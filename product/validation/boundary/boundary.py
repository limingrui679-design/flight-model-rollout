"""Separate schedule variation from cutoff tie variation in the frozen flight replay."""

import argparse
import csv
import gzip
import hashlib
import json
import runpy
from collections import defaultdict
from fractions import Fraction
from math import comb
from pathlib import Path
from typing import NamedTuple

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUTPUT = HERE / "results.json"
SCORER = "156ca49508eaa302361858dc8bbb97dc4b709b80e56991d27f70c47d9619f56c"
PRIOR = "13e05875774500969fa425200a2b6340b0352b4c4d770eb3ca10b11c61a059eb"
DRAWS = 10_000
SEED = 20241212
POLICIES = ("pooled", "quota")
ESTIMANDS = ("fixed", "averaged")


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def load(root):
    folder = root / "product/validation"
    for name, sha in (("run.py", SCORER), ("results.json", PRIOR)):
        check(
            hashlib.sha256((folder / name).read_bytes()).hexdigest() == sha,
            f"Unexpected {name}",
        )
    prior = runpy.run_path(str(folder / "run.py"))
    prior["verify_inputs"](root)
    model = json.loads((root / "confirmation/artifacts/model.json").read_text())
    days = defaultdict(list)
    outcomes = {}
    for january, path in enumerate(
        ("confirmation/results/predictions.csv.gz", "data/january-2025/flights.csv.gz")
    ):
        with gzip.open(root / path, "rt", newline="") as f:
            for r in csv.DictReader(f):
                if january and not (r["scheduled_utc_min"] and r["scheduled_minutes"]):
                    continue
                fid = r["flight_id"]
                check(fid not in outcomes, "Repeated flight")
                scores = (
                    prior["january_score"](model, r)
                    if january
                    else (float(r["baseline"]), float(r["challenger"]))
                )
                tie = hashlib.sha256(("alert-desk-v1|" + fid).encode()).digest()
                days[fid[:10]].append((r["origin"], scores, tie, fid))
                outcomes[fid] = (
                    int(r["delay15"]) if r["status"] == "completed" else None
                )
    return days, outcomes, json.loads((folder / "results.json").read_text())


