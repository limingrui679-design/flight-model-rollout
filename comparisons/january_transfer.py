"""Replay the frozen Q4 models on the next official BTS service month."""

import argparse
import csv
import gzip
import json
from pathlib import Path

from flight_rollout.design import ROOT
from flight_rollout.model import estimates, row_features
from tools.extract import extract

FOLDER = ROOT / "data/january-2025"


def scored():
    model = json.loads((ROOT / "confirmation/artifacts/model.json").read_text())
    with gzip.open(FOLDER / "flights.csv.gz", "rt") as data:
        for row in csv.DictReader(data):
            if not row["service_date"].startswith("2025-01-"):
                raise ValueError("out-of-period flight")
            if not row["scheduled_utc_min"] or not row["scheduled_minutes"]:
                continue
            baseline, revised = estimates(model, row_features(row))
            yield {
                **row,
                "baseline": f"{baseline:.10f}",
                "challenger": f"{revised:.10f}",
            }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--raw", type=Path, required=True, help="directory holding 2025-01.zip"
    )
    args = p.parse_args()
    extract(args.raw, FOLDER, FOLDER, year=2025)
