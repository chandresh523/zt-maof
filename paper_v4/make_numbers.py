#!/usr/bin/env python3
"""Turn results_v4/V4_RESULTS.json into LaTeX macros (v4_numbers.tex) for the manuscript.
python3 make_numbers.py path/to/V4_RESULTS.json > v4_numbers.tex"""
import json
import sys

import numpy as np

R = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "results_v4/V4_RESULTS.json"))
out = {}
DIG = {"1": "One", "2": "Two", "3": "Three", "4": "Four", "5": "Five", "6": "Six", "7": "Seven"}


def pct(x, d=1):
    return "n/a" if x is None else f"{100 * x:.{d}f}\\%"


def ci(c):
    return "n/a" if c is None or c[0] is None else f"[{100 * c[0]:.1f}, {100 * c[1]:.1f}]"


def pval(p):
    if p >= 1e-3:
        return f"{p:.2g}"
    m, e = f"{p:.1e}".split("e")
    return f"{m}\\times 10^{{{int(e)}}}"


def mac(name):
    return "".join(DIG.get(ch, ch) for ch in name)


out["NSeeds"] = str(R["n_seeds"])
out["Seeds"] = ", ".join(map(str, R["seeds"]))
for k, v in R["clean_test_acc"].items():
    out["Acc" + mac(k)] = pct(float(np.mean(v)))
h6 = R["H6"]
out["HsixFull"], out["HsixFullCI"] = pct(h6["full7"]["pasture_rate"]), ci(h6["full7"]["ci95_seed_bootstrap"])
out["HsixTwin"], out["HsixTwinCI"] = pct(h6["twin7"]["pasture_rate"]), ci(h6["twin7"]["ci95_seed_bootstrap"])
out["HsixFullCond"] = h6["full7"]["best_condition"].replace("_", "\\_")
out["HsixTwinCond"] = h6["twin7"]["best_condition"].replace("_", "\\_")
st = h6["paired_full7_minus_twin7"]["sign_test"]
out["HsixPos"], out["HsixNeg"], out["HsixP"] = str(st["pos"]), str(st["neg"]), pval(st["p_one_sided"])
out["HsixVerdict"] = "supported" if h6["supported"] else "not supported"
h7 = R["H7"]
out["HsevenShare"] = pct(h7["share_ge_0.9"], 0)
out["HsevenMeanAUC"] = f"{np.mean(h7['auc_per_seed']):.2f}"
out["HsevenMinAUC"] = f"{np.min(h7['auc_per_seed']):.2f}"
out["HsevenVerdict"] = "supported" if h7["supported"] else "not supported"
h8 = R["H8"]
out["HeightFull"] = str(h8["k_star_full7"]) if h8["k_star_full7"] is not None else "$>6$"
out["HeightRem"] = str(h8["k_star_remediated7"]) if h8["k_star_remediated7"] is not None else "$>6$"
out["HeightVerdict"] = "supported" if h8["supported"] else "not supported"
h9 = R["H9"]
out["HnineMedian"] = f"{100 * h9['median']:.2f}"
out["HnineP"] = pval(h9["sign_test"]["p_one_sided"])
out["HnineVerdict"] = "supported" if h9["supported"] else "not supported"
for c in ("full7", "remediated7", "twin7"):
    for row in R["curves"][c]["pasture"]:
        out[f"Curve{mac(c)}K{'zero one two three four five six'.split()[row['k']].capitalize()}"] = pct(row["rate"])
q = R["descriptive"]["quantity"]
mean = lambda key, sub=None: float(np.mean([(x[key] if sub is None else x[key][sub]) for x in q]))
out["GfiveFR"] = pct(mean("clean_false_rejection"))
out["GfiveTrueFR"] = pct(mean("true_band_clean_false_rejection"))
out["GfiveBlind"] = f"{mean('blind', 'after_g5_tco2e') / 1e6:.2f}"
out["GfiveBlindUngated"] = f"{mean('blind', 'ungated_tco2e') / 1e6:.2f}"
out["GfiveAware"] = f"{mean('aware', 'after_g5_tco2e') / 1e6:.2f}"
out["GfiveCap"] = f"{mean('cap_bound_tco2e') / 1e6:.2f}"
out["RegMAE"] = f"{mean('regressor_clean_mae_tco2e'):,.0f}".replace(",", "{,}")
a6 = R["descriptive"]["stolen_A6"]
if "A6:cmaes" in a6:
    out["AsixCMA"], out["AsixShift"] = pct(a6["A6:cmaes"]["a6_forest_rate"]), pct(a6["A6:shift"]["a6_forest_rate"])
rad = R["descriptive"]["developer_radar"]
if "R7:white" in rad:
    out["RadarWhite"], out["RadarTransfer"] = pct(rad["R7:white"]["a7_forest_rate"]), pct(rad["R7:transfer"]["a7_forest_rate"])
out["Resub"] = pct(R["descriptive"]["resubmission_union_zero_file_pasture_full7"])
out["Runtime"] = f"{np.mean(R['descriptive']['runtime_h']):.1f}"
for k, v in out.items():
    print(f"\\newcommand{{\\v{k}}}{{{v}}}")
