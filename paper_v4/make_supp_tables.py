#!/usr/bin/env python3
"""LaTeX tables for the supplement from results_v4/V4_RESULTS.json -> supp_v4_tables.tex"""
import json
import sys

import numpy as np

R = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "results_v4/V4_RESULTS.json"))
P = lambda x: "--" if x is None else f"{100 * x:.1f}"
esc = lambda s: s.replace("_", "\\_").replace("+", "{+}")
L = [f"\\paragraph{{Seeds.}} {R['n_seeds']} seeds: {', '.join(map(str, R['seeds']))}."]

acc = R["clean_test_acc"]
L.append("\\begin{center}\\scriptsize\\begin{tabular}{@{}l" + "r" * len(acc) + "@{}}\\toprule")
L.append(" & " + " & ".join(acc) + "\\\\\\midrule")
L.append("test acc. (\\%) & " + " & ".join(f"{100 * np.mean(v):.1f}" for v in acc.values()) + "\\\\")
L.append("\\bottomrule\\end{tabular}\\end{center}")

L.append("\\begin{center}\\scriptsize\\begin{tabular}{@{}rllrrr@{}}\\toprule seed & committee & clusters & $K$ & $t^\\ast$ & liveness\\\\\\midrule")
for i, s in enumerate(R["seeds"]):
    for c in ("full7", "twin7", "remediated7", "full6"):
        e = R["committees"][c][i]
        cl = " ".join("\\{" + ",".join(x) + "\\}" for x in e["clusters"])
        L.append(f"{s} & {c} & {cl} & {e['K']} & {e['t_star']} & {P(e['liveness_at_t_star'])}\\\\")
L.append("\\bottomrule\\end{tabular}\\end{center}")

pc = R["descriptive"]["per_class"]
for c in ("full7", "twin7", "remediated7", "full6"):
    tab = pc[c]
    conds = [k for k in tab if k.startswith("T:") or k.startswith("C:") or k == "clean"]
    classes = [k for k in next(iter(tab.values())) if k != "all"]
    L.append(f"\\paragraph{{{c}: share of each class's test tiles minted as Forest (\\%).}}")
    L.append("\\begin{center}\\scriptsize\\begin{tabular}{@{}l" + "r" * (len(classes) + 1) + "@{}}\\toprule")
    L.append("condition & " + " & ".join(x[:6] for x in classes) + " & all\\\\\\midrule")
    for k in conds:
        L.append(esc(k) + " & " + " & ".join(P(tab[k][x]) for x in classes) + f" & {P(tab[k]['all'])}\\\\")
    L.append("\\bottomrule\\end{tabular}\\end{center}")

L.append("\\paragraph{$\\epsilon$ sweep (full7; Pasture / HerbaceousVegetation, \\%).}")
L.append("\\begin{center}\\scriptsize\\begin{tabular}{@{}lrr@{}}\\toprule condition & Pasture & Herb.\\\\\\midrule")
for k, v in R["descriptive"]["eps_sweep"].items():
    L.append(esc(k) + f" & {P(v['pasture'])} & {P(v['herb'])}\\\\")
L.append("\\bottomrule\\end{tabular}\\end{center}")

a6 = R["descriptive"]["stolen_A6"]
rad = R["descriptive"]["developer_radar"]
L.append("\\paragraph{Stolen A6, developer radar, resubmission.} "
         + "; ".join(f"{esc(k)}: A6 votes Forest on {P(v['a6_forest_rate'])}\\% of its tiles, full7 fake mints {P(v['full7_fake'])}\\%"
                     for k, v in a6.items())
         + ". " + "; ".join(f"{esc(k)}: A7 votes Forest on {P(v['a7_forest_rate'])}\\%" for k, v in rad.items())
         + f". Union of zero-file attempts on Pasture (full7): {P(R['descriptive']['resubmission_union_zero_file_pasture_full7'])}\\%.")

q = R["descriptive"]["quantity"]
L.append("\\paragraph{Quantity channel and G5 (per seed).}")
L.append("\\begin{center}\\scriptsize\\begin{tabular}{@{}rrrrrrr@{}}\\toprule seed & FR (\\%) & FR true band (\\%) & blind ungated & blind after G5 & aware after G5 & cap\\\\\\midrule")
for s, x in zip(R["seeds"], q):
    L.append(f"{s} & {P(x['clean_false_rejection'])} & {P(x['true_band_clean_false_rejection'])} & "
             f"{x['blind']['ungated_tco2e'] / 1e6:.2f} & {x['blind']['after_g5_tco2e'] / 1e6:.2f} & "
             f"{x['aware']['after_g5_tco2e'] / 1e6:.2f} & {x['cap_bound_tco2e'] / 1e6:.2f}\\\\")
L.append("\\bottomrule\\end{tabular}\\end{center}\\noindent Over-issuance in Mt CO$_2$e per seed (1{,}000 test tiles).")

L.append("\\paragraph{Spoof-then-inflate.} " + "; ".join(
    f"seed {s}: {j['spoofed']}/{j['tiles']} tiles minted as Forest, {j['pass_g5']} within the Forest band, "
    f"{j['fmv_regression_tco2e'] / 1e3:.1f} kt CO$_2$e credited above true stock"
    for s, j in zip(R["seeds"], R["descriptive"]["spoof_then_inflate"])) + ".")
L.append("\\paragraph{Runtime.} " + ", ".join(f"{h:.1f}" for h in R["descriptive"]["runtime_h"]) + " hours per seed.")
open("supp_v4_tables.tex", "w").write("\n".join(L) + "\n")
print("wrote supp_v4_tables.tex")
