"""
verify_pooled.py -- independent check of results/results.json.

Recomputes the headline numbers straight from results/ms_seed*.json with
plain loops (no code shared with aggregate.py) and checks per-seed internal
consistency.  Exit code 0 only if every check passes.
"""
from __future__ import annotations

import glob
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EPS = 8.0 / 255.0
fails = []


def check(cond, msg):
    if not cond:
        fails.append(msg)


def close(a, b, tol=1e-9):
    return (a is None and b is None) or (a is not None and b is not None and abs(a - b) <= tol)


def main():
    files = sorted(f for f in glob.glob(os.path.join(HERE, "results", "ms_seed*.json"))
                   if "_fast" not in f and "splits_" not in os.path.basename(f))
    runs = [json.load(open(f)) for f in files]
    runs = [r for r in runs if r.get("schema") == "zt-maof-poc-v2/2"]
    R = json.load(open(os.path.join(HERE, "results", "results.json")))
    check(sorted(R["seeds"]) == sorted(r["seed"] for r in runs), "seed list mismatch")
    n_checks = 0

    for r in runs:
        s = r["seed"]
        # perturbation budget
        for k, v in r["perturbation"].items():
            check(v["linf_max"] <= EPS + 1e-6, f"seed {s}: {k} L_inf {v['linf_max']} > 8/255")
            n_checks += 1
        for arm, A in r["arms"].items():
            adm = A["admitted"]
            for key in ("pgd_ucb_all", "pgd_ucb_cnn"):
                P = A["audit"]["partitions"][key]
                flat = [m for c in P["clusters"] for m in c]
                scope = adm if key.endswith("all") else [m for m in adm if m != "A6"]
                check(sorted(flat) == sorted(scope), f"seed {s} {arm} {key}: clusters do not partition admitted agents")
                check(P["K"] == len(P["clusters"]) and P["halt"] == (P["K"] < 4), f"seed {s} {arm} {key}: K/halt inconsistent")
                n_checks += 2
            for comm, key in (("all6", "pgd_ucb_all"), ("cnn5", "pgd_ucb_cnn")):
                C = A["committee"][comm]
                check(C["clusters"] == A["audit"]["partitions"][key]["clusters"],
                      f"seed {s} {arm} {comm}: committee clusters != audit partition")
                n_checks += 1
                for cond, E in C["conditions"].items():
                    for proto in ("raw", "cfa_bft"):
                        e = E[proto]
                        check(e["correct"] + e["no_quorum"] + e["wrong_but_agreed"] == e["n"],
                              f"seed {s} {arm} {comm} {cond} {proto}: outcome counts do not sum to n")
                        check(e["forest_spoof_minted"] <= e["wrong_but_agreed"],
                              f"seed {s} {arm} {comm} {cond} {proto}: spoof > wba")
                        n_checks += 2
                    if E["cfa_bft"].get("halted"):
                        check(E["cfa_bft"]["no_quorum"] == E["cfa_bft"]["n"],
                              f"seed {s} {arm} {comm} {cond}: halted but something minted")
                        n_checks += 1

    # pooled means, recomputed
    for arm in R["arms"]:
        for comm in R["arms"][arm]["committee"]:
            for cond, D in R["arms"][arm]["committee"][comm].items():
                for proto in ("raw", "cfa_bft"):
                    vals = [r["arms"][arm]["committee"][comm]["conditions"][cond][proto] for r in runs]
                    m = sum(v["forest_spoof_minted"] / v["n"] for v in vals) / len(vals)
                    check(close(m, D[proto]["spoof_rate"]["mean"]), f"{arm} {comm} {cond} {proto}: spoof mean {m} != {D[proto]['spoof_rate']['mean']}")
                    tot = sum(v["forest_spoof_minted"] for v in vals)
                    check(tot == D[proto]["spoof_total"], f"{arm} {comm} {cond} {proto}: spoof total mismatch")
                    n_checks += 2
                d = [(a["forest_spoof_minted"] - b["forest_spoof_minted"]) / a["n"]
                     for a, b in ((r["arms"][arm]["committee"][comm]["conditions"][cond]["raw"],
                                   r["arms"][arm]["committee"][comm]["conditions"][cond]["cfa_bft"]) for r in runs)]
                check(close(sum(d) / len(d), D["raw_minus_cfa"]["spoof_rate"]["diff"]["mean"]),
                      f"{arm} {comm} {cond}: paired diff mismatch")
                check(sum(x > 0 for x in d) == D["raw_minus_cfa"]["spoof_rate"]["a_gt_b"],
                      f"{arm} {comm} {cond}: win count mismatch")
                n_checks += 2
        # K histogram
        Ks = [r["arms"][arm]["audit"]["partitions"]["pgd_ucb_all"]["K"] for r in runs]
        hist = {}
        for k in Ks:
            hist[str(k)] = hist.get(str(k), 0) + 1
        check(hist == {str(k): v for k, v in R["arms"][arm]["K_all"]["hist"].items()}, f"{arm}: K histogram mismatch")
        n_checks += 1

    # quantity channel
    q = [r["quantity_inflation"] for r in runs]
    red = [1 - x["g5_eq1_band"]["tco2e"] / x["mint_gated_class_invariant_raw"]["tco2e"] for x in q]
    check(close(sum(red) / len(red), R["quantity_inflation"]["g5_eq1_reduction"]["mean"]), "G5 (Eq.1 band) reduction mismatch")
    for x in q:
        check(x["g5_eq1_band"]["tiles"] + x["g5_eq1_band"]["rejected_tiles"] == x["mint_gated_class_invariant_raw"]["tiles"],
              "G5 tiles + rejected != gated tiles")
        n_checks += 1
    n_checks += 1

    # t interval sanity for one headline number
    v = [r["arms"]["shared"]["committee"]["all6"]["conditions"]["joint_all"]["raw"]["forest_spoof_minted"] /
         r["arms"]["shared"]["committee"]["all6"]["conditions"]["joint_all"]["raw"]["n"] for r in runs]
    if len(v) > 1:
        from scipy.stats import t as student_t
        mu = sum(v) / len(v)
        sd = math.sqrt(sum((x - mu) ** 2 for x in v) / (len(v) - 1))
        h = student_t.ppf(0.975, len(v) - 1) * sd / math.sqrt(len(v))
        got = R["arms"]["shared"]["committee"]["all6"]["joint_all"]["raw"]["spoof_rate"]
        check(close(mu - h, got["lo"]) and close(mu + h, got["hi"]), "t interval mismatch (shared all6 joint_all raw)")
        n_checks += 1

    print(f"{n_checks} checks over {len(runs)} seeds; {len(fails)} failed")
    for f in fails[:40]:
        print("FAIL:", f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
