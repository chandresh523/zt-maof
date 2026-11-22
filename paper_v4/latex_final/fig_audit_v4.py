#!/usr/bin/env python3
"""Fig. (audit) -- what the v4 correlated-failure audit sees on full7's optical agents A1-A6 (A7 is isolated by design).
Cell (i, j): mean over the 20 seeds of U_ij - rho0_j, the one-sided 95% Clopper-Pearson upper bound on targeted transfer
from attacks crafted on agent i (A6 through its distilled surrogate) onto agent j, minus j's random-sign null.
Two agents link when both directions exceed tau = 0.10. Row labels give n, the mean number of tiles per target on which
the white-box attack moved source i: A4 and A6 are rarely moved, so their bounds are wide and they link in every seed.
Standalone: python3 fig_audit_v4.py [results_v4 dir]  ->  fig_audit_v4.pdf / .eps / .png"""
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

root = sys.argv[1] if len(sys.argv) > 1 else "results_v4"
seeds = json.load(open(os.path.join(root, "V4_RESULTS.json")))["seeds"]
A = ["A1", "A2", "A3", "A4", "A5", "A6"]
TAU = 0.10
D = np.full((len(seeds), 6, 6), np.nan)
N = np.full((len(seeds), 6, 6), np.nan)
links = np.zeros((6, 6))
for s_i, s in enumerate(seeds):
    au = json.load(open(os.path.join(root, f"seed{s}_v4.json")))["audit"]
    for a, i in enumerate(A):
        for b, j in enumerate(A):
            if i == j:
                continue
            D[s_i, a, b] = au["ucb"][i][j] - au["null"][j]
            N[s_i, a, b] = au["n"][i][j]
    for a in range(6):
        for b in range(6):
            if a != b and min(D[s_i, a, b], D[s_i, b, a]) > TAU:
                links[a, b] += 1
M = np.nanmean(D, axis=0)
n_row = np.nanmean(N, axis=(0, 2))

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "Liberation Serif", "DejaVu Serif"],
                     "font.size": 7, "axes.linewidth": 0.6, "pdf.fonttype": 42, "ps.fonttype": 42,
                     "xtick.major.width": 0.6, "ytick.major.width": 0.6})
fig, ax = plt.subplots(figsize=(3.45, 1.24))
im = ax.imshow(np.where(np.isnan(M), 0, M), cmap="Blues", vmin=0, vmax=0.6, aspect="auto")
for a in range(6):
    for b in range(6):
        if a == b:
            ax.add_patch(Rectangle((b - 0.5, a - 0.5), 1, 1, color="white", lw=0))
            continue
        v = M[a, b]
        ax.text(b, a, f"{v:.2f}", ha="center", va="center", fontsize=5.6,
                color="white" if v > 0.33 else "black", fontweight="bold" if v > TAU else "normal")
# the only pair over tau in both directions: A4-A6 (linked in every seed)
for a, b in [(3, 5), (5, 3)]:
    ax.add_patch(Rectangle((b - 0.5, a - 0.5), 1, 1, fill=False, ec="#b71c1c", lw=1.1))
ax.set_xticks(range(6))
ax.set_xticklabels(A)
ax.set_yticks(range(6))
ax.set_yticklabels([f"{a} ($n$={n:.0f})" for a, n in zip(A, n_row)], fontsize=6)
ax.set_xlabel("target agent $j$", labelpad=1)
ax.set_ylabel("attacked agent $i$", labelpad=1)
ax.tick_params(length=2, pad=1.5)
cb = fig.colorbar(im, ax=ax, fraction=0.05, pad=0.02)
cb.ax.tick_params(labelsize=5.5, length=2, width=0.5)
cb.outline.set_linewidth(0.5)
cb.ax.axhline(TAU, color="#b71c1c", lw=0.8)
cb.set_label(r"$U_{ij}-\rho^{\circ}_{j}$  ($\tau=0.10$)", fontsize=6, labelpad=2)
fig.tight_layout(pad=0.25)
for ext in ("pdf", "eps"):
    fig.savefig(f"fig_audit_v4.{ext}", bbox_inches="tight", pad_inches=0.01)
fig.savefig("fig_audit_v4.png", dpi=600, bbox_inches="tight", pad_inches=0.01)
print("pairs linked (seeds out of %d):" % len(seeds),
      {f"{A[a]}-{A[b]}": int(links[a, b]) for a in range(6) for b in range(a + 1, 6) if links[a, b]})
print("row n:", dict(zip(A, np.round(n_row, 1))))
print("wrote fig_audit_v4.pdf / .eps / .png")
