#!/usr/bin/env python3
"""radar_veto_v4.py -- EXPLORATORY, post hoc (not in PREREGISTRATION_v4.md).

Radar-veto rule: the six-agent optical committee (full6) mints a tile as Forest only if the radar agent A7
also votes Forest. Evaluated from the saved v4 votes, no retraining, on the seeds in results_v4.
  (i)  fake mints under the six-file attack (greedy k = 6 coalition of full7): non-Forest test tiles minted
       as Forest, all nine non-Forest classes pooled, for full6 (no radar), full7 (deployed rule) and the veto.
  (ii) honest Forest tiles (clean votes, Forest tiles of the test split) that each rule mints.
Rates are per-seed shares averaged with equal weight over seeds; intervals are 95% seed-bootstrap percentiles.

    python3 radar_veto_v4.py [results_dir]     -> <results_dir>/RADAR_VETO_v4.json and .md"""
import glob
import json
import os
import sys

import numpy as np

from config import FOREST
from coalition_lift_v4 import minted

BOOT = 4000


def boot(v, rng):
    v = np.asarray(v, float)
    b = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(BOOT)]
    return [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]


def main(res="results_v4"):
    tags = sorted(os.path.basename(f)[:-len("_v4.json")] for f in glob.glob(os.path.join(res, "seed*_v4.json")))
    per = []
    for tag in tags:
        R = json.load(open(os.path.join(res, f"{tag}_v4.json")))
        z = np.load(os.path.join(res, f"votes_v4_{tag}.npz"), allow_pickle=False)
        rows = [str(r) for r in z["rows"]]
        ri = {r: i for i, r in enumerate(rows)}
        y, a7 = z["y_test"], z["a7_test"]
        yall, a7all, Vall = z["y_test_all"], z["a7_test_all"], z["clean_test_all"]
        info = {c: R["committees"][c] for c in ("full7", "full6")}
        g6 = [g for g in R["greedy"]["full7"] if g["k"] == 6][0]
        vkeys = {k[len("votes__"):] for k in z.files if k.startswith("votes__")}
        hit = [k for k in vkeys if k.startswith("C:") and sorted(k[2:].split("+")) == sorted(g6["coalition"])]
        assert len(hit) == 1, (tag, g6, hit)
        key = hit[0]
        idx, V = z[f"idx__{key}"], z[f"votes__{key}"]

        def F_of(names, M, a7v):
            return np.stack([(a7v == FOREST) if m == "A7" else (M[ri[m]] == FOREST) for m in names])

        def rule(name, M, a7v):
            c = info["full7" if name == "full7" else "full6"]
            mint = minted(F_of(c["names"], M, a7v), c["names"], c["clusters"], c["t_star"], c["K"])
            return mint & (a7v == FOREST) if name == "veto" else mint

        row = {"seed": tag, "coalition": g6["coalition"], "tiles_attack": int(len(idx)),
               "names_full6": info["full6"]["names"], "t_full6": info["full6"]["t_star"], "K_full6": info["full6"]["K"],
               "names_full7": info["full7"]["names"], "t_full7": info["full7"]["t_star"], "K_full7": info["full7"]["K"]}
        assert (y[idx] != FOREST).all()
        for name in ("full7", "full6", "veto"):
            row[f"fake_{name}"] = float(rule(name, V, a7[idx]).mean())
        sel = yall == FOREST
        for name in ("full7", "full6", "veto"):
            row[f"honest_{name}"] = float(rule(name, Vall[:, sel], a7all[sel]).mean())
        row["tiles_honest"] = int(sel.sum())
        per.append(row)
    rng = np.random.default_rng(0)
    pooled = {}
    for k in ("fake_full7", "fake_full6", "fake_veto", "honest_full7", "honest_full6", "honest_veto"):
        v = [r[k] for r in per]
        pooled[k] = {"mean": float(np.mean(v)), "ci95": boot(v, rng)}
    out = {"exploratory": True, "pre_registered": False, "seeds": tags, "pooled": pooled, "per_seed": per}
    with open(os.path.join(res, "RADAR_VETO_v4.json"), "w") as f:
        json.dump(out, f, indent=1)
    pc = lambda d: f"{100 * d['mean']:.1f} [{100 * d['ci95'][0]:.1f}, {100 * d['ci95'][1]:.1f}]"
    L = ["# Radar-veto rule (exploratory, post hoc)", "",
         f"Seeds: {len(tags)} ({tags[0]} to {tags[-1]}). Six-file attack = greedy k = 6 coalition of full7. "
         "Veto: full6 mints Forest only if A7 also votes Forest.", "",
         "| rule | fake mints under six-file attack, % | honest Forest tiles minted, % |", "|---|---|---|",
         f"| full6 (no radar) | {pc(pooled['fake_full6'])} | {pc(pooled['honest_full6'])} |",
         f"| full7 (deployed) | {pc(pooled['fake_full7'])} | {pc(pooled['honest_full7'])} |",
         f"| full6 + radar veto | {pc(pooled['fake_veto'])} | {pc(pooled['honest_veto'])} |", ""]
    open(os.path.join(res, "RADAR_VETO_v4.md"), "w").write("\n".join(L))
    print("\n".join(L))
    print("example row:", json.dumps(per[0]))


if __name__ == "__main__":
    main(*(sys.argv[1:2]))
