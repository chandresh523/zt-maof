"""
Generates the schematic figures for Academic_Draft_LitRev_Methodology, grounded
directly in the ZT-MAOF architecture as specified in that document (six-layer
pipeline, N=7/K=5 verifier committee, CFA-BFT quorum arithmetic, VRA minting flow).
Figures 1-5 are conceptual/architectural. Figure 6 (results) is generated
separately from real simulation output once available.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import os

OUT = "/Users/divyanshi/Desktop/Research (Carbon Credits)/paper_assets/figures"
os.makedirs(OUT, exist_ok=True)

NAVY = "#1b2a4a"
STEEL = "#3d5a80"
TEAL = "#2a9d8f"
AMBER = "#e9884a"
SLATE = "#5c6b73"
LIGHT = "#eef2f6"
RED = "#b3492e"

plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["font.size"] = 10.5


def box(ax, xy, w, h, text, fc=LIGHT, ec=NAVY, fontsize=10, textcolor="black", lw=1.4, bold=False):
    x, y = xy
    patch = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                            linewidth=lw, edgecolor=ec, facecolor=fc)
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
             fontsize=fontsize, color=textcolor, wrap=True,
             fontweight="bold" if bold else "normal")
    return patch


def arrow(ax, start, end, color=SLATE, lw=1.6, style="-|>"):
    a = FancyArrowPatch(start, end, arrowstyle=style, mutation_scale=14,
                         linewidth=lw, color=color)
    ax.add_patch(a)


# ---------------------------------------------------------------------------
# Figure 1: Six-layer ZT-MAOF architecture (L0-L5), off-chain/on-chain boundary
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.5, 11.5))
ax.set_xlim(0, 10)
ax.set_ylim(0, 16)
ax.axis("off")

all_layers = [
    ("L0 · DATA INGESTION", "EuroSAT-MS (13-band Sentinel-2) +\nEuroSAT-SAR (Sentinel-1 VV/VH)\npreprocessing & tiling", STEEL),
    ("L1 · ADVERSARIAL THREAT SIMULATION", "Green-spoofing / quantity-inflation\nFGSM · I-FGSM/PGD · band-focused ·\nblack-box transfer · adaptive", AMBER),
    ("L2 · HETEROGENEOUS VERIFIER COMMITTEE", "N=7 agents / K=5 correlation clusters\n(CNNs · ViT · edge CNN · rule-based · SAR)", STEEL),
    ("L3 · CORRELATED-FAILURE-ADJUSTED\nCONSENSUS (CFA-BFT)", "Transferability audit -> EIVC ->\ncluster-quorum vote -> benign-shift check", TEAL),
    ("L4 · VERIFIABLE ROBUSTNESS\nATTESTATION (VRA)", "t-of-n threshold-BLS aggregate signature\nover consensus class/CDI/radius/hash", TEAL),
    ("L5 · SMART CONTRACT ORACLE BINDING", "VerifierRegistry -> mint() precondition ->\nCarbonCreditToken.mint() or DisputeResolution", NAVY),
]

box_h = 1.75
gap = 0.40
top_y = 14.3  # top edge of the L0 box
tops = [top_y - i * (box_h + gap) for i in range(len(all_layers))]

for i, (title, body, color) in enumerate(all_layers):
    y_box = tops[i] - box_h
    box(ax, (1, y_box), 8, box_h, f"{title}\n\n{body}", fc=color, textcolor="white", fontsize=9.1, bold=(i == 0))
    if i > 0:
        prev_bottom = tops[i - 1] - box_h
        arrow(ax, (5, prev_bottom), (5, tops[i]))
boundary_y = ((tops[4] - box_h) + tops[5]) / 2  # trust boundary sits in the gap between L4 and L5

ax.plot([0.3, 9.7], [boundary_y, boundary_y], color=RED, lw=2, linestyle=(0, (6, 3)))
ax.text(9.75, boundary_y, "TRUST\nBOUNDARY", color=RED, fontsize=8, fontweight="bold",
        va="center", ha="left")

l5_bottom = tops[5] - box_h

ax.text(5, 15.3, "Zero-Trust Multi-Agent Oracle Framework (ZT-MAOF)", ha="center",
        fontsize=12.5, fontweight="bold", color=NAVY)
ax.text(5, 14.85, "Six-Layer Pipeline", ha="center", fontsize=11, color=NAVY)
ax.text(0.1, l5_bottom - 0.55, "OFF-CHAIN (untrusted / adversarial environment) — layers L0-L4", fontsize=8,
        color=SLATE, style="italic")
ax.text(0.1, l5_bottom - 0.95, "ON-CHAIN (trusted-by-construction) — layer L5", fontsize=8, color=SLATE, style="italic")

plt.tight_layout()
plt.savefig(f"{OUT}/fig1_architecture.png", dpi=220, bbox_inches="tight")
plt.close()

# ---------------------------------------------------------------------------
# Figure 2: Heterogeneous verifier committee & correlation clusters
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(8.5, 6))
ax.set_xlim(0, 12)
ax.set_ylim(0, 8)
ax.axis("off")

clusters = [
    ("C1", ["A1: ResNet-50", "A2: DenseNet-121", "A3: EfficientNet-B0"], STEEL, (0.4, 3.4, 3.0, 3.6)),
    ("C2", ["A4: ViT-B/16"], TEAL, (3.7, 4.7, 2.1, 2.3)),
    ("C3", ["A5: MobileNetV3\n(edge, no shared backbone)"], AMBER, (6.1, 4.7, 2.5, 2.3)),
    ("C4", ["A6: Rule-based\nNDVI/NDWI/BSI"], SLATE, (8.9, 4.7, 2.6, 2.3)),
    ("C5", ["A7: Sentinel-1 SAR CNN\n(non-optical)"], RED, (3.7, 0.6, 2.5, 2.3)),
]

for name, members, color, (x, y, w, h) in clusters:
    box(ax, (x, y), w, h, "", fc="white", ec=color, lw=2.2)
    ax.text(x + 0.15, y + h - 0.3, name, fontsize=11, fontweight="bold", color=color)
    for i, m in enumerate(members):
        ax.text(x + w / 2, y + h - 0.75 - i * 0.85, m, ha="center", fontsize=8.6, color="black")

ax.text(6, 7.5, "L2 Verifier Committee: N=7 agents -> K=5 correlation clusters", ha="center",
        fontsize=12, fontweight="bold", color=NAVY)
ax.text(6, 0.15, "Clusters are the output of an empirical Correlated-Failure Audit (pairwise\n"
                  "transferability matrix ρ_ij), not an a-priori grouping — re-run periodically.",
        ha="center", fontsize=8.3, color=SLATE, style="italic")

plt.tight_layout()
plt.savefig(f"{OUT}/fig2_committee_clusters.png", dpi=220, bbox_inches="tight")
plt.close()

# ---------------------------------------------------------------------------
# Figure 3: Attack pipeline (green-spoofing vs quantity-inflation)
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(8, 7.5))
ax.set_xlim(0, 11)
ax.set_ylim(0, 9.2)
ax.axis("off")

ax.text(5.5, 8.7, "L1 Adversarial Threat Simulation", ha="center",
        fontsize=12.5, fontweight="bold", color=NAVY)
ax.text(5.5, 8.25, "Two attacker objectives from the same perturbation step", ha="center",
        fontsize=10, color=SLATE)

# Row 1: clean tile -> FGSM
box(ax, (0.5, 6.4), 3.2, 1.35, "Clean tile x\n(EuroSAT, 13-band)", fc=LIGHT, ec=NAVY, fontsize=9.5)
box(ax, (4.4, 6.4), 4.0, 1.35, "FGSM / PGD / band-focused\nx_adv = clip(x + ε·sign(∇L), 0, 1)", fc=AMBER, textcolor="white", fontsize=9.3)
arrow(ax, (3.7, 7.075), (4.4, 7.075))

# Row 2: two attack objectives, side by side beneath FGSM
box(ax, (0.9, 3.9), 4.3, 1.6, "Green-spoofing\n(classification-level)\nBaseline class -> High-stock class", fc=STEEL, textcolor="white", fontsize=8.9)
box(ax, (5.7, 3.9), 4.3, 1.6, "Quantity-inflation\n(regression-level)\nCDI ↑, class held unchanged", fc=TEAL, textcolor="white", fontsize=8.9)
arrow(ax, (5.4, 6.4), (3.6, 5.5))
arrow(ax, (7.4, 6.4), (7.9, 5.5))

# Row 3: both feed the verifier committee
box(ax, (3.3, 1.0), 4.4, 1.4, "Verifier committee (L2)\nvotes on x_adv", fc=LIGHT, ec=NAVY, fontsize=9.5)
arrow(ax, (2.7, 3.9), (4.6, 2.4))
arrow(ax, (8.2, 3.9), (6.4, 2.4))

plt.tight_layout()
plt.savefig(f"{OUT}/fig3_attack_pipeline.png", dpi=220, bbox_inches="tight")
plt.close()

# ---------------------------------------------------------------------------
# Figure 4: Standard BFT vs CFA-BFT under a correlated attack (from methodology's
# own stated expected result: 3/7 raw votes (43%) vs 1/5 cluster votes flipped)
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(6.8, 4.6))
labels = ["Standard BFT\n(5-of-7 raw majority)", "CFA-BFT\n(4-of-5 cluster quorum)"]
flipped_pct = [3 / 7 * 100, 1 / 5 * 100]
bft_tolerance = [2 / 7 * 100, None]

bars = ax.bar(labels, flipped_pct, color=[RED, TEAL], width=0.5)
for b, v in zip(bars, flipped_pct):
    ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", fontsize=10.5, fontweight="bold")

ax.axhline(2 / 7 * 100, color=SLATE, linestyle="--", lw=1.3)
ax.text(1.05, 2 / 7 * 100 + 1.2, "nominal BFT tolerance f = ⌊(n-1)/3⌋ ≈ 28.6%", fontsize=8, color=SLATE)

ax.set_ylabel("Votes flipped by one transferable\nperturbation against Cluster C1 (%)")
ax.set_title("Design-basis comparison: correlated-failure impact\non consensus quorum (expected result, §Evaluation Plan 1)",
              fontsize=10, color=NAVY)
ax.set_ylim(0, 55)
for spine in ["top", "right"]:
    ax.spines[spine].set_visible(False)

plt.tight_layout()
plt.savefig(f"{OUT}/fig4_bft_vs_cfabft.png", dpi=220, bbox_inches="tight")
plt.close()

# ---------------------------------------------------------------------------
# Figure 5: Smart contract oracle binding / VRA minting sequence
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(8.5, 6.8))
ax.set_xlim(0, 12)
ax.set_ylim(-0.5, 9)
ax.axis("off")

steps = [
    "Verifier agents sign structured VRA\npayload (class, CDI, radius, hashes)",
    "CFA-BFT quorum satisfied off-chain\n(4-of-5 clusters agree)",
    "Partial BLS signatures aggregated\ninto single VRA record",
    "mint() precondition check:\nsignature · diversity ≥4/5 · radius ≥ r_min ·\nfreshness · class/CDI consistency",
]
colors = [STEEL, TEAL, TEAL, NAVY]
y = 7.6
for i, (s, c) in enumerate(zip(steps, colors)):
    box(ax, (1, y), 10, 1.3, s, fc=c, textcolor="white", fontsize=9.2)
    if i < len(steps) - 1:
        arrow(ax, (6, y), (6, y - 0.35))
    y -= 1.65

# branch: mint vs dispute
arrow(ax, (4, y + 1.3), (2.7, y + 0.2))
arrow(ax, (8, y + 1.3), (9.3, y + 0.2))
box(ax, (0.5, y - 1.1), 4.2, 1.2, "All conditions pass:\nCarbonCreditToken.mint()", fc=TEAL, textcolor="white", fontsize=9)
box(ax, (7.3, y - 1.1), 4.2, 1.2, "Any condition fails:\nDisputeResolutionContract\n(staked-juror arbitration)", fc=AMBER, textcolor="white", fontsize=8.6)

ax.text(6, 8.7, "L4-L5: VRA-Gated Smart Contract Minting Flow", ha="center",
        fontsize=12, fontweight="bold", color=NAVY)

plt.tight_layout()
plt.savefig(f"{OUT}/fig5_minting_flow.png", dpi=220, bbox_inches="tight")
plt.close()

print("Wrote 5 figures to", OUT)
for f in sorted(os.listdir(OUT)):
    print(" -", f)
