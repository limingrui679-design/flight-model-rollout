"""Independent vectorized time-window, routing and settlement audit, plus a live service smoke check."""

import argparse
import gzip
import hashlib
import json
from math import isclose
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import numpy as np
import pandas as pd

from flight_rollout.design import ALERT, MIN_LABELS, PROMOTE, ROLLBACK, ROOT, ZONES
from flight_rollout.model import estimates
from flight_rollout.service import release_states, server


def close(a, b, tol=2e-8):
    if not isclose(float(a), float(b), abs_tol=tol, rel_tol=0):
        raise AssertionError(f"{a} != {b}")


def service_check(model, gates):
    row = {
        "carrier": "DL",
        "origin": "ATL",
        "destination": "JFK",
        "hour": 9,
        "minute": 15,
        "weekday": 2,
        "month": 6,
        "scheduled_minutes": 135,
    }
    client = build_opener(ProxyHandler({}))
    with server("127.0.0.1", 0, model, gates) as s:
        thread = Thread(target=s.serve_forever, daemon=True)
        thread.start()
        addr = f"http://127.0.0.1:{s.server_port}"
        try:
            with client.open(addr + "/health", timeout=5) as response:
                assert json.load(response)["status"] == "ok"

            def post(payload, endpoint="/predict"):
                request = Request(
                    addr + endpoint,
                    data=json.dumps(payload).encode(),
                    headers={"Content-Type": "application/json"},
                )
                with client.open(request, timeout=5) as r:
                    return json.load(r)

            result = post(row)
            base, challenger = estimates(model, row)
            close(base, result["baseline_probability"])
            close(challenger, result["challenger_probability"])
            assert post({**row, "origin": "SFO"})["cold_start_origin"]
            for (origin, day), share in list(gates.items())[:12]:
                dest = "LAX"
                route = post(
                    {
                        "schedule": {**row, "origin": origin, "destination": dest},
                        "flight_id": "example-leg",
                        "review_date": day,
                    },
                    "/route",
                )
                assert route["archived_challenger_share"] == share
                use = (
                    int.from_bytes(hashlib.sha256(b"example-leg").digest()[:8], "big")
                    < share * 2**64
                )
                assert (
                    route["served_probability"]
                    == route[
                        "challenger_probability" if use else "baseline_probability"
                    ]
                )
            for invalid in (
                {**row, "actual_arrival_delay": 41},
                {**row, "hour": 24},
                {**row, "scheduled_minutes": False},
            ):
                try:
                    post(invalid)
                except HTTPError as error:
                    assert error.code == 400
                else:
                    raise AssertionError("accepted an invalid forecast feature")
        finally:
            s.shutdown()
            thread.join(timeout=3)


