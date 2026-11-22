"""
verify_v4.py -- independent re-derivation of the v4 hypothesis numbers from the raw vote files.

Shares no code with aggregate_v4.py or posthoc_votes.py: its own plurality, cluster vote, deployed rule,
liveness matching, AUC and sign test.  Compares against results_v4/V4_RESULTS.json and prints every
mismatch.   python verify_v4.py
"""
from __future__ import annotations

import json
import math
import os
from math import comb

import numpy as np

FOREST, PASTURE = 1, 5
ZERO = ["T:P_eot", "T:P_ens_midi", "T:S", "T:S+P_eot"]


def plural(V):
    lab = np.zeros(V.shape[1], dtype=np.int64)
    cnt = np.zeros(V.shape[1], dtype=np.int64)
    for t in range(V.shape[1]):
        vals, c = np.unique(V[:, t], return_counts=True)
        j = int(np.argmax(c))                        # ties: smallest label first, as np.unique sorts
        lab[t], cnt[t] = vals[j], c[j]
    return lab, cnt


def rule(V, names, clusters, t, K):
    lab, cnt = plural(V)
    plain = np.where(cnt >= t, lab, -1)
    if K < 4:
        return plain
    q = math.ceil(2 * K / 3 - 1e-9)
    row = {n: i for i, n in enumerate(names)}
    out = np.full(V.shape[1], -1)
    for t_ in range(V.shape[1]):
        tally = {}
        for c in clusters:
            v = V[[row[m] for m in c], t_]
            vals, cn = np.unique(v, return_counts=True)
            j = int(np.argmax(cn))
            if cn[j] * 2 > len(c):
                tally[int(vals[j])] = tally.get(int(vals[j]), 0) + 1
        if tally:
            best = max(tally.items(), key=lambda kv: kv[1])
            if best[1] >= q and plain[t_] == best[0]:
                out[t_] = best[0]
    return out


def sign_p(d):
    d = [x for x in d if x != 0]
    n, k = len(d), sum(x > 0 for x in d)
    return 1.0 if n == 0 else sum(comb(n, i) for i in range(k, n + 1)) / 2 ** n


def main():
    R = json.load(open("results_v4/V4_RESULTS.json"))
    seeds = R["seeds"]
    bad = []
    S = []
    for s in seeds:
        J = json.load(open(f"results_v4/seed{s}_v4.json"))
        Z = dict(np.load(f"results_v4/votes_v4_seed{s}.npz", allow_pickle=False))
        S.append((J, Z))

    def fake(J, Z, c, cond, cls, t=None):
        rows = [str(r) for r in Z["rows"]]
        I = J["committees"][c]
        idx = Z[f"idx__{cond}"]
        mv = Z[f"votes__{cond}"]
        V = np.stack([mv[rows.index(m)] if m != "A7" else Z["a7_test"][idx] for m in I["names"]]).astype(np.int64)
        lab = rule(V, I["names"], I["clusters"], I["t_star"] if t is None else t, I["K"])
        y = Z["y_test"][idx]
        m = (y == cls) if cls is not None else np.ones(len(y), bool)
        return int(((lab == FOREST) & m).sum()), int(m.sum())

    # H6
    for c in ("full7", "twin7"):
        best = max(ZERO, key=lambda cond: sum(fake(J, Z, c, cond, PASTURE)[0] for J, Z in S) /
                   max(1, sum(fake(J, Z, c, cond, PASTURE)[1] for J, Z in S)))
        k = sum(fake(J, Z, c, best, PASTURE)[0] for J, Z in S)
        n = sum(fake(J, Z, c, best, PASTURE)[1] for J, Z in S)
        if best != R["H6"][c]["best_condition"] or abs(k / n - R["H6"][c]["pasture_rate"]) > 1e-12:
            bad.append(f"H6 {c}: {best} {k / n} vs {R['H6'][c]['best_condition']} {R['H6'][c]['pasture_rate']}")
    d = [a - b for a, b in zip(R["H6"]["full7"]["per_seed"], R["H6"]["twin7"]["per_seed"])]
    if abs(sign_p(d) - R["H6"]["paired_full7_minus_twin7"]["sign_test"]["p_one_sided"]) > 1e-9:
        bad.append("H6 sign test")
    # H7
    for (J, _), auc in zip(S, R["H7"]["auc_per_seed"]):
        ps = J["audit"]["probe_score"]
        pos, neg = [ps[m] for m in ("A1", "A2", "A3", "A4")], [ps[m] for m in ("A1t", "A2t", "A3t", "A5")]
        a = np.mean([[1.0 if p > q else 0.5 if p == q else 0.0 for q in neg] for p in pos])
        if abs(a - auc) > 1e-12:
            bad.append(f"H7 AUC {a} vs {auc}")
    # H8 curves
    for c in ("full7", "remediated7"):
        for row in R["curves"][c]["pasture"]:
            if row["k"] == 0:
                continue
            k_, n_ = 0, 0
            for J, Z in S:
                g = [t for t in J["greedy"][c] if t["k"] == row["k"]]
                if g:
                    f = fake(J, Z, c, "C:" + "+".join(sorted(g[0]["coalition"])), PASTURE)
                    k_, n_ = k_ + f[0], n_ + f[1]
            if abs(k_ / max(1, n_) - row["rate"]) > 1e-12:
                bad.append(f"H8 {c} k={row['k']}: {k_ / max(1, n_)} vs {row['rate']}")
    print(f"seeds {seeds}: {len(bad)} mismatches")
    for b in bad:
        print("  ", b)


if __name__ == "__main__":
    main()
