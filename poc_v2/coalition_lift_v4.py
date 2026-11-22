#!/usr/bin/env python3
"""coalition_lift_v4.py -- EXPLORATORY, post hoc (not in PREREGISTRATION_v4.md).

Question: do verifier failures co-occur more often than a Byzantine quorum's cost model assumes, and
more often than the pairwise correlated-failure audit predicts?  For every seed, committee and attack
condition, the observed fake-mint rate (deployed rule: t* of n plus the cluster quorum) is compared
with two predictions built from per-verifier vote rates on the same tiles:

  independent  each verifier votes Forest at its observed marginal rate, independently of the others;
  pairwise     a verifier the attacker did not steal votes Forest at its clean rate plus a noisy-OR of
               the audit's pairwise transfer rates from each stolen file and from the free public
               fine-tunes P1-P4; a stolen verifier at its observed rate; A7 at its clean radar rate
               (optical pixels never reach it).

lift = observed / predicted.  Rates are pooled over seeds with equal weight; intervals are 95%
seed-bootstrap percentiles.  Fake mints are non-forest test tiles minted as Forest.

    python3 coalition_lift_v4.py [results_dir] [--cutoff 2026-10-10T12:00:00+05:30] [--tags seed20,seed21]
writes <results_dir>/COALITION_LIFT_v4.json and COALITION_LIFT_v4.md"""
import argparse
import datetime as dt
import glob
import itertools
import json
import math
import os

import numpy as np

from config import CLASSES, FOREST

PASTURE = CLASSES.index("Pasture")
K_MIN = 4
FREE = ("P1", "P2", "P3", "P4")
BOOT = 4000


def mint_table(names, clusters, t, K):
    """Every Forest / not-Forest pattern over `names` and whether the deployed rule mints it."""
    pats = np.array(list(itertools.product((False, True), repeat=len(names))), dtype=bool)
    ok = pats.sum(1) >= t
    if K >= K_MIN:
        pos = {m: i for i, m in enumerate(names)}
        cf = sum((2 * pats[:, [pos[m] for m in c]].sum(1) > len(c)).astype(int) for c in clusters)
        ok &= cf >= math.ceil(2 * K / 3 - 1e-9)
    return pats, ok


def minted(F, names, clusters, t, K):
    """F: (members, tiles) Forest votes -> tiles minted as Forest."""
    ok = F.sum(0) >= t
    if K >= K_MIN:
        pos = {m: i for i, m in enumerate(names)}
        cf = sum((2 * F[[pos[m] for m in c]].sum(0) > len(c)).astype(int) for c in clusters)
        ok &= cf >= math.ceil(2 * K / 3 - 1e-9)
    return ok


def p_mint(p, pats, ok):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return float(np.prod(np.where(pats, p, 1.0 - p), axis=1)[ok].sum())


def transfer(audit, src, tgt):
    n = audit["n"].get(src, {}).get(tgt, 0)
    return audit["k"].get(src, {}).get(tgt, 0) / n if n else 0.0


def seed_rows(R, z):
    rows = [str(r) for r in z["rows"]]
    ri = {r: i for i, r in enumerate(rows)}
    y, a7 = z["y_test"], z["a7_test"]
    col = {int(t): j for j, t in enumerate(z["idx__clean"])}
    Vc = z["votes__clean"]
    vkeys = {k[len("votes__"):] for k in z.files if k.startswith("votes__")}
    audit = R["audit"]
    out = []
    for cname in ("full7", "twin7", "remediated7", "full6"):
        if cname not in R["committees"]:
            continue
        info = R["committees"][cname]
        names, clusters, t, K = info["names"], info["clusters"], info["t_star"], info["K"]
        if t is None or not names:
            continue
        pats, ok = mint_table(names, clusters, t, K)
        greedy = R["greedy"].get("full7" if cname == "full6" else cname, [])
        conds = [("clean", "clean", ()), ("T:P_eot", "T:P_eot", FREE), ("T:P_ens_midi", "T:P_ens_midi", FREE)]
        for g in greedy:
            hit = [k for k in vkeys if k.startswith("C:") and sorted(k[2:].split("+")) == sorted(g["coalition"])]
            if hit:
                conds.append((f"k={g['k']}", hit[0], tuple(g["coalition"]) + FREE))
        for label, key, sources in conds:
            if key not in vkeys:
                continue
            idx = z[f"idx__{key}"] if f"idx__{key}" in z.files else np.arange(len(y))
            V = z[f"votes__{key}"]
            F = np.stack([(a7[idx] == FOREST) if m == "A7" else (V[ri[m]] == FOREST) for m in names])
            cols = [col[int(i)] for i in idx]
            clean = {m: float(np.mean(a7[idx] == FOREST)) if m == "A7" else float(np.mean(Vc[ri[m], cols] == FOREST))
                     for m in names}
            stolen = set(sources) - set(FREE)
            for subset, sel in (("all", np.ones(len(idx), bool)), ("pasture", y[idx] == PASTURE)):
                if not sel.any():
                    continue
                Fs = F[:, sel]
                obs = float(minted(Fs, names, clusters, t, K).mean())
                marg = Fs.mean(1)
                pred_ind = p_mint(marg, pats, ok)
                phat = []
                for j, m in enumerate(names):
                    if m == "A7" or label == "clean":
                        phat.append(marg[j])
                    elif m in stolen:
                        phat.append(marg[j])
                    else:
                        miss = 1.0
                        for src in sources:
                            miss *= 1.0 - (audit["probe_rate"].get(src, {}).get(m, 0.0) if src in FREE
                                           else transfer(audit, src, m))
                        c0 = clean[m]
                        phat.append(c0 + (1.0 - c0) * (1.0 - miss))
                pred_pair = p_mint(phat, pats, ok)
                out.append({"committee": cname, "condition": label, "key": key, "subset": subset,
                            "tiles": int(sel.sum()), "observed": obs, "pred_independent": pred_ind,
                            "pred_pairwise": pred_pair, "stolen": sorted(stolen)})
    return out


