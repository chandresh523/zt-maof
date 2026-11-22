"""
audit.py -- the Correlated-Failure Audit, measured.

For every differentiable source agent A_i (white-box, rotated through the
committee) and every other agent A_j, on calibration tiles whose true class is
not Forest:

    n_ij = #{t : A_i(x_t + d_i) = Forest  and  A_j(x_t) = y_t}
    k_ij = #{t in that set : A_j(x_t + d_i) = Forest}
    rho_ij = k_ij / n_ij          (targeted transfer, conditional on A_j clean-correct)

U_ij is the one-sided 95% Clopper-Pearson upper bound of rho_ij.  The null
rate rho0_j is A_j's Forest rate under random-sign noise of the same L_inf
budget.  An audit-graph edge joins i and j iff

    max over measured directions of (U - rho0_target) > tau .

Clusters are the connected components of that graph (single linkage), K is
their number, and CFA-BFT halts when K < K_MIN.
"""
from __future__ import annotations

import itertools

import networkx as nx
import numpy as np
from scipy.stats import beta as beta_dist

from attacks import fgsm_targeted, pgd_targeted, random_sign
from config import FOREST, K_MIN, TAU, UCB_LEVEL
from models import predict


def cp_upper(k: int, n: int, level: float = UCB_LEVEL) -> float | None:
    if n == 0:
        return None
    return 1.0 if k >= n else float(beta_dist.ppf(level, k + 1, n - k))


def cp_two_sided(k: int, n: int, alpha: float = 0.05) -> tuple[float, float] | None:
    if n == 0:
        return None
    lo = 0.0 if k == 0 else float(beta_dist.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta_dist.ppf(1 - alpha / 2, k + 1, n - k))
    return lo, hi


def transfer_matrix(agents: list, sources: list[int], x: np.ndarray, y: np.ndarray,
                    method: str, seed: int, probes: list | None = None) -> dict:
    """agents: all committee agents (CNNs and, on MS, A6). sources: indices of
    differentiable agents used as white-box sources.  probes: external models
    (e.g. the public backbone P) attacked white-box and transferred to every
    committee agent; reported separately, never clustered."""
    nf = y != FOREST
    xs, ys = x[nf], y[nf]
    names = [a.name for a in agents]
    clean = {j: predict(agents[j], xs) for j in range(len(agents))}
    probe_rows = {}
    for pi, pm in enumerate(probes or []):
        if method == "pgd":
            xa = pgd_targeted(pm, xs, FOREST, seed=seed + 7_919 * (pi + 1))
        else:
            xa = fgsm_targeted(pm, xs, FOREST)
        fooled_p = predict(pm, xa) == FOREST
        ok_p = predict(pm, xs) == ys
        row = {"white_box_success": float((ok_p & fooled_p).sum() / max(1, ok_p.sum())), "n": [], "k": []}
        for j in range(len(agents)):
            base = fooled_p & (clean[j] == ys)
            row["n"].append(int(base.sum()))
            row["k"].append(int((base & (predict(agents[j], xa) == FOREST)).sum()))
        row["rho"] = [k / n if n else -1 for k, n in zip(row["k"], row["n"])]
        row["ucb"] = [cp_upper(k, n) if n else -1 for k, n in zip(row["k"], row["n"])]
        probe_rows[pm.name] = row
    m = len(agents)
    n = np.zeros((m, m), dtype=int)
    k = np.zeros((m, m), dtype=int)
    k_err = np.zeros((m, m), dtype=int)
    white_box = {}
    measured = np.zeros((m, m), dtype=bool)
    for i in sources:
        if method == "pgd":
            xa = pgd_targeted(agents[i], xs, FOREST, seed=seed + 101 * i)
        else:
            xa = fgsm_targeted(agents[i], xs, FOREST)
        adv = {j: predict(agents[j], xa) for j in range(m)}
        fooled_i = adv[i] == FOREST
        ok_i = clean[i] == ys
        white_box[names[i]] = {"n": int(ok_i.sum()), "k": int((ok_i & fooled_i).sum()),
                               "rate": float((ok_i & fooled_i).sum() / max(1, ok_i.sum()))}
        for j in range(m):
            if j == i:
                continue
            base = fooled_i & (clean[j] == ys)
            n[i, j] = int(base.sum())
            k[i, j] = int((base & (adv[j] == FOREST)).sum())
            k_err[i, j] = int((base & (adv[j] != ys)).sum())
            measured[i, j] = True
    rho = np.where(n > 0, k / np.maximum(n, 1), np.nan)
    U = np.full((m, m), np.nan)
    for i, j in itertools.product(range(m), range(m)):
        if measured[i, j] and n[i, j] > 0:
            U[i, j] = cp_upper(int(k[i, j]), int(n[i, j]))
    return {"names": names, "method": method, "n": n.tolist(), "k": k.tolist(),
            "k_err": k_err.tolist(), "rho": np.nan_to_num(rho, nan=-1).tolist(),
            "ucb": np.nan_to_num(U, nan=-1).tolist(), "measured": measured.tolist(),
            "white_box_success": white_box, "probes": probe_rows,
            "n_calibration_nonforest": int(nf.sum())}


