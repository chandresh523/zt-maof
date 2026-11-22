# ZT-MAOF PoC v2: the Correlated-Failure Audit, measured

PoC v2 replaces the single-seed, RGB, untargeted run in `src/simulation/` (kept untouched) with the experiment the revision plan and the council asked for. One code version produces all ten seeds.

## What it measures

1. **Data.** EuroSAT-MS (13 Sentinel-2 bands, 64 x 64 GeoTIFF) from a fixed pool of 1,200 tiles per class (`data/eurosat_ms_pool_manifest.txt`, built by `data/make_pool.py` from `EuroSAT_MS.zip`). Every seed redraws disjoint splits from the pool, per class: train 200, calibration 50, test 100, public 200. So seed-to-seed spread covers both data sampling and model training. Bands are scaled per band to [0, 1] with 1st/99th-percentile limits fitted on the training split only.
2. **Eq. (1) CDI.** CDI = clip(NDVI, 0, 1) x beta(c) + eta, with eta ~ N(0, (kappa beta(c) clip(NDVI,0,1))^2), kappa = 0.10, and CDI truncated to [0, beta(c)] (tC/ha). Stock per tile = CDI x 44/12 x 40.96 ha.
3. **Models.**
   - A0-A4: five CNNs trained from scratch on the training split (same recipes as `src/simulation/consensus.py`). Input transforms (flip, blur, gain) sit inside each model, so an attacker's gradients pass through them.
   - A6: a non-differentiable spectral-index rule agent (random forest on NDVI/NDWI/BSI and band statistics).
   - P: the "public pretrained model", trained on the public split. An attack crafted on P is gray-box against every verifier fine-tuned from it.
   - A1s-A3s: three verifiers fine-tuned from P (head-only with flip, full with blur, partial with gain). They stand in for the paper's shared-backbone cluster C1.
   - S: an attacker surrogate with its own recipe, trained on the public split. Never votes.
   - R: a stand-alone CDI regressor for the scoped quantity-inflation sentence.
4. **Two committees per seed.** `independent` = A0-A4 + A6. `shared` = A0, A1s, A2s, A3s, A4 + A6. Each is evaluated as all six agents (`all6`) and as the five CNNs alone (`cnn5`).
5. **Correlated-Failure Audit** (calibration split), per committee:
   - Targeted-to-Forest PGD-20 (step eps/4) and FGSM at L_inf eps = 8/255, white-box on each CNN in turn, transferred to every other agent.
   - rho_ij = k_ij / n_ij: the share of tiles where A_j also flips to Forest, among tiles where A_i was fooled and A_j was correct on the clean tile.
   - Edge (i, j) iff max(U_ij - rho0_j, U_ji - rho0_i) > tau = 0.35, where U is the one-sided 95% Clopper-Pearson upper bound and rho0 the Forest rate under random-sign noise at the same budget.
   - Clusters are connected components (single linkage, networkx); K is their count. Admission needs balanced accuracy >= 0.60 on calibration. CFA-BFT halts if K < 4.
   - Probe rows: attacks crafted on P and on S, transferred to every agent (reported, never clustered).
   - Coalition audit: one perturbation crafted jointly on one representative of every differentiable cluster.
6. **Committee outcomes** on the non-Forest test tiles under eight conditions: clean; FGSM and PGD-20 from S; PGD-20 through P; white-box on the voter A0; P + A0 jointly; P + A0 + A4 jointly; all committee CNNs jointly (white-box ceiling). Raw ceil(2n/3) quorum vs CFA-BFT (strict-majority cluster votes, ceil(2K/3) clusters).
7. **FMV.** One rule for every attack: mint-gated and attack-attributable against the same tile's clean counterfactual (`fmv.py`).
8. **Quantity channel and G5.** PGD ascent on R at the same budget; over-issuance counted only on tiles the committee would mint with an unchanged class, then again after the G5 class-band gate (Eq. (1) band, and an empirical 1st-99th percentile band).

## Files

