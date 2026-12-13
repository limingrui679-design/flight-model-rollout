"""Balance routes before scoring an equal number of daily alert slots."""

import argparse
import hashlib
import json
import runpy
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DESIGN = "e266a3629b44f0c01feea56a935ea171d38337f7819c3ac5aca2e1281bcfa27d"
JUL_SEP = {
    7: "74309a3a734d5104b4c212390c06eb3acacff15124b9cea49ba7d69a609a0d19",
    8: "405668b8a807266236a635efbc1e9364abfb756db1a5c895e45abc9c7b7684f1",
    9: "adc722b1c14944451b20ddcdbeec69bbc092310ab8044f758b8f4b82fde8d017",
}


def require(test, detail):
    if not test:
        raise ValueError(detail)


def digest(text):
    return hashlib.sha256(text.encode()).digest()


def pair(days, width, seed):
    """Construct equal cell weights without using outcomes or model scores."""
    for service, roster in sorted(days.items()):
        if not width:
            yield service, roster
            continue
        strata = defaultdict(lambda: [[], []])
        for side in (0, 1):
            for x in roster[side]:
                strata[(x[4], x[5] // width)][side].append(x)
        matched = [[], []]
        for both in strata.values():
            n = min(map(len, both))
            if not n:
                continue
            for batch, side in zip(matched, both):
                batch.extend(
                    sorted(side, key=lambda x: digest(f"overlap-v1|{seed}|{x[3]}"))[:n]
                )
        a, b = [Counter((r[4], r[5] // width) for r in side) for side in matched]
        require(a == b and a and len(matched[0]) >= 10, "no common distribution")
        yield service, matched


def evaluate(days, width, seed, prior, labels, detail=False):
    counts = Counter()
    series = [[], []]
    cells = 0
    for service, matched in pair(days, width, seed):
        if width:
            cells += len({(x[4], x[5] // width) for x in matched[0]})
        for j, rows in enumerate(matched):
            counts[j] += len(rows)
            roster = [x[:4] for x in rows]
            result = prior["daily_totals"](roster, labels)
            require(
                result[0] == len(rows) // 10 and max(result[1:5]) <= result[0],
                "daily cap",
            )
            series[j].append(result)
    totals = np.array(series, dtype=int)
    out = {
        "band_hours": width,
        "seed": seed,
        "rosters": [counts[0], counts[1]],
        "slots": totals[:, :, 0].sum(1).tolist(),
    }
    if width:
        require(np.array_equal(*totals[:, :, 0]), "unequal capacity")
        out["occupied_strata"] = cells
    for j, (key, offset) in enumerate([("pooled", 1), ("quota", 3)]):
        pairs = totals[:, :, offset : offset + 2].sum(axis=1)
        diffs = totals[:, :, offset + 1] - totals[:, :, offset]
        point = 100 * diffs.sum(axis=1) / np.array(out["slots"])
        require(
            (pairs[:, 1] - pairs[:, 0] == diffs.sum(axis=1)).all(), "hit accounting"
        )
        info = {
            "hits": pairs.tolist(),
            "delta_per100": point.round(5).tolist(),
            "new_minus_original": round(float(point[1] - point[0]), 5),
        }
        if detail:
            u = totals[:, :, 5 + 2 * j : 7 + 2 * j].sum(axis=1)
            bounds = (
                100
                * (diffs.sum(axis=1)[:, None] + u * np.array([-1, 1]))
                / np.array(out["slots"])[:, None]
            )
            info["unknown_bounds"] = bounds.round(5).tolist()
            info["gap_bounds"] = [
                round(float(bounds[1, t] - bounds[0, 1 - t]), 5) for t in (0, 1)
            ]
            n = len(days)
            starts = np.random.default_rng(25317).integers(
                n, size=(10000, (n + 6) // 7)
            )
            ids = ((starts[:, :, None] + np.arange(7)) % n).reshape(10000, -1)[:, :n]
            effect = 100 * diffs[:, ids].sum(2) / totals[:, :, 0][:, ids].sum(2)
            info["intervals"] = (
                np.quantile(
                    np.vstack([effect, effect[1] - effect[0]]), [0.025, 0.975], axis=1
                )
                .round(5)
                .T.tolist()
            )
        out[key] = info
    if detail and width:
        out["audit_by_date"] = totals.transpose(1, 0, 2).tolist()
    return out


def study(root, cache):
    prior_dir = root / "product" / "validation"
    sys.path.insert(0, str(root))
    from tools import extract

    prior = runpy.run_path(str(prior_dir / "run.py"))
    prior["verify_inputs"](root)
    source = runpy.run_path(str(prior_dir / "replication/experiment.py"))
    source["DIGEST"].update(JUL_SEP)
    model = json.loads((root / "confirmation/artifacts/model.json").read_text())
    require(
        hashlib.sha256((HERE / "design.txt").read_bytes()).hexdigest() == DESIGN,
        "plan changed",
    )
    data = {"sources": source["DIGEST"], "quarters": {}}
    bars = []
    for start in (4, 7):
        key = "Q2" if start == 4 else "Q3"
        days = defaultdict(lambda: [[], []])
        truth = {}
        counts = {}
        for month in range(start, start + 3):
            events, counts[str(month)] = source["load_month"](month, cache, extract)
            for row in events:
                side = int(row["origin"] in source["OTHER"])
                fid = row["flight_id"]
                require(fid not in truth, "duplicate")
                days[row["service_date"]][side].append(
                    (
                        row["origin"],
                        prior["january_score"](model, row),
                        digest("alert-desk-v1|" + fid),
                        fid,
                        row["destination"],
                        int(row["hour"]),
                    )
                )
                truth[fid] = row["delay15"] if row["status"] == "completed" else None
        require(
            len(days) == (date(2025, start + 3, 1) - date(2025, start, 1)).days,
            "missing days",
        )
        reference = evaluate(days, 0, 0, prior, truth, True)
        matched = evaluate(days, 3, 0, prior, truth, True)
        checks = [
            evaluate(days, w, seed, prior, truth)
            for w, seed in [(3, 1), (3, 2), (3, 3), (3, 4), (1, 0), (6, 0)]
        ]
        require(
            all(matched["slots"] == x["slots"] for x in checks[:4]),
            "seed changed capacity",
        )
        if start == 4:
            require(
                sum(reference["rosters"]) == 99854 and sum(reference["slots"]) == 9907,
                "prior sample",
            )
            require(
                [y - x for x, y in reference["pooled"]["hits"]] == [-980, -376],
                "prior policy",
            )
        data["quarters"][key] = {
            "counts": counts,
            "original": reference,
            "matched": matched,
            "sensitivity": checks,
        }
        for j, group in enumerate(["original 6", "new 3"]):
            for rule in ("pooled", "quota"):
                x = matched[rule]
                l, h = x["intervals"][j]
                bars.append(
                    [
                        f"{key} {group} {rule}",
                        round(x["delta_per100"][j], 2),
                        f"{matched['slots'][j]:,} slots, 95% interval {l:+.2f} to {h:+.2f}",
                    ]
                )
    return data, bars


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--cache", type=Path)
    p.add_argument("--check", action="store_true")
    opts = p.parse_args()
    data, bars = study(opts.root.resolve(), opts.cache)
    print(json.dumps(bars))
    for name, d in data["quarters"].items():
        print(
            name,
            d["matched"]["rosters"],
            d["original"]["rosters"],
            d["matched"]["pooled"],
            d["matched"]["quota"],
        )
    out = {
        "title": "Does matching the flight schedule change the model verdict?",
        "answer": "With dates, destinations and time bands balanced, pooling lost 6.85 to 9.49 verified delays per 100 alerts in all four groups. Under airport quotas, all four intervals include zero. Neither quarter resolves a geographic difference.",
        "metric": "Challenger minus incumbent delays found per 100 slots",
        "unit": "",
        "digits": 2,
        "rows": bars,
        "method": "Match date, destination and local three-hour departure band before ranking. Each group gets the same daily alert budget. Keep January scores frozen through Q2 and Q3 2025. Compare pooling to origin quotas. Intervals resample paired seven-day blocks.",
        "boundary": "Matching aligns schedules. Carriers, route lengths and airports still differ. Delays are observed outcomes in a replay, not effects of sending an alert.",
        "source": "US DOT Bureau of Transportation Statistics · April to September 2025",
        "sourceUrl": "https://www.transtats.bts.gov/ONTIME/",
        "details": data,
    }
    blob = json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    f = HERE / "results.json"
    if opts.check:
        require(json.loads(blob) == json.loads(f.read_text()), "result drift")
    else:
        f.write_text(blob)


if __name__ == "__main__":
    main()
