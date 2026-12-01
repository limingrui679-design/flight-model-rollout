"""Measure sequential end-to-end loopback HTTP latency from a started server; excludes model load."""

import argparse
import json
import platform
import time
from pathlib import Path
from statistics import median, quantiles
from threading import Thread
from urllib.request import ProxyHandler, Request, build_opener

from flight_rollout.design import ROOT
from flight_rollout.service import server


def measure(model_path, n):
    model = json.loads(model_path.read_text())
    times = []
    client = build_opener(ProxyHandler({}))
    with server("127.0.0.1", 0, model) as s:
        th = Thread(target=s.serve_forever, daemon=True)
        th.start()
        try:
            for i in range(n + 25):
                row = {
                    "carrier": "DL",
                    "origin": "ATL",
                    "destination": "JFK",
                    "hour": i % 24,
                    "minute": i % 60,
                    "weekday": i % 7 + 1,
                    "month": 10,
                    "scheduled_minutes": 140,
                }
                req = Request(
                    f"http://127.0.0.1:{s.server_port}/predict",
                    data=json.dumps(row).encode(),
                    headers={"Content-Type": "application/json"},
                )
                tic = time.perf_counter_ns()
                with client.open(req, timeout=5) as r:
                    assert (
                        r.status == 200
                        and 0 <= json.load(r)["challenger_probability"] <= 1
                    )
                elapsed = (time.perf_counter_ns() - tic) / 1e6
                if i >= 25:
                    times.append(elapsed)
        finally:
            s.shutdown()
            th.join(timeout=2)
    return {
        "requests": n,
        "warmups": 25,
        "median_ms": median(times),
        "p95_ms": quantiles(times, n=100, method="inclusive")[94],
        "platform": platform.system(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "concurrency": 1,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--requests", type=int, default=500)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if a.requests < 20:
        p.error("use at least 20 measured requests")
    report = (
        json.dumps(
            measure(ROOT / "confirmation/artifacts/model.json", a.requests), indent=2
        )
        + "\n"
    )
    if a.out:
        a.out.write_text(report)
    print(report)
