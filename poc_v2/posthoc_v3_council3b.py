# EXPLORATORY follow-up to posthoc_v3_council3.py (6 Oct 2026): confidence intervals for the per-class cells,
# which zero-file attack wins on pasture, and remediation driven by a public-ancestor probe (EOT through P).
import json, math, sys, numpy as np
exec(open("posthoc_v3_council3.py").read().split("# ------------------------------------------------------------------ load everything once")[0])
R = "results_v3"
spoof, Y, J_all, Z_all = {}, [], [], []
for s in SEEDS:
    J = json.load(open(f"{R}/ms_seed{s}_v3.json")); Z = np.load(f"{R}/votes_v3_ms_seed{s}.npz"); J_all.append(J); Z_all.append(Z)
    voters = [str(v) for v in Z["voters"]]; y = Z["y_test"].astype(np.int64); Y.append(y)
    CONDS = [(c[0], c[2]) for c in J["conditions"]]
    for cn in ("independent", "shared", "bigc"):
        info = J["committee"][cn]["all"]; names = info["names"]; t = math.ceil(2 * len(names) / 3 - 1e-9)
        idx = [voters.index(m) for m in names]
        for c, f in CONDS:
            spoof.setdefault((cn, c), []).append((raw(Z[f"votes__{c}"].astype(np.int64)[idx], t) == FOREST) & (y != FOREST))
zero = [c for c, f in CONDS if f == 0]
print("== per-class zero-file cells (plain voting): best single zero-file attack and the union over zero-file attempts, 95% t-interval over seeds")
for cn in ("independent", "shared", "bigc"):
    for k, nm in ((5, "Pasture"), (2, "HerbaceousVegetation"), (0, "AnnualCrop"), (6, "PermanentCrop")):
        per = {c: [spoof[(cn, c)][s][Y[s] == k].mean() for s in SEEDS] for c in zero}
        best = max(per, key=lambda c: np.mean(per[c]))
        un = [np.any(np.stack([spoof[(cn, c)][s] for c in zero]), 0)[Y[s] == k].mean() for s in SEEDS]
        print(f"   {cn:11s} {nm:21s} best zero-file {best:8s} {ci(per[best])}   union of zero-file attempts {ci(un)}")
print("\n== public-ancestor probe (EOT through P) as an admission flag, threshold tau_P on the calibration rate")
LIN = ("A1s", "A2s", "A3s"); IND = ("A0", "A1", "A2", "A3", "A4", "A6")
for tp in (0.03, 0.04, 0.05, 0.07):
    hit = np.mean([[J["audit"]["shared"]["probes"]["probe_Peot"][m] > tp for m in LIN] for J in J_all])
    clo = np.mean([[J["audit"]["bigc"]["probes"]["probe_Peot"][m] > tp for m in ("B1", "B2", "B3")] for J in J_all])
    fa = np.mean([[J["audit"]["independent"]["probes"]["probe_Peot"][m] > tp for m in IND if m in J["audit"]["independent"]["probes"]["probe_Peot"]] for J in J_all])
    print(f"   tau_P {tp:.2f}: fine-tunes flagged {hit:.2f}, clones flagged {clo:.2f}, independent agents falsely flagged {fa:.3f}")
SWAP = {"A1s": "A1", "A2s": "A2", "A3s": "A3"}
for tp in (0.03, 0.05):
    rem = {c: [] for c, _ in CONDS}; nflag = 0
    for s, (J, Z) in enumerate(zip(J_all, Z_all)):
        voters = [str(v) for v in Z["voters"]]; names = list(J["committee"]["shared"]["all"]["names"])
        pr = J["audit"]["shared"]["probes"]["probe_Peot"]
        new = [SWAP[m] if (m in SWAP and pr[m] > tp) else m for m in names]; nflag += sum(m in SWAP and pr[m] > tp for m in names)
        idx = [voters.index(m) for m in new]; t = math.ceil(2 * len(new) / 3 - 1e-9)
        for c, _ in CONDS:
            rem[c].append((raw(Z[f"votes__{c}"].astype(np.int64)[idx], t) == FOREST) & (Y[s] != FOREST))
    best = {f: max(np.mean([a.mean() for a in rem[c]]) for c, ff in CONDS if ff <= f) for f in (0, 1, 2, 3, 5)}
    past = {f: max(np.mean([a[Y[s] == 5].mean() for s, a in enumerate(rem[c])]) for c, ff in CONDS if ff <= f) for f in (0, 1, 2, 3, 5)}
    k5 = min([f for f in best if best[f] >= 0.05], default=None); k5p = min([f for f in past if past[f] >= 0.05], default=None)
    print(f"   remediation at tau_P {tp:.2f}: {nflag}/60 fine-tunes swapped; best spoof by files {{{', '.join(f'{f}: {100*v:.2f}' for f, v in best.items())}}} kappa5 {k5}; Pasture {{{', '.join(f'{f}: {100*v:.1f}' for f, v in past.items())}}} kappa5 {k5p}")
