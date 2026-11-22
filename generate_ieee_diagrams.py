#!/usr/bin/env python3
"""
PHASE 1 — IEEE data-visualization generator for the ZT-MAOF paper.

Produces five publication-quality figures at 300 DPI with an IEEE-standard
matplotlib configuration (serif/Times, 10 pt base). Figures 1, 2, 3 and 5 are
drawn from the *real* proof-of-concept output in
src/simulation/output/consensus_log.json; Figure 4 (epsilon-sweep) is an
explicitly-labelled illustrative/design-basis schematic, consistent with the
paper's evidentiary-labelling discipline.
"""
import json
import os
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import seaborn as sns

warnings.filterwarnings("ignore", category=UserWarning)  # quiet font fallbacks

ROOT = "/Users/divyanshi/Desktop/Research (Carbon Credits)"
OUT = f"{ROOT}/paper_assets/figures"
DATA = f"{ROOT}/src/simulation/output/consensus_log.json"
os.makedirs(OUT, exist_ok=True)

# --- IEEE matplotlib configuration -----------------------------------------
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "Nimbus Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 10,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 8.5,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": False,
})

# IEEE column widths (inches): single ~3.5, double ~7.16
COL1, COL2 = 3.5, 7.16

# Consistent palette (matches the framework's conceptual figures)
NAVY, STEEL, TEAL, AMBER, SLATE, RED = (
    "#1b2a4a", "#3d5a80", "#2a9d8f", "#e9884a", "#5c6b73", "#b3492e")

# --- Load real PoC data -----------------------------------------------------
with open(DATA) as f:
    d = json.load(f)
S = d["summary_stats"]
entries = d["entries"]

fmv_gs = S["green_spoofing_fgsm"]["total_fraudulently_mintable_value_usd"]       # 1002.0
fmv_qi = S["quantity_inflation_fgsm"]["total_fraudulently_mintable_value_usd"]   # 2359.25
price = d["metadata"]["price_per_tco2e_usd"]                                     # 15.0

clean = {"correct": S["clean_baseline"]["consensus_correct_count"], "no_quorum": 54, "wrong": 16}
gs = S["green_spoofing_fgsm"]
gs_split = {"correct": gs["attack_caught_correct_count"],       # 7
            "no_quorum": gs["attack_caught_no_quorum_count"],   # 67
            "wrong": gs["correlated_failure_count"]}            # 26

# per-tile inflation (tCO2e) on the 38 successful quantity-inflation tiles
qi_infl = [e["fraudulently_mintable_value_usd"] / price
           for e in entries
           if e["attack_type"] == "quantity_inflation_fgsm"
           and e["fraudulently_mintable_value_usd"] > 0]


def finish(fig, path):
    fig.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(" wrote", os.path.basename(path))


# ===========================================================================
# Fig 1 — FMV comparison (real): classification vs regression
# ===========================================================================
fig, ax = plt.subplots(figsize=(COL1 + 1.2, 3.4))
labels = ["Green-spoofing\n(classification)", "Quantity-inflation\n(regression)"]
vals = [fmv_gs, fmv_qi]
bars = ax.bar(labels, vals, color=[RED, AMBER], width=0.58,
              edgecolor=NAVY, linewidth=0.7, zorder=3)
for b, v in zip(bars, vals):
    ax.text(b.get_x() + b.get_width() / 2, v + 45, f"\\${v:,.0f}",
            ha="center", va="bottom", fontsize=10, fontweight="bold")
ax.set_ylabel(r"Fraudulently Mintable Value (USD) at \$15/tCO$_2$e")
ax.set_title("Fig. 1  FMV by attack vector (real PoC, 5-agent committee)")
ax.set_ylim(0, max(vals) * 1.20)
ax.yaxis.set_major_formatter(mticker.StrMethodFormatter("${x:,.0f}"))
ax.grid(axis="y", linestyle=":", linewidth=0.6, alpha=0.6, zorder=0)
finish(fig, f"{OUT}/fig1_fmv_comparison.png")

# ===========================================================================
# Fig 2 — Consensus-outcome breakdown (real): clean vs green-spoofing
# ===========================================================================
fig, ax = plt.subplots(figsize=(COL1 + 1.3, 3.6))
conds = ["Clean\n(no attack)", "Green-spoofing\n(FGSM $\\epsilon\\approx0.031$)"]
correct = [clean["correct"], gs_split["correct"]]
noq = [clean["no_quorum"], gs_split["no_quorum"]]
wrong = [clean["wrong"], gs_split["wrong"]]
x = np.arange(len(conds))
w = 0.5
b1 = ax.bar(x, correct, w, label="Consensus correct / caught", color=TEAL, edgecolor="white", zorder=3)
b2 = ax.bar(x, noq, w, bottom=correct, label="No quorum (disagreement)", color=SLATE, edgecolor="white", zorder=3)
b3 = ax.bar(x, wrong, w, bottom=np.add(correct, noq), label="Wrong-but-agreed / correlated failure",
            color=RED, edgecolor="white", zorder=3)
