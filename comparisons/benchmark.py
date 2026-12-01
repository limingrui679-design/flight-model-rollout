"""Score the archived service responses and disclose uncertainty across probability bands."""

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss


def measure():
    rows = []
    for period, prefix in (("summer", ""), ("Q4", "confirmation/")):
        frame = pd.read_csv(prefix + "results/predictions.csv.gz")
        frame = frame[frame.status == "completed"]
        for model in ("baseline", "challenger", "served_probability"):
            probability = frame[model].to_numpy()
            outcome = frame.delay15.to_numpy()
            score = brier_score_loss(outcome, probability)
            if abs(score - np.mean((probability - outcome) ** 2)) > 1e-12:
                raise ValueError((period, model))
            for k in range(10):
                lower, upper = k / 10, (k + 1) / 10
                keep = (probability >= lower) & (
                    (probability < upper) if k < 9 else (probability <= upper)
                )
                n = int(keep.sum())
                if n:
                    predicted = float(probability[keep].mean())
                    actual = float(outcome[keep].mean())
                    rows.append(
                        [
                            period,
                            model,
                            lower,
                            upper,
                            n,
                            round(predicted, 6),
                            round(actual, 6),
                            round(100 * (actual - predicted), 4),
                            round(score, 8),
                        ]
                    )
    return [
        "period",
        "policy",
        "band_from",
        "band_to",
        "completed_flights",
        "mean_predicted",
        "observed_rate",
        "observed_minus_predicted_pp",
        "period_brier",
    ], rows


if __name__ == "__main__":
    import csv
    import sys

    columns, records = measure()
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(columns)
    output.writerows(records)
