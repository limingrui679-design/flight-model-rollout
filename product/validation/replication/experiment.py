"""Transfer a frozen January schedule scorer to Q2 2025 without changing the daily quota."""

import argparse
import hashlib
import io
import json
import runpy
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from http.client import IncompleteRead
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from zipfile import ZipFile

import pandas as pd

HERE = Path(__file__).resolve().parent
SOURCE = "https://www.transtats.bts.gov/PREZIP/On_Time_Reporting_Carrier_On_Time_Performance_1987_present_2025_{}.zip"
DIGEST = {
    4: "f3718431e988e2afd53a1714dfca37f67355b6fc06b02eb506bffa39300d608c",
    5: "17c3419d7169b313b2bc8ddd3fd57e1e2d4d959c35f2da17f6a5610d4bac7d63",
    6: "087b75e4e059516ca1181e58955d062f341933adb2706e5b2404ed10c9ecbdc6",
}
OTHER = {
    "LAX": "America/Los_Angeles",
    "MCO": "America/New_York",
    "SEA": "America/Los_Angeles",
}


def require(cond, why):
    if not cond:
        raise ValueError(why)


def download(month):
    """Repeat a short or transiently failed transfer, always from byte zero."""
    url = SOURCE.format(month)
    for attempt in range(4):
        try:
            with urlopen(url, timeout=240) as stream:
                expected = stream.headers.get("Content-Length")
                data = bytearray()
                while chunk := stream.read(1024 * 1024):
                    data.extend(chunk)
                if expected and len(data) < int(expected):
                    raise IncompleteRead(data, int(expected) - len(data))
                return data
        except HTTPError as exc:
            exc.close()
            if exc.code not in {408, 429, 500, 502, 503, 504} or attempt == 3:
                raise
        except (IncompleteRead, URLError, TimeoutError, ConnectionError):
            if attempt == 3:
                raise
        sleep(2**attempt)


def archive(month, cache):
    """Verify the publisher digest before parsing or publishing a cache entry."""
    file = cache / f"{month}.zip" if cache else None
    cached = file is not None and file.exists()
    data = file.read_bytes() if cached else download(month)
    require(
        hashlib.sha256(data).hexdigest() == DIGEST[month], f"source changed: {month}"
    )
    if file and not cached:
        file.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=file.parent) as tmp:
            pending = Path(tmp) / file.name
            pending.write_bytes(data)
            pending.replace(file)
    return data


def load_month(month, cache, ext):
    data = archive(month, cache)
    counts = Counter()
    seen = {}
    with ZipFile(io.BytesIO(data)) as z, patch.dict(ext.ZONES, OTHER):
        [member] = [m for m in z.namelist() if m.lower().endswith(".csv")]
        with z.open(member) as f:
            for frame in pd.read_csv(
                f,
                usecols=ext.COLS,
                encoding="utf-8-sig",
                dtype=str,
                keep_default_na=False,
                chunksize=75000,
            ):
                require(
                    frame.FlightDate.str.startswith(f"2025-{month:02d}-").all(),
                    "date check",
                )
                counts["source"] += len(frame)
                subset = frame.loc[
                    frame.Origin.isin(ext.ZONES) & frame.Dest.isin(ext.DESTINATIONS),
                    ext.COLS,
                ]
                for raw in subset.itertuples(index=False, name=None):
                    row = dict(zip(ext.FIELDS, ext.event(raw)))
                    key = row["flight_id"]
                    if key in seen:
                        require(seen[key] == row, "conflicting scheduled record")
                        counts["duplicates"] += 1
                    else:
                        seen[key] = row
    counts["unique"] = len(seen)
    kept = []
    for row in seen.values():
        if not row["scheduled_minutes"] or row["scheduled_utc_min"] is None:
            counts["bad_schedule"] += 1
        else:
            kept.append(row)
    require(counts["unique"] == counts["bad_schedule"] + len(kept), "exclusions")
    return kept, dict(counts)


