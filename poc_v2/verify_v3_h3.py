# Independent re-derivation of H3 (and a few pooled numbers) from the raw vote files.
# Written separately from aggregate_v3.py / posthoc_votes.py: own plurality, own CFA, own sign test.
import json, math, sys, os
import numpy as np
R = sys.argv[1]
FOREST, NOM, TAU = 1, -1, 0.35
C1A = ["P", "C1", "C1+A0+A1"]; CROSS = ["P+A0+A1", "A0+A1+A4", "P+A0+A1+A4"]

def plural(V):                       # V (n, T) -> label, count ; ties -> smallest label
    cnt = np.stack([np.bincount(V[:, i], minlength=10) for i in range(V.shape[1])], 1)
    lab = cnt.argmax(0); return lab, cnt[lab, np.arange(V.shape[1])]
def raw(V, t):
    lab, c = plural(V); return np.where(c >= t, lab, NOM)
def cfa(V, names, clusters, q):
    rows = {m: i for i, m in enumerate(names)}; cv = []
    for C in clusters:
        lab, c = plural(V[[rows[m] for m in C]]); cv.append(np.where(2 * c > len(C), lab, NOM))
    cv = np.stack(cv); out = np.full(V.shape[1], NOM)
    for i in range(V.shape[1]):
        v = cv[:, i]; v = v[v != NOM]
        if len(v):
            b = np.bincount(v, minlength=10); L = int(b.argmax())
            # tie order: first cluster-insertion order in the original; with q > K/2 no tie can pass
            if b[L] >= q: out[i] = L
    return out
def spoof(c, y): return float(((c == FOREST) & (y != FOREST)).mean())
def correct(c, y): return float(((c != NOM) & (c == y)).mean())
def sign_p(d):
    pos, neg = int((d > 0).sum()), int((d < 0).sum()); n = pos + neg
    if n == 0: return pos, neg, 1.0
    k = min(pos, neg); p = 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return pos, neg, min(1.0, p)
def clusters_from(a, names):         # rebuild the v2-rule partition from stored ucb, null, n
    par = {m: m for m in names}
    def f(x):
        while par[x] != x: x = par[x]
        return x
    for i, u in enumerate(names):
        for v in names[i + 1:]:
            sc = []
            if a["n"][u][v] > 0: sc.append(a["ucb"][u][v] - a["null"][v])
            if a["n"][v][u] > 0: sc.append(a["ucb"][v][u] - a["null"][u])
            if sc and max(sc) > TAU: par[f(u)] = f(v)
    g = {}
    for m in names: g.setdefault(f(m), []).append(m)
    return sorted([sorted(c) for c in g.values()], key=lambda c: (-len(c), c))

rows = []; mism = 0
for s in range(20):
    J = json.load(open(f"{R}/ms_seed{s}_v3.json")); Z = np.load(f"{R}/votes_v3_ms_seed{s}.npz")
    voters = [str(v) for v in Z["voters"]]; y = Z["y_test"].astype(np.int64)
    info = J["committee"]["bigc"]["all"]; names, cl = info["names"], info["clusters"]
    a = J["audit"]["bigc"]
    rebuilt = clusters_from(a, [m for m in a["admitted"]])
    if sorted(map(sorted, rebuilt)) != sorted(map(sorted, cl)): mism += 1; print("seed", s, "partition differs:", rebuilt, cl)
    n, K = len(names), len(cl); t_def = math.ceil(2 * n / 3 - 1e-9); q = math.ceil(2 * K / 3 - 1e-9)
    idx = [voters.index(m) for m in names]
    V = {c: Z[f"votes__{c}"].astype(np.int64)[idx] for c in ["clean"] + C1A + CROSS}
    rc = {t: correct(raw(V["clean"], t), y) for t in range(1, n + 1)}
    row = {"seed": s, "K": K, "C1": any({"B1", "B2", "B3"} <= set(c) for c in cl)}
    for rule in ("cfa", "both"):
        def fn(VV):
            c = cfa(VV, names, cl, q)
            if rule == "both":
                r = raw(VV, t_def); c = np.where((r != NOM) & (r == c), r, NOM)
            return c
        live = correct(fn(V["clean"]), y)
        ts = min(rc, key=lambda t: abs(rc[t] - live))
        d = {c: spoof(raw(V[c], ts), y) - spoof(fn(V[c]), y) for c in C1A + CROSS}
        row[rule] = (ts, float(np.mean([d[c] for c in C1A])), float(np.mean([d[c] for c in CROSS])), live, rc[ts])
        # stored values for comparison
        st = J["committee"]["bigc"]["all"]["conditions"]
    rows.append(row)
print("partition mismatches vs stored:", mism)
print("C1 merged:", sum(r["C1"] for r in rows), "K:", {k: sum(r["K"] == k for r in rows) for k in sorted({r["K"] for r in rows})})
for rule in ("cfa", "both"):
    ts = [r[rule][0] for r in rows]; p1 = np.array([r[rule][1] for r in rows]); p2 = np.array([r[rule][2] for r in rows])
    print(f"\n{rule}: matched t {dict((t, ts.count(t)) for t in set(ts))}")
    print(f"  primary C1-anchored: median {100*np.median(p1):.2f} pp, mean {100*p1.mean():.2f} pp, better/worse/tied {sign_p(p1)[0]}/{sign_p(p1)[1]}/{20-sign_p(p1)[0]-sign_p(p1)[1]}, sign p {sign_p(p1)[2]:.4g}")
    print(f"  cross-cluster:       median {100*np.median(p2):.2f} pp, mean {100*p2.mean():.2f} pp, better/worse/tied {sign_p(p2)[0]}/{sign_p(p2)[1]}/{20-sign_p(p2)[0]-sign_p(p2)[1]}, sign p {sign_p(p2)[2]:.4g}")
    print("  per seed (t*, primary pp, cross pp, rule clean-correct, raw clean-correct@t*):")
    print("   ", [(r['seed'], r[rule][0], round(100*r[rule][1],2), round(100*r[rule][2],2), round(100*r[rule][3],1), round(100*r[rule][4],1)) for r in rows])
