"""Choose launch airports on two earlier blocks, then open the Q4 ledger."""

import csv
import gzip
import hashlib
import json
from datetime import date, timedelta
from fractions import Fraction
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "comparisons/rollout_gate"
PIN = "5de00de0b5bd5e3a5c890f1ab3613006e9cb68d84dd7d00fe623fd8e44ef9d53"
PORTS = ["ATL", "DEN", "DFW", "JFK", "LAX", "MCO", "ORD", "SEA", "SFO"]


def blocks(raw):
    periods = [(4, 7), (7, 9), (10, 13)]
    totals = [[[[0] * 6 for _ in PORTS] for _ in range(16)] for _ in periods]
    seen = set()
    dates = {date(2025, 4, 1) + timedelta(days=i) for i in range(275)}
    dates = {d for d in dates if d.month != 9}
    for row in csv.DictReader(gzip.decompress(raw).decode().splitlines()):
        d = date.fromisoformat(row.pop("day"))
        i = PORTS.index(row.pop("origin"))
        s = int(row.pop("seed"))
        key = (d, i, s)
        if d not in dates or not 0 <= s < 16 or key in seen:
            raise ValueError("Invalid origin date")
        seen.add(key)
        t = next(j for j, (a, b) in enumerate(periods) if a <= d.month < b)
        roster, slots, shared, base, alt, u, v = (
            int(row[f])
            for f in (
                "scheduled",
                "slots",
                "shared",
                "base",
                "candidate",
                "base_unknown",
                "candidate_unknown",
            )
        )
        if (
            min(roster, slots, shared, base, alt, u, v) < 0
            or max(shared + max(u, v), base + u, alt + v) > slots
            or slots > roster
        ):
            raise ValueError("Invalid paired counts")
        totals[t][s][i] = [
            a + b
            for a, b in zip(
                totals[t][s][i], (slots, base, alt - base, u, v, roster), strict=True
            )
        ]
    if len(seen) != len(dates) * 9 * 16:
        raise ValueError("Incomplete replay")
    for block in totals:
        if any([r[0] for r in seed] != [r[0] for r in block[0]] for seed in block):
            raise ValueError("Tie order changed the budget")
    return totals


def subtotal(sample, ports, field):
    return sum(sample[i][field] for i in ports)


def gain(sample, ports):
    return subtotal(sample, ports, 2)


def subset_table(historical):
    """Rates share one network denominator per historical block."""
    rows = []
    for size in range(len(PORTS) + 1):
        for ports in combinations(range(len(PORTS)), size):
            point = sum(gain(block[0], ports) for block in historical)
            safe = all(
                r[2] >= r[3]
                for block in historical
                for s in block
                for i in ports
                for r in [s[i]]
            )
            floor = min(
                Fraction(gain(s, ports) - subtotal(s, ports, 3), sum(r[0] for r in s))
                for b in historical
                for s in b
            )
            rows.append((ports, point, floor, safe))
    return rows


def choose(rows, k, objective):
    if not 0 <= k <= 9 or objective not in ("hits", "network", "each"):
        raise ValueError("Bad selection")
    feasible = [r for r in rows if len(r[0]) <= k and (objective != "each" or r[3])]
    # In an exact tie prefer fewer switches and the first alphabetical set.
    return min(
        feasible,
        key=lambda r: (-r[1] if objective == "hits" else -r[2], -r[1], len(r[0]), r[0]),
    )


def build():
    raw = (DATA / "ledger.csv.gz").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("Flight ledger changed")
    first, second, final = blocks(raw)
    rows = subset_table((first, second))
    if len(rows) != 512:
        raise ValueError("Not all subsets")
    plan = {}
    for objective in ("hits", "network", "each"):
        plan[objective] = []
        for k in range(10):
            airports, point, rate, safe = choose(rows, k, objective)
            plan[objective].append(
                [list(airports), point, rate.numerator, rate.denominator, safe]
            )
    # Q4 appears only in evaluation, never in the selector.
    prior = json.loads((DATA / "results.json").read_text())
    for r in prior:
        s = final[r["seed"]]
        ids = [PORTS.index(name) for name in r["switches"]]
        change = gain(s, ids)
        match = [
            change,
            change - subtotal(s, ids, 3),
            change + subtotal(s, ids, 4),
            sum(v[0] for v in s),
            sum(v[5] for v in s),
        ]
        if match != [r[x] for x in ("delta", "low", "high", "slots", "departures")]:
            raise ValueError("Prior result mismatch")
    return {
        "ports": PORTS,
        "plan": plan,
        "evaluation": final,
        "first": first[0],
        "second": second[0],
    }


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    body = build()
    payload = (
        "export const measurements = "
        + json.dumps(body, separators=(",", ":"), sort_keys=True)
        + ";\n"
    )
    target = HERE.parent / "public" / "decision-data.js"
    if args.write:
        target.write_text(payload, encoding="utf-8")
    if target.read_text(encoding="utf-8") != payload:
        raise ValueError("Product replay changed")
    print("Rebuilt all 512 switches, 30 choices and 16 final tie orders.")


if __name__ == "__main__":
    main()
