"""
Figure 6: real results from the PoC simulation run (consensus_log.json), not
illustrative. Two panels: (A) outcome-category shares under clean / green-spoofing
/ quantity-inflation conditions, (B) Fraudulently Mintable Value by attack type.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import json
from collections import Counter

OUT = "/Users/divyanshi/Desktop/Research (Carbon Credits)/paper_assets/figures"
DATA = "/Users/divyanshi/Desktop/Research (Carbon Credits)/src/simulation/output/consensus_log.json"

NAVY = "#1b2a4a"
STEEL = "#3d5a80"
TEAL = "#2a9d8f"
AMBER = "#e9884a"
RED = "#b3492e"
SLATE = "#5c6b73"

with open(DATA) as f:
    d = json.load(f)

entries = d["entries"]
clean = [e for e in entries if e["attack_type"] == "none"]
gs = [e for e in entries if e["attack_type"] == "green_spoofing_fgsm"]
qi = [e for e in entries if e["attack_type"] == "quantity_inflation_fgsm"]

clean_counts = Counter(e["failure_mode"] for e in clean)
gs_counts = Counter(e["failure_mode"] for e in gs)

fmv_gs = sum(e["fraudulently_mintable_value_usd"] for e in gs)
fmv_qi = sum(e["fraudulently_mintable_value_usd"] for e in qi)
qi_fooled = [e for e in qi if e["fraudulently_mintable_value_usd"] > 0]

plt.rcParams["font.family"] = "DejaVu Sans"
fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))

# Panel A: stacked outcome shares
conditions = ["Clean\n(n=100)", "Green-spoofing\n(n=100)"]
correct = [clean_counts.get("CLEAN_CORRECT", 0), gs_counts.get("ATTACK_CAUGHT_CORRECT_CONSENSUS", 0)]
no_quorum = [clean_counts.get("CLEAN_NO_QUORUM", 0), gs_counts.get("ATTACK_CAUGHT_NO_QUORUM", 0)]
fooled = [clean_counts.get("CLEAN_INCORRECT", 0), gs_counts.get("CORRELATED_FAILURE", 0)]

ax = axes[0]
x = [0, 1]
ax.bar(x, correct, color=TEAL, label="Consensus correct / attack caught (agreement)")
ax.bar(x, no_quorum, bottom=correct, color=SLATE, label="No quorum (disagreement — attack surfaced)")
bottom2 = [c + n for c, n in zip(correct, no_quorum)]
ax.bar(x, fooled, bottom=bottom2, color=RED, label="Fooled / correlated failure")
ax.set_xticks(x)
ax.set_xticklabels(conditions)
ax.set_ylabel("Tiles (count)")
ax.set_title("A. Consensus outcome by condition\n(real PoC run, 5-agent committee)", fontsize=10.5, color=NAVY)
ax.legend(fontsize=7.3, loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=1, frameon=False)
for spine in ["top", "right"]:
    ax.spines[spine].set_visible(False)

# Panel B: Fraudulently Mintable Value by attack type
ax2 = axes[1]
labels = ["Green-spoofing\n(classification)", "Quantity-inflation\n(regression, n=38 fooled)"]
values = [fmv_gs, fmv_qi]
bars = ax2.bar(labels, values, color=[RED, AMBER], width=0.55)
for b, v in zip(bars, values):
    ax2.text(b.get_x() + b.get_width() / 2, v + 30, f"${v:,.0f}", ha="center", fontsize=10.5, fontweight="bold")
ax2.set_ylabel("Fraudulently Mintable Value (USD)\nat $15/tCO2e")
ax2.set_title("B. FMV surviving the 5-agent committee\n(before CFA-BFT / VRA gating)", fontsize=10.5, color=NAVY)
ax2.set_ylim(0, max(values) * 1.25)
for spine in ["top", "right"]:
    ax2.spines[spine].set_visible(False)

plt.tight_layout()
plt.savefig(f"{OUT}/fig6_results.png", dpi=220, bbox_inches="tight")
plt.close()

print("Wrote fig6_results.png")
print("clean_counts:", clean_counts)
print("gs_counts:", gs_counts)
print("fmv_gs:", fmv_gs, "fmv_qi:", fmv_qi)
print("qi fooled mean delta:", sum(e["quantity_delta_tco2e"] for e in qi_fooled) / len(qi_fooled))
