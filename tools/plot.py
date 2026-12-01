"""Plot operating exposure in the observed replay and the labelled failure drill."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from flight_rollout.design import ROOT


def plot(out):
    gates = pd.read_csv(out / "gates.csv")
    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    for drill, c, label in (
        (0, "#176475", "Archived flights"),
        (1, "#b04a2c", "Injected prediction error"),
    ):
        sub = gates[
            (gates.origin == "ORD")
            & (gates.lag_minutes == 30)
            & (gates.incident == drill)
        ]
        ax.step(
            pd.to_datetime(sub.review_utc_min, unit="m", utc=True),
            100 * sub.share_after,
            where="post",
            label=label,
            color=c,
            linewidth=2,
            linestyle="--" if drill else "-",
        )
    ax.axvline(
        pd.to_datetime(
            json.loads((out / "summary.json").read_text())["shock_utc_min"],
            unit="m",
            utc=True,
        ),
        color="#656c73",
        ls=":",
        label="Drill begins",
    )
    ax.set(
        yticks=[0, 25, 50, 75, 100],
        ylim=(-8, 110),
        ylabel="Flights assigned to challenger (%)",
        title="Chicago O’Hare rollout under delayed labels",
        xlabel="2024 UTC review date",
    )
    fig.legend(
        handles=ax.get_legend_handles_labels()[0],
        loc="outside lower center",
        frameon=False,
        ncols=3,
        fontsize=8,
    )
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(out / "ord-rollout.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=ROOT / "results")
    plot(p.parse_args().out)
