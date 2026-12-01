"""Compare both frozen candidates on identical fourth-quarter outcomes and resample days."""

import argparse
import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from flight_rollout.design import ROOT
from flight_rollout.model import estimates, row_features


def compare(old, new, out):
    original = json.loads(old.read_text())
    revised = json.loads(new.read_text())
    assert {"season_sin", "season_cos"}.isdisjoint(revised["weights"])
    assert {"season_sin", "season_cos"} <= original["weights"].keys()
    sums = defaultdict(lambda: np.zeros(4))
    air = defaultdict(lambda: np.zeros(4))
    with gzip.open(ROOT / "data/q4/flights.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            if r["status"] != "completed":
                continue
            x = row_features(r)
            y = int(r["delay15"])
            base, old_p = estimates(original, x)
            base2, new_p = estimates(revised, x)
            assert base == base2
            assert estimates(revised, {**x, "month": 1})[1] == new_p
            row = np.array([1, (base - y) ** 2, (old_p - y) ** 2, (new_p - y) ** 2])
            sums[r["service_date"]] += row
            air[x["origin"]] += row
    days = np.array([sums[k] for k in sorted(sums)])
    rng = np.random.default_rng(54821)
    idx = rng.integers(0, len(days), size=(4000, len(days)))
    pools = days[idx].sum(axis=1)
    total = days.sum(axis=0)

    def scores(group):
        return dict(
            zip(
                ("baseline", "original", "revised"),
                (group[1:] / group[0]).tolist(),
                strict=True,
            )
        )

    info = {
        "completed_flights": int(total[0]),
        "dates": len(days),
        "brier": scores(total),
        "airports": {k: scores(g) for k, g in air.items()},
        "paired_differences": {},
    }
    for a, method in ((1, "baseline"), (2, "original")):
        dif = (pools[:, 3] - pools[:, a]) / pools[:, 0]
        info["paired_differences"]["revised_minus_" + method] = {
            "mean": float((total[3] - total[a]) / total[0]),
            "date_cluster_95": np.quantile(dif, [0.025, 0.975]).tolist(),
        }
    (out / "matched-models.json").write_text(
        json.dumps(info, indent=2, sort_keys=True) + "\n"
    )
    print(info["brier"], info["paired_differences"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original", type=Path, default=ROOT / "artifacts/model.json")
    p.add_argument(
        "--revised", type=Path, default=ROOT / "confirmation/artifacts/model.json"
    )
    p.add_argument("--out", type=Path, default=ROOT / "confirmation/results")
    a = p.parse_args()
    compare(a.original, a.revised, a.out)
