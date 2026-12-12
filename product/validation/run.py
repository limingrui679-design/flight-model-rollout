"""Reproduce from https://github.com/limingrui679-design/flight-model-rollout/tree/efdd75ccf957637186937f7243dc2b7b6817bad9."""

import argparse
import csv
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np

FILES = {
    "confirmation/results/predictions.csv.gz": "c247b35bbeb4d582f420e476df326049067ad4a615aa02baeaac48dd30cf389d",
    "data/january-2025/flights.csv.gz": "59f35be798bafc04c190497803d749d907e292734c20148b1a180e2ccdf07fbd",
    "confirmation/artifacts/model.json": "96520a640ea581bce863d07d0678ecb62f51a23ef1e785ac548fe51992013b18",
}
HERE = Path(__file__).resolve().parent


def verify_inputs(root):
    for name, digest in FILES.items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected file digest: {name}")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("repo", type=Path, nargs="?", default=Path.cwd())
    cli.add_argument(
        "--write", action="store_true", help="replace the output next to the script"
    )
    args = cli.parse_args()
    root = args.repo.resolve()
    verify_inputs(root)
    result = compute(root)
    out = HERE / "results.json"
    if args.write:
        out.write_text(
            json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        )
    elif not out.exists() or json.loads(out.read_text()) != result:
        raise ValueError(f"Results disagree with {out.name}")
    print(f"Verified {len(FILES)} inputs and {out.name}.")


def january_score(model, row):
    """Same ten-decimal frozen scores as the source repository, schedule only."""
    o, d, c = (row[k] for k in ("origin", "destination", "carrier"))
    hour, minute = int(row["hour"]), int(row["minute"])
    band = hour // 3
    angle = 2 * math.pi * (hour + minute / 60) / 24
    tokens = [
        f"origin={o}",
        f"destination={d}",
        f"carrier={c}",
        f"route={o}/{d}",
        f"weekday={int(row['weekday'])}",
        f"clock={band}",
        f"origin_clock={o}/{band}",
        f"destination_clock={d}/{band}",
        f"carrier_clock={c}/{band}",
        f"operator_route={c}/{o}/{d}",
    ]
    values = dict.fromkeys(tokens, 1.0)
    values.update(
        clock_sin=math.sin(angle),
        clock_cos=math.cos(angle),
        season_sin=0.0,
        season_cos=1.0,
        duration=int(row["scheduled_minutes"]) / 300,
    )
    z = model["intercept"] + sum(
        v * model["weights"].get(k, 0.0) for k, v in values.items()
    )
    prob = 1 / (1 + math.exp(-max(-35.0, min(35.0, z))))
    base = model["origin_band"].get(
        f"{o}/{band}", model["pooled_band"].get(str(band), model["rate"])
    )
    return round(base, 10), round(prob, 10)


