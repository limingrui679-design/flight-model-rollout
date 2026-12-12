"""Show equal-budget Q4 outcomes under two alert-desk assignment policies."""

import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

root = Path(__file__).resolve().parents[1]
d = pd.read_csv(root / "comparisons/alert-capacity.csv").query("cap_percent == 10")
fig, ax = plt.subplots(figsize=(11.6, 4))
bg = "#101c2a"
fg = "#eff4ed"
fig.patch.set_facecolor(bg)
ax.set_facecolor(bg)
fig.subplots_adjust(left=0.22, right=0.94, top=0.7, bottom=0.17)
fig.text(
    0.055,
    0.875,
    "Where should 6,331 alert slots go?",
    fontsize=24,
    weight="semibold",
    color=fg,
)
fig.text(
    0.056,
    0.788,
    "Delays captured on US flight schedules · fixed 10% daily capacity · October–December 2024",
    color="#adbec9",
    fontsize=10,
)
colors = {"pooled": "#8aa9b8", "airport": "#d2ed70"}
for j, rule in enumerate(("baseline", "challenger", "shuffled")):
    for b, scope in enumerate(("pooled", "airport")):
        n = int(d[(d.model == rule) & (d.allocation == scope)].iloc[0].hits)
        y = j + (b - 0.5) * 0.33
        ax.barh(y, n, color=colors[scope], height=0.28)
        ax.text(n + 18, y, f"{n:,}", va="center", color=fg, fontsize=9)
ax.set_yticks(range(3), ["Airport baseline", "Challenger", "Shuffled control"])
ax.invert_yaxis()
ax.set_xlim(0, 1970)
ax.spines[:].set_visible(False)
ax.tick_params(length=0, colors=fg, pad=8)
ax.grid(axis="x", color="#334250")
ax.set_axisbelow(True)
fig.text(0.23, 0.035, "■  Shared across airports", color=colors["pooled"], fontsize=10)
fig.text(0.49, 0.035, "■  Airport quotas", color=colors["airport"], fontsize=10)
fig.savefig(root / "comparisons/alert-capacity.png", dpi=150)
