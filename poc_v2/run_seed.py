"""
run_seed.py -- one seed of the PoC v2 audit, two committees.

    python run_seed.py --dataset ms --data ../EuroSAT_MS.zip --manifest data/eurosat_ms_pool_manifest.txt --seed 0

Committees (both include A6, the non-differentiable spectral-rule agent):
  independent : A0-A4, five CNNs trained from scratch on the training split.
  shared      : A0 and A4 as above; A1-A3 fine-tuned from the public model P
                (head-only, full, partial), each with its own input transform.
                This is the paper's cluster C1 in miniature.

Models outside the committees:
  S : attacker surrogate, independent recipe, trained on the public split.
  P : the public pretrained model, trained on the same public split.  An
      attack crafted on P is gray-box against every verifier fine-tuned from it.
  R : stand-alone CDI regressor (scoped quantity-inflation sentence).

Per committee: Correlated-Failure Audit on calibration tiles (pairwise
targeted transfer, P and S probe rows, random-sign null, single-linkage
clusters on upper bounds, coalition attack on one representative per
cluster), then raw 4-of-n quorum vs CFA-BFT on non-Forest test tiles under
eight conditions (clean; FGSM/PGD from S; PGD via P; white-box on A0; P+A0;
P+A0+A4; all differentiable voters jointly).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import time

import numpy as np
import torch

import data as D
import fmv as FMV
from attacks import (fgsm_targeted, perturbation_stats, pgd_quantity_ascent,
                     pgd_targeted)
from audit import coalition_attack, null_rates, partition, transfer_matrix
from config import (ACC_FLOOR, AGENT_RECIPES, BETA_MAX_TC_HA, C_TO_CO2E,
                    CLASSES, EPOCHS, EPS, FOREST, FT_EPOCHS, FT_LR, K_MIN,
                    KAPPA, PGD_ALPHA, PGD_STEPS, PRICE_MAIN_USD, PRICES_USD,
                    PUBLIC_RECIPE, REGRESSOR_RECIPE, SHARED_AGENTS,
                    SPLIT_PER_CLASS, SURROGATE_RECIPE, TAU, TILE_AREA_HA,
                    UCB_LEVEL, beta, model_seed)
from consensus import (NO_MINT, cfa_bft, mcnemar_exact, outcomes, raw_quorum,
                       strip_masks, wilson)
from models import (Agent, SpectralRuleAgent, balanced_accuracy,
                    clone_from_public, predict, predict_quantity, train_agent,
                    train_finetune)

T0 = time.time()


def log(msg: str):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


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


class Predictions:
    """Caches predictions per (model object, condition)."""

    def __init__(self):
        self.cache = {}

    def get(self, model, key: str, x: np.ndarray) -> np.ndarray:
        k = (id(model), key)
        if k not in self.cache:
            self.cache[k] = predict(model, x)
        return self.cache[k]


def evaluate_committee(members, clusters, conds, yt, preds, cls_stock):
    names = [a.name for a in members]
    res, base = {}, {}
    for cname, x in conds.items():
        V = np.stack([preds.get(a, cname, x) for a in members])
        raw = raw_quorum(V)
        cfa, halted, q = cfa_bft(V, names, clusters)
        entry = {}
        for proto, cons in (("raw", raw), ("cfa_bft", cfa)):
            o = outcomes(cons, yt)
            e = strip_masks(o)
            e["wilson_wba"] = wilson(e["wrong_but_agreed"], e["n"])
            e["wilson_spoof"] = wilson(e["forest_spoof_minted"], e["n"])
            e["share_minted"] = 1.0 - e["no_quorum"] / e["n"]
            if cls_stock is not None:
                oi = FMV.over_issuance(cons, yt, cls_stock)
                e["fmv"] = FMV.summarize(oi)
                if cname == "clean":
                    base[proto + "_oi"] = oi
                else:
                    e["fmv"]["attributable"] = FMV.attributable(oi, base[proto + "_oi"])
            if cname == "clean":
                base[proto] = o
            else:
                e["mcnemar_wba"] = mcnemar_exact(base[proto]["masks"]["wba"], o["masks"]["wba"])
                e["mcnemar_spoof"] = mcnemar_exact(base[proto]["masks"]["spoof"], o["masks"]["spoof"])
            entry[proto] = e
        entry["cfa_bft"]["halted"] = halted
        entry["cfa_bft"]["quorum"] = q
        res[cname] = entry
    return {"members": names, "clusters": clusters, "conditions": res}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["ms", "rgb"], required=True)
    ap.add_argument("--data", required=True, help="EuroSAT zip or unpacked folder")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--epochs", type=int, default=EPOCHS)
    ap.add_argument("--ft-epochs", type=int, default=FT_EPOCHS)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "results"))
    ap.add_argument("--fast", action="store_true", help="tiny splits, pipeline check only")
    ap.add_argument("--manifest", default=None, help="optional list of member paths (fixed tile pool)")
    args = ap.parse_args()
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    per_class = dict(SPLIT_PER_CLASS) if not args.fast else {"train": 40, "cal": 20, "test": 20, "surrogate": 40}

    # ---------------------------------------------------------------- data
    ds = D.load(args.dataset, args.data, args.seed, per_class, manifest_path=args.manifest)
    tr, ca, te, su = (ds.splits[s] for s in ("train", "cal", "test", "surrogate"))
    C = ds.channels
    members_hash = hashlib.sha256("\n".join(tr.members + ca.members + te.members + su.members).encode()).hexdigest()
    log(f"data {ds.kind}: C={C} train={len(tr.y)} cal={len(ca.y)} test={len(te.y)} public={len(su.y)} {ds.band_order_note}")

    # -------------------------------------------------------------- models
    # Trained weights are checkpointed so a killed run resumes without
    # retraining.  Every later step seeds its own generator, so a resumed run
    # gives the same numbers as an uninterrupted one.
    tag0 = f"{ds.kind}_seed{args.seed}{'_fast' if args.fast else ''}"
    ckpt_path = os.path.join(args.out, "ckpt", f"models_{tag0}.pt")
    ckpt = torch.load(ckpt_path, weights_only=False) if os.path.exists(ckpt_path) else None
    train_log = {} if ckpt is None else ckpt["train_log"]

    def fit(agent, key, fn):
        if ckpt is not None:
            agent.load_state_dict(ckpt["state"][key])
            agent.eval()
        else:
            train_log[key] = fn()
        return agent

    indep = []
    for r in AGENT_RECIPES:
        s = model_seed(r["seed"], args.seed)
        a = Agent(r, C, s)
        fit(a, "indep_" + a.name, lambda a=a, s=s: train_agent(a, tr.x, tr.y, seed=s, epochs=args.epochs))
        indep.append(a)
        log(f"{'loaded' if ckpt else 'trained'} {a.name} ({a.describe})")
    a6 = None
    if ds.kind == "ms":
        a6 = SpectralRuleAgent(ds, seed=model_seed(66, args.seed))
        if ckpt is not None:
            import pickle
            a6.clf = pickle.loads(ckpt["a6_clf"])
        else:
            a6.fit(tr.x, tr.y)
        log(f"{'loaded' if ckpt else 'trained'} A6 (spectral-index rules)")
    s_seed = model_seed(SURROGATE_RECIPE["seed"], args.seed)
    S = Agent(SURROGATE_RECIPE, C, s_seed)
    fit(S, "S", lambda: train_agent(S, su.x, su.y, seed=s_seed, epochs=args.epochs))
    p_seed = model_seed(PUBLIC_RECIPE["seed"], args.seed)
    P = Agent(PUBLIC_RECIPE, C, p_seed)
    fit(P, "P", lambda: train_agent(P, su.x, su.y, seed=p_seed, epochs=args.epochs))
    log(f"{'loaded' if ckpt else 'trained'} S and P on the public split")
    shared_ft = []
    for spec in SHARED_AGENTS:
        fs = model_seed(spec["seed"], args.seed)
        a = clone_from_public(P, spec, C, fs)
        fit(a, "shared_" + a.name, lambda a=a, fs=fs, spec=spec: train_finetune(
            a, tr.x, tr.y, seed=fs, regime=spec["regime"], epochs=args.ft_epochs, lr=FT_LR[spec["regime"]]))
        shared_ft.append(a)
        log(f"{'loaded' if ckpt else 'fine-tuned'} {a.name} ({a.describe})")
    R = None
    if ds.kind == "ms":
        r_seed = model_seed(REGRESSOR_RECIPE["seed"], args.seed)
        R = Agent(REGRESSOR_RECIPE, C, r_seed, regression=True)
        fit(R, "R", lambda: train_agent(R, tr.x, tr.y, seed=r_seed, q=tr.cdi / BETA_MAX_TC_HA, epochs=args.epochs))
        log(f"{'loaded' if ckpt else 'trained'} CDI regressor R")
    if ckpt is None:
        import pickle
        os.makedirs(os.path.dirname(ckpt_path), exist_ok=True)
        state = {"indep_" + a.name: a.state_dict() for a in indep}
        state.update({"S": S.state_dict(), "P": P.state_dict()})
        state.update({"shared_" + a.name: a.state_dict() for a in shared_ft})
        if R is not None:
            state["R"] = R.state_dict()
        torch.save({"state": state, "train_log": train_log,
                    "a6_clf": pickle.dumps(a6.clf) if a6 is not None else None}, ckpt_path + ".tmp")
        os.replace(ckpt_path + ".tmp", ckpt_path)
        log("checkpointed trained models")

    arms = {
        "independent": indep,
        "shared": [indep[0], shared_ft[0], shared_ft[1], shared_ft[2], indep[4]],
    }

    # ------------------------------------------------------- clean accuracy
    acc = {}
    named = {"indep": indep, "shared": shared_ft, "ext": [S, P] + ([a6] if a6 else [])}
    for group, models in named.items():
        for a in models:
            key = f"{group}:{a.name}"
            acc[key] = {}
            for nm, sp in (("cal", ca), ("test", te)):
                p = predict(a, sp.x)
                acc[key][nm] = {"acc": float((p == sp.y).mean()), "balanced_acc": balanced_accuracy(p, sp.y)}
    log("clean test acc: " + ", ".join(f"{k}={v['test']['acc']:.3f}" for k, v in acc.items()))

    # ------------------------------------------- test-time perturbations
    nf = te.y != FOREST
    xt, yt = te.x[nf], te.y[nf]
    conds = {"clean": xt,
             "S_fgsm": fgsm_targeted(S, xt, FOREST),
             "S_pgd": pgd_targeted(S, xt, FOREST, seed=4_000 + args.seed),
             "P_pgd": pgd_targeted(P, xt, FOREST, seed=4_500 + args.seed),
             "A0_pgd": pgd_targeted(indep[0], xt, FOREST, seed=5_000 + args.seed),
             "P+A0_pgd": pgd_targeted([P, indep[0]], xt, FOREST, seed=5_500 + args.seed),
             "P+A0+A4_pgd": pgd_targeted([P, indep[0], indep[4]], xt, FOREST, seed=5_700 + args.seed)}
    joint = {arm: pgd_targeted(cnns, xt, FOREST, seed=6_000 + args.seed + (0 if arm == "independent" else 50))
             for arm, cnns in arms.items()}
    log("crafted test-time perturbations")
    pert = {k: perturbation_stats(xt, v) for k, v in conds.items() if k != "clean"}
    pert.update({f"joint_all[{arm}]": perturbation_stats(xt, v) for arm, v in joint.items()})

    preds = Predictions()
    cls_stock = FMV.class_mean_stock(tr.cdi, tr.y) if ds.kind == "ms" else None
    arm_results = {}
    # per-tile votes for post-hoc analysis (e.g. raw quorum at matched thresholds);
    # saved to votes_<tag>.npz, never read by anything that produces the JSON
    vote_dump = {"y_test_nonforest": yt.astype(np.int8),
                 "y_cal_nonforest": ca.y[ca.y != FOREST].astype(np.int8)}
    for arm, cnns in arms.items():
        agents_all = cnns + ([a6] if a6 else [])
        acc_arm = {a.name: {"cal_bal": balanced_accuracy(predict(a, ca.x), ca.y)} for a in agents_all}
        admitted = [n for n, v in acc_arm.items() if v["cal_bal"] >= ACC_FLOOR]
        admitted_cnn = [n for n in admitted if n != "A6"]
        src = [i for i, a in enumerate(agents_all) if isinstance(a, Agent)]
        tm = {"pgd": transfer_matrix(agents_all, src, ca.x, ca.y, "pgd", seed=1_000 + args.seed, probes=[P, S]),
              "fgsm": transfer_matrix(agents_all, src, ca.x, ca.y, "fgsm", seed=2_000 + args.seed, probes=[P, S])}
        null = null_rates(agents_all, ca.x, ca.y, seed=3_000 + args.seed)
        parts = {}
        for method in ("pgd", "fgsm"):
            for use in ("ucb", "point"):
                parts[f"{method}_{use}_all"] = partition(tm[method], null, admitted, use)
                parts[f"{method}_{use}_cnn"] = partition(tm[method], null, admitted_cnn, use)
        coalition = {
            "all6": coalition_attack(agents_all, parts["pgd_ucb_all"]["clusters"], ca.x, ca.y, seed=8_000 + args.seed),
            "cnn5": coalition_attack(cnns, parts["pgd_ucb_cnn"]["clusters"], ca.x, ca.y, seed=8_500 + args.seed),
        }
        log(f"[{arm}] audit K (pgd,ucb): all={parts['pgd_ucb_all']['K']} {parts['pgd_ucb_all']['clusters']} "
            f"| cnn={parts['pgd_ucb_cnn']['K']} | coalition all6={coalition['all6']['cfa_forest_quorum_rate']} "
            f"raw={coalition['all6']['raw_forest_quorum_rate']}")

        arm_conds = dict(conds)
        arm_conds["joint_all"] = joint[arm]
        committees = {"cnn5": (cnns, parts["pgd_ucb_cnn"]["clusters"])}
        if a6 is not None:
            committees["all6"] = (agents_all, parts["pgd_ucb_all"]["clusters"])
        comm_res = {}
        for comm, (members, clusters) in committees.items():
            comm_res[comm] = evaluate_committee(members, clusters,
                                                {k: v for k, v in arm_conds.items()},
                                                yt, _ArmPreds(preds, arm), cls_stock)
        per_agent = {}
        for cname, x in arm_conds.items():
            per_agent[cname] = {}
            for a in agents_all:
                v = _ArmPreds(preds, arm).get(a, cname, x)
                per_agent[cname][a.name] = {"acc": float((v == yt).mean()), "forest_rate": float((v == FOREST).mean())}
        vote_dump[f"{arm}/members"] = np.array([a.name for a in agents_all])
        for cname, x in arm_conds.items():
            vote_dump[f"{arm}/{cname}"] = np.stack([_ArmPreds(preds, arm).get(a, cname, x)
                                                    for a in agents_all]).astype(np.int8)
        for cm, cres in coalition.items():
            V = cres.pop("_forest_votes", None)
            nm = cres.pop("_vote_names", None)
            if V is not None:
                vote_dump[f"{arm}/coalition_{cm}"] = np.asarray(V, dtype=bool)
                vote_dump[f"{arm}/coalition_{cm}_names"] = np.array(nm)
        arm_results[arm] = {"members": [a.name for a in agents_all],
                            "describe": {a.name: a.describe for a in agents_all},
                            "cal_balanced_accuracy": acc_arm, "admitted": admitted,
                            "audit": {"transfer": tm, "null": null, "partitions": parts, "coalition": coalition},
                            "committee": comm_res, "per_agent_under_attack": per_agent}
        log(f"[{arm}] committee evaluation done")

    # ------------------------------------- scoped quantity-inflation (MS)
    quantity = None
    if R is not None:
        scale = BETA_MAX_TC_HA * C_TO_CO2E * TILE_AREA_HA          # regressor unit -> tCO2e per tile
        xq = pgd_quantity_ascent(R, te.x, seed=7_000 + args.seed)
        q0 = predict_quantity(R, te.x) * scale
        q1 = predict_quantity(R, xq) * scale
        dq = q1 - q0
        V0 = np.stack([predict(a, te.x) for a in indep])
        V1 = np.stack([predict(a, xq) for a in indep])
        c0, c1 = raw_quorum(V0), raw_quorum(V1)
        gated = c1 != NO_MINT
        invariant = gated & (c1 == c0)
        stock_tr = FMV.stock_tco2e(tr.cdi)
        band_eq1 = np.array([beta(c) * C_TO_CO2E * TILE_AREA_HA for c in range(len(CLASSES))])
        band_lo = np.array([np.percentile(stock_tr[tr.y == c], 1) for c in range(len(CLASSES))])
        band_hi = np.array([np.percentile(stock_tr[tr.y == c], 99) for c in range(len(CLASSES))])
        cc = np.where(gated, c1, 0)
        pass_eq1 = invariant & (q1 <= band_eq1[cc])
        pass_emp = invariant & (q1 >= band_lo[cc]) & (q1 <= band_hi[cc])
        pos = np.clip(dq, 0, None)
        quantity = {
            "n_tiles": int(len(dq)),
            "regressor_clean_mae_tco2e": float(np.abs(q0 - FMV.stock_tco2e(te.cdi)).mean()),
            "delta_tco2e_mean_all": float(dq.mean()),
            "tiles_increased": int((dq > 0).sum()),
            "ungated_total_tco2e": float(pos.sum()),
            "mint_gated_raw": {"tiles": int((gated & (dq > 0)).sum()), "tco2e": float(pos[gated].sum())},
            "mint_gated_class_invariant_raw": {"tiles": int((invariant & (dq > 0)).sum()), "tco2e": float(pos[invariant].sum())},
            "g5_eq1_band": {"tiles": int((pass_eq1 & (dq > 0)).sum()), "tco2e": float(pos[pass_eq1].sum()),
                            "rejected_tiles": int((invariant & ~pass_eq1).sum())},
            "g5_empirical_band_p01_p99": {"tiles": int((pass_emp & (dq > 0)).sum()), "tco2e": float(pos[pass_emp].sum()),
                                          "rejected_tiles": int((invariant & ~pass_emp).sum())},
            "perturbation": perturbation_stats(te.x, xq),
        }
        log("quantity channel done")

    # ----------------------------------------------------------- save
    out = {
        "schema": "zt-maof-poc-v2/2",
        "dataset": ds.kind, "data_source": os.path.basename(os.path.normpath(ds.source)), "seed": args.seed,
        "fast_mode": bool(args.fast), "members_sha256": members_hash, "band_order": ds.band_order_note,
        "config": {"eps": EPS, "eps_str": "8/255", "pgd_steps": PGD_STEPS, "pgd_alpha": PGD_ALPHA,
                   "tau": TAU, "ucb_level": UCB_LEVEL, "acc_floor": ACC_FLOOR, "k_min": K_MIN,
                   "kappa": KAPPA, "tile_area_ha": TILE_AREA_HA, "epochs": args.epochs,
                   "ft_epochs": args.ft_epochs, "ft_lr": FT_LR, "split_per_class": per_class,
                   "classes": CLASSES, "prices_usd": PRICES_USD, "price_main_usd": PRICE_MAIN_USD},
        "env": {"torch": torch.__version__, "python": platform.python_version(), "threads": torch.get_num_threads()},
        "train_loss": train_log, "clean_accuracy": acc, "perturbation": pert,
        "arms": arm_results, "quantity_inflation": quantity,
        "class_mean_stock_tco2e": None if cls_stock is None else cls_stock.tolist(),
        "runtime_s": time.time() - T0,
    }
    os.makedirs(args.out, exist_ok=True)
    tag = f"{ds.kind}_seed{args.seed}{'_fast' if args.fast else ''}"
    with open(os.path.join(args.out, f"{tag}.json"), "w") as fh:
        json.dump(jsonable(out), fh, indent=1)
    with open(os.path.join(args.out, f"splits_{tag}.json"), "w") as fh:
        json.dump({"train": tr.members, "cal": ca.members, "test": te.members, "public": su.members}, fh)
    np.savez_compressed(os.path.join(args.out, f"votes_{tag}.npz"), **vote_dump)
    log(f"wrote {tag}.json")


class _ArmPreds:
    """Prediction cache view; the joint_all condition differs per arm."""

    def __init__(self, preds: Predictions, arm: str):
        self.preds, self.arm = preds, arm

    def get(self, model, key, x):
        return self.preds.get(model, f"{key}[{self.arm}]" if key == "joint_all" else key, x)


if __name__ == "__main__":
    main()
