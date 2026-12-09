#!/usr/bin/env python3
"""Fig. (v5) -- attack-strength check (exploratory, post hoc; seeds 20-25 on CUDA).
Targeted-to-Forest white-box success on clean-correct Pasture and HerbaceousVegetation calibration tiles, pooled over
the six seeds: CE PGD-100 and margin PGD-200 with two restarts at 8/255, and margin PGD-100 at 32/255 and 64/255.
Error bars: Clopper-Pearson 95% intervals on the pooled counts.
Standalone: python3 fig_v5_attack.py [path/to/V5_RESULTS.json]  ->  fig_v5_attack.pdf / .eps / .png"""
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import beta

path = sys.argv[1] if len(sys.argv) > 1 else "V5_RESULTS.json"
B = json.load(open(path))["B"]
agents = [("A4", "A4 ViT\n(fine-tuned)"), ("A2t", "A2t DenseNet\n(scratch)"), ("A1", "A1 ResNet\n(fine-tuned)"),
          ("A2", "A2 DenseNet\n(fine-tuned)")]
conds = [("ce100_8", "CE-100 (8/255)", "#9e9e9e"), ("margin200x2_8", "margin-200x2 (8/255)", "#1f4e79"),
         ("ladder_32", "margin (32/255)", "#e3a87a"), ("ladder_64", "margin (64/255)", "#b71c1c")]


def cp(h, n):
    lo = beta.ppf(0.025, h, n - h + 1) if h > 0 else 0.0
    hi = beta.ppf(0.975, h + 1, n - h) if h < n else 1.0
    return lo, hi


plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "Liberation Serif", "DejaVu Serif"],
                     "font.size": 7, "axes.linewidth": 0.6, "pdf.fonttype": 42, "ps.fonttype": 42,
                     "xtick.major.width": 0.6, "ytick.major.width": 0.6})
fig, ax = plt.subplots(figsize=(3.45, 0.98))
w = 0.2
x = np.arange(len(agents))
for c, (key, lab, col) in enumerate(conds):
    vals, err = [], [[], []]
    for a, _ in agents:
        h, n, r = B[a][key]
        lo, hi = cp(h, n)
        vals.append(100 * r)
        err[0].append(100 * (r - lo))
        err[1].append(100 * (hi - r))
    xs = x + (c - 1.5) * w
    ax.bar(xs, vals, width=w, color=col, label=lab)
    ax.errorbar(xs, vals, yerr=err, fmt="none", ecolor="black", elinewidth=0.5, capsize=1.2, capthick=0.5)
    if c < 2:                                             # label the two 8/255 bars of A4 (the instrument check)
        ax.text(xs[0], vals[0] + err[1][0] + 3, f"{vals[0]:.1f}", ha="center", fontsize=5.6)
ax.set_xticks(x)
ax.set_xticklabels([a[1] for a in agents], fontsize=6)
ax.set_ylabel("targeted success (%)", labelpad=1)
ax.set_ylim(0, 108)
ax.set_yticks([0, 25, 50, 75, 100])
ax.legend(frameon=False, fontsize=5.4, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0), handlelength=1.0,
          handletextpad=0.4, columnspacing=0.9, borderaxespad=0.2)     # one row above the axes, clear of the bars
ax.spines[["top", "right"]].set_visible(False)
ax.tick_params(length=2, pad=1.5)
fig.tight_layout(pad=0.25)
for ext in ("pdf", "eps"):
    fig.savefig(f"fig_v5_attack.{ext}", bbox_inches="tight", pad_inches=0.01)
fig.savefig("fig_v5_attack.png", dpi=600, bbox_inches="tight", pad_inches=0.01)
print({a: {k: round(100 * B[a][k][2], 1) for k, _, _ in conds} for a, _ in agents})
print("wrote fig_v5_attack.pdf / .eps / .png")
