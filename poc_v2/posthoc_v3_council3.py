# EXPLORATORY, post hoc (not in PREREGISTRATION_v3.md). Written 6 Oct 2026 after the v3 verdict and Council 3.
# Saved votes and JSON only, no retraining. Asks:
#  (1) fake-mint rates per source class and as a per-tile union over attacks (a resubmitting attacker);
#      H2 and the stolen-file counts kappa_5% / kappa_10% per class; split-sample best attack; seed bootstrap;
#      the paired 2-file contrast (EOT through P + A0 + A4) shared vs independent.
#  (2) the audit: does transfer from the public model P separate fine-tunes and clones from independent agents?
#      tau sweep of the pairwise audit against known lineage; remediation by swapping flagged fine-tunes.
#  (3) A6 forced to vote Forest: how much does the spectral-rule agent alone block?
import json, math, sys
import numpy as np
R = sys.argv[1] if len(sys.argv) > 1 else "results_v3"
CL = ["AnnualCrop", "Forest", "HerbaceousVegetation", "Highway", "Industrial", "Pasture", "PermanentCrop", "Residential", "River", "SeaLake"]
FOREST, NOM, SEEDS = 1, -1, list(range(20))
rng = np.random.default_rng(2026)

def plural(V):
    cnt = np.stack([np.bincount(V[:, i], minlength=10) for i in range(V.shape[1])], 1)
    lab = cnt.argmax(0); return lab, cnt[lab, np.arange(V.shape[1])]
def raw(V, t):
    lab, c = plural(V); return np.where(c >= t, lab, NOM)
def cfa(V, names, clusters, q):
    if q is None: return np.full(V.shape[1], NOM)
    rows = {m: i for i, m in enumerate(names)}; cv = []
    for C in clusters:
        lab, c = plural(V[[rows[m] for m in C]]); cv.append(np.where(2 * c > len(C), lab, NOM))
    cv = np.stack(cv); out = np.full(V.shape[1], NOM)
    for i in range(V.shape[1]):
        v = cv[:, i]; v = v[v != NOM]
        if len(v):
            b = np.bincount(v, minlength=10); L = int(b.argmax())
            if b[L] >= q: out[i] = L
    return out
def sign_p(d):
    d = np.asarray(d); pos, neg = int((d > 0).sum()), int((d < 0).sum()); n = pos + neg
    if n == 0: return pos, neg, 1.0
    k = min(pos, neg); return pos, neg, min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)
def ci(x):
    x = np.asarray(x, float); m = x.mean(); h = 2.093 * x.std(ddof=1) / math.sqrt(len(x)) if len(x) > 1 else 0.0
    return round(100 * m, 2), round(100 * (m - h), 2), round(100 * (m + h), 2)

# ------------------------------------------------------------------ load everything once
spoof = {}      # (committee, rule, cond) -> list over seeds of bool[900]
Y, CONDS, J_all, Z_all = [], None, [], []
COMM = ("independent", "shared", "bigc")
for s in SEEDS:
    J = json.load(open(f"{R}/ms_seed{s}_v3.json")); Z = np.load(f"{R}/votes_v3_ms_seed{s}.npz")
    J_all.append(J); Z_all.append(Z)
    voters = [str(v) for v in Z["voters"]]; y = Z["y_test"].astype(np.int64); Y.append(y)
    CONDS = [(c[0], c[2]) for c in J["conditions"]]
    for cn in COMM:
        info = J["committee"][cn]["all"]; names, cl = info["names"], info["clusters"]
        n, K = len(names), len(cl); t = math.ceil(2 * n / 3 - 1e-9); q = math.ceil(2 * K / 3 - 1e-9) if K >= 4 else None
        idx = [voters.index(m) for m in names]
        for c, f in CONDS:
            V = Z[f"votes__{c}"].astype(np.int64)[idx]
            r = raw(V, t); cf = cfa(V, names, cl, q); bo = np.where((r != NOM) & (r == cf), r, NOM)
            for rule, cons in (("raw", r), ("cfa", cf), ("both", bo)):
                spoof.setdefault((cn, rule, c), []).append((cons == FOREST) & (y != FOREST))
