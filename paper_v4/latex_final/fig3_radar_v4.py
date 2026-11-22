#!/usr/bin/env python3
"""Fig. 3 -- radar provenance (v4, exploratory read-out of saved votes).
Fraudulent Forest mints over all nine non-forest classes against stolen optical agent files (k = 1..6,
full7's greedy coalitions, 20 seeds pooled), under four radar conditions. Seed-bootstrap 95% intervals.
Standalone: python3 fig3_radar_v4.py [path/to/RADAR_CURVES_v4.json]  ->  fig3_radar_v4.pdf / .eps / .png
(the JSON is written by poc_v2/radar_curves_v4.py from results_v4/votes_v4_seed*.npz)."""
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

path = sys.argv[1] if len(sys.argv) > 1 else "results_v4/RADAR_CURVES_v4.json"
D = json.load(open(path))
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "Liberation Serif", "DejaVu Serif"],
                     "font.size": 7, "axes.linewidth": 0.6, "pdf.fonttype": 42, "ps.fonttype": 42,
                     "xtick.major.width": 0.6, "ytick.major.width": 0.6})
style = {"none": ("#7f7f7f", "^", "-", "no radar (full6)"),
         "whitebox": ("#b71c1c", "v", "-", "developer radar, A7 stolen"),
         "transfer": ("#e08a00", "D", "--", "developer radar, transfer"),
         "oracle": ("#1f4e79", "o", "-", "oracle-fetched radar (full7)")}
fig, ax = plt.subplots(figsize=(3.45, 1.42))
for s in sorted(D["series"], key=lambda s: -s["rows"][-1]["rate"]):
    col, mk, ls, lab = style[s["key"]]
    k = np.array([r["k"] for r in s["rows"]])
    y = np.array([r["rate"] for r in s["rows"]]) * 100
    lo = np.array([r["ci95"][0] for r in s["rows"]]) * 100
    hi = np.array([r["ci95"][1] for r in s["rows"]]) * 100
    rgb = np.array(matplotlib.colors.to_rgb(col))
    ax.fill_between(k, lo, hi, color=tuple(1 - 0.2 * (1 - rgb)), lw=0)     # solid tint: EPS has no alpha
    ax.plot(k, y, color=col, marker=mk, ms=2.6, lw=0.9, ls=ls, label=lab)
    ax.text(6.12, y[-1], f"{y[-1]:.1f}%", color=col, fontsize=6, va="center")
ax.set_xlabel("stolen optical agent files $k$")
ax.set_ylabel("non-forest minted as Forest (%)")
ax.set_xticks(range(1, 7))
ax.set_xlim(0.8, 6.75)
ax.set_ylim(0, 80)
ax.legend(frameon=False, fontsize=5.6, loc="upper left", handlelength=1.6)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(pad=0.3)
for ext in ("pdf", "eps"):
    fig.savefig(f"fig3_radar_v4.{ext}", bbox_inches="tight", pad_inches=0.01)
fig.savefig("fig3_radar_v4.png", dpi=600, bbox_inches="tight", pad_inches=0.01)
print("wrote fig3_radar_v4.pdf / .eps / .png")
