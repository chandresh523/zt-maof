"""
attack_strength.py -- is PGD-20 saturated?  One seed, saved models, no retraining.

    python attack_strength.py --seed 0 --ckpt results/ckpt/models_ms_seed0.pt

1. White-box targeted-to-Forest success on A0 (stolen verifier) vs steps,
   restarts, loss (cross-entropy vs logit margin) and eps.
2. Joint attack on the five independent CNNs: PGD-20 vs PGD-100 + margin loss.
3. Stronger transfer: momentum + input-diversity ensemble attack on S + P
   (MI-DI), transferred to every committee agent.
Output: results/attack_strength_seed<k>.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import pickle
import time

import numpy as np
import torch
import torch.nn.functional as F

import data as D
from config import (AGENT_RECIPES, EPS, FOREST, PUBLIC_RECIPE, SHARED_AGENTS,
                    SPLIT_PER_CLASS, SURROGATE_RECIPE, CLASSES, model_seed)
from consensus import raw_quorum
from models import Agent, SpectralRuleAgent, clone_from_public, predict

T0 = time.time()


def log(m):
    print(f"[{time.time() - T0:7.1f}s] {m}", flush=True)


def loss_fn(models, xb, t, kind):
    tot = 0.0
    for m in models:
        z = m.logits(xb)
        if kind == "ce":
            tot = tot + F.cross_entropy(z, t)
        else:                                      # targeted logit margin (minimize)
            zt = z.gather(1, t[:, None]).squeeze(1)
            zo = z.clone()
            zo[torch.arange(len(t)), t] = -1e9
            tot = tot + (zo.max(1).values - zt).clamp(min=-10.0).mean()
    return tot / len(models)


def pgd(models, x, eps, steps, kind="ce", restarts=1, seed=0, mi=0.0, di=False, alpha=None, bs=128):
    """Targeted-to-Forest L_inf PGD with optional restarts (keep a success),
    momentum (MI) and input diversity (DI: random resize + pad)."""
    alpha = alpha if alpha is not None else eps / 4
    gen = torch.Generator().manual_seed(seed)
    out = x.copy()
    done = np.zeros(len(x), bool)
    for r in range(restarts):
        for s in range(0, len(x), bs):
            x0 = torch.from_numpy(x[s:s + bs])
            t = torch.full((x0.shape[0],), FOREST, dtype=torch.long)
            xa = (x0 + (torch.rand(x0.shape, generator=gen) * 2 - 1) * eps).clamp(0, 1)
            g_m = torch.zeros_like(x0)
            for _ in range(steps):
                xa.requires_grad_(True)
                xin = xa
                if di and torch.rand(1, generator=gen).item() < 0.7:
                    k = int(torch.randint(52, 64, (1,), generator=gen).item())
                    xr = F.interpolate(xa, size=(k, k), mode="bilinear", align_corners=False)
                    pl = int(torch.randint(0, 64 - k + 1, (1,), generator=gen).item())
                    pt = int(torch.randint(0, 64 - k + 1, (1,), generator=gen).item())
                    xin = F.pad(xr, (pl, 64 - k - pl, pt, 64 - k - pt))
                g, = torch.autograd.grad(loss_fn(models, xin, t, kind), xa)
                if mi > 0:
                    g_m = mi * g_m + g / g.abs().flatten(1).mean(1).clamp(min=1e-12).view(-1, 1, 1, 1)
                    g = g_m
                xa = xa.detach() - alpha * g.sign()
                xa = torch.max(torch.min(xa, x0 + eps), x0 - eps).clamp(0, 1)
            xa = xa.detach().numpy()
            if restarts == 1:
                out[s:s + bs] = xa
            else:
                ok = np.ones(len(xa), bool)
                for m in models:
                    ok &= predict(m, xa) == FOREST
                new = ok & ~done[s:s + bs]
                out[s:s + bs][new] = xa[new]
                first = (r == 0)
                if first:
                    out[s:s + bs][~ok] = xa[~ok]
                done[s:s + bs] |= ok
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--data", default="data/ms_pool")
    ap.add_argument("--manifest", default="data/eurosat_ms_pool_manifest.txt")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()
    torch.manual_seed(a.seed)
    ds = D.load("ms", a.data, a.seed, dict(SPLIT_PER_CLASS), manifest_path=a.manifest)
    te = ds.splits["test"]
    C = ds.channels
    ck = torch.load(a.ckpt, weights_only=False)

    def mk(recipe, key):
        m = Agent(recipe, C, model_seed(recipe["seed"], a.seed))
        m.load_state_dict(ck["state"][key])
        return m.eval()

    indep = [mk(r, "indep_" + r["name"]) for r in AGENT_RECIPES]
    S = mk(SURROGATE_RECIPE, "S")
    P = mk(PUBLIC_RECIPE, "P")
    shared = []
    for spec in SHARED_AGENTS:
        m = clone_from_public(P, spec, C, model_seed(spec["seed"], a.seed))
        m.load_state_dict(ck["state"]["shared_" + spec["name"]])
        shared.append(m.eval())
    a6 = SpectralRuleAgent(ds, seed=model_seed(66, a.seed))
    a6.clf = pickle.loads(ck["a6_clf"])
    nf = te.y != FOREST
    xt, yt = te.x[nf], te.y[nf]
    log(f"loaded seed {a.seed}: {len(yt)} non-forest test tiles")
    res = {"seed": a.seed, "n_tiles": int(len(yt))}

    # 1. white-box saturation on A0
    A0 = indep[0]
    wb = {}
    for name, kw in [("pgd20_ce", dict(steps=20)), ("pgd100_ce", dict(steps=100)),
                     ("pgd100_margin", dict(steps=100, kind="margin")),
                     ("pgd100_margin_5restarts", dict(steps=100, kind="margin", restarts=5))]:
        xa = pgd([A0], xt, EPS, seed=11, **kw)
        wb[name] = float((predict(A0, xa) == FOREST).mean())
        log(f"A0 white-box {name}: {wb[name]:.3f}")
    per_class = {}
    xa = pgd([A0], xt, EPS, steps=100, kind="margin", seed=11)
    pa = predict(A0, xa)
    for c in np.unique(yt):
        per_class[CLASSES[c]] = float((pa[yt == c] == FOREST).mean())
    eps_sweep = {}
    for e in (2, 4, 8, 16, 32):
        xa = pgd([A0], xt, e / 255, steps=100, kind="margin", seed=11)
        eps_sweep[f"{e}/255"] = float((predict(A0, xa) == FOREST).mean())
        log(f"A0 eps {e}/255 PGD-100 margin: {eps_sweep[f'{e}/255']:.3f}")
    res["A0_white_box"] = wb
    res["A0_per_class_pgd100_margin"] = per_class
    res["A0_eps_sweep_pgd100_margin"] = eps_sweep

    # 2. joint attack on the independent committee
    def committee(xa, cnns):
        V = np.stack([predict(m, xa) for m in cnns] + [a6.predict(xa)])
        cons = raw_quorum(V)
        return {"spoof": float(((cons == FOREST)).mean()),
                "per_agent_forest": [float((v == FOREST).mean()) for v in V]}
    joint = {}
    for name, kw in [("pgd20_ce", dict(steps=20)), ("pgd100_margin", dict(steps=100, kind="margin"))]:
        xa = pgd(indep, xt, EPS, seed=21, **kw)
        joint[name] = committee(xa, indep)
        log(f"joint (independent) {name}: spoof {joint[name]['spoof']:.3f}")
    res["joint_independent"] = joint

    # 3. stronger transfer: MI-DI ensemble on S + P (attacker holds only public models)
    tr = {}
    for name, kw in [("pgd20_ce_SP", dict(steps=20)),
                     ("midi50_margin_SP", dict(steps=50, kind="margin", mi=1.0, di=True, alpha=EPS / 8))]:
        xa = pgd([S, P], xt, EPS, seed=31, **kw)
        tr[name] = {"independent": committee(xa, indep),
                    "shared": committee(xa, [indep[0], shared[0], shared[1], shared[2], indep[4]]),
                    "white_box_on_S": float((predict(S, xa) == FOREST).mean()),
                    "white_box_on_P": float((predict(P, xa) == FOREST).mean())}
        log(f"transfer {name}: indep spoof {tr[name]['independent']['spoof']:.3f}, "
            f"shared spoof {tr[name]['shared']['spoof']:.3f}, on S {tr[name]['white_box_on_S']:.2f}, on P {tr[name]['white_box_on_P']:.2f}")
    res["transfer_SP"] = tr
    clean = committee(xt, indep)
    res["clean_independent_spoof"] = clean["spoof"]
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f"attack_strength_seed{a.seed}.json")
    json.dump(res, open(path, "w"), indent=1)
    log(f"wrote {path}")


if __name__ == "__main__":
    main()
