"""Compare alert policies at explicit costs on the frozen confirmation flights."""

import csv
import gzip
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("baseline", "challenger", "served_probability")


def loss(probability, delayed, missed_cost):
    # At equality, alert under all policies.
    alert = probability >= 1 / (1 + missed_cost)
    return int(alert and not delayed) + missed_cost * int(delayed and not alert)


def main():
    daily = defaultdict(lambda: np.zeros((4, 4), dtype=int))
    costs = (1, 2, 4, 9)
    with gzip.open(ROOT / "confirmation/results/predictions.csv.gz", "rt") as stream:
        for row in csv.DictReader(stream):
            if row["status"] != "completed":
                continue
            by_cost = daily[row["flight_id"].split("|")[0]]
            delayed = int(row["delay15"])
            for i, ratio in enumerate(costs):
                by_cost[i, 0] += 1
                for j, model in enumerate(MODELS, start=1):
                    by_cost[i, j] += loss(float(row[model]), delayed, ratio)
    days = np.stack([daily[day] for day in sorted(daily)])
    # Paired resampling keeps the same whole flight dates for each policy.
    rng = np.random.default_rng(42017)
    indices = rng.integers(len(days), size=(2000, len(days)))
    sampled = days[indices].sum(axis=1)
    totals = days.sum(axis=0)
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        (
            "miss_to_false_alert_cost",
            "decision_threshold",
            "policy",
            "flight_dates",
            "completed_flights",
            "cost_per_100",
            "delta_vs_baseline_per_100",
            "date_bootstrap_low",
            "date_bootstrap_high",
        )
    )
    for i, (ratio, row) in enumerate(zip(costs, totals, strict=True)):
        for j, model in enumerate(MODELS, start=1):
            diff = 100 * (sampled[:, i, j] - sampled[:, i, 1]) / sampled[:, i, 0]
            low, high = np.quantile(diff, [0.025, 0.975])
            values = (
                100 * row[j] / row[0],
                100 * (row[j] - row[1]) / row[0],
                low,
                high,
            )
            out.writerow(
                (
                    ratio,
                    f"{1 / (1 + ratio):.3f}",
                    model,
                    len(days),
                    row[0],
                    *(f"{value:.4f}" for value in values),
                )
            )


if __name__ == "__main__":
    main()
