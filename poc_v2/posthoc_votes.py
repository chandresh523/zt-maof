"""
posthoc_votes.py -- threshold-matched comparison of CFA-BFT and raw quorum.

CFA-BFT changes two things at once: it groups correlated agents into one
vote, and (because the quorum is a fraction of K, not of n) it changes the
effective supermajority.  A lower spoof rate could come from either.  This
script separates them using the per-tile votes in results/votes_ms_seed*.npz:

  1. raw quorum at every threshold t = 1..n  -> (correct, spoof) curve
  2. CFA-BFT at every cluster threshold q = 1..K on the audited clusters
  3. CFA-BFT on every alternative partition with the same cluster sizes
     (e.g. every possible pair when the audit merged one pair), at the same q

A cluster-awareness effect exists only if the audited partition beats the
raw curve at matched liveness AND beats the alternative partitions.
Output: results/posthoc_votes.json
"""
from __future__ import annotations

import glob
import itertools
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FOREST = 1
NO_MINT = -1


def plurality(votes):
    """(n_agents, n_tiles) -> label, count; ties go to the smallest label,
    as np.unique + argmax does in consensus.raw_quorum."""
    n_lab = int(votes.max()) + 1
    counts = np.stack([(votes == c).sum(0) for c in range(n_lab)])   # (labels, tiles)
    lab = counts.argmax(0)
    return lab, counts[lab, np.arange(votes.shape[1])]


def raw_at(votes, t):
    lab, cnt = plurality(votes)
    return np.where(cnt >= t, lab, NO_MINT)


def cfa_at(votes, names, clusters, q):
    """Same rule as consensus.cfa_bft but with an explicit cluster quorum q."""
    row = {nm: i for i, nm in enumerate(names)}
    n_tiles = votes.shape[1]
    out = np.full(n_tiles, NO_MINT, dtype=np.int64)
    cl_lab = []
    for c in clusters:
        sub = votes[[row[m] for m in c]]
        lab, cnt = plurality(sub)
        cl_lab.append(np.where(cnt * 2 > len(c), lab, NO_MINT))
    cl_lab = np.stack(cl_lab)                       # (K, tiles)
    for t in range(n_tiles):
        tally = {}
        for k in range(len(clusters)):            # insertion order = cluster order, as in cfa_bft
            v = int(cl_lab[k, t])
            if v != NO_MINT:
                tally[v] = tally.get(v, 0) + 1
        if tally:
            lab, cnt = max(tally.items(), key=lambda kv: kv[1])
            if cnt >= q:
                out[t] = lab
    return out


def rates(cons, y):
    minted = cons != NO_MINT
    return {"correct": float((minted & (cons == y)).mean()),
            "spoof": float((minted & (cons == FOREST) & (y != FOREST)).mean()),
            "wba": float((minted & (cons != y)).mean()),
            "minted": float(minted.mean())}


def same_shape_partitions(names, clusters):
    """All set partitions of `names` whose multiset of cluster sizes equals
    the audited one (e.g. all 15 pairings of 6 agents when one pair merged)."""
    sizes = sorted((len(c) for c in clusters), reverse=True)
    seen, out = set(), []

    def rec(remaining, sizes_left, acc):
        if not sizes_left:
            key = tuple(sorted(tuple(sorted(g)) for g in acc))
            if key not in seen:
                seen.add(key)
                out.append([sorted(g) for g in acc])
            return
        first = remaining[0]
        for s in sorted(set(sizes_left)):
            for comb in itertools.combinations(remaining[1:], s - 1):
                grp = [first, *comb]
                rest = [r for r in remaining if r not in grp]
                sl = list(sizes_left)
                sl.remove(s)
                rec(rest, sl, acc + [grp])

    rec(list(names), sizes, [])
    return out


