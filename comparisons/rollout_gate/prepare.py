"""BTS revision checks, frozen schedule scoring and origin-day sufficient statistics."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

from product.validation import run as scorer
from product.validation.extension.experiment import JUL_SEP
from product.validation.replication import experiment as reader
from tools import extract

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
Q4 = {
    10: "05d14d3fd67fa3e04b97c4d6bc7386f4a6c1cda13d2506cf0e9f0a6c620ed111",
    11: "6d5b68eea3ebb25f3cb2843e701a6c809b5455301b3bbd7802a20d522ed770c8",
    12: "a2af96d186bc9997fef47382b8589198281c9a722286d88f30032af8ee7dcd0f",
}


def compare(batch, labels, seed):
    salt = "alert-desk-v1|" if seed == 0 else f"gate-order-{seed}|"
    roster = [
        (o, p, hashlib.sha256((salt + k).encode()).digest(), k) for o, p, k in batch
    ]
    slots = len(roster) // 10
    b, c = (scorer.choose(roster, slots, m)[1] for m in (0, 1))
    cells = defaultdict(set)
    for o, _, _, key in roster:
        cells[o].add(key)
    if sum(map(len, cells.values())) != len(roster) or len(cells) != 9:
        raise ValueError("incomplete or duplicate schedule")
    for origin, ids in sorted(cells.items()):
        first, second = b & ids, c & ids
        if len(first) != len(second):
            raise ValueError("quota mismatch")
        yield [
            origin,
            len(ids),
            len(first),
            len(first & second),
            sum(labels[k] == 1 for k in first),
            sum(labels[k] == 1 for k in second),
            sum(labels[k] is None for k in first - second),
            sum(labels[k] is None for k in second - first),
        ]


def build(cache):
    scorer.verify_inputs(ROOT)
    model = json.loads((ROOT / "confirmation/artifacts/model.json").read_text())
    sink = io.StringIO()
    writer = csv.writer(sink, lineterminator="\n")
    writer.writerow(
        [
            "day",
            "seed",
            "origin",
            "scheduled",
            "slots",
            "shared",
            "base",
            "candidate",
            "base_unknown",
            "candidate_unknown",
        ]
    )
    counts = {}
    with patch.dict(reader.DIGEST, {**JUL_SEP, **Q4}):
        for month in (4, 5, 6, 7, 8, 10, 11, 12):
            flights, totals = reader.load_month(month, cache, extract)
            counts[str(month)] = {
                **totals,
                "eligible": len(flights),
                "url": reader.SOURCE.format(month),
                "sha256": reader.DIGEST[month],
            }
            print(month, len(flights), flush=True)
            schedule, labels = defaultdict(list), {}
            for row in flights:
                key = row["flight_id"]
                if key in labels:
                    raise ValueError("duplicate")
                score = scorer.january_score(model, row)
                schedule[row["service_date"]].append((row["origin"], score, key))
                labels[key] = row["delay15"] if row["status"] == "completed" else None
            for day, roster in sorted(schedule.items()):
                for seed in range(16):
                    for record in compare(roster, labels, seed):
                        writer.writerow([day, seed, *record])
    return sink.getvalue().encode(), json.dumps(counts, sort_keys=True, indent=2) + "\n"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, default=ROOT / ".cache/gate")
    p.add_argument("--write", action="store_true")
    opts = p.parse_args()
    raw, metadata = build(opts.cache)
    path, sources = OUT / "ledger.csv.gz", OUT / "sources.json"
    if opts.write:
        path.write_bytes(gzip.compress(raw, mtime=0))
        sources.write_text(metadata)
    if gzip.decompress(path.read_bytes()) != raw or sources.read_text() != metadata:
        raise ValueError("unexpected change to archive, scores or ledger")


if __name__ == "__main__":
    main()
