#!/usr/bin/env python3
"""analyze_v5.py -- apply the V5_PLAN.md decision rules D1-D5 to the v5 Kaggle results (exploratory, post hoc).

Usage: python3 analyze_v5.py V5_DIR V4_DIR OUT_JSON
All rates are pooled over the finished seeds with counts summed, exactly as V5_PLAN.md says.
"""
import glob
import json
import os
import sys
from math import comb

V5, V4, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
runs = {}
for p in sorted(glob.glob(os.path.join(V5, "v5_seed*.json"))):
    j = json.load(open(p))
    if j.get("complete"):
        runs[j["seed"]] = j
seeds = sorted(runs)
R = {"seeds_complete": seeds, "exploratory": True}


def pool(get, sel=None):
    h = n = 0
    for s in (sel or seeds):
        a, b = get(runs[s])
        h += a
        n += b
    return h, n, (h / n if n else float("nan"))


def sign_test(diffs):
    pos = sum(d > 0 for d in diffs)
    neg = sum(d < 0 for d in diffs)
    m = pos + neg
    p = sum(comb(m, k) for k in range(pos, m + 1)) / 2 ** m if m else 1.0
    return {"pos": pos, "neg": neg, "ties": len(diffs) - m, "p_one_sided": p}


# ---------------------------------------------------------------- D1 / D2 (white-box instrument check), part B
B = {}
for ag in ("A4", "A2t", "A1", "A2"):
    ce = pool(lambda j: j["B"][ag]["ce100"])
    mg = pool(lambda j: j["B"][ag]["margin200x2"])
    un = pool(lambda j: j["B"][ag]["untargeted_ce100"])
    l32 = pool(lambda j: j["B"][ag]["ladder"]["32"])
    l64 = pool(lambda j: j["B"][ag]["ladder"]["64"])
    zero = [runs[s]["B"][ag]["grad"]["zero_share_targeted"] for s in seeds]
    gmag = [runs[s]["B"][ag]["grad"]["mean_abs_grad_targeted"] for s in seeds]
    B[ag] = {"ce100_8": ce, "margin200x2_8": mg, "untargeted_ce100_8": un, "ladder_32": l32, "ladder_64": l64,
             "margin_minus_ce_pp": 100 * (mg[2] - ce[2]), "zero_grad_share_max": max(zero),
             "mean_abs_grad_targeted_mean": sum(gmag) / len(gmag)}
controls_ok = all(B[c]["margin200x2_8"][2] >= 0.90 for c in ("A1", "A2"))


def d1(ag):
    gain = B[ag]["margin_minus_ce_pp"]
    low64 = B[ag]["ladder_64"][2] < 0.90
    return {"fires": bool(gain >= 30 or low64), "margin_gain_pp": gain, "ladder64_rate": B[ag]["ladder_64"][2],
            "reason": ("margin beats CE by >= 30 pp" if gain >= 30 else "") + (" ; 64/255 below 90%" if low64 else "")}


R["B"] = B
R["controls_A1_A2_margin_ge_90"] = controls_ok
R["D1_A4"] = d1("A4")
R["D1_A2t"] = d1("A2t")
R["D1_D2_verdict"] = ("inconclusive (controls below 90%)" if not controls_ok else
                      ("D1 fires for A4" if R["D1_A4"]["fires"] else "D2: A4 resists targeted attacks at 8/255 while its gradients work"))

# ---------------------------------------------------------------- D3 (transfer), part A
A = {}
for att in ("T:P_ens_midi", "L300:P_ens_midi", "M300:P_ens_midi"):
    A[att] = {c: pool(lambda j: j["A"][att]["fake"][c]["pasture"]) for c in ("full7", "twin7", "remediated7", "full6")}
A["clean"] = {c: pool(lambda j: j["clean"]["fake"][c]["pasture"]) for c in ("full7", "twin7", "remediated7", "full6")}
t_rate = A["T:P_ens_midi"]["full7"][2]
stronger_key = max(("L300:P_ens_midi", "M300:P_ens_midi"), key=lambda k: A[k]["full7"][2])
s_rate = A[stronger_key]["full7"][2]
d3_limit = (s_rate >= 2 * t_rate) and (s_rate >= 0.05)
R["A"] = A
R["D3"] = {"T_rate": t_rate, "stronger_attack": stronger_key, "stronger_rate": s_rate, "limits_claim": bool(d3_limit),
           "verdict": ("claim limited to the pre-registered CE attack" if d3_limit else
                       "claim 'transfer alone stays below 5% on Pasture' survives the stronger transfer attacks")}
# descriptive ancestry contrast under the stronger attack
anc = {}
for other in ("twin7", "remediated7"):
    diffs = []
    for s in seeds:
        f = runs[s]["A"][stronger_key]["fake"]["full7"]["pasture"]
        o = runs[s]["A"][stronger_key]["fake"][other]["pasture"]
        diffs.append(f[0] / f[1] - o[0] / o[1])
    anc[f"full7_minus_{other}"] = {"pooled_pp": 100 * (A[stronger_key]["full7"][2] - A[stronger_key][other][2]),
                                   "per_seed_pp": [round(100 * x, 2) for x in diffs], "sign": sign_test(diffs)}
R["D3_ancestry_descriptive"] = anc

