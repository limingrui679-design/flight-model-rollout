"""Refit both variants, rebuild all release histories, and independently audit the two periods."""

import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from flight_rollout.design import ROOT
from tools.confirmation import compare
from tools.plot import plot
from tools.replay import SHOCK, main
from tools.train import freeze
from tools.verify import check


def equivalent(a, b, *, atol=2e-6):
    if isinstance(a, dict):
        assert set(a) == set(b)
        for k in a:
            equivalent(a[k], b[k], atol=atol)
    elif isinstance(a, list):
        assert len(a) == len(b)
        for x, y in zip(a, b, strict=True):
            equivalent(x, y, atol=atol)
    elif isinstance(a, float):
        assert np.isclose(a, b, atol=atol, rtol=1e-7), (a, b)
    else:
        assert a == b


def compare_files(ref, out):
    for name in ("gates.csv", "predictions.csv.gz"):
        a = pd.read_csv(ref / name)
        b = pd.read_csv(out / name)
        assert list(a) == list(b) and len(a) == len(b)
        for col in a:
            if col in {"challenger", "served_probability", "paired_brier_delta"}:
                # Independent fits on ARM and x86 can converge to slightly
                # different coefficients. Operational decisions must match exactly.
                worst = (a[col] - b[col]).abs().max()
                print(f"{name}/{col}: largest absolute difference {worst:.3g}")
                assert np.allclose(a[col], b[col], atol=1e-5, rtol=0, equal_nan=True), (
                    name,
                    col,
                    worst,
                )
            else:
                assert a[col].equals(b[col]), (name, col)
    equivalent(
        json.loads((ref / "summary.json").read_text()),
        json.loads((out / "summary.json").read_text()),
    )


def reproduce():
    with tempfile.TemporaryDirectory() as path:
        tmp = Path(path)
        models = []
        for is_q4 in (False, True):
            home = tmp / ("q4" if is_q4 else "primary")
            base = ROOT / "confirmation" if is_q4 else ROOT
            data = ROOT / ("data/q4" if is_q4 else "data")
            out = home / "results"
            freeze(home, seasonal=not is_q4)
            model = home / "model.json"
            models.append(model)
            equivalent(
                json.loads((base / "artifacts/model.json").read_text()),
                json.loads(model.read_text()),
                atol=1e-5,
            )
            shock = (
                int(datetime(2024, 11, 15, tzinfo=UTC).timestamp() // 60)
                if is_q4
                else SHOCK
            )
            main(model, out, data / "flights.csv.gz", shock)
            plot(out)
            check(out, model, data)
            compare_files(base / "results", out)
        compare(*models, out)
        equivalent(
            json.loads((ROOT / "confirmation/results/matched-models.json").read_text()),
            json.loads((out / "matched-models.json").read_text()),
        )
    print(
        "Both trained models, twelve replay scenarios, all flight probabilities and gate decisions reproduced."
    )


if __name__ == "__main__":
    reproduce()
