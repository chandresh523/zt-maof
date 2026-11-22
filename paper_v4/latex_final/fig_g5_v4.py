#!/usr/bin/env python3
"""Fig. (G5) -- the quantity channel on ESA CCI biomass (v4).
Over-issuance per seed over the 1,000 test tiles (Mt CO2e), mean of the seeds whose stock regressor trained
(seeds 38 and 39 are left out: their regressor collapsed, clean MAE about 2,150 tCO2e against about 1,030 in the
other seeds, and their G5 ceilings fell to about zero). Seed-bootstrap 95% intervals (10,000 resamples).
Reference lines: honest stock of the test tiles and the analytic cap of the gate-aware attack.
Standalone: python3 fig_g5_v4.py [results_v4 dir]  ->  fig_g5_v4.pdf / .eps / .png"""
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

root = sys.argv[1] if len(sys.argv) > 1 else "results_v4"
R = json.load(open(os.path.join(root, "V4_RESULTS.json")))
EXCLUDE = (38, 39)
rows = []
for s, q in zip(R["seeds"], R["descriptive"]["quantity"]):
    if s in EXCLUDE:
        continue
    per = json.load(open(os.path.join(root, f"seed{s}_v4.json")))["quantity"]
    rows.append({"blind_ungated": q["blind"]["ungated_tco2e"], "blind_g5": q["blind"]["after_g5_tco2e"],
                 "aware_ungated": q["aware"]["ungated_tco2e"], "aware_g5": q["aware"]["after_g5_tco2e"],
                 "cap": q["cap_bound_tco2e"], "honest": 100 * sum(per["class_mean_stock_tco2e"]),
                 "fr": q["clean_false_rejection"], "tfr": q["true_band_clean_false_rejection"]})
rng = np.random.default_rng(0)


def mean_ci(key):
    v = np.array([r[key] for r in rows]) / 1e6
    bs = rng.choice(v, (10000, len(v))).mean(axis=1)
    return v.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)


bars = [("gate-blind, no G5", "blind_ungated", "#9e9e9e"), ("gate-blind, G5", "blind_g5", "#1f4e79"),
        ("gate-aware, no G5", "aware_ungated", "#e3a87a"), ("gate-aware, G5", "aware_g5", "#b71c1c")]
stats = {k: mean_ci(k) for _, k, _ in bars}
honest = mean_ci("honest")[0]
cap = mean_ci("cap")[0]

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "Liberation Serif", "DejaVu Serif"],
                     "font.size": 7, "axes.linewidth": 0.6, "pdf.fonttype": 42, "ps.fonttype": 42,
                     "xtick.major.width": 0.6, "ytick.major.width": 0.6})
fig, ax = plt.subplots(figsize=(3.45, 0.94))
for y, (lab, k, col) in enumerate(bars):
    m, lo, hi = stats[k]
    ax.barh(y, m, color=col, height=0.62)
    ax.errorbar(m, y, xerr=[[m - lo], [hi - m]], color="black", lw=0.6, capsize=1.6, capthick=0.6)
    x_lab = hi + 0.15 if (hi + 0.9 < honest or lo > cap) else cap + 0.15      # keep labels off the reference lines
    ax.text(x_lab, y, f"{m:.2f}", va="center", fontsize=6)
ax.axvline(honest, color="#2e7d32", ls="--", lw=0.8)
ax.axvline(cap, color="black", ls=":", lw=0.8)
ax.text(honest - 0.12, -0.85, f"honest stock {honest:.2f}", color="#2e7d32", fontsize=5.6, ha="right")
ax.text(cap + 0.1, -0.85, f"cap {cap:.2f}", color="black", fontsize=5.6, ha="left")
ax.set_yticks(range(len(bars)))
ax.set_yticklabels([b[0] for b in bars], fontsize=6.2)
ax.invert_yaxis()
ax.set_ylim(len(bars) - 0.45, -1.15)
ax.set_xlim(0, 13.2)
ax.set_xlabel(r"over-issuance per seed, 1,000 test tiles (Mt CO$_2$e)", labelpad=1)
ax.tick_params(length=2, pad=1.5)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(pad=0.25)
for ext in ("pdf", "eps"):
    fig.savefig(f"fig_g5_v4.{ext}", bbox_inches="tight", pad_inches=0.01)
fig.savefig("fig_g5_v4.png", dpi=600, bbox_inches="tight", pad_inches=0.01)
print(f"seeds used: {len(rows)} (excluded {EXCLUDE})")
for _, k, _ in bars:
    print(k, "mean %.3f  CI [%.3f, %.3f] Mt" % stats[k])
print("honest stock %.3f Mt, cap %.3f Mt" % (honest, cap))
print("G5 false rejection %.4f, true-stock band %.4f" % (np.mean([r["fr"] for r in rows]), np.mean([r["tfr"] for r in rows])))
print("wrote fig_g5_v4.pdf / .eps / .png")
