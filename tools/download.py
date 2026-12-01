"""Retrieve and hash original BTS monthly archives; validate file integrity before extraction."""

import argparse
import concurrent.futures
import hashlib
import json
import subprocess
import time
import zipfile
from pathlib import Path

from flight_rollout.design import ROOT, SOURCE


def get(month, cache, expected):
    url = SOURCE.format(month)
    target = cache / f"2024-{month:02}.zip"
    for i in range(6):
        if target.exists() and zipfile.is_zipfile(target):
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            if expected and expected["sha256"] != digest:
                raise ValueError(f"publisher hash changed for {month}")
            with zipfile.ZipFile(target) as f:
                if f.testzip() is None:
                    return str(month), {
                        "url": url,
                        "sha256": digest,
                        "bytes": target.stat().st_size,
                        "members": f.namelist(),
                    }
        tmp = target.with_suffix(".partial")
        cmd = [
            "curl",
            "-fLsS",
            "--connect-timeout",
            "15",
            "--max-time",
            "245",
            "--retry",
            "2",
            "--retry-all-errors",
            "-o",
            str(tmp),
            url,
        ]
        run = subprocess.run(cmd, check=False, capture_output=True)
        if run.returncode == 0 and zipfile.is_zipfile(tmp):
            tmp.replace(target)
        else:
            time.sleep(1 + i)
    raise OSError(f"failed to retrieve BTS month {month}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=ROOT / ".cache/raw")
    p.add_argument("--record", action="store_true")
    p.add_argument(
        "--q4",
        action="store_true",
        help="use the separately registered October–December archive",
    )
    a = p.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    manifest = ROOT / ("data/q4/sources.json" if a.q4 else "data/sources.json")
    manifest.parent.mkdir(exist_ok=True, parents=True)
    if a.record and manifest.exists():
        p.error("source manifest already exists")
    pins = {} if a.record else json.loads(manifest.read_text())
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        files = dict(
            pool.map(
                lambda m: get(m, a.cache, pins.get(str(m))),
                range(10, 13) if a.q4 else range(1, 10),
            )
        )
    if pins and pins != files:
        raise ValueError("source manifest differs")
    if a.record:
        manifest.write_text(json.dumps(files, indent=2, sort_keys=True) + "\n")
    print(
        f"Verified {len(files)} original BTS ZIPs, {sum(x['bytes'] for x in files.values()):,} bytes."
    )


if __name__ == "__main__":
    main()
