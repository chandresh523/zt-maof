#!/usr/bin/env python3
"""radar_curves_v4.py -- exploratory (post hoc), from saved v4 votes only; no model is loaded.
Fraudulent Forest mints over all nine non-forest classes as optical agent files are stolen (k = 1..6,
full7's greedy coalitions, 30 test tiles per class per seed, 20 seeds pooled), under four radar conditions:
no radar (full6), radar fetched by the oracle (full7), developer-supplied radar attacked by transfer from S7,
developer-supplied radar with A7's weights stolen (white-box). Seed-bootstrap 95% intervals.
    python3 radar_curves_v4.py  ->  results_v4/RADAR_CURVES_v4.json"""
import json
import numpy as np
from aggregate_v4 import Seed, coal_key, boot_ci

S = [Seed(f"results_v4/seed{s}_v4.json", f"results_v4/votes_v4_seed{s}.npz") for s in range(20, 40)]
COND = [("none", "No radar (full6)", "full6", None), ("oracle", "Radar fetched by the oracle (full7)", "full7", None),
        ("transfer", "Developer radar, transfer attack", "full7", "R7:transfer"),
        ("whitebox", "Developer radar, A7 stolen", "full7", "R7:white")]
out = {"exploratory": True, "classes": "all nine non-forest", "seeds": [s for s in range(20, 40)], "series": []}
for key, label, cname, a7key in COND:
    rows = []
    for k in range(1, 7):
        ks, ns = [], []
        for s in S:
            coal = [t for t in s.J["greedy"]["full7"] if t["k"] == k][0]["coalition"]
            a7 = None if a7key is None else s.Z[f"a7__{a7key}"].astype(np.int64)
            f = s.fake(cname, coal_key(coal), None, a7=a7)
            ks.append(f[0]); ns.append(f[1])
        rows.append({"k": k, "rate": sum(ks) / sum(ns), "ci95": boot_ci(ks, ns), "hits": sum(ks), "tiles": sum(ns)})
    out["series"].append({"key": key, "label": label, "rows": rows})
json.dump(out, open("results_v4/RADAR_CURVES_v4.json", "w"), indent=1)
for s in out["series"]:
    print(s["key"], [round(100 * r["rate"], 1) for r in s["rows"]], [round(100 * x, 1) for x in s["rows"][-1]["ci95"]])
