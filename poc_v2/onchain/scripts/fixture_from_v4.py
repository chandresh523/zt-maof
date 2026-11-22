#!/usr/bin/env python3
"""Build an on-chain end-to-end fixture from one v4 seed's real committee outputs.

    python3 scripts/fixture_from_v4.py --json ../results_v4/seed21_v4.json \
        --npz ../results_v4/votes_v4_seed21.npz --out test/fixtures/committee_outputs_v4.json

Takes 3 clean test tiles per class.  Class and signers come from the full7 committee's real votes
(A7 from its radar prediction), the quantity from the seed's regressor, the clusters and t* from the
seed's audit, the G5 bands from the seed's ceilings.  Scenes and certified radii are synthetic
(EuroSAT carries no scene ids), so G3 and G4 pass by construction.  'expect' follows the contract's
gate order (G5, then G2: threshold, clusters)."""
import argparse
import json
import math

import numpy as np

CLASSES = ["AnnualCrop", "Forest", "HerbaceousVegetation", "Highway", "Industrial",
           "Pasture", "PermanentCrop", "Residential", "River", "SeaLake"]
MODELS = {"A1": "ResNet-50, ImageNet-1k, 13-band", "A2": "DenseNet-121, ImageNet-1k, 13-band",
          "A3": "EfficientNet-B0, ImageNet-1k, 13-band", "A4": "ViT-B/16, ImageNet-21k, 13-band",
          "A5": "MobileNetV3-Small, scratch", "A6": "spectral-index forest", "A7": "Sentinel-1 CNN, scratch",
          "A1t": "ResNet-50, scratch", "A2t": "DenseNet-121, scratch", "A3t": "EfficientNet-B0, scratch"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--npz", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-class", type=int, default=3)
    a = ap.parse_args()
    J = json.load(open(a.json))
    Z = np.load(a.npz, allow_pickle=False)
    I = J["committees"]["full7"]
    names, clusters, t_star, K = I["names"], I["clusters"], int(I["t_star"]), int(I["K"])
    if K < 4:
        raise SystemExit("full7 is halted in this seed (K < 4): the contract would revert every submit")
    rows = [str(r) for r in Z["rows"]]
    V = Z["clean_test_all"].astype(int)
    a7 = Z["a7_test_all"].astype(int)
    y = Z["y_test_all"].astype(int)
    q = Z["q_test_all"]
    ceil = np.asarray(Z["ceiling"])
    vid = {m: i for i, m in enumerate(names)}
    n = len(names)
    raw_quorum = max(t_star, math.ceil(2 * n / 3 - 1e-9))
    cl_quorum = math.ceil(2 * K / 3 - 1e-9)
    rng = np.random.default_rng(0)
    pick = sorted(int(i) for c in range(10) for i in rng.choice(np.flatnonzero(y == c), a.per_class, replace=False))
    scene = "SYNTHETIC-PASS-v4-seed%d" % J["seed"]
    tiles = []
    for t in pick:
        votes = {m: (int(a7[t]) if m == "A7" else int(V[rows.index(m), t])) for m in names}
        labs, cnt = np.unique(list(votes.values()), return_counts=True)
        lab = int(labs[np.argmax(cnt)])
        agree = sorted(vid[m] for m, v in votes.items() if v == lab)
        qty = int(round(float(q[t])))
        hi = max(1, int(round(float(ceil[lab]))))
        cvotes = sum(1 for c in clusters if 2 * sum(votes[m] == lab for m in c) > len(c))
        if qty < 1 or qty > hi:                          # the contract needs floor >= 1 when a band is set
            expect = "QuantityOutOfBand"
        elif len(agree) < raw_quorum:
            expect = "BelowThreshold"
        elif cvotes < cl_quorum:
            expect = "TooFewClusters"
        else:
            expect = "mint"
        tiles.append({"tile": f"seed{J['seed']}_test{t}_{CLASSES[y[t]]}", "trueClass": CLASSES[y[t]],
                      "classId": lab, "quantityTco2e": qty, "agree": agree, "scene": scene,
                      "epoch": int(J["seed"]), "certifiedRadiusL2": 0.47, "expect": expect})
    fx = {"description": f"Real committee outputs of v4 seed {J['seed']} (full7, clean test tiles): class and "
                         "signers from the verifiers' votes, quantity from the regressor, clusters and t* from the "
                         "audit, G5 bands from the seed's ceilings. Scenes and radii are synthetic.",
          "verifiers": [{"id": vid[m], "name": m, "model": MODELS.get(m, m), "keySeed": f"zt-maof/v4/seed{J['seed']}/{m}"}
                        for m in names],
          "clusters": clusters, "tStar": t_star, "minRadius": 0.25, "maxAgeDays": 5,
          "classes": {c: i for i, c in enumerate(CLASSES)},
          "bands": {c: [1, max(1, int(round(float(ceil[i]))))] for i, c in enumerate(CLASSES)},
          "scenes": [{"scene": scene, "ageHours": 24}], "tiles": tiles}
    json.dump(fx, open(a.out, "w"), indent=1)
    exp = {}
    for t in tiles:
        exp[t["expect"]] = exp.get(t["expect"], 0) + 1
    print(f"wrote {a.out}: {len(tiles)} tiles, n = {n}, K = {K}, t* = {t_star}; expected outcomes {exp}")


if __name__ == "__main__":
    main()
