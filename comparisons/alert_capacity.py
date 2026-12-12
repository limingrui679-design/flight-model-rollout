"""Equal-budget comparisons on a frozen schedule with outcomes revealed after selection."""

import csv
import gzip
import hashlib
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("shuffled", "baseline", "challenger")


def quotas(origins, budget):
    n = sum(origins.values())
    if not 0 <= budget <= n or n == 0:
        raise ValueError("infeasible daily budget")
    quota = {k: v * budget // n for k, v in origins.items()}
    rank = sorted(origins, key=lambda k: (-(origins[k] * budget % n), k))
    for k in rank[: budget - sum(quota.values())]:
        quota[k] += 1
    return quota


def choose(rows, model, budget, local):
    def priority(row):
        score = float(row[model]) if model != "shuffled" else 0.0
        return (-score, row["tie"], row["flight_id"])

    ordered = sorted(rows, key=priority)
    if not local:
        return ordered[:budget]
    remaining = quotas(Counter(r["origin"] for r in rows), budget)
    selected = []
    for row in ordered:
        airport = row["origin"]
        if remaining[airport]:
            selected.append(row)
            remaining[airport] -= 1
    return selected


def compute():
    by_day = defaultdict(list)
    with gzip.open(ROOT / "confirmation/results/predictions.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            fid = row["flight_id"]
            row["tie"] = hashlib.sha256(("alert-desk-v1|" + fid).encode()).digest()
            by_day[fid.split("|", 1)[0]].append(row)
    n_days = len(by_day)
    rng = np.random.default_rng(26514)
    boot = rng.integers(n_days, size=(2000, n_days))
    all_delays = sum(
        r["delay15"] == "1" and r["status"] == "completed"
        for day in by_day.values()
        for r in day
    )
    for percent in (5, 10, 20):
        for local in (False, True):
            counts = {m: [] for m in MODELS}
            for date, day in sorted(by_day.items()):
                for model in MODELS:
                    chosen = choose(day, model, len(day) * percent // 100, local)
                    if len(chosen) != len(day) * percent // 100:
                        raise ValueError(f"lost alert slots on {date}")
                    completed = [r for r in chosen if r["status"] == "completed"]
                    hits = sum(r["delay15"] == "1" for r in completed)
                    counts[model].append(
                        [hits, len(completed) - hits, len(chosen) - len(completed)]
                    )
            base = np.array(counts["baseline"])
            for m in MODELS:
                daily = np.array(counts[m])
                hits, false, unknown = daily.sum(axis=0).tolist()
                delta = daily[:, 0] - base[:, 0]
                cap = daily.sum(axis=1)
                interval = np.quantile(
                    100 * delta[boot].sum(axis=1) / cap[boot].sum(axis=1),
                    [0.025, 0.975],
                )
                yield dict(
                    cap_percent=percent,
                    allocation="airport" if local else "pooled",
                    model=m,
                    dates=n_days,
                    scheduled=sum(map(len, by_day.values())),
                    alerts=int(cap.sum()),
                    hits=hits,
                    false_alerts=false,
                    incomplete=unknown,
                    completed_delays=all_delays,
                    recall=f"{100 * hits / all_delays:.4f}",
                    hits_per_100_slots=f"{100 * hits / cap.sum():.4f}",
                    delta_vs_baseline=f"{100 * delta.sum() / cap.sum():.4f}",
                    interval_low=f"{interval[0]:.4f}",
                    interval_high=f"{interval[1]:.4f}",
                )


if __name__ == "__main__":
    result = list(compute())
    w = csv.DictWriter(sys.stdout, result[0], lineterminator="\n")
    w.writeheader()
    w.writerows(result)
