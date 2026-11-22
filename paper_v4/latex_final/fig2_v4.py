#!/usr/bin/env python3
"""Fig. 2 -- v4 results.  (a) Pasture fake-mint rate against stolen agent files, greedy coalitions,
pooled over seeds with seed-bootstrap 95% intervals.  (b) Ancestor-probe scores per agent and seed,
fine-tuned (A1-A4) against from-scratch (A1t-A3t, A5), with the threshold tau_P.
Standalone: python3 fig2_v4.py [path/to/V4_RESULTS.json]  ->  fig2_v4.pdf / .eps / .png"""
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

path = sys.argv[1] if len(sys.argv) > 1 else "results_v4/V4_RESULTS.json"
R = json.load(open(path))
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "Liberation Serif", "DejaVu Serif"],
                     "font.size": 7, "axes.linewidth": 0.6, "pdf.fonttype": 42, "ps.fonttype": 42,
                     "xtick.major.width": 0.6, "ytick.major.width": 0.6})
fig, (a, b) = plt.subplots(1, 2, figsize=(3.45, 1.36), gridspec_kw={"width_ratios": [1.25, 1]})

style = {"full7": ("#1f4e79", "o", "full7 (fine-tuned)"), "remediated7": ("#2e7d32", "s", "remediated7"),
         "twin7": ("#9e9e9e", "^", "twin7")}
for c in ("full7", "remediated7", "twin7"):
    rows = R["curves"][c]["pasture"]
    if c == "twin7" and rows == R["curves"]["remediated7"]["pasture"]:
        continue                                                # identical committee in every seed
    k = np.array([r["k"] for r in rows])
    y = np.array([r["rate"] for r in rows]) * 100
    lo = np.array([np.nan if r["ci95"][0] is None else r["ci95"][0] for r in rows]) * 100
    hi = np.array([np.nan if r["ci95"][1] is None else r["ci95"][1] for r in rows]) * 100
    col, mk, lab = style[c]
    rgb = np.array(matplotlib.colors.to_rgb(col))
    a.fill_between(k, lo, hi, color=tuple(1 - 0.18 * (1 - rgb)), lw=0)     # solid tint: EPS has no alpha
    a.plot(k, y, color=col, marker=mk, ms=2.6, lw=0.9, label=lab)
a.axhline(5, color="#b71c1c", lw=0.6, ls="--")
a.text(6.0, 5.4, "5%", color="#b71c1c", fontsize=6, ha="right")
a.set_xlabel("stolen agent files $k$")
a.set_ylabel("pasture minted as Forest (%)")
a.set_xticks(range(0, 7))
a.set_ylim(bottom=0)
a.legend(frameon=False, fontsize=5.6, loc="upper left", handlelength=1.4)
a.set_title("(a)", fontsize=7, loc="left", pad=2)

fine, scr = ("A1", "A2", "A3", "A4"), ("A1t", "A2t", "A3t", "A5")
rng = np.random.default_rng(0)
for i, group in enumerate((fine, scr)):
    vals = [100 * s[m] for s in R["H7"]["probe_scores"] for m in group]
    x = i + rng.uniform(-0.18, 0.18, size=len(vals))
    b.scatter(x, vals, s=4, color=("#1f4e79" if i == 0 else "#2e7d32"), lw=0)
tau = 4.0
b.axhline(tau, color="#b71c1c", lw=0.6, ls="--")
b.text(1.45, tau + 0.4, "$\\tau_P$", color="#b71c1c", fontsize=6, ha="right")
b.set_xticks([0, 1])
b.set_xticklabels(["fine-tuned\nA1–A4", "from scratch\nA1t–A3t, A5"], fontsize=6)
b.set_xlim(-0.5, 1.5)
b.set_ylabel("probe transfer (%)")
b.set_ylim(bottom=0)
b.set_title("(b)", fontsize=7, loc="left", pad=2)
for ax in (a, b):
    ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(pad=0.3, w_pad=0.8)
for ext in ("pdf", "eps"):
    fig.savefig(f"fig2_v4.{ext}", bbox_inches="tight", pad_inches=0.01)
fig.savefig("fig2_v4.png", dpi=600, bbox_inches="tight", pad_inches=0.01)   # raster copy for Word
print("wrote fig2_v4.pdf / .eps / .png")
