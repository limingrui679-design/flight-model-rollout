"""Local schema-validated delay-probability service for scheduled domestic legs."""

import argparse
import json
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .design import ROOT
from .model import estimates


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, model, **kwargs):
        self.model = model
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
            self.answer(200, {"model": "schedule-logistic-2024-06", "status": "ok"})
        else:
            self.answer(404, {"error": "unknown endpoint"})

    def do_POST(self):
        if self.path != "/predict":
            self.answer(404, {"error": "unknown endpoint"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError("supply a small JSON schedule")
            row = json.loads(self.rfile.read(size))
            if not isinstance(row, dict):
                raise TypeError("expected a schedule object")
            base, new = estimates(self.model, row)
        except (ValueError, TypeError, KeyError) as ex:
            self.answer(400, {"error": str(ex)})
            return
        self.answer(
            200,
            {
                "model": "schedule-logistic-2024-06",
                "baseline_probability": base,
                "challenger_probability": new,
                "cold_start_origin": row["origin"] not in self.model["origins"],
            },
        )

    def log_message(self, format, *args):
        pass


def server(host, port, model):
    return ThreadingHTTPServer((host, port), partial(Handler, model=model))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8765)
    a = p.parse_args()
    model = json.loads((ROOT / "artifacts/model.json").read_text())
    with server("127.0.0.1", a.port, model) as s:
        s.serve_forever()