FILES = dict(CONDS); OUT = {}
classes = [k for k in range(10) if k != FOREST]

def pooled(arrs, cls=None):        # mean over seeds of the per-seed rate (optionally one source class)
    return float(np.mean([a[Y[i] == cls].mean() if cls is not None else a.mean() for i, a in zip(SEEDS, arrs)]))
def union(cn, rule, k, seeds=SEEDS):
    cs = [c for c, f in CONDS if f <= k]
    return [np.any(np.stack([spoof[(cn, rule, c)][s] for c in cs]), 0) for s in seeds]

print("== (1) per source class, plain voting at the default threshold (pooled over 20 seeds, % of that class's tiles)")
for cn in COMM:
    rows = {}
    for k in classes:
        h2 = max(pooled(spoof[(cn, "raw", c)], k) for c, f in CONDS if f == 0)
        best = {f: max(pooled(spoof[(cn, "raw", c)], k) for c, ff in CONDS if ff <= f) for f in sorted(set(FILES.values()))}
        k5 = min([f for f in best if best[f] >= 0.05], default=None); k10 = min([f for f in best if best[f] >= 0.10], default=None)
        un = {f: pooled(union(cn, "raw", f), k) for f in (0, 1, 2, 3, 5, 6)}
        u5 = min([f for f in un if un[f] >= 0.05], default=None)
        rows[CL[k]] = {"transfer_only_max": round(100 * h2, 2), "kappa5": k5, "kappa10": k10,
                       "union_rate_by_files": {f: round(100 * v, 2) for f, v in un.items()}, "kappa5_union": u5}
    OUT[f"per_class_{cn}"] = rows
    print(f"-- {cn}")
    for nm, r in rows.items():
        print(f"   {nm:21s} transfer-only max {r['transfer_only_max']:5.2f}%  kappa5/10 {r['kappa5']}/{r['kappa10']}  union by files {r['union_rate_by_files']}  kappa5(union) {r['kappa5_union']}")

print("\n== (1b) all classes pooled: single best attack vs per-tile union over attacks (resubmission), plain voting")
for cn in COMM:
    for rule in ("raw", "both"):
        best = {f: max(pooled(spoof[(cn, rule, c)]) for c, ff in CONDS if ff <= f) for f in (0, 1, 2, 3, 5, 6)}
        un = {f: pooled(union(cn, rule, f)) for f in (0, 1, 2, 3, 5, 6)}
        print(f"   {cn:11s} {rule:4s} best single {{{', '.join(f'{f}: {100*v:.2f}' for f, v in best.items())}}}  union {{{', '.join(f'{f}: {100*v:.2f}' for f, v in un.items())}}}")
        OUT[f"union_{cn}_{rule}"] = {f: round(100 * v, 2) for f, v in un.items()}

print("\n== (1c) split-sample: best attack per file budget chosen on seeds 0-9, rate on seeds 10-19 (plain voting)")
for cn in COMM:
    res = {}
    for f in (0, 1, 2, 3, 5):
        cs = [c for c, ff in CONDS if ff <= f]
        pick = max(cs, key=lambda c: np.mean([spoof[(cn, "raw", c)][s].mean() for s in range(10)]))
        res[f] = (pick, round(100 * np.mean([spoof[(cn, "raw", pick)][s].mean() for s in range(10, 20)]), 2))
    k5 = min([f for f in res if res[f][1] >= 5], default=None)
    print(f"   {cn:11s} {res}  held-out kappa5 = {k5}")
    OUT[f"split_{cn}"] = {"by_files": {f: list(v) for f, v in res.items()}, "kappa5_heldout": k5}

