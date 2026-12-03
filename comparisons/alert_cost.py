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
    policies = (*MODELS, "never_alert", "always_alert")
    daily = defaultdict(lambda: np.zeros((4, 1 + len(policies)), dtype=int))
    costs = (1, 2, 4, 9)
    with gzip.open(ROOT / "confirmation/results/predictions.csv.gz", "rt") as stream:
        for row in csv.DictReader(stream):
            if row["status"] != "completed":
                continue
            by_cost = daily[row["flight_id"].split("|")[0]]
            delayed = int(row["delay15"])
            probabilities = [*(float(row[model]) for model in MODELS), 0.0, 1.0]
            for i, ratio in enumerate(costs):
                by_cost[i, 0] += 1
                for j, probability in enumerate(probabilities, start=1):
                    by_cost[i, j] += loss(probability, delayed, ratio)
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
            "delta_vs_never_alert_per_100",
            "never_alert_low",
            "never_alert_high",
            "delta_vs_always_alert_per_100",
            "always_alert_low",
            "always_alert_high",
        )
    )
    for i, (ratio, row) in enumerate(zip(costs, totals, strict=True)):
        # The misses under silence and false alerts under universal alerts
        # exhaust the completed cohort, independently of either prediction model.
        if row[-2] % ratio or row[-2] // ratio + row[-1] != row[0]:
            raise ValueError(
                "Constant-policy losses do not reconcile with observed labels"
            )
        for j, model in enumerate(policies, start=1):
            values = [100 * row[j] / row[0]]
            for reference in (1, len(policies) - 1, len(policies)):
                diff = (
                    100
                    * (sampled[:, i, j] - sampled[:, i, reference])
                    / sampled[:, i, 0]
                )
                low, high = np.quantile(diff, [0.025, 0.975])
                values.extend((100 * (row[j] - row[reference]) / row[0], low, high))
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
