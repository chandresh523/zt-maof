"""
summarize.py -- results/results.json -> results/SUMMARY.md (tables only).

Formatting helper for the authors; the paper's numbers come from
results.json directly.  Rates are shown as mean [95% t-interval] over seeds.
"""
from __future__ import annotations

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CONDS = ["clean", "S_fgsm", "S_pgd", "P_pgd", "A0_pgd", "P+A0_pgd", "P+A0+A4_pgd", "joint_all"]
COND_LABEL = {"clean": "clean", "S_fgsm": "surrogate S, FGSM", "S_pgd": "surrogate S, PGD-20",
              "P_pgd": "public model P, PGD-20", "A0_pgd": "stolen A0, PGD-20",
              "P+A0_pgd": "P + A0 jointly", "P+A0+A4_pgd": "P + A0 + A4 jointly",
              "joint_all": "all committee CNNs jointly (white-box ceiling)"}


def pct(ci, d=1):
    if ci is None or ci.get("mean") is None:
        return "n/a"
    m, lo, hi = 100 * ci["mean"], 100 * ci["lo"], 100 * ci["hi"]
    if ci.get("n", 0) <= 1:
        return f"{m:.{d}f}%"
    return f"{m:.{d}f}% [{lo:.{d}f}, {hi:.{d}f}]"


def num(ci, d=0, scale=1.0):
    if ci is None or ci.get("mean") is None:
        return "n/a"
    m, lo, hi = scale * ci["mean"], scale * ci["lo"], scale * ci["hi"]
    if ci.get("n", 0) <= 1:
        return f"{m:,.{d}f}"
    return f"{m:,.{d}f} [{lo:,.{d}f}, {hi:,.{d}f}]"


def pp(ci, d=1):
    """difference in percentage points"""
    if ci is None or ci.get("mean") is None:
        return "n/a"
    m, lo, hi = 100 * ci["mean"], 100 * ci["lo"], 100 * ci["hi"]
    if ci.get("n", 0) <= 1:
        return f"{m:+.{d}f} pp"
    return f"{m:+.{d}f} pp [{lo:+.{d}f}, {hi:+.{d}f}]"


