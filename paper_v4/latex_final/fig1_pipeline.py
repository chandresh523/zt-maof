#!/usr/bin/env python3
"""Fig. 1 -- the ZT-MAOF pipeline as built.  Standalone; writes fig1_pipeline.pdf and .eps (IEEE
single-column width, vector) plus a 300 dpi .png for the Word copy.  Run: python3 fig1_pipeline.py"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "Liberation Serif", "DejaVu Serif"],
                     "font.size": 6.5, "pdf.fonttype": 42, "ps.fonttype": 42})
W, H = 3.45, 3.55                                      # inches; IEEE column is 3.5 in
fig = plt.figure(figsize=(W, H))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 100)
ax.set_ylim(0, 103)
ax.axis("off")

PUB, SCR, RULE, RAD = "#d9e6f2", "#e3efd9", "#f4e6cc", "#e8def2"   # public ckpt, scratch, rules, radar
EDGE = "#2b2b2b"


def box(x, y, w, h, text, fc="white", ec=EDGE, lw=0.6, ls="-", size=6.5, weight="normal"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=1.2",
                                fc=fc, ec=ec, lw=lw, ls=ls))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, weight=weight, linespacing=1.15)


def arrow(x0, y0, x1, y1):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=6, lw=0.7, color=EDGE))


box(2, 94, 96, 7, "Developer: Sentinel-2 tile, scene id, claimed class and quantity", fc="#f2f2f2")
arrow(50, 94, 50, 90.5)

ax.add_patch(FancyBboxPatch((1, 52), 98, 38, boxstyle="round,pad=0.3,rounding_size=1.5", fc="none",
                            ec="#7a7a7a", lw=0.6, ls="--"))
ax.text(3, 87.6, "Off-chain committee (one operator per agent)", fontsize=6.5, weight="bold", va="center")
agents = [("A1", "ResNet-50", PUB), ("A2", "DenseNet\n-121", PUB), ("A3", "Efficient\nNet-B0", PUB),
          ("A4", "ViT-B/16", PUB), ("A5", "MobileNet\nV3-S", SCR), ("A6", "spectral\nforest", RULE),
          ("A7", "Sentinel-1\nCNN", RAD)]
w, gap, x0 = 12.6, 1.2, 2.6
for i, (a, d, c) in enumerate(agents):
    box(x0 + i * (w + gap), 72, w, 12.5, f"{a}\n{d}", fc=c, size=6)
ax.text(50, 69.2, "public checkpoints (A1–A4) | random init (A5, A7) | rules (A6)",
        ha="center", fontsize=5.6, style="italic")
box(3, 54.5, 94, 11.5, "Correlated-Failure Audit: pairwise transfer test\n"
    "(UCB $-$ null $> \\tau$ both ways) → clusters $K$; ancestor probe ($\\tau_P$)\n"
    "→ admission; from-scratch twins replace flagged agents", fc="white", size=6)
arrow(50, 52, 50, 47.6)
box(8, 39.5, 84, 8, "Mint vote: $\\geq t^\\ast$ of $n$ agents and $\\geq\\lceil 2K/3\\rceil$ clusters agree\n"
    "→ BLS shares → aggregate signature + signer bitmap", fc="white", size=6)

ax.plot([1, 99], [36.2, 36.2], color="#5a3d8a", lw=0.9, ls=(0, (4, 2)))
ax.text(50, 36.2, " trust boundary ", ha="center", va="center", fontsize=5.8, color="#5a3d8a",
        bbox=dict(fc="white", ec="none", pad=0.4))
arrow(50, 39.5, 50, 33.2)

ax.add_patch(FancyBboxPatch((1, 1), 98, 31.5, boxstyle="round,pad=0.3,rounding_size=1.5", fc="#eef5ee",
                            ec="#3c7a3c", lw=0.7))
ax.text(3, 29.6, "On-chain (EIP-2537 BLS12-381)", fontsize=6.5, weight="bold", va="center")
gates = [("G1", "aggregate\nsignature"), ("G2", "admission,\nclusters"), ("G3", "certified\nradius ($L_2$)"),
         ("G4", "satellite-pass\nfreshness"), ("G5", "per-class\ncarbon band")]
w, gap = 17.6, 1.4
for i, (g, d) in enumerate(gates):
    box(2.6 + i * (w + gap), 15.8, w, 10.5, f"{g}\n{d}", fc="white", size=6)
box(3, 3.2, 44, 9.5, "fee kept on gate failure;\ndeveloper bond; ERC-1155 escrow", fc="white", size=6)
box(53, 3.2, 44, 9.5, "dispute window, juror panel\n→ finalize; equivocation → slash", fc="white", size=6)
arrow(47.5, 8, 52.5, 8)

for ext in ("pdf", "eps", "png"):                      # png: 300 dpi raster for the Word submission copy
    fig.savefig(f"fig1_pipeline.{ext}", bbox_inches="tight", pad_inches=0.01, dpi=300)
print("wrote fig1_pipeline.pdf / .eps / .png")