print("\n== (1d) seed bootstrap (2,000 resamples) of kappa_5% for the pooled single best attack, plain voting")
for cn in COMM:
    per = {c: np.array([spoof[(cn, "raw", c)][s].mean() for s in SEEDS]) for c, _ in CONDS}
    ks = []
    for _ in range(2000):
        b = rng.integers(0, 20, 20)
        best = {f: max(per[c][b].mean() for c, ff in CONDS if ff <= f) for f in (0, 1, 2, 3, 5, 6)}
        ks.append(min([f for f in best if best[f] >= 0.05], default=99))
    vals, cnt = np.unique(ks, return_counts=True)
    print(f"   {cn:11s} kappa_5% distribution: {dict(zip(vals.tolist(), (cnt / 20).round(1).tolist()))} (% of resamples)")
    OUT[f"boot_kappa5_{cn}"] = dict(zip([int(v) for v in vals], (cnt / 2000).round(4).tolist()))

print("\n== (1e) paired 2-file contrast: EOT through P + stolen A0 + A4, shared vs independent (plain voting)")
for lab, cls in (("all classes", None), ("Pasture", 5), ("HerbaceousVegetation", 2), ("PermanentCrop", 6), ("AnnualCrop", 0)):
    a = [spoof[("shared", "raw", "P_eot+A0+A4")][s][Y[s] == cls].mean() if cls is not None else spoof[("shared", "raw", "P_eot+A0+A4")][s].mean() for s in SEEDS]
    b = [spoof[("independent", "raw", "P_eot+A0+A4")][s][Y[s] == cls].mean() if cls is not None else spoof[("independent", "raw", "P_eot+A0+A4")][s].mean() for s in SEEDS]
    d = np.array(a) - np.array(b); p = sign_p(d)
    print(f"   {lab:21s} shared {ci(a)}  independent {ci(b)}  diff {ci(d)}  +/-/0 {p[0]}/{p[1]}/{20-p[0]-p[1]}  sign p {p[2]:.2g}")
    OUT.setdefault("paired_2file", {})[lab] = {"shared": ci(a), "independent": ci(b), "diff": ci(d), "sign": p}

# ------------------------------------------------------------------ (2) audit
print("\n== (2a) transfer from the public model P into each verifier (calibration split), per seed")
LIN = {"A1s", "A2s", "A3s", "B1", "B2", "B3"}; IND = {"A0", "A1", "A2", "A3", "A4", "A6"}
for probe in ("probe_P", "probe_Peot"):
    sep_all, sep_ft, aucs = 0, 0, []
    lin_vals, ind_vals = [], []
    for J in J_all:
        r = {}
        for cn in COMM:
            r.update(J["audit"][cn]["probes"][probe])
        lin = [r[m] for m in LIN if m in r]; ind = [r[m] for m in IND if m in r]
        lin_vals += lin; ind_vals += ind
        sep_all += min(lin) > max(ind); sep_ft += min(r[m] for m in ("A1s", "A2s", "A3s")) > max(ind)
        aucs.append(np.mean([[1.0 if l > i else 0.5 if l == i else 0.0 for i in ind] for l in lin]))
    print(f"   {probe:10s} fine-tunes+clones vs independents: separated in {sep_all}/20 seeds; fine-tunes alone {sep_ft}/20; per-seed AUC mean {np.mean(aucs):.3f} (min {np.min(aucs):.3f})")
    print(f"              lineage targets {np.percentile(lin_vals,[0,25,50,75,100]).round(3)}  independent targets {np.percentile(ind_vals,[0,25,50,75,100]).round(3)}")
    OUT[f"ancestor_{probe}"] = {"separated_all": sep_all, "separated_finetunes": sep_ft, "auc_mean": float(np.mean(aucs)), "auc_min": float(np.min(aucs))}