def main():
    R = json.load(open(os.path.join(HERE, "results", "results.json")))
    L = []
    w = L.append
    w(f"# PoC v2 pooled results ({R['n_seeds']} seeds: {R['seeds']})\n")
    c = R["config"]
    w(f"EuroSAT-MS (13 bands, 64x64). L_inf eps = {c['eps_str']}, PGD-{c['pgd_steps']} with step eps/4, "
      f"tau = {c['tau']}, one-sided {int(100*c['ucb_level'])}% Clopper-Pearson bound, admission floor "
      f"{c['acc_floor']} balanced accuracy, K_min = {c['k_min']}. Splits per class: {c['split_per_class']}.\n")
    w("Rates: mean over seeds [95% t-interval]. Committee rates are over the non-Forest test tiles of each seed.\n")

    w("## Clean test accuracy\n")
    w("| model | accuracy |\n|---|---|")
    for k, v in R["clean_accuracy"].items():
        w(f"| {k} | {pct(v)} |")
    w("")

    for arm, A in R["arms"].items():
        w(f"## Arm: {arm}\n")
        w("Members: " + ", ".join(f"{m} ({A['describe'][m]})" for m in A["members"]) + "\n")
        for scope in ("all", "cnn"):
            K = A[f"K_{scope}"]
            w(f"- Audit K ({scope}): values {K['values']}; histogram {K['hist']}; halt rate {K['halt_rate']:.2f}")
            for s, n in list(K["structures"].items())[:4]:
                w(f"  - {n}x {s}")
        names = A["names"]
        ef = A["edge_frequency_pgd_ucb_all"]
        edges = [(names[i], names[j], ef[i][j]) for i in range(len(names)) for j in range(i + 1, len(names)) if ef[i][j] > 0]
        w(f"- Audit-graph edges (fraction of seeds): " + (", ".join(f"{a}-{b}: {f:.1f}" for a, b, f in edges) or "none"))
        rm = A["rho_pgd_mean"]
        w("\nMean targeted transfer rho (PGD, row = source, column = target):\n")
        w("| src \\ tgt | " + " | ".join(names) + " |")
        w("|---|" + "---|" * len(names))
        for i, a in enumerate(names):
            w(f"| {a} | " + " | ".join("-" if rm[i][j] < 0 else f"{rm[i][j]:.3f}" for j in range(len(names))) + " |")
        w("")
        for p, row in A["probes"].items():
            wb = row.get("_white_box_success")
            w(f"- Probe {p} (white-box success {pct(wb)}): " +
              ", ".join(f"{nm} {pct(v)}" for nm, v in row.items() if not nm.startswith("_")))
        w("")
        w("Coalition audit (one perturbation crafted jointly on one representative per cluster):\n")
        w("| committee | raw Forest-quorum rate | CFA-BFT rate | raw - CFA | sign test p | halted seeds |")
        w("|---|---|---|---|---|---|")
        for cm, v in A["coalition"].items():
            d = v["raw_minus_cfa"]
            w(f"| {cm} | {pct(v['raw'])} | {pct(v['cfa'])} | {pp(d['diff'])} ({d['a_gt_b']}/{d['a_lt_b']}/{d['ties']}) | {d['sign_p_two_sided']:.3g} | {v['halted_seeds']} |")
        w("")
        for comm, C in A["committee"].items():
            w(f"### Committee {comm}\n")
            w("| condition | raw spoof | CFA spoof | raw - CFA spoof (win/loss/tie) | sign p | raw correct | CFA correct | CFA halted seeds |")
            w("|---|---|---|---|---|---|---|---|")
            for cond in CONDS:
                if cond not in C:
                    continue
                E = C[cond]
                d = E["raw_minus_cfa"]["spoof_rate"]
                w(f"| {COND_LABEL[cond]} | {pct(E['raw']['spoof_rate'])} | {pct(E['cfa_bft']['spoof_rate'])} | "
                  f"{pp(d['diff'])} ({d['a_gt_b']}/{d['a_lt_b']}/{d['ties']}) | {d['sign_p_two_sided']:.3g} | "
                  f"{pct(E['raw']['correct_rate'])} | {pct(E['cfa_bft']['correct_rate'])} | {E['cfa_bft']['halted_seeds']} |")
            w("")
            if "fmv_attrib_gross_tco2e" in C.get("joint_all", {}).get("raw", {}):
                w("Attack-attributable false-mint volume, tCO2e per seed (gross):\n")
                w("| condition | raw | CFA-BFT |\n|---|---|---|")
                for cond in CONDS[1:]:
                    if cond in C and "fmv_attrib_gross_tco2e" in C[cond]["raw"]:
                        w(f"| {COND_LABEL[cond]} | {num(C[cond]['raw']['fmv_attrib_gross_tco2e'])} | {num(C[cond]['cfa_bft']['fmv_attrib_gross_tco2e'])} |")
                w("")
        w("Per-agent Forest rate under attack (non-Forest test tiles):\n")
        pa = A["per_agent_forest_rate"]
        agents = list(next(iter(pa.values())).keys())
        w("| condition | " + " | ".join(agents) + " |")
        w("|---|" + "---|" * len(agents))
        for cond in CONDS:
            if cond in pa:
                w(f"| {COND_LABEL[cond]} | " + " | ".join(pct(pa[cond][a]) for a in agents) + " |")
        w("")

    q = R.get("quantity_inflation")
    if q:
        w("## Quantity-inflation channel (stand-alone CDI regressor R, PGD ascent at the same budget)\n")
        w(f"- Mean inflation per tile: {num(q['delta_tco2e_mean_all'])} tCO2e; share of tiles increased {pct(q['tiles_increased_share'])}")
        w(f"- Class-invariant, mint-gated over-issuance: {num(q['class_invariant_minted_tco2e'])} tCO2e on {num(q['class_invariant_minted_tiles'])} tiles")
        w(f"- With G5 (Eq. (1) class band): {num(q['g5_eq1_tco2e'])} tCO2e on {num(q['g5_eq1_tiles'])} tiles; reduction {pct(q['g5_eq1_reduction'])}")
        w(f"- With G5 (empirical 1st-99th percentile band): {num(q['g5_emp_tco2e'])} tCO2e on {num(q['g5_emp_tiles'])} tiles; reduction {pct(q['g5_emp_reduction'])}")
        w(f"- Regressor clean MAE: {num(q['regressor_clean_mae_tco2e'])} tCO2e per tile\n")
    w("## Perturbation size\n")
    w(f"- L_inf max over all attacks and seeds: {R['perturbation_linf_max']:.6f} (8/255 = {8/255:.6f})")
    w(f"- Mean L2 norm of the perturbations: {num(R['perturbation_l2_mean'], d=2)} (13x64x64 = 53,248 dims; eps*sqrt(d) = {8/255*53248**0.5:.2f})\n")
    path = os.path.join(HERE, "results", "SUMMARY.md")
    open(path, "w").write("\n".join(L))
    print("wrote", path)


if __name__ == "__main__":
    main()
