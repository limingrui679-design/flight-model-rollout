"""Local schema-validated delay-probability service for scheduled domestic legs."""

import argparse
import csv
import hashlib
import json
from datetime import UTC, datetime
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .design import ROOT
from .model import estimates


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, model, gates, **kwargs):
        self.model = model
        self.gates = gates
        super().__init__(*args, **kwargs)

    def answer(self, status, obj):
        data = json.dumps(obj, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self.answer(200, {"model": self.model["variant"], "status": "ok"})
        else:
            self.answer(404, {"error": "unknown endpoint"})

    def do_POST(self):
        if self.path not in ("/predict", "/route"):
            self.answer(404, {"error": "unknown endpoint"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError("supply a small JSON schedule")
            row = json.loads(self.rfile.read(size))
            if not isinstance(row, dict):
                raise TypeError("expected a schedule object")
            route = {}
            if self.path == "/route":
                if set(row) != {
                    "schedule",
                    "flight_id",
                    "review_date",
                } or not isinstance(row["schedule"], dict):
                    raise ValueError("supply schedule, flight_id and UTC review_date")
                key, day, row = row["flight_id"], row["review_date"], row["schedule"]
                if not isinstance(key, str) or not 1 <= len(key) <= 150:
                    raise ValueError("invalid flight identifier")
            base, new = estimates(self.model, row)
            if self.path == "/route":
                share = self.gates.get((row["origin"], day))
                if share is None:
                    raise ValueError(
                        "no archived rollout decision for this origin and UTC date"
                    )
                use = (
                    int(hashlib.sha256(key.encode()).hexdigest()[:16], 16)
                    < share * 2**64
                )
                route = {
                    "archived_challenger_share": share,
                    "served_model": "challenger" if use else "baseline",
                    "served_probability": new if use else base,
                }
        except (ValueError, TypeError, KeyError) as ex:
            self.answer(400, {"error": str(ex)})
            return
        self.answer(
            200,
            {
                "model": self.model["variant"],
                "baseline_probability": base,
                "challenger_probability": new,
                "cold_start_origin": row["origin"] not in self.model["origins"],
                **route,
            },
        )

    def log_message(self, format, *args):
        pass


def release_states(path):
    with path.open() as f:
        return {
            (
                r["origin"],
                datetime.fromtimestamp(int(r["review_utc_min"]) * 60, tz=UTC)
                .date()
                .isoformat(),
            ): float(r["share_after"])
            for r in csv.DictReader(f)
            if r["lag_minutes"] == "30" and r["incident"] == "0"
        }


def server(host, port, model, gates=None):
    return ThreadingHTTPServer(
        (host, port), partial(Handler, model=model, gates=gates or {})
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8765)
    a = p.parse_args()
    model = json.loads((ROOT / "confirmation/artifacts/model.json").read_text())
    with server(
        "127.0.0.1",
        a.port,
        model,
        release_states(ROOT / "confirmation/results/gates.csv"),
    ) as s:
        s.serve_forever()
