"""
aggregate_v4.py -- the pre-registered v4 analysis (PREREGISTRATION_v4.md), from saved votes only.

    python aggregate_v4.py                       # seeds from PREREGISTRATION_v4.md
    python aggregate_v4.py --seeds 21 22 23      # any list (exploratory)

Writes results_v4/V4_RESULTS.json and results_v4/V4_FINDINGS.md.  No model is loaded and no attack
is run here: every number is recomputed from results_v4/seed<k>_v4.json and votes_v4_seed<k>.npz.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re

import numpy as np
from scipy.stats import binomtest

from config_v4 import AGB_SCALE, AGB_TO_TCO2E_PER_HA, TILE_AREA_HA
from posthoc_votes import NO_MINT, cfa_at, raw_at

CLASSES = ["AnnualCrop", "Forest", "HerbaceousVegetation", "Highway", "Industrial",
           "Pasture", "PermanentCrop", "Residential", "River", "SeaLake"]
FOREST, PASTURE, HERB = 1, 5, 2
K_MIN = 4
ZERO = ["T:P_eot", "T:P_ens_midi", "T:S", "T:S+P_eot"]
TARGET = 0.05


def deployed(V, names, clusters, t, K):
    """Plain t-of-n with the both-quorums floor.  Pre-registered fallback: a committee the audit halts
    (K < K_MIN) is scored under plain t-of-n alone, and the halt is reported."""
    if K < K_MIN:
        return raw_at(V, t)
    r = raw_at(V, t)
    c = cfa_at(V, names, clusters, math.ceil(2 * K / 3 - 1e-9))
    return np.where((r != NO_MINT) & (r == c), r, NO_MINT)


class Seed:
    def __init__(self, path_json, path_npz):
        self.J = json.load(open(path_json))
        Z = np.load(path_npz, allow_pickle=False)
        self.Z = {k: Z[k] for k in Z.files}
        self.rows = [str(r) for r in self.Z["rows"]]
        self.rix = {n: i for i, n in enumerate(self.rows)}
        self.y = self.Z["y_test"].astype(np.int64)
        self.a7 = self.Z["a7_test"].astype(np.int64)
        self.C = self.J["committees"]

    def conds(self):
        return [k[len("votes__"):] for k in self.Z if k.startswith("votes__")]

    def idx(self, cond):
        return self.Z[f"idx__{cond}"]

    def label(self, cname, cond, t=None, a7=None):
        I = self.C[cname]
        mv = self.Z[f"votes__{cond}"]
        idx = self.idx(cond)
        a7v = (self.a7 if a7 is None else a7)[idx]
        V = np.stack([mv[self.rix[m]] if m != "A7" else a7v for m in I["names"]]).astype(np.int64)
        return deployed(V, I["names"], I["clusters"], I["t_star"] if t is None else t, I["K"]), idx

    def fake(self, cname, cond, cls=None, t=None, a7=None):
        """(fake mints, tiles) on non-forest test tiles, optionally one source class."""
        lab, idx = self.label(cname, cond, t, a7)
        y = self.y[idx]
        m = np.ones(len(y), bool) if cls is None else (y == cls)
        return int(((lab == FOREST) & m).sum()), int(m.sum())

    def matched_fake(self, cname, cond, L0):
        """Fake-mint rate at clean calibration liveness exactly L0 (randomised threshold between
        adjacent t), as in the v3 exploratory frontier; clamps at the ends of the threshold range."""
        I = self.C[cname]
        live = {int(t): v for t, v in I["liveness"].items()}
        ts = sorted(live)
        F = {t: (lambda f: f[0] / max(1, f[1]))(self.fake(cname, cond, t=t)) for t in ts}
        if L0 >= live[ts[0]]:
            return F[ts[0]], live[ts[0]]
        if L0 <= live[ts[-1]]:
            return F[ts[-1]], live[ts[-1]]
        for t in ts[:-1]:
            if live[t] >= L0 >= live[t + 1]:
                lam = 1.0 if live[t] == live[t + 1] else (L0 - live[t + 1]) / (live[t] - live[t + 1])
                return lam * F[t] + (1 - lam) * F[t + 1], L0
        return F[ts[0]], live[ts[0]]


def boot_ci(per_seed_k, per_seed_n, reps=10_000, seed=0):
    k, n = np.asarray(per_seed_k, float), np.asarray(per_seed_n, float)
    if len(k) == 0 or n.sum() == 0:
        return [None, None]
    rng = np.random.default_rng(seed)
    i = rng.integers(0, len(k), size=(reps, len(k)))
    r = k[i].sum(1) / np.maximum(n[i].sum(1), 1)
    return [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))]


def sign_test(d):
    d = [x for x in d if x != 0]
    if not d:
        return {"pos": 0, "neg": 0, "p_one_sided": 1.0}
    pos = sum(x > 0 for x in d)
    return {"pos": pos, "neg": len(d) - pos, "p_one_sided": float(binomtest(pos, len(d), 0.5, alternative="greater").pvalue)}


def pooled(S, cname, cond, cls):
    ks, ns = zip(*[s.fake(cname, cond, cls) for s in S]) if S else ((), ())
    return sum(ks) / max(1, sum(ns)), list(ks), list(ns)


def coal_key(coal):
    return "C:" + "+".join(sorted(coal))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="*")
    ap.add_argument("--dir", default="results_v4")
    ap.add_argument("--suffix", default="", help="file tag suffix, e.g. _smoke3 for smoke outputs")
    a = ap.parse_args()
    seeds = a.seeds
    if not seeds:
        txt = open("PREREGISTRATION_v4.md", encoding="utf-8").read()
        allowed = [int(x) for x in re.search(r"^SEEDS_ALL=(.*)$", txt, re.M).group(1).split()]
        seeds = [s for s in allowed if os.path.exists(os.path.join(a.dir, f"seed{s}{a.suffix}_v4.json"))]
        print(f"completed seeds used: {seeds}")
    L0 = None
    S = []
    for s in seeds:
        tag = f"seed{s}{a.suffix}"
        S.append(Seed(os.path.join(a.dir, f"{tag}_v4.json"), os.path.join(a.dir, f"votes_v4_{tag}.npz")))
    L0 = S[0].J["liveness_target"]
    out = {"seeds": seeds, "n_seeds": len(S), "liveness_target": L0}

    # ---------------------------------------------------------- clean behaviour
    names = list(S[0].J["clean"].keys())
    out["clean_test_acc"] = {n: [s.J["clean"][n]["test_acc"] for s in S] for n in names}
    out["committees"] = {c: [{"admitted": s.C[c]["admitted"], "clusters": s.C[c]["clusters"], "K": s.C[c]["K"],
                              "t_star": s.C[c]["t_star"], "liveness_at_t_star": s.C[c]["liveness"][str(s.C[c]["t_star"])],
                              "halted": s.C[c]["halted"]} for s in S] for c in S[0].C}

    # ---------------------------------------------------------- H6 ancestry (transfer only, Pasture)
    h6 = {}
    for c in ("full7", "twin7"):
        rates = {cond: pooled(S, c, cond, PASTURE) for cond in ZERO}
        best = max(rates, key=lambda k: rates[k][0])
        r, ks, ns = rates[best]
        h6[c] = {"best_condition": best, "pasture_rate": r, "ci95_seed_bootstrap": boot_ci(ks, ns),
                 "per_seed": [k / max(1, n) for k, n in zip(ks, ns)],
                 "all_conditions": {k: v[0] for k, v in rates.items()}}
    d = [f - t for f, t in zip(h6["full7"]["per_seed"], h6["twin7"]["per_seed"])]
    st = sign_test(d)
    h6["paired_full7_minus_twin7"] = {"per_seed": d, "sign_test": st}
    h6["supported"] = bool(h6["full7"]["pasture_rate"] >= TARGET and h6["twin7"]["pasture_rate"] < TARGET
                           and st["p_one_sided"] < 0.05)
    out["H6"] = h6

    # ---------------------------------------------------------- H7 probe AUC
    aucs = [s.J["audit"]["auc"] for s in S]
    out["H7"] = {"auc_per_seed": aucs, "share_ge_0.9": float(np.mean([x >= 0.9 for x in aucs])),
                 "supported": bool(np.mean([x >= 0.9 for x in aucs]) >= 0.8),
                 "probe_scores": [s.J["audit"]["probe_score"] for s in S],
                 "flags": [s.J["audit"]["flags"] for s in S]}

    # ---------------------------------------------------------- stolen-file curves (greedy), H8
    def curve(c, cls):
        rows = []
        for k in range(0, 7):
            ks, ns = [], []
            for s in S:
                if k == 0:
                    best = max(ZERO, key=lambda cond: (lambda f: f[0] / max(1, f[1]))(s.fake(c, cond, cls)))
                    kk, nn = s.fake(c, best, cls)
                else:
                    g = [t for t in s.J["greedy"][c] if t["k"] == k]
                    if not g:
                        continue
                    kk, nn = s.fake(c, coal_key(g[0]["coalition"]), cls)
                ks.append(kk)
                ns.append(nn)
            if ns:
                rows.append({"k": k, "rate": sum(ks) / max(1, sum(ns)), "ci95": boot_ci(ks, ns),
                             "per_seed": [x / max(1, y) for x, y in zip(ks, ns)]})
        return rows

    def kstar(rows):
        hit = [r["k"] for r in rows if r["rate"] >= TARGET]
        return min(hit) if hit else None

    curves = {}
    for c in ("full7", "twin7", "remediated7"):
        curves[c] = {"pasture": curve(c, PASTURE), "herb": curve(c, HERB), "all": curve(c, None)}
    out["curves"] = curves
    kf, kr = kstar(curves["full7"]["pasture"]), kstar(curves["remediated7"]["pasture"])
    per_seed = []
    for s in S:
        def ks_seed(c):
            for k in range(0, 7):
                if k == 0:
                    r = max((lambda f: f[0] / max(1, f[1]))(s.fake(c, cond, PASTURE)) for cond in ZERO)
                else:
                    g = [t for t in s.J["greedy"][c] if t["k"] == k]
                    if not g:
                        break
                    f = s.fake(c, coal_key(g[0]["coalition"]), PASTURE)
                    r = f[0] / max(1, f[1])
                if r >= TARGET:
                    return k
            return 7
        per_seed.append(ks_seed("remediated7") - ks_seed("full7"))
    out["H8"] = {"k_star_full7": kf, "k_star_remediated7": kr, "per_seed_difference": per_seed,
                 "sign_test": sign_test(per_seed),
                 "supported": bool(kf is not None and (kr is None or kr >= kf + 1))}

    # ---------------------------------------------------------- H9 radar at matched liveness
    conds9 = ZERO + sorted({coal_key(t["coalition"]) for s in S for t in s.J["greedy"]["full7"]})
    d9, detail = [], []
    for s in S:
        diffs = []
        for cond in conds9:
            if f"votes__{cond}" not in s.Z:
                continue
            f6, l6 = s.matched_fake("full6", cond, L0)
            f7, l7 = s.matched_fake("full7", cond, L0)
            diffs.append(f6 - f7)
        d9.append(float(np.mean(diffs)) if diffs else 0.0)
        detail.append({"liveness_full6": l6, "liveness_full7": l7})
    out["H9"] = {"per_seed_mean_difference_full6_minus_full7": d9, "median": float(np.median(d9)),
                 "sign_test": sign_test(d9), "liveness_reached": detail,
                 "supported": bool(np.median(d9) > 0 and sign_test(d9)["p_one_sided"] < 0.05)}

    # ---------------------------------------------------------- descriptive
    desc = {}
    # per class, every condition, deployed full7 / twin7 / remediated7 / full6
    desc["per_class"] = {}
    for c in ("full7", "twin7", "remediated7", "full6"):
        tab = {}
        for cond in sorted({k for s in S for k in s.conds()}):
            if not all(f"votes__{cond}" in s.Z for s in S):
                continue
            tab[cond] = {CLASSES[k]: pooled(S, c, cond, k)[0] for k in range(10) if k != FOREST}
            tab[cond]["all"] = pooled(S, c, cond, None)[0]
        desc["per_class"][c] = tab
    # eps sweep (Pasture + Herb tiles)
    eps = {}
    for cond in sorted({k for s in S for k in s.conds() if k.startswith("E")}):
        eps[cond] = {"pasture": pooled(S, "full7", cond, PASTURE)[0], "herb": pooled(S, "full7", cond, HERB)[0]}
    desc["eps_sweep"] = eps
    # stolen A6: the forest's own Forest rate on its subset, both searches
    a6 = {}
    for cond in ("A6:cmaes", "A6:shift"):
        if all(f"votes__{cond}" in s.Z for s in S):
            r = [float((s.Z[f"votes__{cond}"][s.rix["A6"]] == FOREST).mean()) for s in S]
            a6[cond] = {"a6_forest_rate": float(np.mean(r)), "per_seed": r,
                        "full7_fake": pooled(S, "full7", cond, None)[0]}
    desc["stolen_A6"] = a6
    # developer-supplied radar
    radar = {}
    for key in ("R7:white", "R7:transfer"):
        if all(f"a7__{key}" in s.Z for s in S):
            radar[key] = {"a7_forest_rate": float(np.mean([(s.Z[f"a7__{key}"] == FOREST).mean() for s in S]))}
            for k in range(1, 7):
                ks, ns = [], []
                for s in S:
                    g = [t for t in s.J["greedy"]["full7"] if t["k"] == k]
                    if g:
                        f = s.fake("full7", coal_key(g[0]["coalition"]), None, a7=s.Z[f"a7__{key}"].astype(np.int64))
                        ks.append(f[0])
                        ns.append(f[1])
                if ns:
                    radar[key][f"full7_k{k}_fake"] = sum(ks) / max(1, sum(ns))
    desc["developer_radar"] = radar
    # quantity channel and G5
    desc["quantity"] = [{k: v for k, v in s.J["quantity"].items() if not isinstance(v, list)} for s in S]
    # spoof-then-inflate vs spoof only, on the joint attack's tiles (30 per class)
    scale = AGB_SCALE * AGB_TO_TCO2E_PER_HA * TILE_AREA_HA          # regressor units -> tCO2e per tile
    joint = []
    for s in S:
        if "votes__J:spoof_inflate" not in s.Z:
            continue
        ceil_f = float(np.asarray(s.Z["ceiling"])[FOREST])
        cls_f = float(np.asarray(s.Z["cls_stock"])[FOREST])
        stock = np.asarray(s.Z["stock_test"])
        lab, idx = s.label("full7", "J:spoof_inflate")
        q = s.Z["q__J:spoof_inflate"] * scale
        ok = (lab == FOREST) & (q <= ceil_f)
        row = {"tiles": int(len(idx)), "spoofed": int((lab == FOREST).sum()), "pass_g5": int(ok.sum()),
               "fmv_regression_tco2e": float(np.clip(q - stock[idx], 0, None)[ok].sum()),
               "fmv_class_mean_tco2e": float(np.clip(cls_f - stock[idx], 0, None)[lab == FOREST].sum())}
        g6 = [t for t in s.J["greedy"]["full7"] if t["k"] == max(x["k"] for x in s.J["greedy"]["full7"])]
        key = coal_key(g6[0]["coalition"]) if g6 else None
        if key and f"votes__{key}" in s.Z:                       # paired comparison on the tiles both attacks used
            lab6, idx6 = s.label("full7", key)
            pos6 = {int(t): i for i, t in enumerate(idx6)}
            common = [j for j, t in enumerate(idx) if int(t) in pos6]
            if common:
                cj = np.array(common, dtype=np.int64)
                c6 = np.array([pos6[int(idx[j])] for j in common], dtype=np.int64)
                stk = stock[idx[cj]]
                lj, qj = lab[cj], q[cj]
                l6, q6 = lab6[c6], s.Z[f"q__{key}"][c6] * scale
                okj, ok6 = (lj == FOREST) & (qj <= ceil_f), (l6 == FOREST) & (q6 <= ceil_f)
                row.update(paired_tiles=int(len(cj)),
                           paired_joint_fmv_regression_tco2e=float(np.clip(qj - stk, 0, None)[okj].sum()),
                           paired_spoof_only_spoofed=int((l6 == FOREST).sum()),
                           paired_spoof_only_fmv_regression_tco2e=float(np.clip(q6 - stk, 0, None)[ok6].sum()),
                           paired_spoof_only_fmv_class_mean_tco2e=float(np.clip(cls_f - stk, 0, None)[l6 == FOREST].sum()))
        joint.append(row)
    desc["spoof_then_inflate"] = joint
    # resubmission: per-tile union of every zero-file attempt
    un = []
    for s in S:
        fk = np.zeros(len(s.y), bool)
        for cond in ZERO:
            lab, idx = s.label("full7", cond)
            fk[idx] |= lab == FOREST
        un.append((int((fk & (s.y == PASTURE)).sum()), int((s.y == PASTURE).sum())))
    desc["resubmission_union_zero_file_pasture_full7"] = sum(u[0] for u in un) / max(1, sum(u[1] for u in un))
    desc["timings_s"] = [s.J["timings_s"] for s in S]
    desc["runtime_h"] = [s.J["runtime_s"] / 3600 for s in S]
    out["descriptive"] = desc

    os.makedirs(a.dir, exist_ok=True)
    with open(os.path.join(a.dir, "V4_RESULTS.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    pct = lambda x: "n/a" if x is None else f"{100 * x:.1f}%"
    lines = [f"# PoC v4 results ({len(S)} seeds: {' '.join(map(str, seeds))})", "",
             "Generated by aggregate_v4.py from saved votes. Pre-registered tests first.", "",
             "| Hypothesis | Result | Supported |", "|---|---|---|",
             f"| H6 ancestry | full7 {pct(h6['full7']['pasture_rate'])} ({h6['full7']['best_condition']}), "
             f"twin7 {pct(h6['twin7']['pasture_rate'])} ({h6['twin7']['best_condition']}); sign test p = "
             f"{st['p_one_sided']:.3g} | {h6['supported']} |",
             f"| H7 probe AUC | AUC >= 0.9 in {pct(out['H7']['share_ge_0.9'])} of seeds | {out['H7']['supported']} |",
             f"| H8 remediation | k* full7 = {kf}, remediated7 = {kr} | {out['H8']['supported']} |",
             f"| H9 radar | median full6 - full7 = {100 * out['H9']['median']:.2f} pp, p = "
             f"{out['H9']['sign_test']['p_one_sided']:.3g} | {out['H9']['supported']} |", "",
             "## Pasture fake mints by stolen files (greedy coalitions)", "",
             "| k | full7 | twin7 | remediated7 |", "|---|---|---|---|"]
    for k in range(7):
        cells = []
        for c in ("full7", "twin7", "remediated7"):
            r = [x for x in curves[c]["pasture"] if x["k"] == k]
            cells.append(pct(r[0]["rate"]) if r else "n/a")
        lines.append(f"| {k} | " + " | ".join(cells) + " |")
    lines += ["", f"Resubmission (union of zero-file attempts), Pasture, full7: "
                  f"{pct(desc['resubmission_union_zero_file_pasture_full7'])}", "",
              f"Runtime per seed (h): {', '.join(f'{x:.1f}' for x in desc['runtime_h'])}"]
    open(os.path.join(a.dir, "V4_FINDINGS.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
