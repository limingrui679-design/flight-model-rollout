"""Match scheduled US flight events to reported outcomes and build UTC availability clocks."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import zipfile
from collections import Counter
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from flight_rollout.design import DESTINATIONS, ROOT, ZONES

COLS = [
    "FlightDate",
    "Reporting_Airline",
    "Flight_Number_Reporting_Airline",
    "Origin",
    "Dest",
    "CRSDepTime",
    "CRSElapsedTime",
    "DepDelay",
    "ActualElapsedTime",
    "ArrDelay",
    "ArrDel15",
    "Cancelled",
    "Diverted",
]
FIELDS = [
    "flight_id",
    "service_date",
    "carrier",
    "number",
    "origin",
    "destination",
    "hour",
    "minute",
    "weekday",
    "month",
    "scheduled_minutes",
    "scheduled_utc_min",
    "arrival_utc_min",
    "available_utc_min",
    "arrival_delay",
    "delay15",
    "status",
]


def integer(s):
    if s is None or s == "":
        return None
    x = float(s)
    if not x.is_integer():
        raise ValueError(f"non-integer time or count {s}")
    return int(x)


def event(row):
    (
        day,
        air,
        num,
        origin,
        dst,
        clock,
        duration,
        dep,
        elapsed,
        delay,
        del15,
        canceled,
        diverted,
    ) = row
    d = date.fromisoformat(day)
    hhmm = integer(clock)
    duration = integer(duration)
    h, m = divmod(hhmm, 100) if hhmm is not None else (-1, -1)
    roll = h == 24 and m == 0
    if roll:
        h = 0
    valid = h in range(24) and m in range(60) and duration is not None and duration > 0
    epoch = None
    if valid:
        local = datetime.combine(
            d + timedelta(days=int(roll)), time(h, m), ZoneInfo(ZONES[origin])
        )
        if local.utcoffset() == local.replace(fold=1).utcoffset():
            epoch = int(local.timestamp() // 60)
    key = f"{day}|{air}|{num}|{origin}|{dst}|{clock}"
    arr = None
    avail = None
    y = None
    late = None
    if integer(canceled) == 1:
        status = "cancelled"
    elif integer(diverted) == 1:
        status = "diverted"
    elif epoch is None:
        status = "unusable_schedule"
    elif any(integer(x) is None for x in (dep, elapsed, delay, del15)):
        status = "missing_outcome"
    else:
        depart, actual, late, y = map(integer, (dep, elapsed, delay, del15))
        arr = epoch + depart + actual
        if (
            late != depart + actual - duration
            or y != int(late >= 15)
            or actual <= 0
            or arr < epoch
        ):
            status = "inconsistent_clock"
            arr = None
            y = None
            late = None
        else:
            status = "completed"
            avail = arr + 30
    return [
        key,
        day,
        air,
        num,
        origin,
        dst,
        h,
        m,
        d.isoweekday(),
        d.month,
        duration,
        epoch,
        arr,
        avail,
        late,
        y,
        status,
    ]


def extract(raw, out, source_dir=None, year=2024):
    manifest = json.loads(((source_dir or ROOT / "data") / "sources.json").read_text())
    out.mkdir(parents=True, exist_ok=True)
    stats = Counter()
    unique = {}
    conflicts = set()
    for month in sorted(map(int, manifest)):
        path = raw / f"{year}-{month:02}.zip"
        if (
            hashlib.sha256(path.read_bytes()).hexdigest()
            != manifest[str(month)]["sha256"]
        ):
            raise ValueError(path)
        with zipfile.ZipFile(path) as archive:
            (member,) = [n for n in archive.namelist() if n.lower().endswith(".csv")]
            with archive.open(member) as data:
                for chunk in pd.read_csv(
                    data,
                    usecols=COLS,
                    dtype=str,
                    keep_default_na=False,
                    chunksize=120000,
                    encoding="utf-8-sig",
                ):
                    if (
                        not chunk["FlightDate"]
                        .str.startswith(f"{year}-{month:02}-")
                        .all()
                    ):
                        raise ValueError(
                            f"source archive contains observations outside {year}-{month:02}"
                        )
                    stats["all_source_rows"] += len(chunk)
                    selected = chunk[
                        chunk["Origin"].isin(ZONES) & chunk["Dest"].isin(DESTINATIONS)
                    ]
                    for r in selected[COLS].itertuples(index=False, name=None):
                        result = event(r)
                        key = result[0]
                        stats["selected_source_rows"] += 1
                        if key in unique:
                            stats["duplicate_source_rows"] += 1
                            if unique[key] != result:
                                conflicts.add(key)
                        else:
                            unique[key] = result
    statuses = Counter()
    files = out / "flights.csv.gz"
    with (
        files.open("wb") as rawf,
        gzip.GzipFile(filename="", fileobj=rawf, mode="wb", mtime=0) as gz,
        io.TextIOWrapper(gz, encoding="utf8", newline="") as f,
    ):
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        for key, r in sorted(unique.items()):
            if key in conflicts:
                r[-1] = "conflicting_duplicate"
                r[12:16] = [None] * 4
            statuses[r[-1]] += 1
            writer.writerow(r)
    (out / "coverage.json").write_text(
        json.dumps(
            {
                "source": dict(stats),
                "unique_flight_keys": len(unique),
                "statuses": dict(statuses),
                "conflicting_keys": len(conflicts),
                "sha256_uncompressed": hashlib.sha256(
                    gzip.decompress(files.read_bytes())
                ).hexdigest(),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(
        f"{stats['all_source_rows']:,} BTS rows, {len(unique):,} routes/date/schedule keys; {dict(statuses)}"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=ROOT / ".cache/raw")
    p.add_argument("--out", type=Path, default=ROOT / "data")
    p.add_argument("--q4", action="store_true")
    a = p.parse_args()
    extract(
        a.cache, a.out / "q4" if a.q4 else a.out, ROOT / "data/q4" if a.q4 else None
    )
