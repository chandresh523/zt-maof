"""
aggregate_v3.py -- pool PoC v3 seeds and run the tests fixed in PREREGISTRATION_v3.md.

    python aggregate_v3.py            # reads results_v3/ms_seed*_v3.json + votes_v3_*.npz

Writes results_v3/results_v3.json and results_v3/SUMMARY_v3.md.
"""
from __future__ import annotations

import glob
import itertools
import json
import math
import os
import sys
from collections import Counter

import numpy as np
from scipy.stats import binomtest, t as student_t, wilcoxon

from posthoc_votes import FOREST, NO_MINT, cfa_at, raw_at

HERE = os.path.dirname(os.path.abspath(__file__))
C1_ANCHORED = ["P", "C1", "C1+A0+A1"]
CROSS = ["P+A0+A1", "A0+A1+A4", "P+A0+A1+A4"]
TRANSFER = ["S", "P", "SP_midi", "P_eot"]


def mci(v):
    v = np.asarray([x for x in v if x is not None], float)
    if len(v) == 0:
        return {"mean": None, "lo": None, "hi": None, "n": 0}
    m = float(v.mean())
    h = float(student_t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / math.sqrt(len(v))) if len(v) > 1 else 0.0
    return {"mean": m, "lo": m - h, "hi": m + h, "n": int(len(v))}


def sign_test(d):
    d = np.asarray(d, float)
    pos, neg = int((d > 0).sum()), int((d < 0).sum())
    p = 1.0 if pos + neg == 0 else float(binomtest(min(pos, neg), pos + neg, 0.5).pvalue)
    try:
        w = float(wilcoxon(d[d != 0]).pvalue) if (d != 0).sum() > 0 else 1.0
    except ValueError:
        w = None
    return {"pos": pos, "neg": neg, "ties": int(len(d) - pos - neg), "sign_p_two_sided": p, "wilcoxon_p": w,
            "median": float(np.median(d)) if len(d) else None, "mean": mci(d)}


def both_at(V, names, clusters, t, q):
    r = raw_at(V, t)
    c = cfa_at(V, names, clusters, q)
    return np.where((r != NO_MINT) & (r == c), r, NO_MINT)


def rate(cons, y, what):
    minted = cons != NO_MINT
    if what == "spoof":
        return float((minted & (cons == FOREST) & (y != FOREST)).mean())
    return float((minted & (cons == y)).mean())


