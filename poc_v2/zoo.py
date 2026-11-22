"""
zoo.py -- every model of one seed, trained once and checkpointed (PoC v3).

v2 models (A0-A4, A6, S, P, the shared fine-tunes A1s-A3s, R) are built with
exactly the calls run_seed.py uses and stored in the same checkpoint file
(results/ckpt/models_ms_seed<k>.pt), so v3 reuses the v2 Mac checkpoints for
seeds 0-9 and trains seeds 10-19 the same way.

Experiment B adds C1 = B1-B3: three verifiers fine-tuned from P with the
identity transform (head / partial / full), stored in a second checkpoint.

All training runs on CPU, as in v2.  Attack crafting may run elsewhere
(see attacks_v3.py); evaluation always runs on these CPU models.
"""
from __future__ import annotations

import os
import pickle

import torch

from config import (AGENT_RECIPES, BETA_MAX_TC_HA, FT_EPOCHS, FT_LR, EPOCHS,
                    PUBLIC_RECIPE, REGRESSOR_RECIPE, SHARED_AGENTS,
                    SURROGATE_RECIPE, model_seed)
from models import (Agent, SpectralRuleAgent, clone_from_public, train_agent,
                    train_finetune)

# Experiment B: C1 clones of P without input transforms (the design basis:
# three fine-tunes of one public backbone).
B_AGENTS = [
    dict(name="B1", transform="identity", regime="head",    seed=223),
    dict(name="B2", transform="identity", regime="partial", seed=237),
    dict(name="B3", transform="identity", regime="full",    seed=241),
]


def _save(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    torch.save(obj, path + ".tmp")
    os.replace(path + ".tmp", path)


def v2_models(ds, seed: int, ckpt_path: str, log, epochs: int = EPOCHS, ft_epochs: int = FT_EPOCHS):
    """Same order, seeds and calls as run_seed.py.  Returns a dict of models."""
    tr, su = ds.splits["train"], ds.splits["surrogate"]
    C = ds.channels
    ck = torch.load(ckpt_path, weights_only=False) if os.path.exists(ckpt_path) else None
    train_log = {} if ck is None else ck["train_log"]

    def fit(agent, key, fn):
        if ck is not None:
            agent.load_state_dict(ck["state"][key])
            agent.eval()
        else:
            train_log[key] = fn()
        return agent

    m = {}
    for r in AGENT_RECIPES:
        s = model_seed(r["seed"], seed)
        a = Agent(r, C, s)
        fit(a, "indep_" + a.name, lambda a=a, s=s: train_agent(a, tr.x, tr.y, seed=s, epochs=epochs))
        m[a.name] = a
    a6 = SpectralRuleAgent(ds, seed=model_seed(66, seed))
    if ck is not None:
        a6.clf = pickle.loads(ck["a6_clf"])
    else:
        a6.fit(tr.x, tr.y)
    m["A6"] = a6
    s_seed = model_seed(SURROGATE_RECIPE["seed"], seed)
    S = Agent(SURROGATE_RECIPE, C, s_seed)
    fit(S, "S", lambda: train_agent(S, su.x, su.y, seed=s_seed, epochs=epochs))
    p_seed = model_seed(PUBLIC_RECIPE["seed"], seed)
    P = Agent(PUBLIC_RECIPE, C, p_seed)
    fit(P, "P", lambda: train_agent(P, su.x, su.y, seed=p_seed, epochs=epochs))
    m["S"], m["P"] = S, P
    for spec in SHARED_AGENTS:
        fs = model_seed(spec["seed"], seed)
        a = clone_from_public(P, spec, C, fs)
        fit(a, "shared_" + spec["name"], lambda a=a, fs=fs, spec=spec: train_finetune(
            a, tr.x, tr.y, seed=fs, regime=spec["regime"], epochs=ft_epochs, lr=FT_LR[spec["regime"]]))
        a.name = spec["name"] + "s"                    # A1s, A2s, A3s
        m[a.name] = a
    r_seed = model_seed(REGRESSOR_RECIPE["seed"], seed)
    R = Agent(REGRESSOR_RECIPE, C, r_seed, regression=True)
    fit(R, "R", lambda: train_agent(R, tr.x, tr.y, seed=r_seed, q=tr.cdi / BETA_MAX_TC_HA, epochs=epochs))
    m["R"] = R
    if ck is None:
        state = {"indep_" + r["name"]: m[r["name"]].state_dict() for r in AGENT_RECIPES}
        state.update({"S": S.state_dict(), "P": P.state_dict(), "R": R.state_dict()})
        state.update({"shared_" + s["name"]: m[s["name"] + "s"].state_dict() for s in SHARED_AGENTS})
        _save({"state": state, "train_log": train_log, "a6_clf": pickle.dumps(a6.clf)}, ckpt_path)
        log(f"trained and checkpointed v2 models -> {ckpt_path}")
    else:
        log(f"loaded v2 models from {ckpt_path}")
    return m


def b_models(ds, seed: int, P, ckpt_path: str, log, ft_epochs: int = FT_EPOCHS):
    tr = ds.splits["train"]
    C = ds.channels
    ck = torch.load(ckpt_path, weights_only=False) if os.path.exists(ckpt_path) else None
    out, state, tl = {}, {}, {}
    for spec in B_AGENTS:
        fs = model_seed(spec["seed"], seed)
        a = clone_from_public(P, spec, C, fs)
        if ck is not None:
            a.load_state_dict(ck["state"][spec["name"]])
            a.eval()
        else:
            tl[spec["name"]] = train_finetune(a, tr.x, tr.y, seed=fs, regime=spec["regime"],
                                              epochs=ft_epochs, lr=FT_LR[spec["regime"]])
            state[spec["name"]] = a.state_dict()
        a.name = spec["name"]
        out[a.name] = a
    if ck is None:
        _save({"state": state, "train_log": tl}, ckpt_path)
        log(f"fine-tuned and checkpointed C1 clones B1-B3 -> {ckpt_path}")
    else:
        log(f"loaded C1 clones from {ckpt_path}")
    return out


def p_with_transform(P, spec_transform: str, spec_seed: int, C: int, seed: int):
    """The public model P behind a known verifier's input transform (the
    attacker reads the preprocessing code): P's full weights, that transform."""
    spec = dict(name=f"P_{spec_transform}", transform=spec_transform, regime="none", seed=spec_seed)
    a = clone_from_public(P, spec, C, model_seed(spec_seed, seed))
    a.net.load_state_dict(P.net.state_dict())
    a.eval()
    return a
