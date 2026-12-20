"""Learn switches on two historical blocks, replay on an untouched quarter."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ORIGINS = ("ATL", "DEN", "DFW", "JFK", "LAX", "MCO", "ORD", "SEA", "SFO")


def choose(first, second):
    """Gain uses verified arrivals. Lower bound debits unshared incumbent unknowns."""
    evidence = []
    for block in (first, second):
        by = block.groupby("origin")[["candidate", "base", "base_unknown"]].sum()
        if tuple(by.index) != ORIGINS:
            raise ValueError("origin missing")
        gain = by.candidate - by.base
        evidence.append((gain, gain - by.base_unknown))
    naive = evidence[0][0] + evidence[1][0] > 0
    safe = (evidence[0][1] > 0) & (evidence[1][1] > 0)
    return {
        "baseline": [],
        "candidate": list(ORIGINS),
        "past_gain": list(naive[naive].index),
        "two_blocks": list(safe[safe].index),
    }


def check_ledger(data):
    if (
        set(data.seed) != set(range(16))
        or data.duplicated(["seed", "day", "origin"]).any()
    ):
        raise ValueError("missing seed or duplicate cell")
    expected = [
        *pd.date_range("2025-04-01", "2025-08-31"),
        *pd.date_range("2025-10-01", "2025-12-31"),
    ]
    if sorted(data.day.unique()) != expected:
        raise ValueError("calendar mismatch")
    groups = data.groupby(["seed", "day"])
    if len(groups) != len(expected) * 16 or not groups.size().eq(9).all():
        raise ValueError("incomplete city-days")
    if not (groups.slots.sum() == groups.scheduled.sum() // 10).all():
        raise ValueError("slot violation")
    if (
        not data.groupby(["day", "origin"])[["scheduled", "slots"]]
        .nunique()
        .eq(1)
        .all()
        .all()
    ):
        raise ValueError("tie order altered schedule")
    if (data.select_dtypes("number") < 0).any().any() or (
        data.shared > data.slots
    ).any():
        raise ValueError("invalid count")
    for policy in ["base", "candidate"]:
        u = data[policy + "_unknown"]
        if ((data[policy] + u > data.slots) | (u > data.slots - data.shared)).any():
            raise ValueError("unpaired outcome")


def audit(data):
    check_ledger(data)
    results = []
    dates = np.random.default_rng(814).integers(92, size=(10000, 14))
    draw = ((dates[:, :, None] + np.arange(7)) % 92).reshape(10000, -1)[:, :92]
    for seed, ledger in data.groupby("seed"):
        rules = choose(
            ledger[ledger.day.dt.month <= 6], ledger[ledger.day.dt.month.between(7, 8)]
        )
        hold = ledger.loc[ledger.day.dt.month >= 10].copy()
        base = int(hold.base.sum())
        for policy, active in rules.items():
            on = hold.origin.isin(active)
            changes = (hold.candidate - hold.base).where(on, 0)
            daily = changes.groupby(hold.day).sum().to_numpy()
            capacity = hold.groupby("day").slots.sum().to_numpy()
            rates = 100 * daily[draw].sum(axis=1) / capacity[draw].sum(axis=1)
            lo, hi = np.quantile(rates, [0.025, 0.975])
            delta = int(changes.sum())
            results.append(
                {
                    "seed": int(seed),
                    "policy": policy,
                    "switches": active,
                    "departures": int(hold.scheduled.sum()),
                    "slots": int(capacity.sum()),
                    "verified_hits": base + delta,
                    "delta": delta,
                    "low": delta - int(hold.loc[on, "base_unknown"].sum()),
                    "high": delta + int(hold.loc[on, "candidate_unknown"].sum()),
                    "paired_per100": round(100 * delta / int(capacity.sum()), 4),
                    "block_interval": [round(float(x), 4) for x in (lo, hi)],
                }
            )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    df = pd.read_csv(HERE / "ledger.csv.gz", parse_dates=["day"])
    results = audit(df)
    target = HERE / "results.json"
    if parser.parse_args().write:
        target.write_text(json.dumps(results, indent=2) + "\n")
    if json.loads(target.read_text()) != results:
        raise ValueError("decision changes")
    print("Verified 16 tie orders and 64 switch policies on a full quarter.")