| file | role |
|---|---|
| `run_seed.py` | one seed, both committees; writes `results/ms_seed<k>.json`, `splits_ms_seed<k>.json` (exact tiles) and `votes_ms_seed<k>.npz` (every agent's vote on every test tile, per condition, plus coalition votes) |
| `run_queue.sh` | resumable ten-seed queue; trained models are checkpointed in `results/ckpt/`, so a killed seed resumes after training with identical numbers |
| `aggregate.py` | pools the seeds into `results/results.json`: means with t intervals, seed-level paired raw-vs-CFA tests (sign test, Wilcoxon), audit structure and edge frequencies |
| `verify_pooled.py` | recomputes the headline numbers from the seed files with independent code and checks per-seed consistency |
| `posthoc_votes.py` | from the vote files: raw quorum at every threshold, CFA-BFT at every cluster quorum, and every alternative partition of the same shape; separates the cluster effect from the threshold effect |
| `posthoc_extra.py` | from the vote files: the "both quorums" rule (raw AND cluster quorum) on committees and coalition votes |
| `summarize.py` | `results.json` -> `results/SUMMARY.md` tables |

Every number in the paper and every figure comes from `results.json` or `posthoc_votes.json`.

## Run on a Mac (the ten-seed run)

```bash
cd "<your folder>/poc_v2"
caffeinate -i bash run_mac.sh
```

`run_mac.sh` builds `.venv` and unzips the tile pool on the first run (internet needed once), then trains and evaluates all ten seeds offline, choosing how many seeds to run at once from the Mac's RAM and cores (override with `JOBS=1` or `JOBS=2`). It is resumable: run the same command again after any interruption. It ends with `ALL DONE` and writes `results/results.json`, `results/posthoc_votes.json` and `results/SUMMARY.md`. `caffeinate -i` keeps the Mac awake; keep it on power.

`results_cloud/` holds seed 0 as computed in the cloud workspace (Linux, two threads). Rerunning it there reproduced the JSON exactly; the Mac's seed 0 will differ slightly (different floating-point libraries) and serves as a cross-platform check.

## Run manually (macOS or Linux, CPU)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# one seed straight from the original archive (same tiles as the pool):
python run_seed.py --dataset ms --data ../EuroSAT_MS.zip --manifest data/eurosat_ms_pool_manifest.txt --seed 0
# all ten seeds, then pool, check and tabulate:
for s in 0 1 2 3 4 5 6 7 8 9; do python run_seed.py --dataset ms --data ../EuroSAT_MS.zip --manifest data/eurosat_ms_pool_manifest.txt --seed $s; done
python aggregate.py && python verify_pooled.py && python posthoc_votes.py && python posthoc_extra.py && python summarize.py
```

One seed takes about 20-25 minutes on two CPU cores and needs about 3 GB of RAM. Do not run two seeds at once on an 8 GB machine.

## Scope notes

- The PoC has a single operator, so the operator-disjointness rule is not exercised.
- A6 is reached only by transfer; nothing attacks it directly. Its resistance may partly reflect gradient masking, so it is not claimed as robustness.
- The input transforms are public in a deployed oracle. Decorrelation they produce against a transfer attack is not a security property; the joint and coalition attacks, which differentiate through the transforms, are the honest numbers.
- No Sentinel-1 data exists for EuroSAT, so the SAR agent (A7 in the framework) is not part of the PoC.
- P is a small CNN trained on 2,000 public tiles, not an ImageNet-scale backbone. It reproduces the mechanism (shared features, separate heads), not the scale.

## PoC v3 (Council 2): saturated attacks, experiment B, G5 and A6 attacks

`PREREGISTRATION_v3.md` fixes the protocol and tests before any run; `PREREGISTRATION_v3.sha256` locks the code (the runner refuses to start if it changed). Run after v2 (it reuses `.venv`, `data/ms_pool` and the v2 checkpoints in `results/ckpt`):

```bash
cd "<your folder>/poc_v2"
caffeinate -i bash run_v3_mac.sh
```

| file | role |
|---|---|
| `zoo.py` | all models of a seed; reuses v2 checkpoints, trains seeds 10-19 the same way; experiment B's C1 clones |
| `attacks_v3.py` | PGD-100, EOT through public transforms, MI-DI transfer, gate-aware CDI attack, direct A6 attack; Apple-GPU crafting with a CPU self-test |
| `run_v3.py` | one seed: audit of three committees, 15 attacks scored by stolen weight files, G5 bands, A6; resumable by stage |
| `aggregate_v3.py` | pooled tables and the pre-registered tests (H3 primary) -> `results_v3/results_v3.json`, `SUMMARY_v3.md` |
| `attack_strength.py`, `attack_strength2.py` | the saturation check that motivated v3 (`results_cloud/attack_strength_seed0.json`) |
