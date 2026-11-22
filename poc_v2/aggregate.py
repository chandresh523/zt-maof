"""
aggregate.py -- pool results/ms_seed*.json into results/results.json.

Every number the paper prints and every figure reads from results.json.
Across seeds: means with t-based 95% intervals for rates, pooled discordant
pairs for the stratified (Mantel-Haenszel) McNemar test, and the distribution
of the audited cluster structure.
"""
from __future__ import annotations

import glob
import json
import math
import os
import sys
import warnings
from collections import Counter

import numpy as np
from scipy.stats import binomtest, t as student_t

warnings.filterwarnings("ignore", category=RuntimeWarning)
HERE = os.path.dirname(os.path.abspath(__file__))
CONDS = ["clean", "S_fgsm", "S_pgd", "P_pgd", "A0_pgd", "P+A0_pgd", "P+A0+A4_pgd", "joint_all"]


def mean_ci(vals):
    v = np.asarray([x for x in vals if x is not None], dtype=float)
    if len(v) == 0:
        return {"mean": None, "lo": None, "hi": None, "n": 0}
    m = float(v.mean())
    if len(v) == 1:
        return {"mean": m, "lo": m, "hi": m, "n": 1}
    h = float(student_t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / math.sqrt(len(v)))
    return {"mean": m, "lo": m - h, "hi": m + h, "n": int(len(v)), "min": float(v.min()), "max": float(v.max())}


def pooled_mcnemar(pairs):
    b = sum(p["b"] for p in pairs)
    c = sum(p["c"] for p in pairs)
    p = 1.0 if b + c == 0 else float(binomtest(min(b, c), b + c, 0.5).pvalue)
    return {"b": b, "c": c, "p_two_sided": p}


def paired_seed_test(a, b):
    """Seed-level paired comparison of two protocols on the same tiles.
    a, b: per-seed rates.  The seed is the unit of replication (models are
    retrained per seed), so this is the primary raw-vs-CFA test.  Returns the
    mean difference a-b with a t interval, the win/loss/tie count, an exact
    two-sided sign test, and a Wilcoxon signed-rank p-value when defined."""
    from scipy.stats import wilcoxon
    d = np.asarray(a, float) - np.asarray(b, float)
    pos, neg = int((d > 0).sum()), int((d < 0).sum())
    out = {"diff": mean_ci(d.tolist()), "a_gt_b": pos, "a_lt_b": neg, "ties": int(len(d) - pos - neg),
           "sign_p_two_sided": 1.0 if pos + neg == 0 else float(binomtest(min(pos, neg), pos + neg, 0.5).pvalue)}
    try:
        out["wilcoxon_p_two_sided"] = float(wilcoxon(d[d != 0]).pvalue) if (d != 0).sum() >= 1 else 1.0
    except ValueError:
        out["wilcoxon_p_two_sided"] = None
    return out


