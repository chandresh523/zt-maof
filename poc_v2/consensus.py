"""
consensus.py -- raw-vote quorum vs CFA-BFT, outcome bookkeeping, paired tests.

Raw quorum: the plurality label mints iff at least ceil(2n/3) of n agents cast it.
CFA-BFT  : agents are grouped into the audited clusters C_1..C_K (static for the
           audit epoch).  Cluster k votes label y iff a strict majority of its
           members voted y, otherwise it abstains.  A label mints iff at least
           ceil(2K/3) clusters vote for it.  With f_c = floor((K-1)/3) this equals
           the quorum-intersection bound ceil((K + f_c + 1)/2).  If K < K_MIN the
           protocol halts and nothing mints.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.stats import binomtest

from config import FOREST, K_MIN, RAW_QUORUM_FRAC

NO_MINT = -1


def raw_quorum(votes: np.ndarray, frac: float = RAW_QUORUM_FRAC) -> np.ndarray:
    """votes: (n_agents, n_tiles) int labels -> consensus label or NO_MINT."""
    n_agents, n_tiles = votes.shape
    need = math.ceil(frac * n_agents - 1e-9)
    out = np.full(n_tiles, NO_MINT, dtype=np.int64)
    for t in range(n_tiles):
        vals, cnt = np.unique(votes[:, t], return_counts=True)
        j = int(cnt.argmax())
        if cnt[j] >= need:
            out[t] = vals[j]
    return out


def cfa_bft(votes: np.ndarray, names: list[str], clusters: list[list[str]]) -> tuple[np.ndarray, bool, int]:
    K = len(clusters)
    n_tiles = votes.shape[1]
    if K < K_MIN:
        return np.full(n_tiles, NO_MINT, dtype=np.int64), True, 0
    q = math.ceil(2 * K / 3 - 1e-9)
    row = {nm: i for i, nm in enumerate(names)}
    out = np.full(n_tiles, NO_MINT, dtype=np.int64)
    for t in range(n_tiles):
        tally: dict[int, int] = {}
        for c in clusters:
            vals, cnt = np.unique(votes[[row[m] for m in c], t], return_counts=True)
            j = int(cnt.argmax())
            if cnt[j] * 2 > len(c):            # strict majority inside the cluster
                tally[int(vals[j])] = tally.get(int(vals[j]), 0) + 1
        if tally:
            lab, cnt = max(tally.items(), key=lambda kv: kv[1])
            if cnt >= q:
                out[t] = lab
    return out, False, q


def outcomes(cons: np.ndarray, y: np.ndarray) -> dict:
    minted = cons != NO_MINT
    correct = minted & (cons == y)
    wba = minted & (cons != y)
    spoof = wba & (cons == FOREST) & (y != FOREST)
    n = len(y)
    return {"n": int(n), "correct": int(correct.sum()), "no_quorum": int((~minted).sum()),
            "wrong_but_agreed": int(wba.sum()), "forest_spoof_minted": int(spoof.sum()),
            "masks": {"minted": minted, "wba": wba, "spoof": spoof}}


def strip_masks(o: dict) -> dict:
    return {k: v for k, v in o.items() if k != "masks"}


def mcnemar_exact(before: np.ndarray, after: np.ndarray) -> dict:
    """Paired exact McNemar on a boolean event (e.g. wrong-but-agreed)."""
    b = int((~before & after).sum())     # event appears under attack
    c = int((before & ~after).sum())     # event disappears under attack
    p = 1.0 if b + c == 0 else float(binomtest(min(b, c), b + c, 0.5).pvalue)
    return {"b": b, "c": c, "p_two_sided": p}


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)
