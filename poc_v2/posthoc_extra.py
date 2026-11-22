"""
posthoc_extra.py -- two checks computed from the saved votes (no retraining).

1. "Both quorums" rule: mint only if the raw ceil(2n/3) quorum AND the
   CFA-BFT ceil(2K/3) cluster quorum are met for the same label.  It can never
   be looser than raw voting, which removes the K = 4 regression.
2. Same rule on the coalition-audit votes (Forest quorum on calibration tiles).

Output: results/posthoc_extra.json
"""
from __future__ import annotations

import glob
import json
import math
import os
import sys

import numpy as np

from posthoc_votes import FOREST, NO_MINT, cfa_at, raw_at, rates


def both_rule(V, names, clusters, n_def, q_def):
    r = raw_at(V, n_def)
    c = cfa_at(V, names, clusters, q_def)
    return np.where((r != NO_MINT) & (r == c), r, NO_MINT)


def mean_ci(v):
    from scipy.stats import t
    v = np.asarray(v, float)
    m = float(v.mean())
    h = float(t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / math.sqrt(len(v))) if len(v) > 1 else 0.0
    return {"mean": m, "lo": m - h, "hi": m + h, "n": int(len(v))}


def main(res_dir=None):
    res_dir = res_dir or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
    out = {"committee": {}, "coalition": {}}
    rows = {}
    coal = {}
    for f in sorted(glob.glob(os.path.join(res_dir, "votes_ms_seed*.npz"))):
        stem = os.path.basename(f)[len("votes_"):-len(".npz")]
        J = json.load(open(os.path.join(res_dir, f"{stem}.json")))
        Z = np.load(f)
        y = Z["y_test_nonforest"].astype(np.int64)
        for arm in J["arms"]:
            members = [str(m) for m in Z[f"{arm}/members"]]
            for comm, key in (("all6", "pgd_ucb_all"), ("cnn5", "pgd_ucb_cnn")):
                names = members if comm == "all6" else [m for m in members if m != "A6"]
                idx = [members.index(m) for m in names]
                clusters = J["arms"][arm]["audit"]["partitions"][key]["clusters"]
                K, n = len(clusters), len(names)
                t_def = math.ceil(2 * n / 3 - 1e-9)
                q_def = math.ceil(2 * K / 3 - 1e-9) if K >= 4 else None
                for cond in J["arms"][arm]["committee"][comm]["conditions"]:
                    V = Z[f"{arm}/{cond}"].astype(np.int64)[idx]
                    raw = rates(raw_at(V, t_def), y)
                    if q_def is None:      # CFA-BFT halts; so does the combined rule
                        cfa = both = {"correct": 0.0, "spoof": 0.0, "wba": 0.0, "minted": 0.0}
                    else:
                        cfa = rates(cfa_at(V, names, clusters, q_def), y)
                        both = rates(both_rule(V, names, clusters, t_def, q_def), y)
                    rows.setdefault((arm, comm, cond), []).append({"seed": J["seed"], "K": K, "raw": raw, "cfa": cfa, "both": both})
                # coalition votes (Forest / not Forest per agent on calibration tiles)
                ck = f"{arm}/coalition_{comm}"
                if ck in Z.files:
                    Vc = Z[ck]
                    cn = [str(m) for m in Z[ck + "_names"]]
                    raw_hit = Vc.sum(0) >= math.ceil(2 * len(cn) / 3 - 1e-9)
                    row = {m: i for i, m in enumerate(cn)}
                    cl = np.stack([Vc[[row[m] for m in c]].sum(0) * 2 > len(c) for c in clusters])
                    cfa_hit = (cl.sum(0) >= q_def) if q_def is not None else np.zeros_like(raw_hit)
                    coal.setdefault((arm, comm), []).append({"seed": J["seed"], "raw": float(raw_hit.mean()),
                                                             "cfa": float(cfa_hit.mean()),
                                                             "both": float((raw_hit & cfa_hit).mean())})
    for (arm, comm, cond), rs in rows.items():
        d = {}
        for proto in ("raw", "cfa", "both"):
            d[proto] = {k: mean_ci([r[proto][k] for r in rs]) for k in ("spoof", "correct", "minted")}
        d["raw_minus_both_spoof_per_seed"] = [r["raw"]["spoof"] - r["both"]["spoof"] for r in rs]
        d["both_never_looser_than_raw"] = bool(all(r["both"]["minted"] <= r["raw"]["minted"] + 1e-12 for r in rs))
        out["committee"].setdefault(arm, {}).setdefault(comm, {})[cond] = d
    for (arm, comm), rs in coal.items():
        out["coalition"].setdefault(arm, {})[comm] = {p: mean_ci([r[p] for r in rs]) for p in ("raw", "cfa", "both")}
        out["coalition"][arm][comm]["per_seed"] = rs
    path = os.path.join(res_dir, "posthoc_extra.json")
    json.dump(out, open(path, "w"), indent=1)
    print("wrote", path)


if __name__ == "__main__":
    main(*(sys.argv[1:] or []))