def main(res_dir: str | None = None):
    res_dir = res_dir or os.path.join(HERE, "results")
    files = sorted(glob.glob(os.path.join(res_dir, "votes_ms_seed*.npz")))
    runs = {}
    for f in files:
        stem = os.path.basename(f)[len("votes_"):-len(".npz")]          # e.g. ms_seed3 or ms_seed0_fast
        seed = int(stem.split("seed")[1].split("_")[0])
        jf = os.path.join(res_dir, f"{stem}.json")
        if not os.path.exists(jf):
            continue
        runs[seed] = (np.load(f, allow_pickle=False), json.load(open(jf)))
    report = {"seeds": sorted(runs), "arms": {}, "consistency_checks": []}
    for seed, (Z, J) in sorted(runs.items()):
        y = Z["y_test_nonforest"].astype(np.int64)
        for arm in J["arms"]:
            members = [str(m) for m in Z[f"{arm}/members"]]
            for comm, key in (("all6", "pgd_ucb_all"), ("cnn5", "pgd_ucb_cnn")):
                names = members if comm == "all6" else [m for m in members if m != "A6"]
                idx = [members.index(m) for m in names]
                clusters = J["arms"][arm]["audit"]["partitions"][key]["clusters"]
                K = len(clusters)
                for cond, E in J["arms"][arm]["committee"][comm]["conditions"].items():
                    V = Z[f"{arm}/{cond}"].astype(np.int64)[idx]
                    n = len(names)
                    # reproduce the stored default-protocol counts first
                    t_def = math.ceil(2 * n / 3 - 1e-9)
                    r_def = rates(raw_at(V, t_def), y)
                    ok_raw = abs(r_def["spoof"] * len(y) - E["raw"]["forest_spoof_minted"]) < 0.5 and \
                        abs(r_def["correct"] * len(y) - E["raw"]["correct"]) < 0.5
                    if K >= 4:
                        q_def = math.ceil(2 * K / 3 - 1e-9)
                        c_def = rates(cfa_at(V, names, clusters, q_def), y)
                        ok_cfa = abs(c_def["spoof"] * len(y) - E["cfa_bft"]["forest_spoof_minted"]) < 0.5 and \
                            abs(c_def["correct"] * len(y) - E["cfa_bft"]["correct"]) < 0.5
                    else:
                        q_def, ok_cfa = None, True
                    report["consistency_checks"].append({"seed": seed, "arm": arm, "comm": comm, "cond": cond,
                                                         "raw_ok": bool(ok_raw), "cfa_ok": bool(ok_cfa)})
                    raw_curve = {t: rates(raw_at(V, t), y) for t in range(1, n + 1)}
                    cfa_curve = {q: rates(cfa_at(V, names, clusters, q), y) for q in range(1, K + 1)} if K else {}
                    adm = [m for c in clusters for m in c]          # CFA-BFT counts admitted agents only
                    alts = []
                    if 0 < K < len(adm):   # some merging happened: score every same-shape partition at q_def
                        for part in same_shape_partitions(adm, clusters):
                            r = rates(cfa_at(V, names, part, q_def if q_def else 1), y)
                            alts.append({"partition": part, **r,
                                         "audited": sorted(map(sorted, part)) == sorted(map(sorted, clusters))})
                    # tile-level discordance of Forest spoofs: CFA-BFT (default q) vs raw at each t
                    disc = {}
                    if q_def is not None:
                        c_cons = cfa_at(V, names, clusters, q_def)
                        c_sp = (c_cons == FOREST) & (y != FOREST)
                        for t in range(1, n + 1):
                            r_cons = raw_at(V, t)
                            r_sp = (r_cons == FOREST) & (y != FOREST)
                            disc[t] = [int((r_sp & ~c_sp).sum()), int((~r_sp & c_sp).sum())]   # [raw only, CFA only]
                    slot = report["arms"].setdefault(arm, {}).setdefault(comm, {}).setdefault(cond, [])
                    slot.append({"seed": seed, "n_agents": n, "K": K, "clusters": clusters,
                                 "t_default": t_def, "q_default": q_def, "n_tiles": int(len(y)),
                                 "raw_curve": raw_curve, "cfa_curve": cfa_curve, "alternatives": alts,
                                 "spoof_discordance_raw_t_vs_cfa": disc})
    # pooled summaries: matched-liveness comparison at the default protocol points
    summ = {}
    for arm, A in report["arms"].items():
        for comm, C in A.items():
            for cond, seeds in C.items():
                rows = []
                for s in seeds:
                    if s["q_default"] is None:
                        continue
                    cfa = s["cfa_curve"][s["q_default"]]
                    # raw threshold with the closest correct rate (liveness-matched)
                    t_star = min(s["raw_curve"], key=lambda t: abs(s["raw_curve"][t]["correct"] - cfa["correct"]))
                    raw_m = s["raw_curve"][t_star]
                    alt_spoofs = [a["spoof"] for a in s["alternatives"] if not a["audited"]]
                    rows.append({"seed": s["seed"], "cfa_spoof": cfa["spoof"], "cfa_correct": cfa["correct"],
                                 "raw_default_spoof": s["raw_curve"][s["t_default"]]["spoof"],
                                 "raw_default_correct": s["raw_curve"][s["t_default"]]["correct"],
                                 "raw_matched_t": t_star, "raw_matched_spoof": raw_m["spoof"],
                                 "raw_matched_correct": raw_m["correct"],
                                 "alt_spoof_mean": float(np.mean(alt_spoofs)) if alt_spoofs else None,
                                 "alt_spoof_min": float(np.min(alt_spoofs)) if alt_spoofs else None,
                                 "audited_rank_among_partitions": (1 + sum(a < cfa["spoof"] - 1e-12 for a in alt_spoofs)) if alt_spoofs else None,
                                 "n_partitions": 1 + len(alt_spoofs),
                                 "disc_matched": s["spoof_discordance_raw_t_vs_cfa"].get(t_star),
                                 "disc_default": s["spoof_discordance_raw_t_vs_cfa"].get(s["t_default"])})
                summ.setdefault(arm, {}).setdefault(comm, {})[cond] = rows
    report["matched_summary"] = summ
    bad = [c for c in report["consistency_checks"] if not (c["raw_ok"] and c["cfa_ok"])]
    report["consistency_failures"] = bad
    path = os.path.join(res_dir, "posthoc_votes.json")
    json.dump(report, open(path, "w"), indent=1)
    print(f"wrote {path}: seeds {report['seeds']}, {len(report['consistency_checks'])} reproductions, {len(bad)} failures")


if __name__ == "__main__":
    import sys
    main(*(sys.argv[1:] or []))
