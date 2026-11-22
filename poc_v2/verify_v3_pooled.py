# Recompute every committee x condition x rule spoof and correct rate from the raw vote files,
# compare with results_v3.json, and recompute fewest-files and the G5 reductions.
import json, math, sys, numpy as np
src = open(sys.argv[0].replace('verify_v3_pooled.py', 'verify_v3_h3.py')).read().split("rows = []; mism = 0")[0]
R = sys.argv[1]; sys.argv = [sys.argv[0], R]; exec(src)
P = json.load(open(f"{R}/results_v3.json"))
conds = None; acc = {}
for s in range(20):
    J = json.load(open(f"{R}/ms_seed{s}_v3.json")); Z = np.load(f"{R}/votes_v3_ms_seed{s}.npz")
    voters = [str(v) for v in Z["voters"]]; y = Z["y_test"].astype(np.int64)
    conds = [(c[0], c[2]) for c in J["conditions"]]
    for cname in ("independent", "shared", "bigc"):
        info = J["committee"][cname]["all"]; names, cl = info["names"], info["clusters"]
        n, K = len(names), len(cl); t = math.ceil(2 * n / 3 - 1e-9); q = math.ceil(2 * K / 3 - 1e-9) if K >= 4 else None
        idx = [voters.index(m) for m in names]
        for c, files in conds:
            V = Z[f"votes__{c}"].astype(np.int64)[idx]
            r = raw(V, t)
            cf = cfa(V, names, cl, q) if q else np.full(len(y), NOM)
            bo = np.where((r != NOM) & (r == cf), r, NOM)
            for rule, cons in (("raw", r), ("cfa", cf), ("both", bo)):
                st = J["committee"][cname]["all"]["conditions"][c][rule]
                mine = (spoof(cons, y), correct(cons, y))
                stored = (st["spoof"] / st["n"], st["correct"] / st["n"])
                acc.setdefault((cname, c, files, rule), []).append(mine + stored)
mx = 0.0
for k, v in acc.items():
    v = np.array(v); mx = max(mx, np.abs(v[:, 0] - v[:, 2]).max(), np.abs(v[:, 1] - v[:, 3]).max())
print("max |recomputed - stored| per seed, spoof or correct:", mx)
# pooled spoof means vs results_v3.json pooled
mxp = 0.0
for (cname, c, files, rule), v in acc.items():
    m = np.array(v)[:, 0].mean()
    pj = P["committee"][cname]["all"][c][rule]["spoof_rate"]["mean"] if isinstance(P["committee"][cname]["all"][c][rule].get("spoof_rate"), dict) else None
    if pj is not None: mxp = max(mxp, abs(m - pj))
print("max |pooled recomputed - results_v3.json|:", mxp)
for cname in ("independent", "shared", "bigc"):
    for rule in ("raw", "cfa", "both"):
        best = {}
        for (cn, c, files, ru), v in acc.items():
            if cn == cname and ru == rule:
                m = np.array(v)[:, 0].mean(); best[files] = max(best.get(files, 0), m)
        fs = sorted(best); cum = {f: max(best[g] for g in fs if g <= f) for f in fs}
        f5 = min([f for f in fs if cum[f] >= 0.05], default=None); f10 = min([f for f in fs if cum[f] >= 0.10], default=None)
        print(f"{cname:11s} {rule:4s} files for 5%: {f5}, 10%: {f10}; max spoof by files", {f: round(100 * cum[f], 1) for f in fs})
# G5 per-seed reductions (eq1_x1.0): gate-blind and gate-aware vs ungated blind attack
red_b, red_a, fr = [], [], []
for s in range(20):
    J = json.load(open(f"{R}/ms_seed{s}_v3.json")); b = J["quantity"]["bands"]["eq1_x1.0"]
    u = b["blind_ungated_tco2e"]
    if u > 0: red_b.append(1 - b["blind_after_g5_tco2e"] / u); red_a.append(1 - b["aware_after_g5_tco2e"] / u)
    fr.append(b["clean_false_rejection_rate"])
q = P["quantity"]["eq1_x1.0"]
print("G5 eq1_x1.0 ratio of pooled means: blind cut %.1f%%, aware cut %.1f%%" % (100 * (1 - q["blind_after_g5_tco2e"]["mean"] / q["blind_ungated_tco2e"]["mean"]), 100 * (1 - q["aware_after_g5_tco2e"]["mean"] / q["blind_ungated_tco2e"]["mean"])))
print("G5 eq1_x1.0 per-seed median cut: blind %.1f%%, aware %.1f%% (n=%d); min aware cut %.1f%%; FR mean %.1f%%" % (100 * np.median(red_b), 100 * np.median(red_a), len(red_a), 100 * min(red_a), 100 * np.mean(fr)))