def main(res_dir=None):
    res_dir = res_dir or os.path.join(HERE, "results_v3")
    files = sorted(glob.glob(os.path.join(res_dir, "ms_seed*_v3.json")))
    files = [f for f in files if "_smoke" not in f]
    runs = [json.load(open(f)) for f in files]
    runs = [r for r in runs if r.get("schema") == "zt-maof-poc-v3/1"]
    if not runs:
        sys.exit("no v3 seed files")
    runs.sort(key=lambda r: r["seed"])
    seeds = [r["seed"] for r in runs]
    devices = sorted({r["device"] for r in runs})
    out = {"seeds": seeds, "n_seeds": len(runs), "devices": devices, "steps": sorted({r["steps"] for r in runs}),
           "deviations": []}
    if len(devices) > 1:
        by_dev = {d: [r["seed"] for r in runs if r["device"] == d] for d in devices}
        out["deviations"].append(f"crafting device by seed (Amendment 2): {by_dev}")
    out["crafting_device_by_seed"] = {r["seed"]: r["device"] for r in runs}
    conds = [c[0] for c in runs[0]["conditions"]]
    files_of = {c[0]: c[2] for c in runs[0]["conditions"]}

    # ---------------- clean accuracy, audit structure, white-box success
    out["clean_test_acc"] = {n: mci([r["clean"][n]["test_acc"] for r in runs]) for n in runs[0]["clean"]}
    out["audit"] = {}
    for cm in runs[0]["committees"]:
        A = {"K_all_max": Counter(r["audit"][cm]["partitions"]["all_max"]["K"] for r in runs),
             "K_all_min": Counter(r["audit"][cm]["partitions"]["all_min"]["K"] for r in runs),
             "structures": Counter(json.dumps(r["audit"][cm]["partitions"]["all_max"]["clusters"]) for r in runs).most_common(),
             "white_box": {n: mci([r["audit"][cm]["white_box"].get(n) for r in runs]) for n in runs[0]["audit"][cm]["white_box"]},
             "probes": {p: {n: mci([r["audit"][cm]["probes"][p][n] for r in runs]) for n in runs[0]["audit"][cm]["members"]}
                        for p in runs[0]["audit"][cm]["probes"]},
             "rho_mean": {i: {j: mci([r["audit"][cm]["rho"][i][j] for r in runs if r["audit"][cm]["rho"][i][j] >= 0])["mean"]
                              for j in runs[0]["audit"][cm]["members"]} for i in runs[0]["audit"][cm]["members"]},
             "coalition": {sc: {rule: mci([r["audit"][cm]["coalition"].get(sc, {}).get(rule) for r in runs])
                                for rule in ("raw", "cfa", "both")} for sc in ("all", "cnn")}}
        A["K_all_max"] = dict(A["K_all_max"])
        A["K_all_min"] = dict(A["K_all_min"])
        out["audit"][cm] = A

    # ---------------- committee outcomes (default rules)
    out["committee"] = {}
    for cm in runs[0]["committees"]:
        out["committee"][cm] = {}
        for sc in ("all", "cnn"):
            if sc not in runs[0]["committee"][cm]:
                continue
            T = {}
            for cond in conds:
                T[cond] = {"stolen_files": files_of[cond]}
                for rule in ("raw", "cfa", "both"):
                    es = [r["committee"][cm][sc]["conditions"][cond][rule] for r in runs if sc in r["committee"][cm]]
                    T[cond][rule] = {"spoof": mci([e["spoof"] / e["n"] for e in es]),
                                     "correct": mci([e["correct"] / e["n"] for e in es]),
                                     "fmv_attrib_tco2e": mci([e.get("fmv_attrib_tco2e") for e in es])}
                    if rule != "raw":
                        T[cond][f"raw_minus_{rule}_spoof"] = sign_test(
                            [(r["committee"][cm][sc]["conditions"][cond]["raw"]["spoof"] -
                              r["committee"][cm][sc]["conditions"][cond][rule]["spoof"]) /
                             r["committee"][cm][sc]["conditions"][cond]["raw"]["n"] for r in runs if sc in r["committee"][cm]])
            out["committee"][cm][sc] = T
        # fewest stolen weight files reaching a spoof rate, per rule (all-agent committee)
        fw = {}
        for rule in ("raw", "cfa", "both"):
            curve = {}
            for f in sorted(set(files_of.values())):
                cs = [c for c in conds if files_of[c] <= f and c != "clean"]
                curve[f] = max(out["committee"][cm]["all"][c][rule]["spoof"]["mean"] for c in cs) if cs else 0.0
            fw[rule] = {"max_spoof_by_files": curve,
                        "files_for_5pct": next((f for f, v in curve.items() if v >= 0.05), None),
                        "files_for_10pct": next((f for f, v in curve.items() if v >= 0.10), None)}
        out["committee"][cm]["fewest_files"] = fw

    # ---------------- H3: experiment B, matched-liveness comparison (votes)
    h3 = {"per_seed": []}
    for r in runs:
        vz = os.path.join(res_dir, f"votes_v3_ms_seed{r['seed']}.npz")
        if not os.path.exists(vz):
            out["deviations"].append(f"seed {r['seed']}: vote file missing")
            continue
        Z = np.load(vz)
        voters = [str(v) for v in Z["voters"]]
        y = Z["y_test"].astype(np.int64)
        info = r["committee"]["bigc"]["all"]
        names, cl, t_def, q = info["names"], info["clusters"], info["t_default"], info["q_default"]
        idx = [voters.index(m) for m in names]
        row = {"seed": r["seed"], "K": info["K"], "clusters": cl}
        if q is None:
            row["halted"] = True
            h3["per_seed"].append(row)
            continue
        V = {c: Z[f"votes__{c}"].astype(np.int64)[idx] for c in conds}
        raw_clean = {t: rate(raw_at(V["clean"], t), y, "correct") for t in range(1, len(names) + 1)}
        for rule in ("cfa", "both"):
            fn = (lambda VV: cfa_at(VV, names, cl, q)) if rule == "cfa" else (lambda VV: both_at(VV, names, cl, t_def, q))
            live = rate(fn(V["clean"]), y, "correct")
            t_star = min(raw_clean, key=lambda t: abs(raw_clean[t] - live))
            d = {c: rate(raw_at(V[c], t_star), y, "spoof") - rate(fn(V[c]), y, "spoof") for c in C1_ANCHORED + CROSS}
            row[rule] = {"clean_correct": live, "matched_t": t_star, "raw_clean_correct_at_t": raw_clean[t_star],
                         "delta_spoof": d,
                         "delta_c1_anchored": float(np.mean([d[c] for c in C1_ANCHORED])),
                         "delta_cross_cluster": float(np.mean([d[c] for c in CROSS]))}
        h3["per_seed"].append(row)
    for rule in ("cfa", "both"):
        rows = [x for x in h3["per_seed"] if rule in x]
        h3[rule] = {"primary_c1_anchored": sign_test([x[rule]["delta_c1_anchored"] for x in rows]),
                    "secondary_cross_cluster": sign_test([x[rule]["delta_cross_cluster"] for x in rows]),
                    "by_condition": {c: sign_test([x[rule]["delta_spoof"][c] for x in rows]) for c in C1_ANCHORED + CROSS},
                    "matched_t": Counter(x[rule]["matched_t"] for x in rows)}
        p = h3[rule]["primary_c1_anchored"]
        h3[rule]["verdict"] = ("win" if (p["median"] is not None and p["median"] > 0 and p["sign_p_two_sided"] < 0.05)
                               else "null")
        h3[rule]["matched_t"] = dict(h3[rule]["matched_t"])
    h3["seeds_halted"] = sum(1 for x in h3["per_seed"] if x.get("halted"))
    h3["seeds_c1_merged"] = sum(1 for x in h3["per_seed"] if any(set(["B1", "B2", "B3"]) <= set(c) for c in x["clusters"]))
    out["H3_experiment_B"] = h3

    # ---------------- H5: audit-triggered tightening (shared committee, votes)
    eff, merged = [], []
    for r in runs:
        vz = os.path.join(res_dir, f"votes_v3_ms_seed{r['seed']}.npz")
        if not os.path.exists(vz):
            continue
        Z = np.load(vz)
        voters = [str(v) for v in Z["voters"]]
        y = Z["y_test"].astype(np.int64)
        info = r["committee"]["shared"]["all"]
        idx = [voters.index(m) for m in info["names"]]
        Vj = Z["votes__shared_all"].astype(np.int64)[idx]
        n = len(info["names"])
        t0, t1 = math.ceil(2 * n / 3 - 1e-9), math.ceil(2 * n / 3 - 1e-9) + 1
        ds_ = rate(raw_at(Vj, t0), y, "spoof") - rate(raw_at(Vj, t1), y, "spoof")
        dc_ = rate(raw_at(Vj, t0), y, "correct") - rate(raw_at(Vj, t1), y, "correct")
        eff.append(ds_ / dc_ if dc_ > 0 else 0.0)
        merged.append(info["K"] < n)
    eff, merged = np.array(eff), np.array(merged)
    h5 = {"n_merged": int(merged.sum()), "n_seeds": int(len(eff))}
    if 0 < merged.sum() < len(eff):
        obs = eff[merged].mean() - eff[~merged].mean()
        k = int(merged.sum())
        if math.comb(len(eff), k) <= 200_000:
            perm = [eff[list(c)].mean() - np.delete(eff, list(c)).mean() for c in itertools.combinations(range(len(eff)), k)]
        else:
            rng = np.random.default_rng(0)
            perm = []
            for _ in range(100_000):
                c = rng.choice(len(eff), k, replace=False)
                perm.append(eff[c].mean() - np.delete(eff, c).mean())
        h5.update({"eff_merged": float(eff[merged].mean()), "eff_other": float(eff[~merged].mean()),
                   "one_sided_perm_p": float(np.mean([x >= obs - 1e-12 for x in perm]))})
    out["H5_audit_triggered_tightening"] = h5

    # ---------------- G5 and A6
    out["quantity"] = {b: {k: mci([r["quantity"]["bands"][b].get(k) for r in runs])
                           for k in runs[0]["quantity"]["bands"][b]} for b in runs[0]["quantity"]["bands"]}
    out["quantity"]["regressor_clean_mae_tco2e"] = mci([r["quantity"]["regressor_clean_mae_tco2e"] for r in runs])
    out["A6_shift"] = {"A6_forest_rate": mci([r["per_agent_forest"]["A6_shift"]["A6"] for r in runs]),
                       "A6_clean_forest_rate": mci([r["per_agent_forest"]["clean"]["A6"] for r in runs])}
    out["per_agent_forest"] = {c: {n: mci([r["per_agent_forest"][c][n] for r in runs]) for n in runs[0]["per_agent_forest"][c]}
                               for c in conds}
    out["perturbation_l2_mean"] = mci([np.mean([v["l2_mean"] for v in r["perturbation"].values()]) for r in runs])
    out["perturbation_linf_max"] = max(max(v["linf_max"] for v in r["perturbation"].values()) for r in runs)
    out["runtime_s"] = mci([r["runtime_s"] for r in runs])
    # Amendment 2 device check: seed 0 crafted on the GPU vs its pooled (CPU) version
    gp = os.path.join(os.path.dirname(res_dir.rstrip("/")), "results_v3_gpucheck", "ms_seed0_v3.json")
    base0 = next((r for r in runs if r["seed"] == 0), None)
    if os.path.exists(gp) and base0 is not None:
        g = json.load(open(gp))
        diffs = []
        for cm in base0["committee"]:
            for sc in base0["committee"][cm]:
                for cond, e in base0["committee"][cm][sc]["conditions"].items():
                    for rule in ("raw", "cfa", "both"):
                        a_, b_ = e[rule], g["committee"][cm][sc]["conditions"][cond][rule]
                        diffs.append(abs(a_["spoof"] - b_["spoof"]) / a_["n"])
        out["device_check_seed0"] = {"pooled_device": base0["device"], "check_device": g["device"],
                                     "max_abs_spoof_rate_diff": float(max(diffs)), "mean_abs_spoof_rate_diff": float(np.mean(diffs)),
                                     "audit_K_pooled": {c: base0["audit"][c]["partitions"]["all_max"]["K"] for c in base0["audit"]},
                                     "audit_K_check": {c: g["audit"][c]["partitions"]["all_max"]["K"] for c in g["audit"]}}
    json.dump(out, open(os.path.join(res_dir, "results_v3.json"), "w"), indent=1)
    write_summary(out, res_dir)
    print(f"wrote results_v3.json and SUMMARY_v3.md from seeds {seeds}")


