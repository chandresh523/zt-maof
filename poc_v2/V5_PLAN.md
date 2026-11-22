# PoC v5 plan: is the v4 attack strong enough? (exploratory)

- **Written:** 10 Oct 2026, about 17:00 IST.
- **Revised:** 17:18 IST (file time), before any v5 run. No v5 output existed at either time. (This line first said "about 17:50 IST"; corrected at 17:56 IST from the file's modification time.)
- **Revised again (v5.1):** about 22:55 IST, after the first Kaggle run hung for more than 4 h 45 min without writing any output. No v5 result existed. See the second revision note.
- **Status:** v5 is post hoc and exploratory. Every pre-registered v4 result stands as reported, and no v4 number is replaced.

**Revision note.** The first version ran seven zero-file attacks and three committees' coalitions on 200 tiles, for eight seeds. The v4 Kaggle logs show what that costs: training takes 11–12 minutes per seed, and the four-model transfer ensemble costs about 4.8 ms per tile per step on a T4.

At those rates the first design needed about 65 minutes per seed, not the 17 assumed. With its 60-minute start limit it would have finished only two seeds.

This version keeps the attacks the decision rules use, so each seed takes about 29 minutes. The six seeds finish in about 95 minutes, setup included.

**Second revision note (v5.1).** The first Kaggle run used Save & Run All, which hides the log, and it ran for more than 4 h 45 min without writing anything. Its 130-minute stop covered only the seeds, not the package install or the test run before them. So the hang was in one of those two steps, or in the Kaggle environment.

A test of the unchanged `v5_check.py` on real data and real pretrained weights finished in 78 s (CPU, 4 tiles per class, 3% of the epochs, 2% of the steps). The attack code itself does not hang.

v5.1 changes only how the run is driven and where files go:

- One watchdog stops everything at 150 min, setup included. The install has a 25-minute limit and the test run 15.
- Every log line appears in the notebook as it is written, with a status line every 2 minutes. The notebook runs interactively.
- Model weights go to /tmp. Partial results are saved after parts A and B and zipped every 2 minutes.
- No new seed starts after 90 min (was 75), and everything stops at 150 (was 130).

Attacks, losses, tiles, seeds, committees and decision rules are unchanged.

## Why

Council 4 (9 Oct) found that the v4 attack may be too weak to measure the attacker's price:

- **The ViT barely moved.** Targeted CE PGD-100 moved A4 (ViT-B/16) on 2–6% of tiles, in every seed and on every device.
- **A2t resisted too.** The same attack moved A2t (DenseNet-121 from scratch) on 19–39% of tiles.
- **The ε sweep was not monotone.**
- **The transfer attacks used cross-entropy.** Cross-entropy transfers poorly for targeted attacks (Zhao et al., 2021).
- **Mac and cloud seeds disagree.** Zero-file transfer on Pasture, full7, was 5.6% on the five Apple seeds (20–24). On the fifteen CUDA seeds it was 2.0%, less than half.

## What runs

- **Notebook.** `kaggle_v5.ipynb` runs `v5_runner.py`, which runs `v5_check.py` on Kaggle (two T4s), in an interactive session.
- **Seed split.** GPU0 runs seeds 20, 22, 24. GPU1 runs 21, 23, 25.
- **Time limits.** No new seed starts after 90 min, and everything stops at 150 min. The analysis uses every seed whose complete v5 result file exists at the end; partial files are reported separately.
- **Models.** Every v4 model is re-trained with the pre-registered recipes (`run_v4.build_models`, CUDA). S, S7 and R are the exception: v5 does not use them, so untrained placeholders stand in.
- **Fixed from v4.** For each seed, `v5_committees.json` supplies the committees (members, clusters, $t^*$) and v4's greedy coalitions, taken from the v4 result files. Every rule is the one v4 applied to that seed.
- **Code check.** The v4 code runs unchanged; the runner checks it against `PREREGISTRATION_v4.sha256`.

## Files (SHA-256)

v5.1 (current):

```
117cb7d7845f6c1792a6b16dd9cf38cd001e57865ce609f81a936e52efd44ee8  v5_check.py
a6b35645acf2a7e604c04b71ea55bd903ad0f719d798a65358d42bcacb266a0c  v5_runner.py
4d24d72701c2a7ffbd411d49df198b83bc265a42e3d5111955f606041f3ed912  v5_committees.json
```

v5.0 (superseded; it never produced output):

```
3206d75a388f8dac9d05b1a406c147abcdf97fb02814647201267eded967b276  v5_check.py
67aeaf3e1c4b73844e3939570d92d6633905948b1607c586c624716e2ac8d729  v5_runner.py
```

The notebook checks these hashes before it runs anything. The runner writes the hashes it saw to `v5_hashes.txt`.

## Measurements (per seed)

**A. Zero-file transfer.** Run on the 100 Pasture test tiles, at $\epsilon = 8/255$, targeted to Forest.

| Attack | Ensemble and loss | Steps |
|---|---|---|
| `T:P_ens_midi` | v4 protocol | 50 |
| `L300:P_ens_midi` | same ensemble, logit loss | 300 |
| `M300:P_ens_midi` | same ensemble, margin loss | 300 |

Each attack records the votes of every verifier and the fake mints under the deployed rule, for full7, twin7, remediated7 and full6.

**B. White-box check.** Run on A4 and A2t, with A1 and A2 as controls, using 30 + 30 non-forest calibration tiles (Pasture, HerbaceousVegetation). It records:
- input-gradient statistics;
- targeted CE PGD-100 (the v4 audit attack);
- targeted margin PGD-200, with step decay and two restarts;
- untargeted CE PGD-100;
- an ε ladder at 32/255 and 64/255 (margin PGD-100).

**C. Coalitions.** v4's greedy coalitions for full7 and remediated7, re-attacked on the 100 Pasture tiles of A with margin PGD-100 and step decay. Each coalition keeps v4's free EOT group over P1–P4.

## Decision rules

All rates are pooled over the finished seeds, with counts summed.

**D1 (A4 instrument).** D1 fires if either of these holds:
- A4's targeted success at $8/255$, under margin PGD-200 with two restarts, beats CE PGD-100 by at least 30 pp.
- A4's success at $64/255$ is below 90%.

If D1 fires:
- A4's low v4 white-box rate is an attack artifact.
- Every v4 $k^*$ is a loose upper bound on the attacker's price.
- H8 is reported as holding under the pre-registered attack.

**D2 (D1 does not fire).** A4 resists targeted attacks at $8/255$ while its gradients work. The paper reports this in one sentence and a supplement row.

**Scope of D1/D2.** The same rule applies to A2t. If the controls A1 and A2 fall below 90% under margin at $8/255$, the check is inconclusive.

**D3 (transfer).** The stronger transfer rate is the larger of the pooled full7 Pasture fake-mint rates under `L300:P_ens_midi` and `M300:P_ens_midi`.
- **If both conditions hold:** the rate is at least 2× the `T:P_ens_midi` rate on the same models and tiles, and at least 5%. Then the claim "transfer alone stays below 5% on Pasture" is limited to the pre-registered CE attack, and the paper reports the stronger rate.
- **Otherwise:** the claim survives the stronger transfer attacks.

Also pre-specified, as descriptive results: the ancestry contrast under the stronger attack, full7 minus twin7 and full7 minus remediated7, on Pasture, pooled and with per-seed signs.

**D4 (platform).** For seeds 20–24, compare the CUDA re-run with the Apple runs, using pooled full7 Pasture under `T:P_ens_midi` (v4 protocol) on the same seeds.

| Re-run result vs Apple runs | Reading |
|---|---|
| At least 2.0 pp lower | Backend effect |
| Within 1.0 pp | Seed-block effect |
| Anything else | Unresolved |

Seed 25 first ran on Colab CUDA. Its re-run difference gives a CUDA-to-CUDA noise reference.

**D5 (H8 under a stronger attack).** Compute the pooled Pasture $k^*$ (smallest $k$ reaching 5%) for full7 and remediated7, from the margin coalitions. At $k = 0$, use the better of `L300` and `M300`.
- **If** remediated7's $k^*$ is at least full7's $k^* + 1$: H8's direction survives a stronger attack.
- **Otherwise:** H8 holds only under the pre-registered attack.

## Reporting

- Every v5 number is labelled exploratory (post hoc).
- The analysis script reads the v5 and v4 result files and applies D1–D5 as written here.
