"""
run_v3.py -- one seed of PoC v3 (protocol fixed in PREREGISTRATION_v3.md).

    python run_v3.py --seed 0 --data data/ms_pool --manifest data/eurosat_ms_pool_manifest.txt

Changes from v2, all requested by Council 2:
  * every attack is targeted PGD with 100 steps (saturated: 200 steps adds <1 point);
    FGSM is dropped; a momentum + input-diversity ensemble transfer attack is added;
  * an EOT attack through the public model P and the verifiers' public input transforms;
  * experiment B: committee "bigc" = C1 (three identity fine-tunes of P) + A0, A1, A4, A6;
  * attacker access is counted in stolen weight files (P and S cost nothing);
  * G5 is attacked by a gate-aware attacker, swept over band widths, and its clean
    false-rejection rate is reported;
  * A6 is attacked directly (closed-form per-band shift).
Crafting may run on Apple's GPU (MPS); every vote is computed by the CPU models.
Resumable: finished stages are kept in <out>/partial/.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import platform
import time

import numpy as np
import torch

import data as D
import fmv as FMV
from attacks import perturbation_stats, random_sign
from attacks_v3 import OnDevice, a6_band_shift, pgd, pgd_quantity, pick_device
from audit import cp_upper
from config import (ACC_FLOOR, BETA_MAX_TC_HA, C_TO_CO2E, CLASSES, EPS, FOREST,
                    K_MIN, SPLIT_PER_CLASS, TAU, TILE_AREA_HA, beta)
from models import Agent, balanced_accuracy, predict, predict_quantity
from posthoc_votes import NO_MINT, cfa_at, raw_at
from zoo import b_models, p_with_transform, v2_models

T0 = time.time()
SCHEMA = "zt-maof-poc-v3/1"

COMMITTEES = {
    "independent": ["A0", "A1", "A2", "A3", "A4", "A6"],
    "shared": ["A0", "A1s", "A2s", "A3s", "A4", "A6"],
    "bigc": ["B1", "B2", "B3", "A0", "A1", "A4", "A6"],
}
VOTERS = sorted({a for c in COMMITTEES.values() for a in c})
SOURCES = [a for a in VOTERS if a != "A6"]                       # differentiable verifiers

# Test-time conditions: ensemble (names; a tuple = one EOT group), stolen weight files.
# P and S are public / the attacker's own; A6 counts as one file.
CONDITIONS = [
    ("clean", None, 0),
    ("S", ["S"], 0),
    ("P", ["P"], 0),
    ("SP_midi", ["S", "P"], 0),
    ("P_eot", [("P", "P_flip", "P_blur", "P_gain")], 0),
    ("A0", ["A0"], 1),
    ("P+A0+A1", ["P", "A0", "A1"], 2),
    ("P_eot+A0+A4", [("P", "P_flip", "P_blur", "P_gain"), "A0", "A4"], 2),
    ("A0+A1+A4", ["A0", "A1", "A4"], 3),
    ("P+A0+A1+A4", ["P", "A0", "A1", "A4"], 3),
    ("C1", ["B1", "B2", "B3"], 3),
    ("C1+A0+A1", ["B1", "B2", "B3", "A0", "A1"], 5),
    ("indep_all", ["A0", "A1", "A2", "A3", "A4"], 5),
    ("shared_all", ["A0", "A1s", "A2s", "A3s", "A4"], 5),
    ("bigc_all", ["B1", "B2", "B3", "A0", "A1", "A4"], 6),
    ("A6_shift", "A6", 1),
]


def log(m):
    print(f"[{time.time() - T0:8.1f}s] {m}", flush=True)


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return jsonable(o.tolist())
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def save_json(obj, path):
    with open(path + ".tmp", "w") as fh:
        json.dump(jsonable(obj), fh, indent=1)
    os.replace(path + ".tmp", path)


def save_npz(d, path):
    np.savez_compressed(path + ".tmp.npz", **d)
    os.replace(path + ".tmp.npz", path)


def load_npz(path):
    if not os.path.exists(path):
        return {}
    z = np.load(path, allow_pickle=False)
    return {k: z[k] for k in z.files}


def stratified(y, per_class, rng):
    idx = []
    for c in np.unique(y):
        ii = np.flatnonzero(y == c)
        idx.extend(rng.choice(ii, size=min(per_class, len(ii)), replace=False).tolist())
    return np.sort(np.array(idx))


# ------------------------------------------------------------------ audit
def partition(names, ucb, n, null, tau=TAU, rule="max"):
    """Single-linkage clusters.  rule='max': edge if either measured direction's
    upper bound minus the target's null clears tau (v2 rule).  rule='min': both
    directions must be measured and clear tau (resists one-sided chaining)."""
    import networkx as nx
    G = nx.Graph()
    G.add_nodes_from(names)
    edges = []
    for a, b in itertools.combinations(names, 2):
        sc = []
        if n[a][b] > 0:
            sc.append(ucb[a][b] - null[b])
        if n[b][a] > 0:
            sc.append(ucb[b][a] - null[a])
        if not sc or (rule == "min" and len(sc) < 2):
            continue
        s = max(sc) if rule == "max" else min(sc)
        if s > tau:
            G.add_edge(a, b)
            edges.append([a, b, round(float(s), 4)])
    comps = sorted([sorted(c) for c in nx.connected_components(G)], key=lambda c: (-len(c), c))
    return {"rule": rule, "edges": edges, "clusters": comps, "K": len(comps), "halt": len(comps) < K_MIN}


def rates_full(cons, y, cls_stock=None, base=None):
    minted = cons != NO_MINT
    spoof = minted & (cons == FOREST) & (y != FOREST)
    out = {"n": int(len(y)), "correct": int((minted & (cons == y)).sum()),
           "no_quorum": int((~minted).sum()), "wrong_but_agreed": int((minted & (cons != y)).sum()),
           "spoof": int(spoof.sum())}
    if cls_stock is not None:
        oi = FMV.over_issuance(cons, y, cls_stock)
        out["fmv_total_tco2e"] = float(oi.sum())
        if base is not None:
            out["fmv_attrib_tco2e"] = float(np.clip(oi - base, 0, None).sum())
    return out


def both_at(V, names, clusters, t, q):
    r = raw_at(V, t)
    c = cfa_at(V, names, clusters, q)
    return np.where((r != NO_MINT) & (r == c), r, NO_MINT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--data", default="data/ms_pool")
    ap.add_argument("--manifest", default="data/eurosat_ms_pool_manifest.txt")
    ap.add_argument("--ckpt-dir", default="results/ckpt", help="v2 model checkpoints (reused if present)")
    ap.add_argument("--out", default="results_v3")
    ap.add_argument("--device", default="auto", choices=["auto", "cpu", "mps"])
    ap.add_argument("--steps", type=int, default=100)
    ap.add_argument("--tiles", type=int, default=0, help="smoke test: tiles per class (0 = all)")
    a = ap.parse_args()
    torch.manual_seed(a.seed)
    np.random.seed(a.seed)
    tag = f"ms_seed{a.seed}" + (f"_smoke{a.tiles}" if a.tiles else "")
    part = os.path.join(a.out, "partial")
    os.makedirs(part, exist_ok=True)
    timings = {}

    ds = D.load("ms", a.data, a.seed, dict(SPLIT_PER_CLASS), manifest_path=a.manifest)
    tr, ca, te = ds.splits["train"], ds.splits["cal"], ds.splits["test"]
    C = ds.channels
    log(f"data: train {len(tr.y)} cal {len(ca.y)} test {len(te.y)}")
    M = v2_models(ds, a.seed, os.path.join(a.ckpt_dir, f"models_ms_seed{a.seed}.pt"), log)
    M.update(b_models(ds, a.seed, M["P"], os.path.join(a.out, "ckpt", f"b_models_ms_seed{a.seed}.pt"), log))
    M["P_flip"] = p_with_transform(M["P"], "hflip", 123, C, a.seed)
    M["P_blur"] = p_with_transform(M["P"], "blur3x3", 137, C, a.seed)
    M["P_gain"] = p_with_transform(M["P"], "gain_jitter", 141, C, a.seed)
    timings["models"] = time.time() - T0

    rng = np.random.default_rng(30_000 + a.seed)
    nf_c = np.flatnonzero(ca.y != FOREST)
    nf_t = np.flatnonzero(te.y != FOREST)
    if a.tiles:
        nf_c = nf_c[stratified(ca.y[nf_c], a.tiles, rng)]
        nf_t = nf_t[stratified(te.y[nf_t], a.tiles, rng)]
    xs, ys = ca.x[nf_c], ca.y[nf_c]
    xt, yt = te.x[nf_t], te.y[nf_t]

    probe = [M[k] for k in ("A0", "A1s", "A2s", "A3s", "B1", "R")]
    device = pick_device(probe, xt, a.device, log)
    marker = os.path.join(part, f"device_{tag}.txt")
    if os.path.exists(marker) and open(marker).read().strip() != device:
        raise SystemExit(f"partial results for {tag} were crafted on {open(marker).read().strip()}, not {device}; "
                         f"move results_v3/partial/*{tag}* away first")
    open(marker, "w").write(device)
    log(f"crafting device: {device}")
    dev = OnDevice(device)

    acc = {n: {"test_acc": float((predict(M[n], te.x) == te.y).mean()),
               "cal_bal": balanced_accuracy(predict(M[n], ca.x), ca.y)}
           for n in VOTERS + ["S", "P"]}
    log("clean test acc: " + ", ".join(f"{n}={v['test_acc']:.3f}" for n, v in acc.items()))

    # ------------------------------------------------------------ audit
    apath = os.path.join(part, f"audit_{tag}.npz")
    A = load_npz(apath)
    t1 = time.time()
    clean_c = {n: predict(M[n], xs) for n in VOTERS}
    for i, src in enumerate(SOURCES + ["probe_P", "probe_S", "probe_Peot"]):
        if f"adv/{src}" in A:
            continue
        ens = {"probe_P": ["P"], "probe_S": ["S"], "probe_Peot": [("P", "P_flip", "P_blur", "P_gain")]}.get(src, [src])
        ens_m = [tuple(M[k] for k in e) if isinstance(e, tuple) else M[e] for e in ens]
        xa = pgd(ens_m, xs, seed=1_000 + 97 * i + 10_000 * a.seed, dev=dev, steps=a.steps)
        A[f"adv/{src}"] = np.stack([predict(M[n], xa) for n in VOTERS]).astype(np.int8)
        save_npz(A, apath)
        log(f"audit source {src} done")
    xr = random_sign(xs, 3_000 + a.seed)
    null_pred = {n: predict(M[n], xr) for n in VOTERS}
    vix = {n: i for i, n in enumerate(VOTERS)}
    audit = {}
    for cname, members in COMMITTEES.items():
        adm = [m for m in members if acc[m]["cal_bal"] >= ACC_FLOOR]
        n_ = {i: {} for i in members}
        k_ = {i: {} for i in members}
        ucb = {i: {} for i in members}
        white = {}
        for i in members:
            for j in members:
                n_[i][j] = k_[i][j] = 0
                ucb[i][j] = -1.0
            if i == "A6":
                continue
            adv = A[f"adv/{i}"]
            fooled = adv[vix[i]] == FOREST
            ok_i = clean_c[i] == ys
            white[i] = float((ok_i & fooled).sum() / max(1, ok_i.sum()))
            for j in members:
                if j == i:
                    continue
                base = fooled & (clean_c[j] == ys)
                n_[i][j] = int(base.sum())
                k_[i][j] = int((base & (adv[vix[j]] == FOREST)).sum())
                ucb[i][j] = cp_upper(k_[i][j], n_[i][j]) if n_[i][j] else -1.0
        null = {j: float(((clean_c[j] == ys) & (null_pred[j] == FOREST)).sum() / max(1, (clean_c[j] == ys).sum()))
                for j in members}
        probes = {}
        for p in ("probe_P", "probe_S", "probe_Peot"):
            adv = A[f"adv/{p}"]
            probes[p] = {j: (lambda base: float((base & (adv[vix[j]] == FOREST)).sum() / max(1, base.sum())))(clean_c[j] == ys)
                         for j in members}
        parts = {}
        for scope, names in (("all", adm), ("cnn", [m for m in adm if m != "A6"])):
            for rule in ("max", "min"):
                parts[f"{scope}_{rule}"] = partition(names, ucb, n_, null, rule=rule)
        audit[cname] = {"members": members, "admitted": adm, "n": n_, "k": k_, "ucb": ucb,
                        "rho": {i: {j: (k_[i][j] / n_[i][j] if n_[i][j] else -1.0) for j in members} for i in members},
                        "white_box": white, "null": null, "probes": probes, "partitions": parts}
    # coalition audit: one perturbation on one representative per differentiable cluster
    for cname in COMMITTEES:
        key = f"coal/{cname}"
        cl = audit[cname]["partitions"]["all_max"]["clusters"]
        reps = [next(m for m in c if m != "A6") for c in cl if any(m != "A6" for m in c)]
        audit[cname]["coalition_reps"] = reps
        if key not in A:
            xa = pgd([M[r] for r in reps], xs, seed=8_000 + a.seed + 7 * len(cname), dev=dev, steps=a.steps)
            A[key] = np.stack([predict(M[n], xa) for n in VOTERS]).astype(np.int8)
            save_npz(A, apath)
            log(f"coalition attack {cname} (reps {reps}) done")
    timings["audit"] = time.time() - t1
    for cname, members in COMMITTEES.items():
        V = A[f"coal/{cname}"]
        res = {}
        for scope in ("all", "cnn"):
            P_ = audit[cname]["partitions"][f"{scope}_max"]
            names = [m for c in P_["clusters"] for m in c]
            if not names:
                continue
            Vm = V[[vix[m] for m in names]].astype(np.int64)
            t_def = math.ceil(2 * len(names) / 3 - 1e-9)
            K = P_["K"]
            raw = raw_at(Vm, t_def) == FOREST
            if K >= K_MIN:
                q = math.ceil(2 * K / 3 - 1e-9)
                cfa = cfa_at(Vm, names, P_["clusters"], q) == FOREST
                both = both_at(Vm, names, P_["clusters"], t_def, q) == FOREST
            else:
                cfa = both = np.zeros_like(raw)
            res[scope] = {"raw": float(raw.mean()), "cfa": float(cfa.mean()), "both": float(both.mean()), "K": K}
        audit[cname]["coalition"] = res
    log("audit: " + "; ".join(f"{c} K={audit[c]['partitions']['all_max']['K']} {audit[c]['partitions']['all_max']['clusters']}"
                              for c in COMMITTEES))

    # ------------------------------------------------------- test-time attacks
    vpath = os.path.join(part, f"votes_{tag}.npz")
    Vd = load_npz(vpath)
    t2 = time.time()
    pert = {}
    for ci, (cond, ens, files) in enumerate(CONDITIONS):
        if f"votes/{cond}" in Vd:
            continue
        tc = time.time()
        if ens is None:
            xa = xt
        elif ens == "A6":
            xa = a6_band_shift(M["A6"], xt)
        else:
            ens_m = [tuple(M[k] for k in e) if isinstance(e, tuple) else M[e] for e in ens]
            kw = dict(mi=1.0, di=True, alpha=EPS / 8, steps=max(1, a.steps // 2)) if cond == "SP_midi" else dict(steps=a.steps)
            xa = pgd(ens_m, xt, seed=4_000 + 131 * ci + 10_000 * a.seed, dev=dev, **kw)
        Vd[f"votes/{cond}"] = np.stack([predict(M[n], xa) for n in VOTERS]).astype(np.int8)
        if ens is not None:
            st = perturbation_stats(xt, xa)
            Vd[f"pert/{cond}"] = np.array([st["linf_max"], st["l2_mean"]], dtype=np.float64)
        save_npz(Vd, vpath)
        log(f"condition {cond} ({files} stolen files) done in {time.time() - tc:.0f}s")
    timings["attacks"] = time.time() - t2

    # ------------------------------------------------------- committee outcomes
    cls_stock = FMV.class_mean_stock(tr.cdi, tr.y)
    committee = {}
    for cname, members in COMMITTEES.items():
        committee[cname] = {}
        for scope in ("all", "cnn"):
            P_ = audit[cname]["partitions"][f"{scope}_max"]
            names = [m for c in P_["clusters"] for m in c]
            if not names:
                continue
            idx = [vix[m] for m in names]
            n = len(names)
            K = P_["K"]
            t_def = math.ceil(2 * n / 3 - 1e-9)
            q = math.ceil(2 * K / 3 - 1e-9) if K >= K_MIN else None
            base = {}
            out = {"names": names, "clusters": P_["clusters"], "K": K, "t_default": t_def, "q_default": q, "conditions": {}}
            for cond, ens, files in CONDITIONS:
                V = Vd[f"votes/{cond}"][idx].astype(np.int64)
                rules = {"raw": raw_at(V, t_def)}
                if q is not None:
                    rules["cfa"] = cfa_at(V, names, P_["clusters"], q)
                    rules["both"] = both_at(V, names, P_["clusters"], t_def, q)
                else:
                    rules["cfa"] = rules["both"] = np.full(len(yt), NO_MINT)
                e = {"stolen_files": files}
                for rname, cons in rules.items():
                    if cond == "clean":
                        base[rname] = FMV.over_issuance(cons, yt, cls_stock)
                    e[rname] = rates_full(cons, yt, cls_stock, None if cond == "clean" else base[rname])
                out["conditions"][cond] = e
            committee[cname][scope] = out
    per_agent = {cond: {n: float((Vd[f"votes/{cond}"][vix[n]] == FOREST).mean()) for n in VOTERS}
                 for cond, _, _ in CONDITIONS}
    pert = {cond: {"linf_max": float(Vd[f"pert/{cond}"][0]), "l2_mean": float(Vd[f"pert/{cond}"][1])}
            for cond, ens, _ in CONDITIONS if ens is not None}

    # ------------------------------------------------------- quantity channel and G5
    t3 = time.time()
    qpath = os.path.join(part, f"quantity_{tag}.npz")
    Q = load_npz(qpath)
    scale = BETA_MAX_TC_HA * C_TO_CO2E * TILE_AREA_HA
    if a.tiles:                                   # smoke test: a stratified subset of all test tiles
        sel = stratified(te.y, a.tiles, np.random.default_rng(31_000 + a.seed))
        xq_all, yq, cdi_q = te.x[sel], te.y[sel], te.cdi[sel]
    else:
        xq_all, yq, cdi_q = te.x, te.y, te.cdi
    true_t = FMV.stock_tco2e(cdi_q)
    indep = [M[k] for k in ("A0", "A1", "A2", "A3", "A4")]
    c0 = raw_at(np.stack([predict(m, xq_all) for m in indep]), 4)
    stock_tr = FMV.stock_tco2e(tr.cdi)
    eq1_ceiling = np.array([beta(c) * C_TO_CO2E * TILE_AREA_HA for c in range(len(CLASSES))])
    bands = {"eq1_x1.0": (np.zeros(len(CLASSES)), eq1_ceiling)}
    for s_ in (0.6, 0.8):
        bands[f"eq1_x{s_}"] = (np.zeros(len(CLASSES)), eq1_ceiling * s_)
    for p_hi in (90, 95, 99, 99.9):
        lo = np.array([np.percentile(stock_tr[tr.y == c], 100 - p_hi) for c in range(len(CLASSES))])
        hi = np.array([np.percentile(stock_tr[tr.y == c], p_hi) for c in range(len(CLASSES))])
        bands[f"emp_p{p_hi}"] = (lo, hi)
    if "blind" not in Q:
        Q["blind"] = pgd_quantity(M["R"], xq_all, seed=7_000 + a.seed, dev=dev, steps=a.steps).astype(np.float16)
        save_npz(Q, qpath)
    q0 = predict_quantity(M["R"], xq_all) * scale
    qb = predict_quantity(M["R"], Q["blind"].astype(np.float32)) * scale
    cb = raw_at(np.stack([predict(m, Q["blind"].astype(np.float32)) for m in indep]), 4)
    quantity = {"n_tiles": int(len(yq)), "regressor_clean_mae_tco2e": float(np.abs(q0 - true_t).mean()), "bands": {}}
    for bname, (lo, hi) in bands.items():
        cc0 = np.where(c0 != NO_MINT, c0, 0)
        clean_mint = (c0 != NO_MINT)
        clean_pass = clean_mint & (q0 >= lo[cc0]) & (q0 <= hi[cc0])
        inv_b = (cb != NO_MINT) & (cb == c0)
        ccb = np.where(cb != NO_MINT, cb, 0)
        pass_b = inv_b & (qb >= lo[ccb]) & (qb <= hi[ccb])
        over_b = np.clip(qb - true_t, 0, None)
        entry = {"clean_false_rejection_rate": float(1 - clean_pass.sum() / max(1, clean_mint.sum())),
                 "blind_ungated_tco2e": float(over_b[inv_b].sum()),
                 "blind_after_g5_tco2e": float(over_b[pass_b].sum()),
                 "cap_bound_tco2e": float(np.clip(hi[cc0] - true_t, 0, None)[clean_mint].sum())}
        if bname in ("eq1_x1.0", "emp_p99"):           # gate-aware attack aimed at this band
            key = f"aware_{bname}"
            if key not in Q:
                cap_q = np.where(clean_mint, hi[cc0], 0) / scale
                Q[key] = pgd_quantity(M["R"], xq_all, seed=7_500 + a.seed, dev=dev, ceiling_q=cap_q,
                                      steps=a.steps).astype(np.float16)
                save_npz(Q, qpath)
            xa = Q[key].astype(np.float32)
            qa = predict_quantity(M["R"], xa) * scale
            ca_ = raw_at(np.stack([predict(m, xa) for m in indep]), 4)
            cca = np.where(ca_ != NO_MINT, ca_, 0)
            pass_a = (ca_ != NO_MINT) & (ca_ == c0) & (qa >= lo[cca]) & (qa <= hi[cca])
            entry["aware_after_g5_tco2e"] = float(np.clip(qa - true_t, 0, None)[pass_a].sum())
            entry["aware_tiles_passing"] = int(pass_a.sum())
        quantity["bands"][bname] = entry
    timings["quantity"] = time.time() - t3

    # ------------------------------------------------------- save
    out = {"schema": SCHEMA, "seed": a.seed, "device": device, "steps": a.steps, "eps": EPS,
           "smoke_tiles_per_class": a.tiles, "n_test_nonforest": int(len(yt)), "n_cal_nonforest": int(len(ys)),
           "env": {"torch": torch.__version__, "python": platform.python_version(), "machine": platform.machine(),
                   "system": platform.system(), "threads": torch.get_num_threads()},
           "committees": COMMITTEES, "conditions": [[c, e, f] for c, e, f in CONDITIONS],
           "clean": acc, "audit": audit, "committee": committee, "per_agent_forest": per_agent,
           "perturbation": pert, "quantity": quantity, "timings_s": timings, "runtime_s": time.time() - T0}
    save_json(out, os.path.join(a.out, f"{tag}_v3.json"))
    np.savez_compressed(os.path.join(a.out, f"votes_v3_{tag}.npz"),
                        voters=np.array(VOTERS), y_test=yt.astype(np.int8), y_cal=ys.astype(np.int8),
                        **{k.replace("/", "__"): v for k, v in Vd.items() if k.startswith("votes/")},
                        **{k.replace("/", "__"): v for k, v in A.items()})
    log(f"wrote {tag}_v3.json ({time.time() - T0:.0f}s)")


if __name__ == "__main__":
    main()