def pct(c):
    if not c or c.get("mean") is None:
        return "n/a"
    return f"{100*c['mean']:.1f}% [{100*c['lo']:.1f}, {100*c['hi']:.1f}]" if c["n"] > 1 else f"{100*c['mean']:.1f}%"


def write_summary(o, res_dir):
    L = [f"# PoC v3 pooled results ({o['n_seeds']} seeds, PGD-{o['steps']}, crafting on {o['devices']})", ""]
    if o["deviations"]:
        L += ["**Deviations:** " + "; ".join(o["deviations"]), ""]
    h3 = o["H3_experiment_B"]
    L += ["## H3 (primary): experiment B, cluster collapse vs raw voting at matched clean liveness", "",
          f"C1 merged in {h3['seeds_c1_merged']} of {o['n_seeds']} seeds; halted in {h3['seeds_halted']}.", ""]
    for rule in ("cfa", "both"):
        if rule not in h3:
            continue
        p, s = h3[rule]["primary_c1_anchored"], h3[rule]["secondary_cross_cluster"]
        if p["median"] is None:
            L.append(f"- **{rule}**: not evaluable (no seed with K >= 4 on bigc)")
            continue
        L.append(f"- **{rule}**: verdict **{h3[rule]['verdict']}**. C1-anchored: median delta {100*p['median']:.2f} pp, "
                 f"{p['pos']}/{p['neg']}/{p['ties']} seeds better/worse/tied, sign p = {p['sign_p_two_sided']:.3g}. "
                 f"Cross-cluster: median {100*s['median']:.2f} pp, {s['pos']}/{s['neg']}/{s['ties']}, p = {s['sign_p_two_sided']:.3g}. "
                 f"Matched raw thresholds: {h3[rule]['matched_t']}.")
    L.append("")
    for cm, T in o["committee"].items():
        L += [f"## Committee {cm} (all agents): Forest spoofs by attack", "",
              "| attack | stolen files | raw | CFA-BFT | both quorums | raw correct |", "|---|---|---|---|---|---|"]
        for cond, e in T["all"].items():
            L.append(f"| {cond} | {e['stolen_files']} | {pct(e['raw']['spoof'])} | {pct(e['cfa']['spoof'])} | "
                     f"{pct(e['both']['spoof'])} | {pct(e['raw']['correct'])} |")
        fw = T["fewest_files"]
        L += ["", "Fewest stolen weight files reaching 5% / 10% spoofs: " +
              ", ".join(f"{r}: {fw[r]['files_for_5pct']} / {fw[r]['files_for_10pct']}" for r in fw), ""]
        A = o["audit"][cm]
        L += [f"Audit K (v2 rule): {A['K_all_max']}; bidirectional rule: {A['K_all_min']}. Most common structure: {A['structures'][0]}", ""]
    if "device_check_seed0" in o:
        dc = o["device_check_seed0"]
        L += ["## Device check (seed 0, CPU vs GPU crafting)", "",
              f"Spoof rates differ by at most {100*dc['max_abs_spoof_rate_diff']:.2f} points (mean {100*dc['mean_abs_spoof_rate_diff']:.3f}) "
              f"across all committees, attacks and rules; audit K {dc['audit_K_pooled']} vs {dc['audit_K_check']}.", ""]
    h5 = o["H5_audit_triggered_tightening"]
    L += ["## H5: audit-triggered tightening (shared committee)", "", json.dumps(h5), ""]
    L += ["## G5", "", "| band | clean false rejection | blind after G5 (tCO2e) | aware after G5 (tCO2e) | cap bound (tCO2e) |",
          "|---|---|---|---|---|"]
    for b, e in o["quantity"].items():
        if b == "regressor_clean_mae_tco2e":
            continue
        g = lambda k: (f"{e[k]['mean']:,.0f}" if e.get(k) and e[k]["mean"] is not None else "-")
        L.append(f"| {b} | {pct(e['clean_false_rejection_rate'])} | {g('blind_after_g5_tco2e')} | {g('aware_after_g5_tco2e')} | {g('cap_bound_tco2e')} |")
    L += ["", f"A6 Forest rate under the closed-form band shift: {pct(o['A6_shift']['A6_forest_rate'])} "
              f"(clean {pct(o['A6_shift']['A6_clean_forest_rate'])})", ""]
    open(os.path.join(res_dir, "SUMMARY_v3.md"), "w").write("\n".join(L))


if __name__ == "__main__":
    main(*(sys.argv[1:] or []))