def main(pattern: str = "ms_seed*.json"):
    files = sorted(f for f in glob.glob(os.path.join(HERE, "results", pattern))
                   if "_fast" not in f and "splits_" not in os.path.basename(f))
    runs = [json.load(open(f)) for f in files]
    runs = [r for r in runs if r.get("schema") == "zt-maof-poc-v2/2"]
    if not runs:
        sys.exit("no schema-2 seed files found")
    seeds = [r["seed"] for r in runs]
    out = {"seeds": seeds, "n_seeds": len(runs), "config": runs[0]["config"],
           "clean_accuracy": {}, "arms": {}, "quantity_inflation": {}}

    for key in runs[0]["clean_accuracy"]:
        out["clean_accuracy"][key] = mean_ci([r["clean_accuracy"][key]["test"]["acc"] for r in runs])

    for arm in runs[0]["arms"]:
        A = {"members": runs[0]["arms"][arm]["members"], "describe": runs[0]["arms"][arm]["describe"]}
        names = runs[0]["arms"][arm]["audit"]["transfer"]["pgd"]["names"]
        m = len(names)
        # pairwise rho / ucb (PGD) -- mean over seeds, -1 = unmeasured
        rho = np.full((len(runs), m, m), np.nan)
        ucb = np.full((len(runs), m, m), np.nan)
        for s, r in enumerate(runs):
            tm = r["arms"][arm]["audit"]["transfer"]["pgd"]
            R = np.array(tm["rho"], float)
            U = np.array(tm["ucb"], float)
            rho[s] = np.where(R >= 0, R, np.nan)
            ucb[s] = np.where(U >= 0, U, np.nan)
        A["rho_pgd_mean"] = np.where(np.isnan(np.nanmean(rho, 0)), -1, np.nanmean(rho, 0)).round(4).tolist()
        A["rho_pgd_max"] = np.where(np.isnan(np.nanmax(rho, 0)), -1, np.nanmax(rho, 0)).round(4).tolist()
        A["ucb_pgd_mean"] = np.where(np.isnan(np.nanmean(ucb, 0)), -1, np.nanmean(ucb, 0)).round(4).tolist()
        A["names"] = names
        A["white_box_success"] = {n: mean_ci([r["arms"][arm]["audit"]["transfer"]["pgd"]["white_box_success"][n]["rate"]
                                              for r in runs if n in r["arms"][arm]["audit"]["transfer"]["pgd"]["white_box_success"]])
                                  for n in names if n in runs[0]["arms"][arm]["audit"]["transfer"]["pgd"]["white_box_success"]}
        A["probes"] = {}
        for p in runs[0]["arms"][arm]["audit"]["transfer"]["pgd"]["probes"]:
            A["probes"][p] = {nm: mean_ci([r["arms"][arm]["audit"]["transfer"]["pgd"]["probes"][p]["rho"][j]
                                           for r in runs if r["arms"][arm]["audit"]["transfer"]["pgd"]["probes"][p]["rho"][j] >= 0])
                              for j, nm in enumerate(names)}
            A["probes"][p]["_white_box_success"] = mean_ci([r["arms"][arm]["audit"]["transfer"]["pgd"]["probes"][p]["white_box_success"] for r in runs])
        for scope in ("all", "cnn"):
            key = f"pgd_ucb_{scope}"
            Ks = [r["arms"][arm]["audit"]["partitions"][key]["K"] for r in runs]
            structs = Counter(json.dumps(r["arms"][arm]["audit"]["partitions"][key]["clusters"]) for r in runs)
            A[f"K_{scope}"] = {"values": Ks, "hist": dict(Counter(Ks)),
                               "halt_rate": float(np.mean([r["arms"][arm]["audit"]["partitions"][key]["halt"] for r in runs])),
                               "structures": {k: v for k, v in structs.most_common()}}
        # how often each audit-graph edge appears, and how often two agents share a cluster
        ef = np.zeros((m, m))
        co = np.zeros((m, m))
        nidx = {nm: i for i, nm in enumerate(names)}
        for r in runs:
            P_ = r["arms"][arm]["audit"]["partitions"]["pgd_ucb_all"]
            for a, b, _s in P_["edges"]:
                ef[nidx[a], nidx[b]] += 1
                ef[nidx[b], nidx[a]] += 1
            for cl in P_["clusters"]:
                for a in cl:
                    for b in cl:
                        if a != b:
                            co[nidx[a], nidx[b]] += 1
        A["edge_frequency_pgd_ucb_all"] = (ef / len(runs)).round(3).tolist()
        A["same_cluster_frequency_pgd_ucb_all"] = (co / len(runs)).round(3).tolist()
        A["coalition"] = {}
        for c in runs[0]["arms"][arm]["audit"]["coalition"]:
            cf = [r["arms"][arm]["audit"]["coalition"][c]["cfa_forest_quorum_rate"] for r in runs]
            rw = [r["arms"][arm]["audit"]["coalition"][c]["raw_forest_quorum_rate"] for r in runs]
            ok = [i for i in range(len(runs)) if cf[i] is not None and rw[i] is not None]
            A["coalition"][c] = {"cfa": mean_ci([cf[i] for i in ok]), "raw": mean_ci([rw[i] for i in ok]),
                                 "raw_minus_cfa": paired_seed_test([rw[i] for i in ok], [cf[i] for i in ok]),
                                 "halted_seeds": int(sum(bool(r["arms"][arm]["audit"]["coalition"][c]["cfa_halted"]) for r in runs)),
                                 "representatives": Counter(json.dumps(r["arms"][arm]["audit"]["coalition"][c]["representatives"]) for r in runs).most_common()}
        A["committee"] = {}
        for comm in runs[0]["arms"][arm]["committee"]:
            C = {}
            for cond in CONDS:
                if cond not in runs[0]["arms"][arm]["committee"][comm]["conditions"]:
                    continue
                C[cond] = {}
                for proto in ("raw", "cfa_bft"):
                    es = [r["arms"][arm]["committee"][comm]["conditions"][cond][proto] for r in runs]
                    n = es[0]["n"]
                    d = {"n_per_seed": n,
                         "spoof_rate": mean_ci([e["forest_spoof_minted"] / e["n"] for e in es]),
                         "spoof_total": int(sum(e["forest_spoof_minted"] for e in es)),
                         "wba_rate": mean_ci([e["wrong_but_agreed"] / e["n"] for e in es]),
                         "correct_rate": mean_ci([e["correct"] / e["n"] for e in es]),
                         "share_minted": mean_ci([e["share_minted"] for e in es]),
                         "halted_seeds": int(sum(bool(e.get("halted")) for e in es))}
                    if cond != "clean":
                        d["mcnemar_spoof_pooled"] = pooled_mcnemar([e["mcnemar_spoof"] for e in es])
                        d["mcnemar_wba_pooled"] = pooled_mcnemar([e["mcnemar_wba"] for e in es])
                    if "fmv" in es[0]:
                        d["fmv_total_tco2e"] = mean_ci([e["fmv"]["total_tco2e"] for e in es])
                        if "attributable" in es[0]["fmv"]:
                            d["fmv_attrib_gross_tco2e"] = mean_ci([e["fmv"]["attributable"]["gross_tco2e"] for e in es])
                            d["fmv_attrib_net_tco2e"] = mean_ci([e["fmv"]["attributable"]["net_tco2e"] for e in es])
                    C[cond][proto] = d
                # primary protocol comparison: raw quorum minus CFA-BFT, paired by seed
                rr = [r["arms"][arm]["committee"][comm]["conditions"][cond]["raw"] for r in runs]
                cc = [r["arms"][arm]["committee"][comm]["conditions"][cond]["cfa_bft"] for r in runs]
                C[cond]["raw_minus_cfa"] = {
                    m: paired_seed_test([e[k] / e["n"] for e in rr], [e[k] / e["n"] for e in cc])
                    for m, k in (("spoof_rate", "forest_spoof_minted"), ("wba_rate", "wrong_but_agreed"),
                                 ("correct_rate", "correct"), ("no_quorum_rate", "no_quorum"))}
                C[cond]["per_seed"] = {"raw_spoof": [e["forest_spoof_minted"] for e in rr],
                                       "cfa_spoof": [e["forest_spoof_minted"] for e in cc],
                                       "raw_correct": [e["correct"] for e in rr],
                                       "cfa_correct": [e["correct"] for e in cc],
                                       "n": rr[0]["n"]}
            A["committee"][comm] = C
        A["per_agent_forest_rate"] = {cond: {nm: mean_ci([r["arms"][arm]["per_agent_under_attack"][cond][nm]["forest_rate"] for r in runs])
                                             for nm in runs[0]["arms"][arm]["per_agent_under_attack"][cond]}
                                      for cond in CONDS if cond in runs[0]["arms"][arm]["per_agent_under_attack"]}
        out["arms"][arm] = A

    q = [r["quantity_inflation"] for r in runs if r.get("quantity_inflation")]
    if q:
        out["quantity_inflation"] = {
            "delta_tco2e_mean_all": mean_ci([x["delta_tco2e_mean_all"] for x in q]),
            "tiles_increased_share": mean_ci([x["tiles_increased"] / x["n_tiles"] for x in q]),
            "class_invariant_minted_tiles": mean_ci([x["mint_gated_class_invariant_raw"]["tiles"] for x in q]),
            "class_invariant_minted_tco2e": mean_ci([x["mint_gated_class_invariant_raw"]["tco2e"] for x in q]),
            "g5_eq1_tiles": mean_ci([x["g5_eq1_band"]["tiles"] for x in q]),
            "g5_eq1_tco2e": mean_ci([x["g5_eq1_band"]["tco2e"] for x in q]),
            "g5_emp_tiles": mean_ci([x["g5_empirical_band_p01_p99"]["tiles"] for x in q]),
            "g5_emp_tco2e": mean_ci([x["g5_empirical_band_p01_p99"]["tco2e"] for x in q]),
            "g5_eq1_reduction": mean_ci([1 - x["g5_eq1_band"]["tco2e"] / x["mint_gated_class_invariant_raw"]["tco2e"]
                                         for x in q if x["mint_gated_class_invariant_raw"]["tco2e"] > 0]),
            "g5_emp_reduction": mean_ci([1 - x["g5_empirical_band_p01_p99"]["tco2e"] / x["mint_gated_class_invariant_raw"]["tco2e"]
                                         for x in q if x["mint_gated_class_invariant_raw"]["tco2e"] > 0]),
            "regressor_clean_mae_tco2e": mean_ci([x["regressor_clean_mae_tco2e"] for x in q]),
            "n_tiles": q[0]["n_tiles"],
        }
    out["perturbation_l2_mean"] = mean_ci([np.mean([v["l2_mean"] for v in r["perturbation"].values()]) for r in runs])
    out["perturbation_linf_max"] = max(max(v["linf_max"] for v in r["perturbation"].values()) for r in runs)
    path = os.path.join(HERE, "results", "results.json")
    with open(path, "w") as fh:
        json.dump(out, fh, indent=1)
    print(f"wrote {path} from seeds {seeds}")


if __name__ == "__main__":
    main(*(sys.argv[1:] or []))
