# EXPLORATORY, post hoc (not in PREREGISTRATION_v3.md). Written 6 Oct 2026 after the v3 verdict was known.
# EXPLORATORY (post hoc, not pre-registered): compare CFA-BFT with plain voting interpolated between
# thresholds t and t+1 so that clean correct-mint rates match exactly (a randomized quorum).
import json, math, sys, numpy as np
sys.argv = [sys.argv[0], sys.argv[1]]
exec(open(sys.argv[0].replace('posthoc_v3_frontier.py', 'verify_v3_h3.py')).read().split("rows = []; mism = 0")[0])
R = sys.argv[1]
out = {"cfa": [], "both": []}
for s in range(20):
    J = json.load(open(f"{R}/ms_seed{s}_v3.json")); Z = np.load(f"{R}/votes_v3_ms_seed{s}.npz")
    voters = [str(v) for v in Z["voters"]]; y = Z["y_test"].astype(np.int64)
    info = J["committee"]["bigc"]["all"]; names, cl = info["names"], info["clusters"]
    n, K = len(names), len(cl); t_def = math.ceil(2 * n / 3 - 1e-9); q = math.ceil(2 * K / 3 - 1e-9)
    idx = [voters.index(m) for m in names]
    V = {c: Z[f"votes__{c}"].astype(np.int64)[idx] for c in ["clean"] + C1A + CROSS}
    rc = {t: correct(raw(V["clean"], t), y) for t in range(1, n + 1)}
    rs = {c: {t: spoof(raw(V[c], t), y) for t in range(1, n + 1)} for c in C1A + CROSS}
    for rule in ("cfa", "both"):
        def fn(VV):
            c = cfa(VV, names, cl, q)
            if rule == "both":
                r = raw(VV, t_def); c = np.where((r != NOM) & (r == c), r, NOM)
            return c
        live = correct(fn(V["clean"]), y)
        # bracket: largest t with rc[t] >= live, and t+1 with rc[t+1] <= live
        hi = max([t for t in rc if rc[t] >= live], default=1); lo = min(hi + 1, n)
        w = 0.0 if rc[hi] == rc[lo] else (live - rc[lo]) / (rc[hi] - rc[lo])   # weight on the looser threshold hi
        d = {c: (w * rs[c][hi] + (1 - w) * rs[c][lo]) - spoof(fn(V[c]), y) for c in C1A + CROSS}
        out[rule].append((s, hi, lo, round(w, 3), np.mean([d[c] for c in C1A]), np.mean([d[c] for c in CROSS]),
                          {c: round(100 * d[c], 2) for c in C1A + CROSS}))
for rule in out:
    p1 = np.array([x[4] for x in out[rule]]); p2 = np.array([x[5] for x in out[rule]])
    print(f"{rule}: bracket (looser,stricter) {sorted(set((x[1], x[2]) for x in out[rule]))}, weight on looser: median {np.median([x[3] for x in out[rule]]):.2f}")
    print(f"  C1-anchored  exact-liveness delta: median {100*np.median(p1):.2f} pp, mean {100*p1.mean():.2f}, +/-/0 {sign_p(p1)[0]}/{sign_p(p1)[1]}/{20-sign_p(p1)[0]-sign_p(p1)[1]}, sign p {sign_p(p1)[2]:.3g}")
    print(f"  cross-cluster exact-liveness delta: median {100*np.median(p2):.2f} pp, mean {100*p2.mean():.2f}, +/-/0 {sign_p(p2)[0]}/{sign_p(p2)[1]}/{20-sign_p(p2)[0]-sign_p(p2)[1]}, sign p {sign_p(p2)[2]:.3g}")
    allc = {c: np.array([x[6][c] for x in out[rule]]) for c in C1A + CROSS}
    print("  per attack median pp:", {c: round(float(np.median(v)), 2) for c, v in allc.items()})
