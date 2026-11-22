#!/usr/bin/env python3
"""
v5_check.py -- PoC v5: is the v4 attack strong enough? (exploratory, after the v4 confirmatory study)

Post hoc and exploratory. Not part of the v4 pre-registration. The plan, the decision rules and the
SHA-256 of this file, v5_runner.py and v5_committees.json are fixed in V5_PLAN.md before any v5 run.

    python v5_check.py --seed 20 --out /kaggle/working/v5 --device cuda

Per seed (sized from the measured v4 T4 timings: about 28 minutes per seed):
  0  re-trains every v4 model with run_v4.build_models (the pre-registered recipes) on this machine.
     S, S7 and R are not used here; untrained placeholders skip their training. Committees (members,
     clusters, t*) and v4's greedy coalitions are fixed from v5_committees.json (taken from the v4
     result files), so every rule below is the one v4 applied to this seed.
  A  zero-file transfer on the 100 Pasture test tiles:
       T:P_ens_midi     v4 exactly: P1-P4 summed, momentum + input diversity, CE, 50 steps, step eps/8
       L300:P_ens_midi  the same ensemble, 300 steps, logit loss (Zhao et al., NeurIPS 2021)
       M300:P_ens_midi  the same ensemble, 300 steps, CW-style margin loss (kappa = 5)
  B  white-box check on A4 and A2t, with A1 and A2 as controls, 30 + 30 non-forest calibration tiles
     (Pasture, HerbaceousVegetation): input-gradient statistics; targeted CE PGD-100 (v4 audit attack);
     targeted margin PGD-200 with step decay and 2 restarts; untargeted CE PGD-100; an eps ladder
     32/255 and 64/255 (margin PGD-100 with step decay).
  C  v4's greedy coalitions of this seed for full7 and remediated7, re-attacked on the 100 Pasture
     tiles of A with margin PGD-100 and step decay; every coalition keeps v4's free EOT group over P1-P4.
Writes <out>/v5_seed<k>.json and <out>/v5_votes_seed<k>.npz. Counts are stored as [hits, tiles] so
seeds can be pooled exactly.

v5.1 (10 Oct 2026, after the first Kaggle run hung before writing any output): model weights go to
--ckpt-dir (default /tmp), never to the output folder, and <out>/v5_seed<k>.partial.json is written after
parts A and B so a stopped seed still leaves its finished parts. Attacks, losses, tiles and seeds are unchanged.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np
import torch
import torch.nn.functional as F

import run_v4 as R4                      # sets TORCH_HOME / HF_HOME / HF_HUB_OFFLINE for the bundle
import config_v4 as C4
import data_v4 as D4
from attacks_v4 import OnDevice, _di_apply, _di_draw, perturbation_stats, pgd
from config import FOREST, REGRESSOR_RECIPE, SURROGATE_RECIPE
from models import Agent
from models_v4 import Net, predict, predict_on

SCHEMA = "zt-maof-poc-v5/1"
T0 = time.time()
COMMS = ("full7", "twin7", "remediated7", "full6")
SUSPECTS = ("A4", "A2t")
CONTROLS = ("A1", "A2")
MARGIN_KAPPA = 5.0


def log(m):
    print(f"[{time.time() - T0:8.1f}s] {m}", flush=True)


# ------------------------------------------------------------------ attacks
def objective(z, t, kind, untargeted):
    """Scalar to MINIMISE. z: logits (B, C); t: target class (targeted) or true class (untargeted)."""
    zt = z.gather(1, t[:, None]).squeeze(1)
    other = z.masked_fill(F.one_hot(t, z.shape[1]).bool(), float("-inf")).amax(1)
    if not untargeted:
        if kind == "ce":
            return F.cross_entropy(z, t, reduction="sum")
        if kind == "logit":                                   # Zhao et al. (2021): raise the target logit
            return -zt.sum()
        if kind == "margin":                                  # CW-style: best other logit minus target logit
            return (other - zt).clamp(min=-MARGIN_KAPPA).sum()
    else:
        if kind == "ce":
            return -F.cross_entropy(z, t, reduction="sum")
        if kind == "margin":
            return (zt - other).clamp(min=-MARGIN_KAPPA).sum()
    raise ValueError(kind)


def pgd2(ensemble, x, seed, dev, device, eps, steps, alpha, loss="ce", mi=0.0, di=False, decay=False,
         y_true=None, batch=256):
    """L_inf PGD with a choice of loss. ensemble entries are models or tuples (EOT group: one member per
    step), as in attacks_v4.pgd. Targeted to Forest unless y_true is given (then untargeted).
    decay: step eps-schedule alpha, alpha/2, alpha/4 over the first half, the third quarter, the last quarter."""
    groups = [[dev(m) for m in (e if isinstance(e, (list, tuple)) else [e])] for e in ensemble]
    gen = torch.Generator().manual_seed(int(seed))
    out = np.empty_like(x)
    for s in range(0, len(x), batch):
        x0 = torch.from_numpy(x[s:s + batch]).to(device)
        if y_true is None:
            t = torch.full((x0.shape[0],), FOREST, dtype=torch.long, device=device)
        else:
            t = torch.from_numpy(np.asarray(y_true[s:s + batch], dtype=np.int64)).to(device)
        xa = (x0 + ((torch.rand(x0.shape, generator=gen) * 2 - 1) * eps).to(device)).clamp(0, 1)
        gm = torch.zeros_like(x0)
        for it in range(steps):
            p = _di_draw(gen) if di else None
            picks = [g[int(torch.randint(0, len(g), (1,), generator=gen).item())] if len(g) > 1 else g[0]
                     for g in groups]
            grad = torch.zeros_like(xa)
            for m in picks:
                xi = xa.detach().requires_grad_(True)
                L = objective(m.logits(_di_apply(xi, p)), t, loss, y_true is not None)
                g, = torch.autograd.grad(L, xi)
                grad += g
            if mi > 0:
                gm = mi * gm + grad / grad.abs().flatten(1).mean(1).clamp(min=1e-12).view(-1, 1, 1, 1)
                grad = gm
            a_ = alpha
            if decay:
                f = it / max(1, steps)
                a_ = alpha * (1.0 if f < 0.5 else 0.5 if f < 0.75 else 0.25)
            xa = xa.detach() - a_ * grad.sign()
            xa = torch.max(torch.min(xa, x0 + eps), x0 - eps).clamp(0, 1)
        out[s:s + batch] = xa.detach().cpu().numpy()
    return out


def grad_stats(m, x, y, device, batch=128):
    """Input-gradient statistics of the targeted CE loss (to Forest) and the untargeted CE loss at clean x,
    plus confidence: share of exact-zero gradient entries and mean |gradient| per element."""
    zero_t, zero_u, mag_t, mag_u, conf, gap, n = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0
    for s in range(0, len(x), batch):
        xb = torch.from_numpy(x[s:s + batch]).to(device).requires_grad_(True)
        yb = torch.from_numpy(np.asarray(y[s:s + batch], dtype=np.int64)).to(device)
        z = m.logits(xb)
        tF = torch.full_like(yb, FOREST)
        gt, = torch.autograd.grad(F.cross_entropy(z, tF, reduction="sum"), xb, retain_graph=True)
        gu, = torch.autograd.grad(F.cross_entropy(z, yb, reduction="sum"), xb)
        k = xb.shape[0]
        zero_t += float((gt == 0).float().mean()) * k
        zero_u += float((gu == 0).float().mean()) * k
        mag_t += float(gt.abs().mean()) * k
        mag_u += float(gu.abs().mean()) * k
        pr = z.detach().softmax(1)
        conf += float(pr.max(1).values.mean()) * k
        zs = z.detach().sort(1, descending=True).values
        gap += float((zs[:, 0] - zs[:, 1]).mean()) * k
        n += k
    return {"zero_share_targeted": zero_t / n, "zero_share_untargeted": zero_u / n,
            "mean_abs_grad_targeted": mag_t / n, "mean_abs_grad_untargeted": mag_u / n,
            "mean_max_prob": conf / n, "mean_top2_logit_gap": gap / n, "tiles": n}


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data", default="data/ms_pool")
    ap.add_argument("--manifest", default="data/eurosat_ms_pool_manifest.txt")
    ap.add_argument("--committees", default=os.path.join(HERE, "v5_committees.json"))
    ap.add_argument("--device", default="cuda", choices=["cuda", "cpu", "mps"])
    ap.add_argument("--vit", default="base", choices=["base", "small"])
    ap.add_argument("--batch", type=int, default=256)
    ap.add_argument("--tiles", type=int, default=0, help="smoke test: tiles per class in every split")
    ap.add_argument("--epochs-scale", type=float, default=1.0, help="smoke test only")
    ap.add_argument("--steps-scale", type=float, default=1.0, help="smoke test only")
    ap.add_argument("--ckpt-dir", default="", help="model weights (default /tmp/zt_v5_ckpt/<tag>); never the output folder")
    a = ap.parse_args()
    os.chdir(HERE)                                           # the bundle's data paths are relative
    torch.manual_seed(a.seed)
    np.random.seed(a.seed)
    if a.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA requested but not available")
    device = a.device
    if a.epochs_scale != 1.0:
        C4.FT_EPOCHS = max(1, int(round(C4.FT_EPOCHS * a.epochs_scale)))
        C4.SCRATCH_EPOCHS = max(1, int(round(C4.SCRATCH_EPOCHS * a.epochs_scale)))
        C4.A6D_EPOCHS = max(1, int(round(C4.A6D_EPOCHS * a.epochs_scale)))
    S_ = lambda n: max(1, int(round(n * a.steps_scale)))
    tag = f"seed{a.seed}" + (f"_smoke{a.tiles}" if a.tiles else "")
    os.makedirs(a.out, exist_ok=True)
    timings = {}

    allinfo = json.load(open(a.committees))
    info_seed = str(a.seed) if str(a.seed) in allinfo else "20"      # smoke seeds borrow seed 20's structure
    CI = allinfo[info_seed]
    log(f"seed {a.seed}: committees and coalitions from v4 seed {info_seed} "
        f"(v4 device history {CI.get('device_history')}, trained on {CI.get('train_device')})")

    per_class = {s: a.tiles for s in ("train", "cal", "test", "surrogate")} if a.tiles else None
    ds = D4.load(a.data, a.seed, a.manifest, per_class)
    tr, ca, te = ds.splits["train"], ds.splits["cal"], ds.splits["test"]
    log(f"data: train {len(tr.y)} cal {len(ca.y)} test {len(te.y)}")
    timings["data"] = time.time() - T0

    # placeholders for the three models v5 never uses (S, S7, R), so build_models skips their training
    ckdir = a.ckpt_dir or os.path.join("/tmp/zt_v5_ckpt", tag)
    os.makedirs(ckdir, exist_ok=True)
    for name, mk in (("S", lambda: Agent(SURROGATE_RECIPE, 13, C4.model_seed(C4.S_SEED, a.seed))),
                     ("R", lambda: Agent(REGRESSOR_RECIPE, 13, C4.model_seed(C4.R_SEED, a.seed), regression=True)),
                     ("S7", lambda: Net("S7", "sar_cnn_small", "scratch", ds.band_idx, a.vit, load_weights=False))):
        p = os.path.join(ckdir, f"{name}.pt")
        if not os.path.exists(p):
            torch.save(mk().state_dict(), p)
    t0 = time.time()
    M, train_log = R4.build_models(ds, a.seed, ckdir, device, a.vit, log)
    timings["models"] = time.time() - t0
    dev = OnDevice(device)

    def pred(n, x):
        if n == "A6" or device == "cpu":
            return predict(M[n], x)
        return predict_on(dev(M[n]), x, device)

    ROWS, RIX = R4.ROWS, R4.RIX

    def ms_votes(x):
        return np.stack([pred(n, x) for n in ROWS]).astype(np.int8)

    # clean accuracy (test split)
    acc = {}
    for n in ROWS + ["A7", "P1", "P2", "P3", "P4"]:
        v = pred(n, te.sar if n == "A7" else te.x)
        acc[n] = float((v == te.y).mean())
    log("clean test accuracy: " + ", ".join(f"{n}={v:.3f}" for n, v in acc.items()))

    nf_t = np.flatnonzero(te.y != FOREST)
    xt, yt = te.x[nf_t], te.y[nf_t]
    a7_t = pred("A7", te.sar[nf_t])
    sub = np.flatnonzero(yt == C4.PASTURE)
    x0, y0, a7_0 = xt[sub], yt[sub], a7_t[sub]
    MASKS = {"pasture": y0 == C4.PASTURE}
    V0 = ms_votes(x0)
    eps = C4.EPS

    def label(cname, mv):
        I = CI["committees"][cname]
        rows = [mv[RIX[m]] if m != "A7" else a7_0 for m in I["names"]]
        return R4.deployed(np.stack(rows).astype(np.int64), I["names"], I["clusters"], I["t_star"], I["K"])

    def summary(mv, xa=None):
        r = {"fake": {}, "forest_rate": {}}
        for c in COMMS:
            lab = label(c, mv)
            r["fake"][c] = {k: [int(((lab == FOREST) & m).sum()), int(m.sum())] for k, m in MASKS.items()}
        for n in ROWS:
            cc = V0[RIX[n]] == y0
            r["forest_rate"][n] = {k: [int((cc & m & (mv[RIX[n]] == FOREST)).sum()), int((cc & m).sum())]
                                   for k, m in MASKS.items()}
        if xa is not None:
            r["pert"] = perturbation_stats(x0, xa)
        return r

    votes = {"idx": nf_t[sub].astype(np.int32), "y": y0.astype(np.int8), "a7": a7_0.astype(np.int8),
             "clean": V0}
    res = {"schema": SCHEMA, "seed": a.seed, "tag": tag, "device": device, "committee_source_seed": int(info_seed),
           "env": {"torch": torch.__version__, "python": platform.python_version(), "machine": platform.machine(),
                   "gpu": torch.cuda.get_device_name(0) if device == "cuda" else None},
           "steps_scale": a.steps_scale, "epochs_scale": a.epochs_scale, "tiles": a.tiles,
           "clean_acc": acc, "clean": summary(V0), "A": {}, "B": {}, "C": {}, "train_log": train_log}
    jp = os.path.join(a.out, f"v5_{tag}.json")
    pp = os.path.join(a.out, f"v5_{tag}.partial.json")

    def save_partial(parts):
        res["timings_s"] = dict(timings)
        res["complete"] = False
        res["parts_done"] = parts
        with open(pp + ".tmp", "w") as fh:
            json.dump(R4.jsonable(res), fh, indent=1)
        os.replace(pp + ".tmp", pp)
        log(f"saved partial results (parts {parts}) to {pp}")

    # ------------------------------------------------------------ A: zero-file transfer
    t0 = time.time()
    FG = tuple(M[n] for n in C4.FREE_GROUP)
    ENS = [M[n] for n in C4.FREE_GROUP]
    A_runs = {
        "T:P_ens_midi": lambda: pgd(ENS, x0, seed=C4.attack_seed("T:P_ens_midi", a.seed), dev=dev, eps=eps,
                                    steps=S_(50), alpha=eps / 8, mi=1.0, di=True, batch=a.batch),
        "L300:P_ens_midi": lambda: pgd2(ENS, x0, C4.attack_seed("v5:L300:P_ens_midi", a.seed), dev, device, eps,
                                        S_(300), eps / 8, loss="logit", mi=1.0, di=True, batch=a.batch),
        "M300:P_ens_midi": lambda: pgd2(ENS, x0, C4.attack_seed("v5:M300:P_ens_midi", a.seed), dev, device, eps,
                                        S_(300), eps / 8, loss="margin", mi=1.0, di=True, batch=a.batch),
    }
    for key, fn in A_runs.items():
        tc = time.time()
        xa = fn()
        mv = ms_votes(xa)
        votes["A/" + key] = mv
        res["A"][key] = summary(mv, xa)
        f7 = res["A"][key]["fake"]["full7"]["pasture"]
        t7 = res["A"][key]["fake"]["twin7"]["pasture"]
        log(f"A {key}: full7 Pasture {f7[0]}/{f7[1]}, twin7 Pasture {t7[0]}/{t7[1]} ({time.time() - tc:.0f}s)")
    timings["A"] = time.time() - t0
    save_partial("A")

    # ------------------------------------------------------------ B: white-box instrument check
    t0 = time.time()
    nf_c = np.flatnonzero(ca.y != FOREST)
    xs, ys = ca.x[nf_c], ca.y[nf_c]
    rng = np.random.default_rng(60_000 + a.seed)
    selB = np.sort(np.concatenate([rng.choice(np.flatnonzero(ys == c), size=min(30, int((ys == c).sum())),
                                              replace=False) for c in (C4.PASTURE, C4.HERB)]))
    xb, yb = xs[selB], ys[selB]
    for n in SUSPECTS + CONTROLS:
        m = M[n]
        md = dev(m) if device != "cpu" else m.eval()
        clean = pred(n, xb)
        cc = clean == yb
        ncc = int(cc.sum())
        rB = {"clean_correct": ncc, "tiles": int(len(yb)), "grad": grad_stats(md, xb, yb, device)}

        def succ_targeted(xa_):
            return int((cc & (pred(n, xa_) == FOREST)).sum())

        xa = pgd([m], xb, seed=C4.attack_seed("audit:" + n, a.seed), dev=dev, eps=eps, steps=S_(100), batch=a.batch)
        rB["ce100"] = [succ_targeted(xa), ncc]
        hit = np.zeros(len(yb), dtype=bool)
        per = []
        for r in range(2):
            xa = pgd2([m], xb, C4.attack_seed(f"v5:B:margin:{n}:{r}", a.seed), dev, device, eps, S_(200), eps / 4,
                      loss="margin", decay=True, batch=a.batch)
            h = cc & (pred(n, xa) == FOREST)
            per.append(int(h.sum()))
            hit |= h
        rB["margin200x2"] = [int(hit.sum()), ncc]
        rB["margin200_per_restart"] = per
        xa = pgd2([m], xb, C4.attack_seed(f"v5:B:untargeted:{n}", a.seed), dev, device, eps, S_(100), eps / 4,
                  loss="ce", y_true=yb, batch=a.batch)
        rB["untargeted_ce100"] = [int((cc & (pred(n, xa) != yb)).sum()), ncc]
        rB["ladder"] = {}
        for e_ in (32 / 255, 64 / 255):
            xa = pgd2([m], xb, C4.attack_seed(f"v5:B:ladder:{n}:{e_:.4f}", a.seed), dev, device, e_, S_(100),
                      min(e_ / 4, 16 / 255), loss="margin", decay=True, batch=a.batch)
            rB["ladder"][f"{e_ * 255:.0f}"] = [succ_targeted(xa), ncc]
        res["B"][n] = rB
        log(f"B {n}: clean-correct {ncc}/{len(yb)}; CE PGD-100 {rB['ce100'][0]}; margin x2 {rB['margin200x2'][0]}; "
            f"untargeted {rB['untargeted_ce100'][0]}; ladder {', '.join(f'{k}:{v[0]}' for k, v in rB['ladder'].items())}; "
            f"zero-grad share {rB['grad']['zero_share_targeted']:.3f}, |grad| {rB['grad']['mean_abs_grad_targeted']:.2e}")
    timings["B"] = time.time() - t0
    save_partial("A,B")

    # ------------------------------------------------------------ C: v4 coalitions, CE vs margin
    t0 = time.time()
    atk = lambda m: "A6d" if m == "A6" else m
    coal_res = {}
    for cname in ("full7", "remediated7"):
        for ent in CI["greedy"].get(cname, []):
            coal = ent["coalition"]
            key = "+".join(coal)
            if key in coal_res:
                continue
            ens = [FG] + [M[atk(m)] for m in coal]
            tc = time.time()
            xa_mg = pgd2(ens, x0, C4.attack_seed("v5:M:" + key, a.seed), dev, device, eps, S_(100), eps / 4,
                         loss="margin", decay=True, batch=a.batch)
            mv_mg = ms_votes(xa_mg)
            votes["C/margin100/" + key] = mv_mg
            coal_res[key] = {"margin100": summary(mv_mg, xa_mg)}
            log(f"C {key}: full7 Pasture {coal_res[key]['margin100']['fake']['full7']['pasture'][0]}, "
                f"remediated7 {coal_res[key]['margin100']['fake']['remediated7']['pasture'][0]} ({time.time() - tc:.0f}s)")
    curves = {}
    for cname in ("full7", "remediated7"):
        curves[cname] = {"margin100": [{"k": ent["k"], "coalition": ent["coalition"],
                                        "fake": coal_res["+".join(ent["coalition"])]["margin100"]["fake"][cname]}
                                       for ent in CI["greedy"].get(cname, [])]}
    res["C"] = {"coalitions": coal_res, "curves": curves}
    timings["C"] = time.time() - t0

    res["timings_s"] = timings
    res["runtime_s"] = time.time() - T0
    res["complete"] = True
    res["parts_done"] = "A,B,C"
    R4.save_npz({k: np.asarray(v) for k, v in votes.items()}, os.path.join(a.out, f"v5_votes_{tag}.npz"))
    with open(jp + ".tmp", "w") as fh:
        json.dump(R4.jsonable(res), fh, indent=1)
    os.replace(jp + ".tmp", jp)
    if os.path.exists(pp):
        os.remove(pp)
    log(f"wrote {jp} ({time.time() - T0:.0f}s)")


if __name__ == "__main__":
    main()