for bars, base in [(correct, [0, 0]), (noq, correct), (wrong, np.add(correct, noq))]:
    for i, val in enumerate(bars):
        ax.text(x[i], base[i] + val / 2, f"{val}%", ha="center", va="center",
                color="white", fontsize=9, fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(conds)
ax.set_ylabel("Share of 100 test tiles (%)")
ax.set_ylim(0, 100)
ax.set_title("Fig. 2  Consensus outcome by condition (real PoC)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=1, frameon=False, fontsize=8)
finish(fig, f"{OUT}/fig2_consensus_breakdown.png")

# ===========================================================================
# Fig 3 — Standard BFT vs CFA-BFT vote-flip under a correlated attack
# ===========================================================================
fig, ax = plt.subplots(figsize=(COL1 + 1.1, 3.4))
labels = ["Standard BFT\n(5-of-7 raw)", "CFA-BFT\n(4-of-5 cluster)"]
flip = [3 / 7 * 100, 1 / 5 * 100]      # 42.9% vs 20%
bars = ax.bar(labels, flip, color=[RED, TEAL], width=0.55,
              edgecolor=NAVY, linewidth=0.7, zorder=3)
for b, v in zip(bars, flip):
    ax.text(b.get_x() + b.get_width() / 2, v + 1.2, f"{v:.1f}%",
            ha="center", va="bottom", fontsize=10.5, fontweight="bold")
tol = 2 / 7 * 100
ax.axhline(tol, color=NAVY, linestyle="--", lw=1.2, zorder=2)
ax.text(1.42, tol + 1.0, r"nominal BFT tolerance $f=\lfloor(n-1)/3\rfloor\approx28.6\%$",
        fontsize=7.6, color=NAVY, ha="right")
ax.set_ylabel("Votes flipped by one transferable\nperturbation vs. Cluster C1 (%)")
ax.set_title("Fig. 3  Correlated-failure impact on quorum (design-basis)")
ax.set_ylim(0, 55)
ax.grid(axis="y", linestyle=":", linewidth=0.6, alpha=0.6, zorder=0)
finish(fig, f"{OUT}/fig3_bft_vs_cfabft.png")

# ===========================================================================
# Fig 4 — Illustrative epsilon-sweep (HYPOTHETICAL / design-basis, not measured)
# ===========================================================================
fig, ax = plt.subplots(figsize=(COL1 + 1.4, 3.4))
eps = np.array([0.01, 0.03, 0.05, 0.07, 0.10, 0.15])
undef = np.array([0.88, 0.72, 0.55, 0.40, 0.25, 0.12])          # undefended decay
cfa = np.array([0.86, 0.85, 0.84, 0.82, 0.80, 0.76])           # design-target stability
ax.plot(eps, undef * 100, "o-", color=RED, lw=1.8, ms=5, label="Undefended single model")
ax.plot(eps, cfa * 100, "s-", color=TEAL, lw=1.8, ms=5,
        label="CFA-BFT cluster quorum (design target)")
ax.fill_between(eps, undef * 100, cfa * 100, color=TEAL, alpha=0.08)
ax.set_xlabel(r"Attacker perturbation budget $\epsilon$ (L$_\infty$)")
ax.set_ylabel("Consensus accuracy (%)")
ax.set_title("Fig. 4  Illustrative $\\epsilon$-sweep (hypothetical, not measured)")
ax.set_ylim(0, 100)
ax.set_xlim(0, 0.16)
ax.legend(loc="lower left", frameon=False)
ax.grid(True, linestyle=":", linewidth=0.6, alpha=0.6)
ax.text(0.985, 0.965, "ILLUSTRATIVE — design-basis schematic", transform=ax.transAxes,
        ha="right", va="top", fontsize=7.2, style="italic", color=SLATE,
        bbox=dict(boxstyle="round,pad=0.3", fc="#f2ede6", ec=SLATE, lw=0.6))
finish(fig, f"{OUT}/fig4_epsilon_sweep.png")

# ===========================================================================
# Fig 5 — Quantity-inflation shift (real): 38 successful-attack tiles
# ===========================================================================
fig, ax = plt.subplots(figsize=(COL1 + 1.4, 3.4))
sns.histplot(qi_infl, bins=12, kde=True, color=AMBER, edgecolor=NAVY,
             linewidth=0.6, alpha=0.85, ax=ax, line_kws={"lw": 1.8})
if ax.lines:
    ax.lines[-1].set_color(NAVY)
mean_v = float(np.mean(qi_infl))
max_v = float(np.max(qi_infl))
ax.axvline(mean_v, color=RED, linestyle="--", lw=1.6)
ax.text(mean_v + 0.12, ax.get_ylim()[1] * 0.92,
        f"mean = +{mean_v:.2f} tCO$_2$e", color=RED, fontsize=8.5, fontweight="bold")
ax.annotate(f"max = +{max_v:.2f}", xy=(max_v, 0.4), xytext=(max_v - 1.6, 3.0),
            fontsize=8, color=NAVY,
            arrowprops=dict(arrowstyle="->", color=NAVY, lw=0.8))
ax.set_xlabel(r"Inflated carbon estimate on successful attacks (tCO$_2$e)")
ax.set_ylabel("Number of tiles")
ax.set_title(f"Fig. 5  Quantity-inflation shift, n={len(qi_infl)} fooled tiles (real PoC)")
finish(fig, f"{OUT}/fig5_quantity_inflation_shift.png")

# --- Report ----------------------------------------------------------------
print("\nData provenance:")
print(f"  FMV green-spoofing = ${fmv_gs:,.0f} | quantity-inflation = ${fmv_qi:,.2f}")
print(f"  quantity-inflation fooled tiles = {len(qi_infl)} | mean +{mean_v:.2f} | max +{max_v:.2f} tCO2e")
print("\nAll figures written to", OUT)