def measure(records, model, prior):
    roster = defaultdict(list)
    truth = {}
    status = Counter()
    for row in records:
        k = row["flight_id"]
        require(k not in truth, "duplicate key")
        scores = prior["january_score"](model, row)
        tie = hashlib.sha256(("alert-desk-v1|" + k).encode()).digest()
        roster[k[:10]].append((row["origin"], scores, tie, k))
        truth[k] = row["delay15"] if row["status"] == "completed" else None
        status[row["status"]] += 1
    days = sorted(roster)
    require(
        days == [str(date(2025, 4, 1) + timedelta(days=i)) for i in range(91)],
        "nonconsecutive service dates",
    )
    totals = []
    for day in days:
        flights = roster[day]
        slots = len(flights) // 10
        out = prior["daily_totals"](flights, truth)
        # Independently rebuild both queues in origin-first order, inspect unknown bounds.
        require(out[0] == slots, "daily alert capacity")
        by_origin = defaultdict(list)
        for r in flights:
            by_origin[r[0]].append(r)
        n = len(flights)
        cap = {o: slots * len(group) // n for o, group in by_origin.items()}
        for o in sorted(cap, key=lambda o: (-(slots * len(by_origin[o]) % n), o))[
            : slots - sum(cap.values())
        ]:
            cap[o] += 1
        for m in (0, 1):

            def ordered(group, idx=m):
                return sorted(
                    group, key=lambda record: (-record[1][idx], record[2], record[3])
                )

            rows = [r for o, g in by_origin.items() for r in ordered(g)[: cap[o]]]
            require(
                len(rows) == slots
                and sum(truth[r[3]] == 1 for r in rows) == out[3 + m],
                "airport counts",
            )
            require(
                sum(truth[r[3]] == 1 for r in ordered(flights)[:slots]) == out[1 + m],
                "network counts",
            )
        totals.append(out)
    stats = prior["summarize"](totals, True)
    for rule in ("pooled", "quota"):
        lo, hi = stats[rule + "_disruption_bounds"]
        require(lo <= stats[rule]["delta"] <= hi, "outcome bound")
    stats.update(scheduled=len(records), statuses=dict(status), monthly={})
    for month in DIGEST:
        part = [x for day, x in zip(days, totals) if int(day[5:7]) == month]
        stats["monthly"][str(month)] = prior["summarize"](part, False)
    return stats


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--cache", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    root = a.root.resolve()
    sys.path.insert(0, str(root))
    from tools import extract

    prior = runpy.run_path(str(root / "product/validation/run.py"))
    prior["verify_inputs"](root)
    model = json.loads((root / "confirmation/artifacts/model.json").read_text())
    require(
        set(OTHER).isdisjoint(extract.ZONES) and len(extract.ZONES) == 6, "origin scope"
    )
    require(
        hashlib.sha256((HERE / "design.txt").read_bytes()).hexdigest()
        == "9f3f4ee4e6a9a3b64abe144572a294480c9eae34dcf7094b9bd8899f3ff14434",
        "design drift",
    )
    groups = {"Original six": [], "New three": []}
    counts = {}
    for month in DIGEST:
        rows, counts[str(month)] = load_month(month, a.cache, extract)
        for row in rows:
            groups["New three" if row["origin"] in OTHER else "Original six"].append(
                row
            )
    stats = {key: measure(part, model, prior) for key, part in groups.items()}
    rows = []
    for key, e in stats.items():
        for label, rule in [("quota", "quota"), ("pooled", "pooled")]:
            s = e[rule]
            lo, hi = s["ci95_7d"]
            rows.append(
                [
                    f"{key} · {label}",
                    s["per100"],
                    f"{s['delta']:+,} hits / {e['slots']:,} slots · 95% interval {lo:.2f} to {hi:.2f}",
                ]
            )
    n = sum(s["scheduled"] for s in stats.values())
    out = {
        "title": "Does the queue effect travel to three new origins?",
        "answer": f"Across {n:,} Q2 2025 departures, the challenger missed about {abs(rows[1][1]):.0f} more delays per 100 alerts at the original airports and {abs(rows[3][1]):.0f} more at the new ones under pooling. With quotas, both intervals included zero.",
        "metric": "Additional late flights flagged per 100 alerts",
        "digits": 2,
        "unit": "",
        "rows": rows,
        "method": "For each group and day, both scorers ranked the same flights for 10% of departures, rounded down. The quota queue splits capacity by traffic. The pooled queue ranks all departures together. Intervals resample consecutive seven-day blocks 10,000 times.",
        "boundary": "The two groups have different route mixes. Unresolved arrivals stay in the queues. Their best and worst cases are in the results file.",
        "source": "US BTS · Reporting Carrier On-Time Performance, Apr–Jun 2025",
        "sourceUrl": "https://www.transtats.bts.gov/ONTIME/",
        "details": {
            "by_origin_group": stats,
            "archive_counts": counts,
            "sha256": DIGEST,
        },
    }
    dest = HERE / "results.json"
    text = json.dumps(out, allow_nan=False, indent=2, ensure_ascii=False) + "\n"
    if a.check:
        require(text == dest.read_text(), "results differ")
    else:
        dest.write_text(text)
    print(n, rows)


if __name__ == "__main__":
    main()