def allocations(day, slots, local):
    """Allocate the same integer daily capacity before inspecting any score or label."""
    n = len(day)
    check(0 <= slots <= n and n > 0, "Invalid capacity")
    groups = defaultdict(list)
    for row in day:
        groups[row[0] if local else "*"].append(row)
    counts = {key: len(rows) * slots // n for key, rows in groups.items()}
    rank = sorted(groups, key=lambda k: (-(len(groups[k]) * slots % n), k))
    for key in rank[: slots - sum(counts.values())]:
        counts[key] += 1
    check(sum(counts.values()) == slots, "Lost slots")
    return [(groups[k], counts[k]) for k in sorted(groups)]


class Split(NamedTuple):
    certain: set
    boundary: set
    needed: int
    fixed: set


def split(rows, slots, model):
    check(0 <= slots <= len(rows), "Cell capacity out of range")
    ordered = sorted(rows, key=lambda r: (-r[1][model], r[2], r[3]))
    picked = {r[3] for r in ordered[:slots]}
    if (
        not slots
        or slots == len(ordered)
        or ordered[slots - 1][1][model] != ordered[slots][1][model]
    ):
        return Split(picked, set(), 0, picked)
    value = ordered[slots][1][model]
    above = {r[3] for r in ordered if r[1][model] > value}
    boundary = {r[3] for r in ordered if r[1][model] == value}
    need = slots - len(above)
    check(0 < need < len(boundary), "Degenerate tie")
    return Split(above, boundary, need, picked)


class Cell(NamedTuple):
    fixed: int
    averaged: Fraction
    base_hits: int
    challenger_hits: int
    tied: int
    needed: int
    late: int
    constant: int
    # Additive offsets from verified-delay differences under unresolved outcomes.
    fixed_extra: tuple
    averaged_extra: tuple


def evaluate(rows, slots, labels):
    base = split(rows, slots, 0)
    challenger = split(rows, slots, 1)
    # This is checked on every cell. Two split blocks would require a joint law.
    check(not challenger.boundary, "Challenger tie requires a joint permutation")

    def hits(ids):
        return sum(labels[i] == 1 for i in ids)

    fixed = hits(base.fixed)
    other = hits(challenger.fixed)
    late = hits(base.boundary)
    n = len(base.boundary)
    prob = Fraction(base.needed, n) if n else Fraction()
    constant = other - hits(base.certain)
    old = [0, 0]
    expected = [Fraction(), Fraction()]
    for i in base.certain | base.boundary | challenger.fixed:
        if labels[i] is not None:
            continue
        selected = int(i in challenger.fixed)
        d = selected - int(i in base.fixed)
        old[int(d > 0)] += d
        d = selected - (prob if i in base.boundary else int(i in base.certain))
        expected[int(d > 0)] += d
    return Cell(
        other - fixed,
        constant - late * prob,
        fixed,
        other,
        n,
        base.needed,
        late,
        constant,
        tuple(old),
        tuple(expected),
    )


def distribution(cells):
    """Return smallest attainable delta and exact integer counts in ascending order."""
    offset = 0
    counts = [1]
    total = 1
    for cell in cells:
        t, k, h = cell.tied, cell.needed, cell.late
        low, high = max(0, k - (t - h)), min(k, h)
        offset += cell.constant - high
        # Enumerate ties by decreasing baseline hits, so net hits increase.
        weights = [comb(h, j) * comb(t - h, k - j) for j in range(high, low - 1, -1)]
        check(sum(weights) == comb(t, k), "Tie mass")
        # A deterministic contribution can be divided by its common factor.
        if low == high:
            continue
        total *= sum(weights)
        next_counts = [0] * (len(counts) + len(weights) - 1)
        for j, weight in enumerate(weights):
            for i, count in enumerate(counts):
                next_counts[i + j] += weight * count
        counts = next_counts
    check(sum(counts) == total, "Convolution mass")
    exact_mean = Fraction(sum((offset + i) * c for i, c in enumerate(counts)), total)
    check(exact_mean == sum(r.averaged for r in cells), "Marginal expectation")
    return offset, counts


def lottery(cells):
    offset, counts = distribution(cells)
    total = sum(counts)

    def quantile(n):
        cdf = 0
        for i, count in enumerate(counts):
            cdf += count
            if cdf * 40 >= n * total:
                return offset + i
        raise ValueError("Incomplete support")

    win = sum(c for i, c in enumerate(counts) if i + offset > 0)
    loss = sum(c for i, c in enumerate(counts) if i + offset < 0)
    return {
        "support": [offset, offset + len(counts) - 1],
        "q025": quantile(1),
        "median": quantile(20),
        "q975": quantile(39),
        "p_win": win / total,
        "p_tie": (total - win - loss) / total,
        "p_loss": loss / total,
    }


def number(x):
    return round(float(x), 6)


def intervals(days, length):
    """Draw shared dates, preserving paired policies and variable daily capacity."""
    n = len(days)
    rng = np.random.default_rng(SEED + length)
    starts = rng.integers(n, size=(DRAWS, (n + length - 1) // length))
    indices = ((starts[:, :, None] + np.arange(length)) % n).reshape(DRAWS, -1)[:, :n]
    totals = np.asarray(days, dtype=float)[indices].sum(axis=1)
    return np.quantile(100 * totals[:, 1:] / totals[:, :1], [0.025, 0.975], axis=0).T


def summarize(records, sensitivity):
    slots = sum(n for n, _, _ in records)
    cells = {
        name: [c for row in records for c in row[j]]
        for j, name in enumerate(POLICIES, 1)
    }
    values = []
    for n, pooled, quota in records:
        day = [n]
        for method in ESTIMANDS:
            a, b = [
                sum(getattr(r, method) for r in section) for section in (pooled, quota)
            ]
            day.extend((a, b, b - a))
        values.append(day)
    results = {"dates": len(records), "slots": slots}
    ci = {b: intervals(values, b) for b in ([1, 7, 14] if sensitivity else [7])}
    for j, name in enumerate((*POLICIES, "interaction")):
        row = {}
        for i, method in enumerate(ESTIMANDS):
            idx = 3 * i + j
            delta = sum(day[idx + 1] for day in values)
            stats = {
                "delta": delta if i == 0 else number(delta),
                "per100": number(100 * delta / slots),
                "positive_dates": sum(day[idx + 1] > 0 for day in values),
                "negative_dates": sum(day[idx + 1] < 0 for day in values),
            }
            for b, est in ci.items():
                stats[f"ci95_{b}d"] = [number(x) for x in est[idx]]
            if name in cells:
                stats["disruption_bounds"] = [
                    number(
                        delta
                        + sum(getattr(c, method + "_extra")[k] for c in cells[name])
                    )
                    for k in (0, 1)
                ]
            row[method] = stats
        if name in cells:
            current = cells[name]
            row["fixed_hits"] = [
                sum(c.base_hits for c in current),
                sum(c.challenger_hits for c in current),
            ]
            row["ties"] = {
                "cells": len(current),
                "split_cells": sum(c.tied > 0 for c in current),
                "tied_flights": sum(c.tied for c in current),
                "tied_slots": sum(c.needed for c in current),
                "challenger_tied_slots": 0,
            }
            row["lottery"] = lottery(current)
        results[name] = row
    return results


def baseline_check(row, prior):
    for key in ("slots", "dates", "scheduled"):
        check(row[key] == prior[key], key)
    for name in (*POLICIES, "interaction"):
        stats = row[name]["fixed"]
        if name in POLICIES:
            check(row[name]["fixed_hits"] == prior[name + "_hits"], "Hits")
            check(
                stats["disruption_bounds"] == prior[name + "_disruption_bounds"],
                "Bounds",
            )
        for k, v in stats.items():
            if k == "disruption_bounds":
                continue
            check(
                np.allclose(v, prior[name][k], rtol=0, atol=0.000051),
                f"Prior mismatch {name} {k}",
            )


def run(root):
    days, labels, original = load(root)
    out = {}
    for pct in (10, 5, 20):
        ledger = {}
        for date, day in sorted(days.items()):
            slots = len(day) * pct // 100
            groups = [
                [
                    evaluate(group, n, labels)
                    for group, n in allocations(day, slots, local)
                ]
                for local in (False, True)
            ]
            ledger[date] = (slots, *groups)
        reports = {}
        for period, baseline in original.items():
            full = period in ("Q4", "2025-01")
            if pct != 10 and not full:
                continue
            dates = [
                d for d in ledger if d.startswith("2024-" if period == "Q4" else period)
            ]
            stats = summarize([ledger[d] for d in dates], full)
            stats["scheduled"] = sum(len(days[d]) for d in dates)
            if pct == 10:
                baseline_check(stats, baseline)
            reports[period] = stats
        if pct == 10:
            out.update(reports)
        else:
            out.setdefault("capacity_sensitivity", {})[str(pct)] = reports
    out["design"] = {
        "percent": 10,
        "draws": DRAWS,
        "seed_plus_block_length": SEED,
        "scorer_sha256": SCORER,
        "published_sha256": PRIOR,
    }
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT)
    flag = p.add_mutually_exclusive_group()
    flag.add_argument("--write", action="store_true")
    flag.add_argument(
        "--check", action="store_true", help="Compare to the stored output (default)"
    )
    args = p.parse_args()
    out = run(args.root.resolve())
    if args.write:
        OUTPUT.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    else:
        check(out == json.loads(OUTPUT.read_text()), "Boundary results differ")
    print("Verified all five periods, three capacities and both allocation rules.")


if __name__ == "__main__":
    main()
