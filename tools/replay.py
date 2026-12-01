"""Gate an airport rollout exclusively on already returned outcomes; log real historical flights and simulated exposures."""

import argparse
import csv
import gzip
import hashlib
import heapq
import io
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from math import log
from pathlib import Path

from flight_rollout.design import ALERT, MIN_LABELS, PROMOTE, ROLLBACK, ROOT, ZONES
from flight_rollout.model import estimates, row_features

SHOCK = int(datetime(2024, 7, 15, tzinfo=UTC).timestamp() // 60)


@dataclass(frozen=True)
class Flight:
    key: str
    origin: str
    t: int
    arrival: int | None
    y: int | None
    base: float
    candidate: float
    hash_fraction: float
    status: str


def assemble(model, data_path=ROOT / "data/flights.csv.gz"):
    flights = []
    counts = Counter()
    with gzip.open(data_path, "rt") as f:
        for row in csv.DictReader(f):
            if int(row["month"]) < 6:
                continue
            counts[row["status"]] += 1
            if not row["scheduled_utc_min"] or not row["scheduled_minutes"]:
                continue
            key = row["flight_id"]
            base, candidate = estimates(model, row_features(row))
            completed = row["status"] == "completed"
            flights.append(
                Flight(
                    key,
                    row["origin"],
                    int(row["scheduled_utc_min"]),
                    int(row["arrival_utc_min"]) if completed else None,
                    int(row["delay15"]) if completed else None,
                    base,
                    candidate,
                    int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")
                    / 2**64,
                    row["status"],
                )
            )
    return sorted(flights, key=lambda x: (x.t, x.key)), counts


class Metrics:
    def __init__(self):
        self.n = 0
        self.brier = 0.0
        self.logloss = 0.0
        self.alerts = 0
        self.tp = 0
        self.fp = 0
        self.late = 0
        self.bins = [[0, 0.0, 0.0] for _ in range(10)]

    def add(self, p, y):
        self.n += 1
        self.brier += (p - y) ** 2
        self.logloss -= log(max(1e-12, p if y else 1 - p))
        alert = p >= ALERT
        self.alerts += alert
        self.tp += int(alert and y)
        self.fp += int(alert and not y)
        self.late += y
        cell = self.bins[min(9, int(p * 10))]
        cell[0] += 1
        cell[1] += p
        cell[2] += y

    def summary(self):
        return {
            "labeled": self.n,
            "late": int(self.late),
            "brier": self.brier / self.n,
            "log_loss": self.logloss / self.n,
            "alerts": int(self.alerts),
            "true_alerts": int(self.tp),
            "false_alerts": int(self.fp),
            "alerts_per_100": 100 * self.alerts / self.n,
            "false_alerts_per_100": 100 * self.fp / self.n,
            "ece_10": sum(abs(p - y) for n, p, y in self.bins) / self.n,
        }


def replay(flights, lag, drill, ledger=None, shock=SHOCK):
    by = defaultdict(list)
    for f in flights:
        by[f.t // 1440].append(f)
    pending = []
    recent = defaultdict(list)
    stage = dict.fromkeys(ZONES, 0.0)
    changed = dict.fromkeys(ZONES, -100000)
    metrics = defaultdict(Metrics)
    reviews = []
    exposures = Counter()
    first_bad = None
    first_rollback = None
    shock_exposure = 0
    for day, cohort in sorted(by.items()):
        now = day * 1440
        start = now - 7 * 1440
        while pending and pending[0][0] <= now:
            arrived, t, _key, o, gap = heapq.heappop(pending)
            if t >= start:
                recent[o].append((t, arrived, gap))
        for o in ZONES:
            recent[o] = [v for v in recent[o] if v[0] >= start]
            known = recent[o]
            damaged_matured = bool(
                drill and o == "ORD" and any(v[0] >= shock for v in known)
            )
            before = stage[o]
            reason = "insufficient_labels"
            gap = sum(v[2] for v in known) / len(known) if known else None
            if len(known) >= MIN_LABELS:
                reason = "hold"
                if gap >= ROLLBACK:
                    reason = "rollback" if before else "adverse_shadow"
                    if before:
                        stage[o] = 0.0
                        changed[o] = day
                    if damaged_matured and first_bad is None:
                        first_bad = now
                    if damaged_matured and before and first_rollback is None:
                        first_rollback = now
                elif gap <= PROMOTE and before < 1 and day - changed[o] >= 3:
                    stage[o] = 0.25 if before == 0 else 1.0
                    changed[o] = day
                    reason = "promote"
            reviews.append(
                [
                    lag,
                    drill,
                    o,
                    now,
                    len(known),
                    max((v[1] for v in known), default=None),
                    round(gap, 9) if gap is not None else None,
                    before,
                    stage[o],
                    reason,
                ]
            )
        for f in cohort:
            altered = bool(drill and f.origin == "ORD" and f.t >= shock)
            new = 1 - f.candidate if altered else f.candidate
            use = f.hash_fraction < stage[f.origin]
            served = new if use else f.base
            exposures[f.origin] += int(use)
            shock_exposure += int(altered and use)
            if f.y is not None:
                for name, p in (
                    ("historical", f.base),
                    ("immediate", new),
                    ("staged", served),
                ):
                    metrics["all", name].add(p, f.y)
                    metrics[f.origin, name].add(p, f.y)
                heapq.heappush(
                    pending,
                    (
                        f.arrival + lag,
                        f.t,
                        f.key,
                        f.origin,
                        (new - f.y) ** 2 - (f.base - f.y) ** 2,
                    ),
                )
            if ledger is not None:
                ledger.writerow(
                    [
                        f.key,
                        f.origin,
                        f.t,
                        f.arrival,
                        f.arrival + lag if f.arrival is not None else None,
                        f.status,
                        f.y,
                        round(f.base, 10),
                        round(new, 10),
                        stage[f.origin],
                        int(use),
                        round(served, 10),
                    ]
                )
    return (
        {
            "label_lag_minutes": lag,
            "injected_incident": bool(drill),
            "forecasted": len(flights),
            "exposed": dict(exposures),
            "injected_predictions_served": shock_exposure,
            "hours_to_adverse_gate": None
            if first_bad is None
            else (first_bad - shock) / 60,
            "hours_to_rollback": None
            if first_rollback is None
            else (first_rollback - shock) / 60,
            "metrics": {
                s: {
                    m: metrics[s, m].summary()
                    for m in ("historical", "immediate", "staged")
                }
                for s in ("all", *ZONES)
            },
        },
        reviews,
    )


def main(model_path, out, data_path=ROOT / "data/flights.csv.gz", shock=SHOCK):
    model = json.loads(model_path.read_text())
    flights, cohort = assemble(model, data_path)
    out.mkdir(parents=True, exist_ok=True)
    studies = []
    gates = []
    with (
        (out / "predictions.csv.gz").open("wb") as binary,
        gzip.GzipFile(filename="", fileobj=binary, mode="wb", mtime=0) as gz,
        io.TextIOWrapper(gz, encoding="utf8", newline="") as f,
    ):
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "flight_id",
                "origin",
                "decision_utc_min",
                "arrival_utc_min",
                "label_available_utc_min",
                "status",
                "delay15",
                "baseline",
                "challenger",
                "rollout_share",
                "served_challenger",
                "served_probability",
            ]
        )
        for lag in (0, 30, 1440):
            for drill in (0, 1):
                values, reviews = replay(
                    flights, lag, drill, w if (lag, drill) == (30, 0) else None, shock
                )
                studies.append(values)
                gates.extend(reviews)
    healthy = {(r[0], r[2], r[3]): r for r in gates if not r[1]}
    for study in studies:
        lag = study["label_lag_minutes"]
        earlier = study["hours_to_adverse_gate"]
        incremental = [
            r[3]
            for r in gates
            if r[0] == lag
            and r[1]
            and r[2] == "ORD"
            and earlier is not None
            and r[3] >= shock + 60 * earlier
            and r[-1] in ("rollback", "adverse_shadow")
            and healthy[(lag, r[2], r[3])][-1] not in ("rollback", "adverse_shadow")
        ]
        study["hours_to_incremental_alarm"] = (
            (min(incremental) - shock) / 60
            if incremental and study["injected_incident"]
            else None
        )
    with (out / "gates.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "lag_minutes",
                "incident",
                "origin",
                "review_utc_min",
                "matured_count",
                "last_label_utc_min",
                "paired_brier_delta",
                "share_before",
                "share_after",
                "action",
            ]
        )
        w.writerows(gates)
    (out / "summary.json").write_text(
        json.dumps(
            {"cohort": dict(cohort), "studies": studies, "shock_utc_min": shock},
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        + "\n"
    )
    for run in studies:
        print(
            run["label_lag_minutes"],
            "incident" if run["injected_incident"] else "historical",
            [
                round(run["metrics"]["all"][m]["brier"], 6)
                for m in ("historical", "immediate", "staged")
            ],
            run["hours_to_rollback"],
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, default=ROOT / "artifacts/model.json")
    p.add_argument("--out", type=Path, default=ROOT / "results")
    p.add_argument("--q4", action="store_true")
    a = p.parse_args()
    main(
        a.model,
        a.out,
        ROOT / "data/q4/flights.csv.gz" if a.q4 else ROOT / "data/flights.csv.gz",
        int(datetime(2024, 11, 15, tzinfo=UTC).timestamp() // 60) if a.q4 else SHOCK,
    )
