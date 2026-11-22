"""attack_strength2.py -- follow-up to attack_strength.py with cross-entropy PGD-100
(the strongest white-box setting in part 1): per-class success, eps sweep, joint
attack on the independent committee, and MI-DI transfer from S + P."""
from __future__ import annotations
import argparse, json, os, pickle
import numpy as np, torch
import data as D
from attack_strength import pgd, log
from config import AGENT_RECIPES, EPS, FOREST, PUBLIC_RECIPE, SHARED_AGENTS, SPLIT_PER_CLASS, SURROGATE_RECIPE, CLASSES, model_seed
from consensus import raw_quorum
from models import Agent, SpectralRuleAgent, clone_from_public, predict

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--ckpt", required=True)
ap.add_argument("--data", default="data/ms_pool"); ap.add_argument("--manifest", default="data/eurosat_ms_pool_manifest.txt")
ap.add_argument("--out", default="results")
a = ap.parse_args()
torch.manual_seed(a.seed)
ds = D.load("ms", a.data, a.seed, dict(SPLIT_PER_CLASS), manifest_path=a.manifest)
te = ds.splits["test"]; C = ds.channels
ck = torch.load(a.ckpt, weights_only=False)
def mk(r, key):
    m = Agent(r, C, model_seed(r["seed"], a.seed)); m.load_state_dict(ck["state"][key]); return m.eval()
indep = [mk(r, "indep_" + r["name"]) for r in AGENT_RECIPES]
S = mk(SURROGATE_RECIPE, "S"); P = mk(PUBLIC_RECIPE, "P")
shared = []
for spec in SHARED_AGENTS:
    m = clone_from_public(P, spec, C, model_seed(spec["seed"], a.seed)); m.load_state_dict(ck["state"]["shared_" + spec["name"]]); shared.append(m.eval())
a6 = SpectralRuleAgent(ds, seed=model_seed(66, a.seed)); a6.clf = pickle.loads(ck["a6_clf"])
nf = te.y != FOREST; xt, yt = te.x[nf], te.y[nf]
A0 = indep[0]
res = {"seed": a.seed, "n_tiles": int(len(yt))}
def committee(xa, cnns):
    V = np.stack([predict(m, xa) for m in cnns] + [a6.predict(xa)])
    return {"spoof": float((raw_quorum(V) == FOREST).mean()), "per_agent_forest": [round(float((v == FOREST).mean()), 4) for v in V]}
xa = pgd([A0], xt, EPS, steps=100, seed=11)
pa = predict(A0, xa)
res["A0_pgd100_ce"] = float((pa == FOREST).mean())
res["A0_per_class_pgd100_ce"] = {CLASSES[c]: round(float((pa[yt == c] == FOREST).mean()), 3) for c in np.unique(yt)}
log(f"A0 PGD-100 CE {res['A0_pgd100_ce']:.3f}; per class {res['A0_per_class_pgd100_ce']}")
res["A0_eps_sweep_pgd100_ce"] = {}
for e in (4, 16):
    xe = pgd([A0], xt, e / 255, steps=100, seed=11)
    res["A0_eps_sweep_pgd100_ce"][f"{e}/255"] = float((predict(A0, xe) == FOREST).mean())
    log(f"A0 eps {e}/255 PGD-100 CE: {res['A0_eps_sweep_pgd100_ce'][f'{e}/255']:.3f}")
res["A0_eps_sweep_pgd100_ce"]["8/255"] = res["A0_pgd100_ce"]
res["joint_independent"] = {}
for name, st in (("pgd20_ce", 20), ("pgd100_ce", 100)):
    xj = pgd(indep, xt, EPS, steps=st, seed=21)
    res["joint_independent"][name] = committee(xj, indep)
    log(f"joint independent {name}: {res['joint_independent'][name]}")
res["transfer_SP"] = {}
for name, kw in (("pgd20_ce", dict(steps=20)), ("midi50_ce", dict(steps=50, mi=1.0, di=True, alpha=EPS / 8))):
    xs = pgd([S, P], xt, EPS, seed=31, **kw)
    res["transfer_SP"][name] = {"independent": committee(xs, indep), "shared": committee(xs, [indep[0], shared[0], shared[1], shared[2], indep[4]]),
                                "on_S": float((predict(S, xs) == FOREST).mean()), "on_P": float((predict(P, xs) == FOREST).mean())}
    log(f"transfer {name}: {res['transfer_SP'][name]}")
res["clean_independent"] = committee(xt, indep)
os.makedirs(a.out, exist_ok=True)
json.dump(res, open(os.path.join(a.out, f"attack_strength2_seed{a.seed}.json"), "w"), indent=1)
log("done")
