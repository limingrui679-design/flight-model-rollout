"""Compare equal-sized alert queues on the flights where their choices disagree."""

import csv
import gzip
import hashlib
import sys
from collections import Counter, defaultdict
from itertools import chain

from .alert_capacity import ROOT, choose
from .january_transfer import scored


def measure():
    by_date = defaultdict(list)
    with gzip.open(ROOT / "confirmation/results/predictions.csv.gz", "rt") as f:
        for r in chain(csv.DictReader(f), scored()):
            fid = r["flight_id"]
            r["tie"] = hashlib.sha256(("alert-desk-v1|" + fid).encode()).digest()
            by_date[fid.split("|", 1)[0]].append(r)
    for pct in (5, 10, 20):
        for local in (False, True):
            periods = defaultdict(Counter)
            examples = {}
            for date, day in sorted(by_date.items()):
                slots = len(day) * pct // 100
                groups = (date[:7], "Q4") if date.startswith("2024-") else (date[:7],)
                queues = [
                    {r["flight_id"]: r for r in choose(day, m, slots, local)}
                    for m in ("baseline", "challenger")
                ]
                base, trial = queues
                assert len(base) == len(trial) == slots
                shared = len(base.keys() & trial.keys())
                counts = Counter(slots=slots, shared=shared, swapped=slots - shared)
                for name, queue, other in (("base", base, trial), ("new", trial, base)):
                    for fid in sorted(queue.keys() - other.keys()):
                        rec = queue[fid]
                        if rec["status"] != "completed":
                            counts[name + "_unknown"] += 1
                        elif rec["delay15"] == "1":
                            counts[name + "_delay"] += 1
                            for period in groups:
                                examples.setdefault((period, name), fid)
                for period in groups:
                    periods[period].update(counts)
            for month, g in periods.items():
                delta = g["new_delay"] - g["base_delay"]
                # Unfinished flights are never double-counted. They count only in the sensitivity endpoint.
                yield {
                    "scenario": f"{month} / {pct}% / {'airport' if local else 'pooled'}",
                    "slots": g["slots"],
                    "both": g["shared"],
                    "swapped_each": g["swapped"],
                    "baseline_only_delays": g["base_delay"],
                    "challenger_only_delays": g["new_delay"],
                    "baseline_only_incomplete": g["base_unknown"],
                    "challenger_only_incomplete": g["new_unknown"],
                    "net_completed_delays": delta,
                    "disruption_low": delta - g["base_unknown"],
                    "disruption_high": delta + g["new_unknown"],
                    "baseline_example": examples.get((month, "base"), "none"),
                    "challenger_example": examples.get((month, "new"), "none"),
                }


if __name__ == "__main__":
    rows = list(measure())
    out = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