def check(out, modelpath, data_dir=ROOT / "data"):
    model = json.loads(modelpath.read_text())
    service_check(model, release_states(out / "gates.csv"))
    raw = data_dir / "flights.csv.gz"
    coverage = json.loads((data_dir / "coverage.json").read_text())
    assert (
        hashlib.sha256(gzip.decompress(raw.read_bytes())).hexdigest()
        == coverage["sha256_uncompressed"]
    )
    assert len(json.loads((data_dir / "sources.json").read_text())) == (
        3 if data_dir.name == "q4" else 9
    )
    assert set(model["origins"]) == set(ZONES) - {"SFO"}
    assert model["C"] == float(
        min(model["validation_loss"], key=model["validation_loss"].get)
    )
    report = json.loads((out / "summary.json").read_text())
    shock = report["shock_utc_min"]
    pred = pd.read_csv(out / "predictions.csv.gz")
    assert pred.flight_id.is_unique
    raw_df = pd.read_csv(
        raw,
        usecols=[
            "flight_id",
            "origin",
            "service_date",
            "month",
            "scheduled_utc_min",
            "arrival_utc_min",
            "delay15",
            "status",
        ],
    )
    test = raw_df.loc[raw_df.month >= 6]
    assert test.status.value_counts().to_dict() == report["cohort"]
    expected = test.dropna(subset=["scheduled_utc_min"])
    assert set(pred.flight_id) == set(expected.flight_id)
    assert (
        pred.set_index("flight_id").status.sort_index()
        == expected.set_index("flight_id").status.sort_index()
    ).all()
    full = (
        pred[pred.status == "completed"]
        .copy()
        .sort_values(["decision_utc_min", "flight_id"])
    )
    assert (
        full.delay15.notna().all()
        and pred.loc[pred.status != "completed", "delay15"].isna().all()
    )
    assert (full.decision_utc_min <= full.arrival_utc_min).all() and (
        full.arrival_utc_min + 30 == full.label_available_utc_min
    ).all()
    z = full.set_index("flight_id")
    rr = expected[expected.status == "completed"].set_index("flight_id").loc[z.index]
    assert np.all(rr.arrival_utc_min == z.arrival_utc_min) and np.all(
        rr.delay15 == z.delay15
    )
    digests = [
        int(hashlib.sha256(k.encode()).hexdigest()[:16], 16) for k in pred.flight_id
    ]
    assigned = np.array(
        [
            int(d < share * 2**64)
            for d, share in zip(digests, pred.rollout_share, strict=True)
        ]
    )
    assert np.array_equal(assigned, pred.served_challenger) and np.allclose(
        np.where(assigned, pred.challenger, pred.baseline),
        pred.served_probability,
        rtol=0,
        atol=1e-9,
    )
    gates = pd.read_csv(out / "gates.csv")
    audit = 0
    for (lag, drill, o), group in gates.groupby(["lag_minutes", "incident", "origin"]):
        q = full[full.origin == o]
        t = q.decision_utc_min.to_numpy()
        a = q.arrival_utc_min.to_numpy() + lag
        y = q.delay15.to_numpy()
        base = q.baseline.to_numpy()
        new = q.challenger.to_numpy()
        if drill and o == "ORD":
            new = np.where(t >= shock, 1 - new, new)
        dif = (new - y) ** 2 - (base - y) ** 2
        previous = 0.0
        last_change = -100000
        for r in group.itertuples():
            now = r.review_utc_min
            lo = np.searchsorted(t, now - 7 * 1440)
            hi = np.searchsorted(t, now)
            eligible = a[lo:hi] <= now
            n = int(sum(eligible))
            assert n == r.matured_count
            assert previous == r.share_before
            if n:
                assert r.last_label_utc_min == max(a[lo:hi][eligible])
                gap = np.mean(dif[lo:hi][eligible])
                close(gap, r.paired_brier_delta)
            else:
                assert np.isnan(r.paired_brier_delta) and np.isnan(r.last_label_utc_min)
            next_share = previous
            if n >= MIN_LABELS and gap >= ROLLBACK:
                next_share = 0.0
            elif n >= MIN_LABELS and gap <= PROMOTE and now // 1440 - last_change >= 3:
                next_share = {0.0: 0.25, 0.25: 1.0, 1.0: 1.0}[previous]
            if next_share != previous:
                last_change = now // 1440
            assert r.share_after == next_share
            previous = next_share
            audit += 1
    for study in report["studies"]:
        lag = study["label_lag_minutes"]
        drill = int(study["injected_incident"])
        study_gates = gates[(gates.lag_minutes == lag) & (gates.incident == drill)]
        share = {
            (r.origin, r.review_utc_min): r.share_after
            for r in study_gates.itertuples()
        }
        a = np.array(
            [
                d < share[o, int(t // 1440) * 1440] * 2**64
                for d, o, t in zip(
                    digests, pred.origin, pred.decision_utc_min, strict=True
                )
            ]
        )
        assert int(sum(a)) == sum(study["exposed"].values())
        new = pred.challenger.to_numpy().copy()
        if drill:
            damaged = (pred.origin == "ORD") & (pred.decision_utc_min >= shock)
            new[damaged] = 1 - new[damaged]
            assert study["injected_predictions_served"] == int(a[damaged].sum())
        for name, p in (
            ("historical", pred.baseline.to_numpy()),
            ("immediate", new),
            ("staged", np.where(a, new, pred.baseline.to_numpy())),
        ):
            for org in ("all", *ZONES):
                take = (pred.status == "completed") & (
                    (pred.origin == org) if org != "all" else True
                )
                obs = pred.delay15.to_numpy()[take]
                pp = p[take]
                m = study["metrics"][org][name]
                triggered = pp >= ALERT
                assert len(obs) == m["labeled"]
                close(np.mean((obs - pp) ** 2), m["brier"])
                close(-np.mean(np.log(np.where(obs == 1, pp, 1 - pp))), m["log_loss"])
                assert int(sum(triggered & (obs == 0))) == m["false_alerts"]
    print(
        f"{len(pred):,} scheduled predictions; {len(full):,} verified outcomes; {audit:,} reconstructed gates; six release scenarios and the HTTP interface passed."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "results")
    p.add_argument("--model", type=Path, default=ROOT / "artifacts/model.json")
    p.add_argument("--q4", action="store_true")
    a = p.parse_args()
    check(a.out, a.model, ROOT / "data/q4" if a.q4 else ROOT / "data")