def pooled(rows, field, rng):
    obs = np.array([r["observed"] for r in rows])
    pre = np.array([r[field] for r in rows])
    def lift(o, p):
        if p.mean() > 0:
            return o.mean() / p.mean()
        return float("inf") if o.mean() > 0 else float("nan")
    point = lift(obs, pre)
    if len(rows) < 2:
        return point, [None, None]
    bs = [lift(obs[i], pre[i]) for i in (rng.integers(0, len(rows), len(rows)) for _ in range(BOOT))]
    bs = [b for b in bs if np.isfinite(b)]
    return point, ([float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))] if bs else [None, None])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results", nargs="?", default="results_v4")
    ap.add_argument("--cutoff", default="", help="ISO time; only result files written by then are used")
    ap.add_argument("--tags", default="", help="comma list of seed tags (default: every seed*_v4.json)")
    a = ap.parse_args()
    tags = [t for t in a.tags.split(",") if t] or sorted(
        os.path.basename(f)[:-len("_v4.json")] for f in glob.glob(os.path.join(a.results, "seed*_v4.json")))
    if a.cutoff:
        lim = dt.datetime.fromisoformat(a.cutoff).timestamp()
        tags = [t for t in tags if os.path.getmtime(os.path.join(a.results, f"{t}_v4.json")) <= lim]
    allrows = []
    for tag in tags:
        R = json.load(open(os.path.join(a.results, f"{tag}_v4.json")))
        z = np.load(os.path.join(a.results, f"votes_v4_{tag}.npz"), allow_pickle=False)
        for r in seed_rows(R, z):
            r["seed"] = tag
            allrows.append(r)
    rng = np.random.default_rng(0)
    table = []
    order = ["clean", "T:P_eot", "T:P_ens_midi"] + [f"k={k}" for k in range(1, 7)]
    for cname in ("full7", "twin7", "remediated7", "full6"):
        for label in order:
            for subset in ("all", "pasture"):
                rows = [r for r in allrows if (r["committee"], r["condition"], r["subset"]) == (cname, label, subset)]
                if not rows:
                    continue
                li, ci_i = pooled(rows, "pred_independent", rng)
                lp, ci_p = pooled(rows, "pred_pairwise", rng)
                table.append({"committee": cname, "condition": label, "subset": subset, "seeds": len(rows),
                              "observed": float(np.mean([r["observed"] for r in rows])),
                              "pred_independent": float(np.mean([r["pred_independent"] for r in rows])),
                              "pred_pairwise": float(np.mean([r["pred_pairwise"] for r in rows])),
                              "lift_independent": li, "lift_independent_ci95": ci_i,
                              "lift_pairwise": lp, "lift_pairwise_ci95": ci_p})
    res = {"exploratory": True, "pre_registered": False, "seeds": tags, "per_seed": allrows, "pooled": table}
    with open(os.path.join(a.results, "COALITION_LIFT_v4.json"), "w") as f:
        json.dump(res, f, indent=1, default=float)
    pc = lambda x: f"{100 * x:.2f}"
    fl = lambda v, c: ("--" if np.isnan(v) else "inf" if not np.isfinite(v) else f"{v:.1f}") + (
        f" [{c[0]:.1f}, {c[1]:.1f}]" if c and c[0] is not None and np.isfinite(c[1]) else "")
    L = ["# Coalition lift (exploratory, post hoc)", "",
         f"Seeds: {', '.join(tags)}. Fake mints = non-forest test tiles minted as Forest (deployed rule).", "",
         "| committee | condition | tiles | observed % | independent % | lift | pairwise % | lift |",
         "|---|---|---|---|---|---|---|---|"]
    for r in table:
        if r["subset"] != "all":
            continue
        L.append(f"| {r['committee']} | {r['condition']} | all | {pc(r['observed'])} | {pc(r['pred_independent'])} | "
                 f"{fl(r['lift_independent'], r['lift_independent_ci95'])} | {pc(r['pred_pairwise'])} | "
                 f"{fl(r['lift_pairwise'], r['lift_pairwise_ci95'])} |")
    with open(os.path.join(a.results, "COALITION_LIFT_v4.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