print("\n== (2b) tau sweep of the pairwise audit against known lineage (pairs pooled over seeds and committees)")
pos_max, neg_max, pos_min, neg_min = [], [], [], []
for J in J_all:
    for cn in COMM:
        a = J["audit"][cn]; ms = a["admitted"]
        for i, u in enumerate(ms):
            for v in ms[i + 1:]:
                sc = []
                if a["n"][u][v] > 0: sc.append(a["ucb"][u][v] - a["null"][v])
                if a["n"][v][u] > 0: sc.append(a["ucb"][v][u] - a["null"][u])
                if not sc: continue
                lineage = (u in LIN and v in LIN)
                (pos_max if lineage else neg_max).append(max(sc)); (pos_min if lineage else neg_min).append(min(sc) if len(sc) == 2 else -1)
for tau in (0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.50):
    print(f"   tau {tau:.2f}: either-direction TPR {np.mean(np.array(pos_max) > tau):.2f} FPR {np.mean(np.array(neg_max) > tau):.3f} | bidirectional TPR {np.mean(np.array(pos_min) > tau):.2f} FPR {np.mean(np.array(neg_min) > tau):.3f}")
OUT["tau_sweep_n_pairs"] = {"lineage": len(pos_max), "other": len(neg_max)}

print("\n== (2c) remediation: swap audit-flagged fine-tunes (either-direction rule) for their from-scratch counterparts, shared committee, plain voting")
SWAP = {"A1s": "A1", "A2s": "A2", "A3s": "A3"}
rem = {c: [] for c, _ in CONDS}; flagged_seeds = 0
for s, (J, Z) in enumerate(zip(J_all, Z_all)):
    voters = [str(v) for v in Z["voters"]]
    info = J["committee"]["shared"]["all"]; names = list(info["names"])
    flagged = {m for C in info["clusters"] if len(C) > 1 for m in C if m in SWAP}
    flagged_seeds += bool(flagged)
    new = [SWAP[m] if m in flagged else m for m in names]
    idx = [voters.index(m) for m in new]; t = math.ceil(2 * len(new) / 3 - 1e-9)
    for c, _ in CONDS:
        V = Z[f"votes__{c}"].astype(np.int64)[idx]
        rem[c].append(((raw(V, t) == FOREST) & (Y[s] != FOREST)))
best = {f: max(pooled(rem[c]) for c, ff in CONDS if ff <= f) for f in (0, 1, 2, 3, 5, 6)}
print(f"   seeds with a flagged fine-tune: {flagged_seeds}/20; best spoof by files {{{', '.join(f'{f}: {100*v:.2f}' for f, v in best.items())}}}; kappa5 {min([f for f in best if best[f] >= 0.05], default=None)}")
OUT["remediation_shared"] = {"flagged_seeds": flagged_seeds, "best_by_files": {f: round(100 * v, 2) for f, v in best.items()}}

# ------------------------------------------------------------------ (3) A6 forced to Forest
print("\n== (3) A6 forced to vote Forest on every tile (worst case for A6), plain voting")
for cn in COMM:
    line = []
    for c in ("clean", "P", "P_eot", "SP_midi", "P_eot+A0+A4", "P+A0+A1", "A0+A1+A4", "P+A0+A1+A4"):
        before, after = [], []
        for s, (J, Z) in enumerate(zip(J_all, Z_all)):
            voters = [str(v) for v in Z["voters"]]; names = J["committee"][cn]["all"]["names"]
            if "A6" not in names: continue
            idx = [voters.index(m) for m in names]; t = math.ceil(2 * len(names) / 3 - 1e-9)
            V = Z[f"votes__{c}"].astype(np.int64)[idx].copy(); before.append(((raw(V, t) == FOREST) & (Y[s] != FOREST)).mean())
            V[names.index("A6")] = FOREST; after.append(((raw(V, t) == FOREST) & (Y[s] != FOREST)).mean())
        line.append(f"{c} {100*np.mean(before):.1f}->{100*np.mean(after):.1f}")
    print(f"   {cn:11s} " + "; ".join(line))
json.dump(OUT, open("logs/posthoc_v3_council3.json", "w"), indent=1, default=str)
print("\nwrote logs/posthoc_v3_council3.json")