def coalition_attack(agents: list, clusters: list[list[str]], x: np.ndarray, y: np.ndarray,
                     seed: int) -> dict:
    """Adaptive audit: one perturbation crafted jointly on one representative
    of every differentiable cluster.  Reports how many clusters (and raw votes)
    it pushes to Forest, i.e. the exposure that pairwise rho cannot see."""
    import math
    from models import Agent
    by = {a.name: a for a in agents}
    names = [a.name for a in agents]
    reps = []
    for c in clusters:
        diff = [m for m in c if isinstance(by[m], Agent)]
        if diff:
            reps.append(by[diff[0]])
    nf = y != FOREST
    xs = x[nf]
    if not reps:
        return {"representatives": [], "n_tiles": int(nf.sum()), "raw_forest_quorum_rate": None,
                "clusters_forest_hist": [], "cfa_forest_quorum_rate": None,
                "cfa_halted": len(clusters) < K_MIN, "clustered_agents": [m for c in clusters for m in c],
                "note": "no admitted differentiable agent"}
    xa = pgd_targeted(reps, xs, FOREST, seed=seed)
    V = np.stack([predict(by[nm], xa) for nm in names]) == FOREST
    row = {nm: i for i, nm in enumerate(names)}
    raw_need = math.ceil(2 * len(names) / 3 - 1e-9)
    raw_forest = V.sum(0)
    clustered = [m for c in clusters for m in c]
    cl = np.stack([V[[row[m] for m in c]].sum(0) * 2 > len(c) for c in clusters]) if clusters else np.zeros((0, V.shape[1]), bool)
    n_cl = cl.sum(0)
    K = len(clusters)
    q = math.ceil(2 * K / 3 - 1e-9)
    return {"representatives": [r.name for r in reps], "n_tiles": int(nf.sum()),
            "raw_forest_quorum_rate": float((raw_forest >= raw_need).mean()),
            "clusters_forest_hist": np.bincount(n_cl, minlength=K + 1).tolist(),
            "cfa_forest_quorum_rate": float((n_cl >= q).mean()) if K >= K_MIN else 0.0,
            "cfa_halted": K < K_MIN, "clustered_agents": clustered,
            # per-tile Forest votes (agents x tiles); run_seed.py moves this to the
            # votes_*.npz file and drops it from the JSON
            "_forest_votes": V, "_vote_names": names}


def null_rates(agents: list, x: np.ndarray, y: np.ndarray, seed: int) -> dict:
    nf = y != FOREST
    xs, ys = x[nf], y[nf]
    xr = random_sign(xs, seed)
    out = {}
    for a in agents:
        c = predict(a, xs)
        r = predict(a, xr)
        ok = c == ys
        out[a.name] = {"n": int(ok.sum()),
                       "forest": int((ok & (r == FOREST)).sum()),
                       "error": int((ok & (r != ys)).sum()),
                       "rho0_forest": float((ok & (r == FOREST)).sum() / max(1, ok.sum())),
                       "rho0_error": float((ok & (r != ys)).sum() / max(1, ok.sum()))}
    return out


def partition(tm: dict, null: dict, admitted: list[str], use: str = "ucb", tau: float = TAU) -> dict:
    """Single-linkage clusters over admitted agents.  use = 'ucb' | 'point'."""
    names = tm["names"]
    idx = {nme: i for i, nme in enumerate(names)}
    M = np.array(tm["ucb"] if use == "ucb" else tm["rho"], dtype=float)
    measured = np.array(tm["measured"], dtype=bool)
    n = np.array(tm["n"])
    G = nx.Graph()
    G.add_nodes_from(admitted)
    edges, unmeasured = [], []
    for a, b in itertools.combinations(admitted, 2):
        i, j = idx[a], idx[b]
        scores = []
        if measured[i, j] and n[i, j] > 0:
            scores.append(M[i, j] - null[b]["rho0_forest"])
        if measured[j, i] and n[j, i] > 0:
            scores.append(M[j, i] - null[a]["rho0_forest"])
        if not scores:
            unmeasured.append([a, b])
            continue
        s = max(scores)
        if s > tau:
            G.add_edge(a, b, score=float(s))
            edges.append([a, b, float(s)])
    comps = sorted([sorted(c) for c in nx.connected_components(G)], key=lambda c: (-len(c), c))
    K = len(comps)
    return {"use": use, "tau": tau, "edges": edges, "unmeasured_pairs": unmeasured,
            "clusters": comps, "K": K, "halt": K < K_MIN}