def choose(roster, slots, model):
    origins = Counter(row[0] for row in roster)
    n = len(roster)
    cap = {key: count * slots // n for key, count in origins.items()}
    priority = sorted(cap, key=lambda k: (-(origins[k] * slots % n), k))
    for key in priority[: slots - sum(cap.values())]:
        cap[key] += 1
    ranked = sorted(roster, key=lambda r: (-r[1][model], r[2], r[3]))
    pooled = {row[3] for row in ranked[:slots]}
    quota = set()
    for airport, _, _, fid in ranked:
        if cap[airport]:
            quota.add(fid)
            cap[airport] -= 1
    assert len(pooled) == len(quota) == slots
    return pooled, quota


def daily_totals(roster, truth):
    slots = len(roster) // 10
    (b0, b1), (c0, c1) = (choose(roster, slots, m) for m in (0, 1))

    # Reveal completion and arrival status only after all four queues are fixed.
    def hits(queue):
        return sum(truth[f] == 1 for f in queue)

    def unknown(queue):
        return sum(truth[f] is None for f in queue)

    return [
        slots,
        hits(b0),
        hits(c0),
        hits(b1),
        hits(c1),
        unknown(b0 - c0),
        unknown(c0 - b0),
        unknown(b1 - c1),
        unknown(c1 - b1),
    ]


def summarize(days, sensitivity=False):
    a = np.asarray(days, dtype=np.int64)
    n = len(a)
    s, b, c, qb, qc, ub, uc, uqb, uqc = a.sum(axis=0).tolist()
    diffs = np.column_stack([a[:, 2] - a[:, 1], a[:, 4] - a[:, 3]])
    x = np.column_stack([a[:, 0], diffs, diffs[:, 1] - diffs[:, 0]])
    out = {
        "dates": n,
        "slots": s,
        "pooled_hits": [b, c],
        "quota_hits": [qb, qc],
        "pooled_disruption_bounds": [c - b - ub, c - b + uc],
        "quota_disruption_bounds": [qc - qb - uqb, qc - qb + uqc],
    }
    names = ("pooled", "quota", "interaction")
    for j, name in enumerate(names, 1):
        v = x[:, j]
        out[name] = {
            "delta": int(v.sum()),
            "per100": round(float(v.sum() * 100 / s), 4),
            "positive_dates": int((v > 0).sum()),
            "negative_dates": int((v < 0).sum()),
        }
    for length in [1, 7, 14] if sensitivity else [7]:
        # Circular moving blocks, one common date index for every policy.
        rng = np.random.default_rng(20241212 + length)
        starts = rng.integers(n, size=(10000, (n + length - 1) // length))
        ids = ((starts[:, :, None] + np.arange(length)) % n).reshape(len(starts), -1)[
            :, :n
        ]
        draws = x[ids].sum(axis=1)
        intervals = np.quantile(
            100 * draws[:, 1:] / draws[:, :1], [0.025, 0.975], axis=0
        )
        for j, name in enumerate(names):
            out[name][f"ci95_{length}d"] = intervals[:, j].round(4).tolist()
    return out


def compute(root):
    model = json.loads((root / "confirmation/artifacts/model.json").read_text())
    plan, outcomes = defaultdict(list), {}
    for j, path in enumerate(list(FILES)[:2]):
        with gzip.open(root / path, "rt") as stream:
            for row in csv.DictReader(stream):
                if j and not (row["scheduled_utc_min"] and row["scheduled_minutes"]):
                    continue
                fid = row["flight_id"]
                assert fid not in outcomes
                scores = (
                    january_score(model, row)
                    if j
                    else (float(row["baseline"]), float(row["challenger"]))
                )
                tie = hashlib.sha256(("alert-desk-v1|" + fid).encode()).digest()
                plan[fid[:10]].append((row["origin"], scores, tie, fid))
                outcomes[fid] = (
                    int(row["delay15"]) if row["status"] == "completed" else None
                )
    dates = sorted(plan)
    assert (
        len(dates) == 123
        and (date.fromisoformat(dates[-1]) - date.fromisoformat(dates[0])).days == 122
    )
    values = {d: daily_totals(plan[d], outcomes) for d in dates}
    periods = {"Q4": [d for d in dates if d.startswith("2024")]}
    for month in sorted({d[:7] for d in dates}):
        periods[month] = [d for d in dates if d.startswith(month)]
    output = {}
    for period, keys in periods.items():
        output[period] = summarize(
            [values[k] for k in keys], period in ("Q4", "2025-01")
        )
        output[period]["scheduled"] = sum(len(plan[k]) for k in keys)
    assert output["Q4"]["quota_hits"] == [1458, 1716] and output["Q4"][
        "pooled_hits"
    ] == [1487, 1435]
    assert output["2025-01"]["quota_disruption_bounds"] == [-7, 73]
    assert output["2025-01"]["quota"]["delta"] == 32
    return output


if __name__ == "__main__":
    main()
