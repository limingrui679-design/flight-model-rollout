"""Repack original forecast ledgers, preserving exact 10-place scoring and SHA order."""

import csv
import gzip
import hashlib
import json
import shutil
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "public"
ROOT = HERE / ".inputs" / "flight-model-rollout"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
from flight_rollout.model import estimates, row_features
from tools.replay import replay, Flight

AIRPORTS = ["ATL", "DEN", "DFW", "JFK", "ORD", "SFO"]
DESTS = [*AIRPORTS, "LAX", "MCO", "SEA"]
CODES = {"cancelled": 2, "diverted": 3, "inconsistent_clock": 4}
MONTHS = defaultdict(lambda: defaultdict(list))
REVISION = "7e5a78044f94c179537437f21494b469e6791501"


def route_fraction(fid):
    return int.from_bytes(hashlib.sha256(fid.encode()).digest()[:8], "big") / 2**64


def date(minute):
    return datetime.fromtimestamp(int(minute) * 60, UTC).date().isoformat()


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(fname, obj):
    p = OUTPUT / fname
    p.write_text(json.dumps(obj, separators=(",", ":"), allow_nan=False) + "\n")
    return {"file": fname, "sha256": digest(p), "bytes": p.stat().st_size}


def january():
    """Score January with the frozen revision. Start a fresh gate in shadow on Jan 1."""
    model = json.loads((ROOT / "confirmation/artifacts/model.json").read_text())
    rows = []
    with gzip.open(ROOT / "data/january-2025/flights.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            fid = row["flight_id"]
            base, trial = estimates(model, row_features(row))
            valid = row["status"] == "completed"
            rows.append(
                Flight(
                    fid,
                    row["origin"],
                    int(row["scheduled_utc_min"]),
                    int(row["arrival_utc_min"]) if valid else None,
                    int(row["delay15"]) if valid else None,
                    base,
                    trial,
                    route_fraction(fid),
                    row["status"],
                )
            )

    class Ledger:
        def __init__(self):
            self.rows = []

        def writerow(self, row):
            fid, origin, t, _, __, status, delay, b, c, s, use, served = row
            self.rows.append(
                dict(
                    flight_id=fid,
                    origin=origin,
                    decision_utc_min=t,
                    status=status,
                    delay15=delay,
                    baseline=b,
                    challenger=c,
                    rollout_share=s,
                    served_challenger=use,
                )
            )

    ledger = Ledger()
    _, reviews = replay(sorted(rows, key=lambda row: (row.t, row.key)), 30, 0, ledger)
    return ledger.rows, reviews


def archive(dirname):
    with gzip.open(ROOT / dirname / "predictions.csv.gz", "rt") as f:
        rows = list(csv.DictReader(f))
    with (ROOT / dirname / "gates.csv").open() as f:
        reviews = [r for r in list(csv.reader(f))[1:] if r[:2] == ["30", "0"]]
    return rows, reviews


def add(rows, reviews):
    gates = {}
    for lag, drill, origin, minute, n, last, gap, before, after, action in reviews:
        assert int(lag) == 30 and int(drill) == 0 and (not last or int(last) <= int(minute))
        gates[date(minute), origin] = [
            date(minute),
            origin,
            int(n),
            float(gap) if gap not in (None, "") else None,
            int(100 * float(before)),
            int(100 * float(after)),
            action,
        ]
    visited = set()
    for row in rows:
        fid = row["flight_id"]
        assert fid not in visited
        visited.add(fid)
        service, carrier, number, origin, dest, clock = fid.split("|")
        assert number == str(int(number)) and f"{int(clock):04d}" == clock
        review = gates[date(row["decision_utc_min"]), origin]
        stage = round(float(row["rollout_share"]) * 100)
        bucket = int(route_fraction(fid) * 100)
        assert stage == review[5] and (bucket < stage) == bool(int(row["served_challenger"]))
        status = int(row["delay15"]) if row["status"] == "completed" else CODES[row["status"]]
        priority = hashlib.sha256(("alert-desk-v1|" + fid).encode()).digest()
        vals = [
            carrier,
            int(number),
            AIRPORTS.index(origin),
            DESTS.index(dest),
            int(clock),
            *[int(Decimal(str(row[key])) * 10**10) for key in ["baseline", "challenger"]],
            bucket,
            stage,
            status,
        ]
        MONTHS[service[:7]][service].append((priority, fid, vals, tuple(review)))


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    add(*archive("results"))
    add(*archive("confirmation/results"))
    add(*january())
    sources = {}
    for name in ["data", "data/q4", "data/january-2025"]:
        year = "2025" if "2025" in name else "2024"
        for key, value in json.loads((ROOT / name / "sources.json").read_text()).items():
            sources[year + f"-{int(key):02}"] = value
    assets = []
    for month, dates in sorted(MONTHS.items()):
        rows = [row for day in dates.values() for row in day]
        carriers = sorted({row[2][0] for row in rows})
        rates = sorted({row[2][5] for row in rows})
        gates = sorted({row[3] for row in rows})
        days = {}
        for service, roster in sorted(dates.items()):
            # Archive order breaks exact ties independently of either score or outcome.
            days[service] = [
                [carriers.index(a), n, o, d, t, rates.index(b), c, h, s, y]
                for _, __, (a, n, o, d, t, b, c, h, s, y), ___ in sorted(roster)
            ]
        counts = Counter(row[2][-1] for row in rows)
        metadata = write(
            "bts-" + month + ".json",
            dict(month=month, carriers=carriers, rates=rates, gates=gates, days=days),
        )
        assets.append(
            dict(
                month=month,
                scheduled=len(rows),
                completed=counts[0] + counts[1],
                delays=counts[1],
                cancelled=counts[2],
                diverted=counts[3],
                inconsistent=counts[4],
                **metadata,
            )
        )
        print(assets[-1])
    assert sum(item["scheduled"] for item in assets) == 171038
    files = [
        "results/predictions.csv.gz",
        "results/gates.csv",
        "confirmation/results/predictions.csv.gz",
        "confirmation/results/gates.csv",
        "confirmation/artifacts/model.json",
        "data/january-2025/flights.csv.gz",
    ]
    metadata = dict(
        source="U.S. DOT Bureau of Transportation Statistics, Reporting Carrier On-Time Performance",
        repository="https://github.com/limingrui679-design/flight-model-rollout/tree/" + REVISION,
        upstream=sources,
        repository_sha256={f: digest(ROOT / f) for f in files},
        assets=assets,
        transformations=[
            "June through September use original model scores and gates. October through December use the revised challenger and new gates. January uses the frozen revised challenger with a fresh gate in shadow on January 1.",
            "The historical 30-minute simulated reporting lag drives staged decisions. Each UTC review uses at least 150 completed labels from the past seven days for promotion or rollback.",
            "A delay means a completed arrival at least 15 minutes late. Cancellations, diversions and clock errors remain scheduled with no completed outcome.",
            "Daily arrays are ordered by SHA-256 of alert-desk-v1| plus flight key, then flight key. SHA-256 of the key alone sets a separate rollout bucket. Scores are preserved to ten decimal places.",
            "This retrospective allocation exercise changes alert selections only. It cannot estimate passenger delays prevented or cash savings.",
        ],
    )
    (OUTPUT / "flight-source.json").write_text(json.dumps(metadata, indent=2) + "\n")
    shutil.copyfile(ROOT / "LICENSE", OUTPUT / "flight-license.txt")


if __name__ == "__main__":
    main()
