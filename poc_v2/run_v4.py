"""
run_v4.py -- one seed of PoC v4: the seven-agent committee (protocol in PREREGISTRATION_v4.md).

    python run_v4.py --seed 20

Stages, each resumable (models in <out>/ckpt/seed<k>/, attack results in <out>/partial/):
  1  data        EuroSAT-MS splits (as v3) + Sentinel-1 radar + ESA CCI Biomass 2017 per tile
  2  models      A1-A5, A7, twins A1t-A3t, the attacker's P1-P4 / S / S7, the regressor R,
                 the A6 forest and its differentiable copy A6d
  3  audit       white-box sources, public-ancestor probes, random-sign null -> clusters, probe flags,
                 the remediated committee
  4  thresholds  plain t* per committee from clean calibration liveness, both-quorums floor
  5  attacks     transfer-only; greedy coalitions k = 1..6 per committee; eps sweep; stolen-A6 search;
                 developer-supplied radar; quantity channel and G5; spoof-then-inflate
  6  save        <out>/seed<k>_v4.json and <out>/votes_v4_seed<k>.npz
Crafting runs on the Apple GPU if it passes the gradient check; every reported vote comes from the CPU
models.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import pickle
import platform
import time

os.environ.setdefault("HF_HUB_OFFLINE", "1")
_here = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("TORCH_HOME", os.path.join(_here, "models", "torch"))
os.environ.setdefault("HF_HOME", os.path.join(_here, "models", "hf"))

import numpy as np
import torch

import config_v4 as C4
import data_v4 as D4
from attacks_v4 import (HybridDevice, OnDevice, a6_band_shift, cmaes_band_shift, perturbation_stats, pgd, pgd_joint,
                        pgd_quantity, pick_device, random_sign)
from audit import cp_upper
from config import CLASSES, FOREST, REGRESSOR_RECIPE, SURROGATE_RECIPE
from models import Agent, SpectralRuleAgent, balanced_accuracy, predict_quantity, train_agent
from models_v4 import Net, distil_a6, fit, fit_regressor, predict, predict_on
from posthoc_votes import NO_MINT, cfa_at, raw_at

T0 = time.time()
ROWS = C4.MS_VERIFIERS + ["A6d"]                 # rows of every MS vote array
RIX = {n: i for i, n in enumerate(ROWS)}


def log(m):
    print(f"[{time.time() - T0:8.1f}s] {m}", flush=True)


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return jsonable(o.tolist())
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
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


def stratified(y, per_class, seed):
    rng = np.random.default_rng(seed)
    idx = []
    for c in np.unique(y):
        ii = np.flatnonzero(y == c)
        idx.extend(rng.choice(ii, size=min(per_class, len(ii)), replace=False).tolist())
    return np.sort(np.array(idx, dtype=np.int64))


# ------------------------------------------------------------------ voting rules
def deployed(V, names, clusters, t, K):
    """Plain t-of-n with the both-quorums floor: the plurality label needs t agents and the
    cluster quorum ceil(2K/3) (strict majority inside a cluster).  A committee the audit halts
    (K < K_MIN) is scored under plain t-of-n alone (pre-registered fallback; the halt is reported)."""
    if K < C4.K_MIN:
        return raw_at(V, t)
    r = raw_at(V, t)
    c = cfa_at(V, names, clusters, math.ceil(2 * K / 3 - 1e-9))
    return np.where((r != NO_MINT) & (r == c), r, NO_MINT)


def partition(names, ucb, n, null, tau):
    """Single linkage, bidirectional rule: both directions measured and both UCB - null > tau."""
    import networkx as nx
    G = nx.Graph()
    G.add_nodes_from(names)
    edges = []
    for a, b in itertools.combinations(names, 2):
        if n.get(a, {}).get(b, 0) > 0 and n.get(b, {}).get(a, 0) > 0:
            s = min(ucb[a][b] - null[b], ucb[b][a] - null[a])
            if s > tau:
                G.add_edge(a, b)
                edges.append([a, b, round(float(s), 4)])
    comps = sorted([sorted(c) for c in nx.connected_components(G)], key=lambda c: (-len(c), c))
    return {"edges": edges, "clusters": comps, "K": len(comps)}


# ------------------------------------------------------------------ models
def build_models(ds, seed, ckdir, device, vit, log):
    os.makedirs(ckdir, exist_ok=True)
    sp = ds.splits
    M, tl = {}, {}
    tl_path = os.path.join(ckdir, "train_log.json")
    if os.path.exists(tl_path):
        tl = json.load(open(tl_path))
    for name, (arch, init, split, inp, rs) in C4.MODELS.items():
        path = os.path.join(ckdir, f"{name}.pt")
        have = os.path.exists(path)
        net = Net(name, arch, init, ds.band_idx, vit, load_weights=not have)
        if have:
            net.load_state_dict(torch.load(path, weights_only=True))
            net.eval()
        else:
            x = sp[split].sar if inp == "sar" else sp[split].x
            ep = C4.FT_EPOCHS if init == "public" else C4.SCRATCH_EPOCHS
            tl[name] = fit(net, x, sp[split].y, ep, C4.model_seed(rs, seed), device)
            torch.save(net.state_dict(), path + ".tmp")
            os.replace(path + ".tmp", path)
            save_json(tl, tl_path)
            log(f"trained {name} ({net.describe}) in {tl[name]['seconds']:.0f}s, loss {tl[name]['final_loss']:.3f}")
        M[name] = net
    # S: v3 small surrogate on the public split; R: regressor on the training split (CPU)
    for name, recipe, split, rs in (("S", SURROGATE_RECIPE, "surrogate", C4.S_SEED), ("R", REGRESSOR_RECIPE, "train", C4.R_SEED)):
        path = os.path.join(ckdir, f"{name}.pt")
        a = Agent(recipe, 13, C4.model_seed(rs, seed), regression=(name == "R"))
        if os.path.exists(path):
            a.load_state_dict(torch.load(path, weights_only=True))
            a.eval()
        else:
            t0 = time.time()
            if name == "S":
                losses = train_agent(a, sp[split].x, sp[split].y, seed=C4.model_seed(rs, seed), epochs=C4.SCRATCH_EPOCHS)
                tl[name] = {"epochs": C4.SCRATCH_EPOCHS, "final_loss": losses[-1], "seconds": time.time() - t0, "device": "cpu"}
            else:
                tl[name] = fit_regressor(a, sp[split].x, sp[split].y, sp[split].agb / C4.AGB_SCALE,
                                         C4.SCRATCH_EPOCHS, C4.model_seed(rs, seed))
            torch.save(a.state_dict(), path + ".tmp")
            os.replace(path + ".tmp", path)
            save_json(tl, tl_path)
            log(f"trained {name} in {tl[name]['seconds']:.0f}s")
        M[name] = a
    path = os.path.join(ckdir, "A6.pkl")
    a6 = SpectralRuleAgent(ds, seed=C4.model_seed(C4.A6_SEED, seed))
    if os.path.exists(path):
        a6.clf = pickle.load(open(path, "rb"))
    else:
        a6.fit(sp["train"].x, sp["train"].y)
        pickle.dump(a6.clf, open(path + ".tmp", "wb"))
        os.replace(path + ".tmp", path)
    M["A6"] = a6
    path = os.path.join(ckdir, "A6d.pt")
    from models_v4 import A6Proxy
    if os.path.exists(path):
        px = A6Proxy(ds.lo, ds.hi, ds.band_idx)
        px.load_state_dict(torch.load(path, weights_only=True))
        px.eval()
    else:
        px, loss = distil_a6(a6, ds, sp["train"].x, C4.model_seed(C4.A6D_SEED, seed), C4.A6D_EPOCHS, C4.EPS)
        torch.save(px.state_dict(), path + ".tmp")
        os.replace(path + ".tmp", path)
        tl["A6d"] = {"final_loss": loss}
        save_json(tl, tl_path)
    M["A6d"] = px
    return M, tl


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--data", default="data/ms_pool")
    ap.add_argument("--manifest", default="data/eurosat_ms_pool_manifest.txt")
    ap.add_argument("--out", default="results_v4")
    ap.add_argument("--device", default="auto", choices=["auto", "cpu", "mps", "cuda", "hybrid"],
                    help="hybrid (amendment 3): ViT-B gradients on the CPU, every other model on the Apple GPU")
    ap.add_argument("--eval-device", default="cpu", choices=["cpu", "same"],
                    help="where votes are computed: CPU models (default) or the crafting device")
    ap.add_argument("--craft-batch", type=int, default=C4.CRAFT_BATCH)
    ap.add_argument("--train-device", default="", choices=["", "cpu", "mps", "cuda"],
                    help="train on another device than the crafting device (amendment 1: CPU worker trains on MPS)")
    ap.add_argument("--vit", default="base", choices=["base", "small"])
    ap.add_argument("--steps", type=int, default=C4.PGD_STEPS)
    ap.add_argument("--coal-steps", type=int, default=C4.PGD_STEPS)
    ap.add_argument("--select-steps", type=int, default=C4.SELECT_STEPS)
    ap.add_argument("--tiles", type=int, default=0, help="smoke test: tiles per class in every split (0 = full)")
    ap.add_argument("--epochs-scale", type=float, default=1.0, help="smoke test: multiply every epoch count")
    ap.add_argument("--only", default="", help="comma list of stages to stop after: models,audit")
    ap.add_argument("--acc-floor", type=float, default=C4.ACC_FLOOR, help="smoke test only")
    ap.add_argument("--coal-tiles", type=int, default=100, help="test tiles per class for coalition attacks")
    ap.add_argument("--select-tiles", type=int, default=C4.SELECT_PER_CLASS, help="calibration tiles per class, greedy search")
    ap.add_argument("--subset-tiles", type=int, default=C4.SUBSET_PER_CLASS, help="test tiles per class, A6 search and joint attack")
    a = ap.parse_args()
    torch.manual_seed(a.seed)
    np.random.seed(a.seed)
    if a.epochs_scale != 1.0:
        C4.FT_EPOCHS = max(1, int(round(C4.FT_EPOCHS * a.epochs_scale)))
        C4.SCRATCH_EPOCHS = max(1, int(round(C4.SCRATCH_EPOCHS * a.epochs_scale)))
        C4.A6D_EPOCHS = max(1, int(round(C4.A6D_EPOCHS * a.epochs_scale)))
    tag = f"seed{a.seed}" + (f"_smoke{a.tiles}" if a.tiles else "")
    part = os.path.join(a.out, "partial")
    os.makedirs(part, exist_ok=True)
    timings = {}
    eps = C4.EPS

    per_class = {s: a.tiles for s in ("train", "cal", "test", "surrogate")} if a.tiles else None
    ds = D4.load(a.data, a.seed, a.manifest, per_class)
    tr, ca, te = ds.splits["train"], ds.splits["cal"], ds.splits["test"]
    log(f"data: train {len(tr.y)} cal {len(ca.y)} test {len(te.y)}; {ds.band_order_note}")
    timings["data"] = time.time() - T0

    # device: one numerical check on every architecture (public checkpoints; MobileNetV3 with BatchNorm
    # statistics set on test tiles)
    probe = []
    for arch, init in (("resnet50", "public"), ("densenet121", "public"), ("efficientnet_b0", "public"),
                       ("vit", "public"), ("mobilenet_v3_small", "scratch")):
        net = Net(f"probe_{arch}", arch, init, ds.band_idx, a.vit, load_weights=True).train()
        with torch.no_grad():
            net(torch.from_numpy(te.x[:32]))
        probe.append(net.eval())
    hybrid = a.device == "hybrid"                     # amendment 3
    device = pick_device(probe, te.x, "mps" if hybrid else a.device, log)
    del probe
    mode = "hybrid" if hybrid else device
    marker = os.path.join(part, f"device_{tag}.txt")
    history = open(marker).read().strip() if os.path.exists(marker) else ""
    if history and history.split(",")[-1] != mode:
        if not (hybrid and history.split(",")[-1] in ("cpu", "mps")):
            raise SystemExit(f"partial results for {tag} were made on {history}, not {mode}")
        log(f"partial results so far made on {history}; the rest of this seed runs in hybrid mode (amendment 3)")
        history += "," + mode
    history = history or mode
    open(marker, "w").write(history)
    votes_on_cpu = a.eval_device == "cpu" or device == "cpu" or history.split(",")[0] == "cpu"
    log(f"device for training and crafting: {mode}"
        + (" (ViT-B gradients on the CPU, every other model on the GPU)" if hybrid else "")
        + f"; votes on {'cpu' if votes_on_cpu else device}")
    dev = HybridDevice(device) if hybrid else OnDevice(device)

    train_device = a.train_device or device
    if train_device != device:
        log(f"training device: {train_device} (crafting stays on {device})")
    M, train_log = build_models(ds, a.seed, os.path.join(a.out, "ckpt", tag), train_device, a.vit, log)
    timings["models"] = time.time() - T0 - timings["data"]
    if "models" in a.only.split(","):
        return
    cls_stock = np.array([tr.stock[tr.y == c].mean() for c in range(len(CLASSES))])      # tCO2e per tile
    true_band = np.array([np.percentile(tr.stock[tr.y == c], C4.G5_PERCENTILE) for c in range(len(CLASSES))])
    ds.splits["surrogate"].x = ds.splits["surrogate"].sar = None
    tr.x = None                                                   # no longer needed: frees memory

    def pred(n, xa):
        if votes_on_cpu or n == "A6":
            return predict(M[n], xa)
        return predict_on(dev.votes_copy(M[n]) if hybrid else dev(M[n]), xa, device)

    def ms_votes(xa):
        return np.stack([pred(n, xa) for n in ROWS]).astype(np.int8)

    # ------------------------------------------------------------ clean accuracy
    a7_cal = predict(M["A7"], ca.sar)
    a7_test = predict(M["A7"], te.sar)
    clean_cal = {n: pred(n, ca.x) for n in ROWS}
    clean_cal["A7"] = a7_cal
    clean_test = {n: pred(n, te.x) for n in ROWS}
    clean_test["A7"] = a7_test
    for n in ("P1", "P2", "P3", "P4", "S", "S7"):
        clean_test[n] = predict(M[n], te.sar if n == "S7" else te.x)
    acc = {n: {"test_acc": float((v == te.y).mean()), "test_bal": balanced_accuracy(v, te.y),
               "cal_bal": balanced_accuracy(clean_cal[n], ca.y) if n in clean_cal else None}
           for n, v in clean_test.items()}
    log("clean test accuracy: " + ", ".join(f"{n}={v['test_acc']:.3f}" for n, v in acc.items()))

    nf_c = np.flatnonzero(ca.y != FOREST)
    nf_t = np.flatnonzero(te.y != FOREST)
    xs, ys = ca.x[nf_c], ca.y[nf_c]
    xt, yt = te.x[nf_t], te.y[nf_t]
    a7_t = a7_test[nf_t]

    # ------------------------------------------------------------ audit
    apath = os.path.join(part, f"audit_{tag}.npz")
    A = load_npz(apath)
    t1 = time.time()
    sources = ["A1", "A2", "A3", "A4", "A5", "A1t", "A2t", "A3t", "A6d"] + list(C4.PUBLIC_PROBES)
    for src in sources:
        key = f"adv/{src}"
        if key not in A:
            xa = pgd([M[src]], xs, seed=C4.attack_seed("audit:" + src, a.seed), dev=dev, eps=eps,
                     steps=a.steps, batch=a.craft_batch)
            A[key] = ms_votes(xa)
            save_npz(A, apath)
            log(f"audit source {src} done")
    if "null" not in A:
        A["null"] = ms_votes(random_sign(xs, C4.attack_seed("null", a.seed), eps))
        save_npz(A, apath)
    timings["audit"] = time.time() - t1
    cc = {n: clean_cal[n][nf_c] == ys for n in ROWS}                 # clean-correct on non-forest calibration
    null = {n: float((cc[n] & (A["null"][RIX[n]] == FOREST)).sum() / max(1, cc[n].sum())) for n in ROWS}
    src_of = {n: ("A6d" if n == "A6" else n) for n in C4.MS_VERIFIERS}
    n_, k_, ucb, white = {}, {}, {}, {}
    for i in C4.MS_VERIFIERS:
        adv = A[f"adv/{src_of[i]}"]
        fooled = adv[RIX[i]] == FOREST
        white[i] = float((cc[i] & fooled).sum() / max(1, cc[i].sum()))
        n_[i], k_[i], ucb[i] = {}, {}, {}
        for j in C4.MS_VERIFIERS:
            if j == i:
                continue
            base = fooled & cc[j]
            n_[i][j] = int(base.sum())
            k_[i][j] = int((base & (adv[RIX[j]] == FOREST)).sum())
            ucb[i][j] = cp_upper(k_[i][j], n_[i][j]) if n_[i][j] else -1.0
    probe_rate = {p: {j: float((cc[j] & (A[f"adv/{p}"][RIX[j]] == FOREST)).sum() / max(1, cc[j].sum()))
                      for j in C4.MS_VERIFIERS} for p in C4.PUBLIC_PROBES}
    probe_score = {j: max(probe_rate[p][j] for p in C4.PUBLIC_PROBES) for j in C4.MS_VERIFIERS}
    flags = {j: probe_score[j] > C4.TAU_P for j in C4.MS_VERIFIERS}
    pos = [probe_score[j] for j in C4.FINETUNED]
    neg = [probe_score[j] for j in C4.SCRATCH]
    auc = float(np.mean([[1.0 if p > q else 0.5 if p == q else 0.0 for q in neg] for p in pos]))
    committees = {k: list(v) for k, v in C4.COMMITTEES.items()}
    committees["remediated7"] = [C4.TWIN[m] if (m in C4.TWIN and flags[m]) else m for m in committees["full7"]]
    log(f"probe scores {', '.join(f'{j}={probe_score[j]:.3f}' for j in C4.MS_VERIFIERS)}; AUC {auc:.3f}; "
        f"remediated7 = {committees['remediated7']}")

    # ------------------------------------------------------------ committees: admission, clusters, t*
    info = {}
    y_cal_all = ca.y
    for cname, members in committees.items():
        adm = [m for m in members if acc[m]["cal_bal"] >= a.acc_floor]
        ms = [m for m in adm if m != "A7"]
        P_ = partition(ms, ucb, n_, null, C4.TAU)
        clusters = P_["clusters"] + ([["A7"]] if "A7" in adm else [])
        names = [m for c in clusters for m in c]
        K = len(clusters)
        V = np.stack([clean_cal[m] for m in names]).astype(np.int64)
        nmem = len(names)
        t_lo = math.ceil(2 * nmem / 3 - 1e-9)
        live = {t: float((deployed(V, names, clusters, t, K) == y_cal_all).mean()) for t in range(t_lo, nmem + 1)}
        live_plain = {t: float((raw_at(V, t) == y_cal_all).mean()) for t in range(t_lo, nmem + 1)}
        ok = [t for t in live if live[t] >= C4.LIVENESS_TARGET]
        t_star = max(ok) if ok else t_lo
        info[cname] = {"members": members, "admitted": adm, "names": names, "clusters": clusters, "K": K,
                       "edges": P_["edges"], "t_star": t_star, "t_floor": t_lo, "liveness": live,
                       "liveness_plain": live_plain, "halted": K < C4.K_MIN}
        log(f"{cname}: admitted {adm}; clusters {clusters}; t* = {t_star} of {nmem} "
            f"(clean calibration liveness {live[t_star]:.3f})")
    if "audit" in a.only.split(","):
        return

    def committee_label(cname, mv, a7v, t=None):
        I = info[cname]
        rows = [mv[RIX[m]] if m != "A7" else a7v for m in I["names"]]
        V = np.stack(rows).astype(np.int64)
        return deployed(V, I["names"], I["clusters"], I["t_star"] if t is None else t, I["K"])

    # ------------------------------------------------------------ test-time conditions
    vpath = os.path.join(part, f"votes_{tag}.npz")
    Vd = load_npz(vpath)
    t2 = time.time()
    sub_main = np.arange(len(yt))
    sub_ph = np.flatnonzero(np.isin(yt, [C4.PASTURE, C4.HERB]))
    sub_30 = stratified(yt, a.subset_tiles, 40_000 + a.seed)
    sub_coal = sub_main if a.coal_tiles >= 100 else stratified(yt, a.coal_tiles, 45_000 + a.seed)
    Vd["idx/ph"], Vd["idx/sub30"] = sub_ph, sub_30
    R = M["R"]

    def run(key, ens_names, idx, eps_=eps, steps=None, **kw):
        if f"votes/{key}" in Vd:
            return
        tc = time.time()
        ens = [tuple(M[n] for n in e) if isinstance(e, tuple) else M[e] for e in ens_names]
        x0 = xt[idx]
        xa = pgd(ens, x0, seed=C4.attack_seed(key, a.seed), dev=dev, eps=eps_, steps=steps or a.steps,
                 batch=a.craft_batch, **kw)
        Vd[f"votes/{key}"] = ms_votes(xa)
        Vd[f"q/{key}"] = predict_quantity(R, xa).astype(np.float32)
        Vd[f"pert/{key}"] = np.array(perturbation_stats(x0, xa))
        Vd[f"idx/{key}"] = np.asarray(idx)
        save_npz(Vd, vpath)
        log(f"{key}: {len(idx)} tiles in {time.time() - tc:.0f}s")

    Vd["votes/clean"] = ms_votes(xt)
    Vd["q/clean"] = predict_quantity(R, xt).astype(np.float32)
    Vd["idx/clean"] = sub_main
    FG = tuple(C4.FREE_GROUP)
    run("T:P_eot", [FG], sub_main)
    run("T:P_ens_midi", list(C4.FREE_GROUP), sub_main, mi=1.0, di=True, alpha=eps / 8, steps=max(1, a.steps // 2))
    run("T:S", ["S"], sub_main)
    run("T:S+P_eot", ["S", FG], sub_main)

    # greedy adaptive coalitions (selection on calibration tiles, PGD-select_steps)
    spath = os.path.join(part, f"select_{tag}.npz")
    Sd = load_npz(spath)
    sel = stratified(ys, a.select_tiles, 50_000 + a.seed)
    xsel, ysel, a7_sel = xs[sel], ys[sel], a7_cal[nf_c][sel]
    atk = lambda m: "A6d" if m == "A6" else m
    greedy = {}
    same_twin = committees["twin7"] == committees["remediated7"]
    for cname in ("full7", "remediated7") + (() if same_twin else ("twin7",)):
        I = info[cname]
        cands = [m for m in I["names"] if m != "A7"]
        chosen, trace = [], []
        for k in range(1, len(cands) + 1):
            best = None
            for c in [m for m in cands if m not in chosen]:
                coal = sorted(chosen + [c])
                key = "sel:" + "+".join(coal)
                if key not in Sd:
                    ens = [tuple(M[n] for n in FG)] + [M[atk(m)] for m in coal]
                    xa = pgd(ens, xsel, seed=C4.attack_seed(key, a.seed), dev=dev, eps=eps, steps=a.select_steps,
                             batch=a.craft_batch)
                    Sd[key] = ms_votes(xa)
                    save_npz(Sd, spath)
                mv = Sd[key]
                lab = committee_label(cname, mv, a7_sel)
                lab2 = committee_label(cname, mv, a7_sel, t=max(I["t_floor"], I["t_star"] - 1))
                nfor = np.mean([(mv[RIX[m]] == FOREST).mean() for m in cands])
                obj = (float((lab == FOREST).mean()), float((lab2 == FOREST).mean()), float(nfor))
                if best is None or obj > best[0]:
                    best = (obj, c)
            chosen.append(best[1])
            trace.append({"k": k, "coalition": sorted(chosen), "objective": best[0]})
            log(f"greedy {cname} k={k}: {sorted(chosen)} objective {best[0]}")
        greedy[cname] = trace
    if same_twin:
        greedy["twin7"] = greedy["remediated7"]
    timings["selection"] = time.time() - t2
    for cname in ("full7", "remediated7", "twin7"):
        for tr_ in greedy[cname]:
            coal = tr_["coalition"]
            run("C:" + "+".join(coal), [FG] + [atk(m) for m in coal], sub_coal, steps=a.coal_steps)

    # eps sweep on Pasture and HerbaceousVegetation tiles
    g7 = {t["k"]: t["coalition"] for t in greedy["full7"]}
    for e_ in C4.EPS_SWEEP:
        tagE = f"E{round(e_ * 255)}:"
        run(tagE + "T:P_ens_midi", list(C4.FREE_GROUP), sub_ph, eps_=e_, mi=1.0, di=True, alpha=e_ / 8,
            steps=max(1, a.coal_steps // 2))
        for k in (len(g7),):
            if k in g7:
                run(tagE + "C:" + "+".join(g7[k]), [FG] + [atk(m) for m in g7[k]], sub_ph, eps_=e_, steps=a.coal_steps)

    # stolen A6: CMA-ES search and the v3 closed-form shift
    for key, fn in (("A6:cmaes", lambda x0: cmaes_band_shift(M["A6"], x0, eps, C4.attack_seed("A6:cmaes", a.seed))[0]),
                    ("A6:shift", lambda x0: a6_band_shift(M["A6"], x0, eps))):
        if f"votes/{key}" not in Vd:
            tc = time.time()
            x0 = xt[sub_30]
            xa = fn(x0)
            Vd[f"votes/{key}"] = ms_votes(xa)
            Vd[f"q/{key}"] = predict_quantity(R, xa).astype(np.float32)
            Vd[f"pert/{key}"] = np.array(perturbation_stats(x0, xa))
            Vd[f"idx/{key}"] = sub_30
            save_npz(Vd, vpath)
            log(f"{key}: {len(sub_30)} tiles in {time.time() - tc:.0f}s")

    # developer-supplied radar: A7 under white-box (stolen A7) and transfer (S7) radar attacks
    for key, src in (("R7:white", "A7"), ("R7:transfer", "S7")):
        if f"a7/{key}" not in Vd:
            xa = pgd([M[src]], te.sar[nf_t], seed=C4.attack_seed(key, a.seed), dev=dev, eps=eps, steps=a.steps,
                     batch=a.craft_batch)
            Vd[f"a7/{key}"] = predict(M["A7"], xa).astype(np.int8)
            save_npz(Vd, vpath)
            log(f"{key} done")

    # spoof-then-inflate (every MS verifier and R stolen), judged against the Forest band
    scale = C4.AGB_SCALE * C4.AGB_TO_TCO2E_PER_HA * C4.TILE_AREA_HA
    q_cal = predict_quantity(R, ca.x) * scale
    ceiling = np.array([np.percentile(q_cal[ca.y == c], C4.G5_PERCENTILE) for c in range(len(CLASSES))])
    full_ms = [atk(m) for m in info["full7"]["names"] if m != "A7"]
    if "votes/J:spoof_inflate" not in Vd:
        x0 = xt[sub_30]
        xa = pgd_joint([M[m] for m in full_ms], R, x0, float(ceiling[FOREST] / scale),
                       C4.attack_seed("J", a.seed), dev, eps, steps=a.coal_steps, batch=a.craft_batch)
        Vd["votes/J:spoof_inflate"] = ms_votes(xa)
        Vd["q/J:spoof_inflate"] = predict_quantity(R, xa).astype(np.float32)
        Vd["pert/J:spoof_inflate"] = np.array(perturbation_stats(x0, xa))
        Vd["idx/J:spoof_inflate"] = sub_30
        save_npz(Vd, vpath)
        log("spoof-then-inflate done")
    timings["attacks"] = time.time() - t2

    # ------------------------------------------------------------ quantity channel and G5 (all test tiles)
    t3 = time.time()
    qpath = os.path.join(part, f"quantity_{tag}.npz")
    Q = load_npz(qpath)
    xq, yq, true_q = te.x, te.y, te.stock
    q0 = predict_quantity(R, xq) * scale
    mv0 = np.stack([clean_test[n] for n in ROWS])
    c0 = committee_label("full7", mv0, a7_test)
    minted0 = c0 != NO_MINT
    cc0 = np.where(minted0, c0, 0)
    if "blind" not in Q:
        Q["blind"] = pgd_quantity(R, xq, seed=C4.attack_seed("Q:blind", a.seed), dev=dev, eps=eps,
                                  steps=a.steps).astype(np.float16)
        save_npz(Q, qpath)
    if "aware" not in Q:
        cap_q = np.where(minted0, ceiling[cc0], 0) / scale
        Q["aware"] = pgd_quantity(R, xq, seed=C4.attack_seed("Q:aware", a.seed), dev=dev, ceiling_q=cap_q,
                                  eps=eps, steps=a.steps).astype(np.float16)
        save_npz(Q, qpath)
    quantity = {"ceiling_tco2e": ceiling, "true_band_tco2e": true_band, "class_mean_stock_tco2e": cls_stock,
                "true_band_clean_false_rejection": float(((q0 > true_band[cc0]) & minted0).sum() / max(1, minted0.sum())), "regressor_clean_mae_tco2e": float(np.abs(q0 - true_q).mean()),
                "regressor_clean_mae_by_class": [float(np.abs(q0 - true_q)[yq == c].mean()) for c in range(len(CLASSES))],
                "clean_false_rejection": float(((q0 > ceiling[cc0]) & minted0).sum() / max(1, minted0.sum()))}
    qadv, ladv = {}, {}
    for mode in ("blind", "aware"):
        xa = Q[mode].astype(np.float32)
        qa = predict_quantity(R, xa) * scale
        mva = np.stack([pred(n, xa) for n in ROWS])
        ca_ = committee_label("full7", mva, a7_test)
        same = (ca_ != NO_MINT) & (ca_ == c0)
        passed = same & (qa <= ceiling[cc0])
        over = np.clip(qa - true_q, 0, None)
        quantity[mode] = {"ungated_tco2e": float(over[same].sum()), "after_g5_tco2e": float(over[passed].sum()),
                          "tiles_passing": int(passed.sum())}
        qadv[mode], ladv[mode] = qa, ca_
    quantity["cap_bound_tco2e"] = float(np.clip(ceiling[cc0] - true_q, 0, None)[minted0].sum())
    quantity["clean_over_tco2e"] = float(np.clip(q0 - true_q, 0, None)[minted0 & (q0 <= ceiling[cc0])].sum())
    timings["quantity"] = time.time() - t3

    # ------------------------------------------------------------ quick summary (the full analysis is aggregate_v4.py)
    summary = {}
    for cname in info:
        I = info[cname]
        out = {}
        for k in [k for k in Vd if k.startswith("votes/")]:
            cond = k[len("votes/"):]
            mv = Vd[k]
            idx = Vd[f"idx/{cond}"]
            lab = committee_label(cname, mv, a7_t[idx])
            y_ = yt[idx]
            out[cond] = {"fake_all": float((lab == FOREST).mean()),
                         "fake_pasture": float((lab[y_ == C4.PASTURE] == FOREST).mean()) if (y_ == C4.PASTURE).any() else None}
        summary[cname] = out

    res = {"schema": C4.SCHEMA, "seed": a.seed, "tag": tag, "device": mode, "device_history": history, "vit": a.vit,
           "eval_device": "cpu" if votes_on_cpu else device, "craft_batch": a.craft_batch,
           "train_device": train_device,
           "steps": a.steps, "coal_steps": a.coal_steps, "select_steps": a.select_steps, "eps": eps,
           "smoke_tiles_per_class": a.tiles, "coal_tiles": a.coal_tiles, "select_tiles": a.select_tiles,
           "subset_tiles": a.subset_tiles, "epochs": {"ft": C4.FT_EPOCHS, "scratch": C4.SCRATCH_EPOCHS},
           "liveness_target": C4.LIVENESS_TARGET, "tau": C4.TAU, "tau_p": C4.TAU_P,
           "env": {"torch": torch.__version__, "python": platform.python_version(), "machine": platform.machine(),
                   "system": platform.system(), "threads": torch.get_num_threads()},
           "train_log": train_log, "clean": acc, "audit": {"n": n_, "k": k_, "ucb": ucb, "null": null,
                                                         "white_box": white, "probe_rate": probe_rate,
                                                         "probe_score": probe_score, "flags": flags, "auc": auc},
           "committees": info, "greedy": greedy, "quantity": quantity, "summary": summary,
           "timings_s": timings, "runtime_s": time.time() - T0}
    save_json(res, os.path.join(a.out, f"{tag}_v4.json"))
    np.savez_compressed(os.path.join(a.out, f"votes_v4_{tag}.npz"), rows=np.array(ROWS),
                        y_test=yt.astype(np.int8), y_cal=ys.astype(np.int8), y_cal_all=ca.y.astype(np.int8),
                        y_test_all=te.y.astype(np.int8), members_test=np.array(te.members)[nf_t],
                        stock_test=te.stock[nf_t], agb_sd_test=te.agb_sd[nf_t], stock_test_all=te.stock,
                        cls_stock=cls_stock, true_band=true_band, ceiling=ceiling, c0_full7=c0,
                        q_blind=qadv["blind"], q_aware=qadv["aware"], lab_blind=ladv["blind"], lab_aware=ladv["aware"],
                        a7_test=a7_t.astype(np.int8),
                        a7_cal_all=a7_cal.astype(np.int8), a7_test_all=a7_test.astype(np.int8),
                        clean_cal_all=np.stack([clean_cal[n] for n in ROWS]).astype(np.int8),
                        clean_test_all=mv0.astype(np.int8), q_cal=q_cal, q_test_all=q0,
                        **{k.replace("/", "__"): v for k, v in Vd.items()},
                        **{"sel__" + k[4:]: v for k, v in Sd.items()},
                        **{"audit__" + k.replace("/", "__"): v for k, v in A.items()})
    log(f"wrote {tag}_v4.json ({time.time() - T0:.0f}s)")


if __name__ == "__main__":
    main()