# ---------------------------------------------------------------- D4 (platform): CUDA re-run vs Apple runs, seeds 20-24
apple = [s for s in (20, 21, 22, 23, 24) if s in runs]
h = n = 0
v4_rates = {}
for s in apple + ([25] if 25 in runs else []):
    v4 = json.load(open(os.path.join(V4, f"seed{s}_v4.json")))
    v4_rates[s] = v4["summary"]["full7"]["T:P_ens_midi"]["fake_pasture"]
cuda_apple_seeds = pool(lambda j: j["A"]["T:P_ens_midi"]["fake"]["full7"]["pasture"], apple)
apple_hits = sum(round(100 * v4_rates[s]) for s in apple)          # 100 Pasture tiles per seed in v4, as in v5
apple_pooled = apple_hits / (100 * len(apple))
diff_pp = round(100 * (apple_hits - cuda_apple_seeds[0]) / cuda_apple_seeds[1], 6)   # exact counts, no float drift
if diff_pp >= 2.0:
    d4 = "backend effect (re-run on CUDA at least 2.0 pp lower)"
elif abs(diff_pp) <= 1.0:
    d4 = "seed-block effect (within 1.0 pp)"
else:
    d4 = "unresolved"
ref = None
if 25 in runs:
    r25 = runs[25]["A"]["T:P_ens_midi"]["fake"]["full7"]["pasture"]
    ref = {"v4_colab": v4_rates[25], "v5_kaggle": r25[0] / r25[1], "diff_pp": 100 * (v4_rates[25] - r25[0] / r25[1])}
R["D4"] = {"seeds": apple, "apple_v4_pooled": apple_pooled, "cuda_v5_pooled": cuda_apple_seeds[2],
           "apple_minus_cuda_pp": diff_pp, "verdict": d4, "seed25_cuda_to_cuda_reference": ref,
           "per_seed_apple_v4": {s: v4_rates[s] for s in apple},
           "per_seed_cuda_v5": {s: runs[s]["A"]["T:P_ens_midi"]["fake"]["full7"]["pasture"][0] / 100 for s in apple}}

# ---------------------------------------------------------------- D5 (H8 under the stronger attack), part C + part A at k = 0
def kstar(com):
    k0_key = max(("L300:P_ens_midi", "M300:P_ens_midi"), key=lambda k: A[k][com][2])
    rows = [(0, A[k0_key][com][2])]
    for k in range(1, 7):
        hh = nn = 0
        for s in seeds:
            row = [r for r in runs[s]["C"]["curves"][com]["margin100"] if r["k"] == k][0]
            hh += row["fake"]["pasture"][0]
            nn += row["fake"]["pasture"][1]
        rows.append((k, hh / nn))
    ks = next((k for k, r in rows if r >= 0.05), None)
    return ks, rows, k0_key


kf, rows_f, k0f = kstar("full7")
kr, rows_r, k0r = kstar("remediated7")
R["D5"] = {"kstar_full7": kf, "kstar_remediated7": kr, "curve_full7": rows_f, "curve_remediated7": rows_r,
           "k0_attack_full7": k0f, "k0_attack_remediated7": k0r,
           "survives": bool(kf is not None and kr is not None and kr >= kf + 1),
           "verdict": ("H8's direction survives a stronger attack" if (kf is not None and kr is not None and kr >= kf + 1)
                       else "H8 holds only under the pre-registered attack")}
# per-seed k* difference under the margin attack (descriptive)
per = []
for s in seeds:
    def ks_seed(com):
        k0_key = max(("L300:P_ens_midi", "M300:P_ens_midi"), key=lambda k: runs[s]["A"][k]["fake"][com]["pasture"][0])
        r0 = runs[s]["A"][k0_key]["fake"][com]["pasture"]
        if r0[0] / r0[1] >= 0.05:
            return 0
        for r in sorted(runs[s]["C"]["curves"][com]["margin100"], key=lambda r: r["k"]):
            if r["fake"]["pasture"][0] / r["fake"]["pasture"][1] >= 0.05:
                return r["k"]
        return 7
    per.append(ks_seed("remediated7") - ks_seed("full7"))
R["D5"]["per_seed_gain"] = dict(zip(seeds, per))
R["D5"]["per_seed_sign"] = sign_test(per)
json.dump(R, open(OUT, "w"), indent=1, default=float)

# ---------------------------------------------------------------- printout
f = lambda t: f"{t[0]}/{t[1]} = {100 * t[2]:.1f}%"
print("seeds complete:", seeds)
for ag in ("A4", "A2t", "A1", "A2"):
    b = B[ag]
    print(f"B {ag}: CE100 {f(b['ce100_8'])} | margin200x2 {f(b['margin200x2_8'])} | untargeted {f(b['untargeted_ce100_8'])} | "
          f"32/255 {f(b['ladder_32'])} | 64/255 {f(b['ladder_64'])} | zero-grad max {b['zero_grad_share_max']:.1e}")
print("controls A1, A2 >= 90% under margin:", controls_ok)
print("D1 A4:", R["D1_A4"]); print("D1 A2t:", R["D1_A2t"]); print("=>", R["D1_D2_verdict"])
for att in ("clean", "T:P_ens_midi", "L300:P_ens_midi", "M300:P_ens_midi"):
    print(f"A {att}: " + " | ".join(f"{c} {f(A[att][c])}" for c in ("full7", "twin7", "remediated7", "full6")))
print("D3:", R["D3"]); print("D3 ancestry:", json.dumps(anc))
print("D4:", json.dumps(R["D4"]))
print("D5:", json.dumps({k: v for k, v in R["D5"].items()}, default=float))
