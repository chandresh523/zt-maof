# PoC v4 pre-registration: the seven-agent committee

Locked 8 Oct 2026, before any v4 outcome existed. Up to this point the v4 code had run only on synthetic smoke-test tiles and in the device probe; no v4 seed had produced a vote on real data. The file hashes in `PREREGISTRATION_v4.sha256` fix the code. Any later change is reported as an amendment with its diff.

## Design

- **Data.** The v3 pool of 12,000 EuroSAT-MS tiles (13 bands, 64 x 64). Each tile is paired with its EuroSAT-SAR tile (Sentinel-1 VV/VH; all 12,000 paired by file name, centre distance at most 7.1 m). Each tile also carries ESA CCI Biomass v7.0 above-ground biomass for 2017, averaged over the tile footprint with area weights. Carbon stock in tCO2e per tile = AGB x 0.47 x 44/12 x 40.96 ha. Per seed and class: 200 train, 50 calibration, 100 test and 200 public tiles, drawn by the v3 loader.
- **Committee** (`config_v4.py`).
  - A1 ResNet-50, A2 DenseNet-121 and A3 EfficientNet-B0 start from their ImageNet-1k checkpoints; A4 ViT-B/16 starts from ImageNet-21k, run at 64 x 64. All four are fine-tuned for 8 epochs. The first convolution or patch embedding is widened to 13 bands: RGB filters go to B04/B03/B02, the other bands get the mean RGB filter, and everything is scaled by 3/13.
  - Trained from random init for 30 epochs: A5 MobileNetV3-Small, A7 (a radar CNN on VV/VH) and the from-scratch twins A1t-A3t of A1-A3.
  - A6 is the spectral-index forest of v3.
  - Attacker's free models: P1-P4, its own fine-tunes of the same public checkpoints on the public split; S, a small surrogate; S7, a radar surrogate.
  - Regressor R: a v3-style CNN trained on AGB.
- **Committees.** full7 = A1-A7. full6 = A1-A6. twin7 = A1t, A2t, A3t, A4, A5, A6, A7. remediated7 = full7 with every probe-flagged verifier that has a twin replaced by its twin.
- **Admission and audit.**
  - A verifier is admitted if its calibration balanced accuracy is at least 0.60.
  - Pairwise audit: white-box targeted PGD-100 from each differentiable verifier (A6 through its distillation A6d) on non-forest calibration tiles. Two verifiers are linked when both directions of (one-sided 95% Clopper-Pearson UCB minus the target's random-sign null) exceed tau = 0.10. Clusters are single-linkage components; A7 is its own cluster.
  - Ancestor probe: PGD-100 from each of P1-P4. A verifier's probe score is the largest Forest transfer rate onto its clean-correct non-forest calibration tiles. It is flagged if the score exceeds tau_P = 0.04.
- **Voting.**
  - Deployed rule: the plurality label mints if at least t* agents and at least ceil(2K/3) clusters back it (strict majority inside each cluster).
  - t* is the largest t >= ceil(2n/3) whose clean calibration correct-mint rate is at least L0 = 0.85; if there is none, t* = ceil(2n/3).
  - A committee with K < 4 is scored under plain t* alone, and the halt is reported.
  - CFA-BFT and plain ceil(2n/3) are reported as baselines.
- **Attacks.** Targeted to Forest, L_inf, eps = 8/255, step eps/4, random start; per-model gradient accumulation; non-forest test tiles.
  - **Zero files, every test tile, PGD-100:** EOT over P1-P4; the P1-P4 ensemble with momentum and input diversity (50 steps, step eps/8, as in v3); S; S with EOT over P1-P4.
  - **Greedy coalitions for k = 1..6 stolen verifier files:** chosen with PGD-20 on 10 calibration tiles per class and run with PGD-50 on 30 test tiles per class. The objective is the committee's fake-mint rate, then the rate at t*-1, then mean Forest votes. The EOT group over P1-P4 is always included. Run for full7, remediated7, and twin7 when it differs from remediated7.
  - **Other attacks:**
    - eps sweep {4, 16}/255 on the Pasture and HerbaceousVegetation test tiles (the zero-file ensemble and full7's largest coalition);
    - stolen A6: CMA-ES over per-band shifts (20 restarts, 30 generations) and the v3 closed-form shift, on 10 test tiles per class;
    - developer-supplied radar: PGD-100 on A7 itself and transfer from S7;
    - quantity channel: PGD-100 on R, gate-blind and gate-aware, every test tile;
    - spoof-then-inflate: PGD-50 jointly on A1-A5, A6d and R, against the Forest band, 10 test tiles per class.
- **G5 band.** A per-class ceiling at the 99th percentile of R's clean predictions on calibration tiles. The band from true-stock percentiles is reported alongside.
- **Devices.** Each worker trains and crafts on one device for the whole seed: CPU, Apple GPU (MPS) or, on a second machine, CUDA. The CPU worker computes votes on the CPU; the GPU workers compute them on their own device (the forest always on the CPU). Probe on this Mac: MPS against CPU, worst gradient cosine 0.99998, sign agreement 0.99988, largest logit difference 5e-5.

## Hypotheses (tests in `aggregate_v4.py`)

- **H6, ancestry.** For full7 and twin7, take the Pasture fake-mint rate pooled over seeds, maximised over the four zero-file attacks. Supported iff full7 >= 5%, twin7 < 5%, and a one-sided exact sign test on the per-seed differences (full7 minus twin7, ties dropped) gives p < 0.05.
- **H7, audit probe.** For each seed, the AUC of the probe score separating {A1, A2, A3, A4} from {A1t, A2t, A3t, A5}. Supported iff the AUC is at least 0.9 in at least 80% of seeds.
- **H8, remediation.** k*_c is the smallest k in {0, ..., 6} at which committee c's pooled Pasture fake-mint rate reaches 5%; k = 0 is the best zero-file attack, and k* = 7 if no k reaches it. Supported iff k*(remediated7) >= k*(full7) + 1. Per-seed sign test reported.
- **H9, radar.** For each seed, take the mean, over the zero-file attacks and full7's greedy coalitions, of the difference in fake-mint rate (full6 minus full7). Both committees are held at clean calibration liveness exactly L0, using a randomised threshold between adjacent t. Supported iff the median is > 0 and a one-sided sign test gives p < 0.05.
- **Descriptive.**
  - all rates per source class, and the resubmission union;
  - the eps sweep;
  - the stolen-A6 search;
  - developer radar;
  - G5: honest false rejection, gate-blind and gate-aware over-issuance after G5, and the analytic cap;
  - spoof-then-inflate against spoof-only, on paired tiles, under regression and class-mean crediting;
  - clean accuracies, clusters, t*, halts, timings.

## Seeds and stopping

Seeds 20-39. This Mac runs them in ascending order with two workers (CPU and MPS), one seed per worker at a time. A second machine, if added, runs them in descending order and skips finished seeds. The run may be stopped at any time for reasons that do not depend on outcomes (the 10 Oct deadline, or adding a machine). The analysis uses every seed whose result file exists at the cutoff. The cutoff is 9 Oct 2026, 20:00 IST, or earlier if all 20 finish. The tests need at least 5 completed seeds; below that they are reported as descriptive only.

SEEDS_ALL=20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39
SEEDS_MAC=20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39
SEEDS_GPU=39-20
VIT=base
PROTOCOL_ARGS=--coal-tiles 30 --coal-steps 50 --select-tiles 10 --subset-tiles 10

## Amendment 1 (8 Oct 2026, about 03:20 IST, before any v4 outcome existed)

The CPU worker trained models at about a quarter of the Apple GPU's speed (the ResNet-50 fine-tune took more than three minutes on the CPU against 44 s on the GPU). It now trains on the Apple GPU (`--train-device mps`) and still crafts attacks and computes votes on the CPU. Only the device that trains the weights changes. Protocol, settings, seeds and hypotheses are unchanged. Files changed: `run_v4.py` (the new option, recorded as `train_device` in each seed's JSON) and `run_v4_mac.sh`. When the change was made, no v4 seed had finished training, and no attack, audit or vote existed.

The same amendment fixes the runner's stop handling: Ctrl-C ended the running seeds but not the worker loops, which went on to start the next seeds. Those aborted starts (seeds 20-25, data loading and training only) are resumed from their checkpoints; nothing was evaluated.

## Amendment 2 (8 Oct 2026, 21:35 IST, before any v4 hypothesis statistic was computed or inspected)

A seed takes 13-22 hours on this laptop, not the planned 4-6. ViT-B/16 dominates: the audit source A4 alone took 1.3 h on the Apple GPU against about 2 minutes per CNN source. The 20:00 IST cutoff on 9 Oct would leave 4 or 5 seeds, so the cutoff moves to **10 Oct 2026, 12:00 IST**. That should give 6-7 seeds on the Mac, plus any seeds from a second machine. Nothing else changes. At the time of this change one seed (21) had finished and none of its outcome statistics had been looked at. The progress log of seed 20 had shown greedy-search objectives on calibration tiles for one committee. Seed 22's first start had failed at once on a device-marker mismatch left by the aborted starts. The stale claim and markers (seeds 22, 24, 25; no results) were moved to `results_v4/_stale/`, so the next free worker picks those seeds up.

## Amendment 3 (8 Oct 2026, about 23:40 IST, after an interim look at seed 21)

The author stopped the run at about 17:45 IST on 8 Oct to use the laptop for other work. Before restarting, a device benchmark (`bench_devices_v4.py`, output in `logs/bench_devices.txt`) measured where each model runs fastest. ViT-B/16 input gradients run 6.9x faster on the CPU than on the Apple GPU, while every CNN's run 11-19x faster on the GPU. One PGD step through A1-A5 + A6d took 47.1 ms per tile on the GPU, 73.7 ms on the CPU, and 11.0 ms with ViT-B on the CPU and the rest on the GPU.

The run therefore continues with one worker in `hybrid` mode (`run_v4.py --device hybrid`). ViT-B gradients are computed on the CPU in a worker thread while the gradients of every other model are computed on the GPU, within the same PGD step. Votes for every model are computed on the GPU, where the ViT-B forward pass is also faster. For a seed started on the CPU, votes stay on the CPU, so that every vote of a seed comes from one device. Training stays on the GPU.

The attacks, their random draws, the step rule, the tiles, the seeds, the analysis, the hypotheses and the cutoff (10 Oct 2026, 12:00 IST) are unchanged. `verify_hybrid_v4.py` checks this before the run starts:
- On one device, the rewritten `pgd()` and `pgd_joint()` return tiles bit-identical to the pre-amendment code, including MI-DI with EOT groups.
- Hybrid tiles agree with all-CPU tiles pixel for pixel, except for float rounding between devices.
- A complete tiny run in hybrid mode finishes.

The unfinished seeds 20 (CPU, stopped in the coalition stage) and 23 (GPU, stopped in the audit) continue in hybrid mode from their saved stages. The device marker and the result file record the history (`device_history`, e.g. `cpu,hybrid`). Each attack condition is crafted entirely in one mode, so comparisons within a condition are unaffected. A ResNet-50 checkpoint left in seed 25's folder by the aborted start on 7 Oct was moved to `results_v4/_stale/`, so seed 25 trains in one go.

Disclosure: before this amendment the author asked for an interim look, and seed 21's per-seed results were inspected: Pasture fake-mint rates per committee and condition, the probe AUC, and the greedy curves. This amendment changes only where computations run and does not depend on those results. Files changed: `attacks_v4.py`, `run_v4.py` and `run_v4_mac.sh`. `verify_hybrid_v4.py` was added and joins the lock. Pre-amendment copies are in `results_v4/_stale/pre_amend3/`.

First verification (8 Oct, 23:47 IST): every check passed except one. Hybrid tiles matched all-CPU tiles on 92.1% of pixels, below a 95% threshold that was set before anything had been measured. Rounding between devices produces drift of this size by itself: sign steps amplify sub-ulp gradient differences, and random-weight models on random tiles have many near-zero gradient entries. The check now compares the hybrid's drift from the all-CPU result with the drift of the pre-registered GPU worker (every model on the GPU) on the same attack, allowing 1 point. A second check confirms that the worker thread changes nothing compared with running the two sides one after the other. Only `verify_hybrid_v4.py` changed. The first output is in `logs/verify_hybrid_attempt1.txt`.

Bookkeeping (9 Oct, about 02:45 IST): in hybrid seeds the result file's `device` field reads `aware`. A later loop in `run_v4.py` (`for mode in ("blind", "aware")`) reuses the variable that holds the device mode. `device_history` and the device marker are correct, and the analysis does not read `device`. The code was left unchanged so that the run was not disturbed. At the author's request seed 20's per-seed results were also inspected after it finished (finished 01:26 IST, inspected about 02:40 IST). Nothing in the protocol, the seeds or the cutoff changed after either look.

## Amendment 4 (9 Oct 2026, about 03:45 IST)

A second Mac (Apple M4) joins at about 13:00 IST on 9 Oct. As "Seeds and stopping" already allows for a second machine, it runs the seeds in descending order (`SEEDS_GPU`, 39 down to 20). It uses the hybrid mode of Amendment 3 after running its own `verify_hybrid_v4.py`, and the same pinned package versions as the first Mac (Python 3.11.16, torch 2.14.1, timm 1.0.30, scikit-learn 1.9.1). `run_v4_mac.sh` gains `V4_ROLE=second`, which selects that order, and `start_second_mac.sh` sets up and starts the second Mac. The cutoff is unchanged: a seed counts only if its result file exists on either machine by 10 Oct 2026, 12:00 IST. If a seed finishes on both machines by then, the first Mac's copy is used. Nothing here depends on the interim looks.

## Amendment 5 (9 Oct 2026, about 04:45 IST)

Cloud GPUs join: a Kaggle notebook (two T4s) and Google Colab (one GPU). They run the CUDA path this file already provided for a second machine: `run_v4.py --device cuda --eval-device same --craft-batch 256`, with VIT and PROTOCOL_ARGS read from this file, TF32 off, and the CPU-vs-GPU gradient check at the start of every seed. `cloud_v4.py` runs it, launched by `kaggle_v4.ipynb` or `colab_v4.ipynb`, after a tiny run on the GPU. Packages match the first Mac where wheels exist (torch 2.14.1 for the driver's CUDA version, timm 1.0.30, scikit-learn 1.9.1, numpy 2.4.6). Where they don't, the platform's versions are used and recorded in `pip_freeze.txt` and in each result file. Seeds are assigned in blocks so machines do not repeat each other: Colab 25-27, Kaggle 28-33, the second Mac from 39 downward, and the first Mac from 20 upward. The first Mac skips seeds claimed by a cloud block while that block is running. If a seed still finishes on two machines by the cutoff, the copy used comes from, in order of priority, the first Mac, the second Mac, Kaggle, Colab. The cutoff is unchanged. Nothing here depends on the interim looks.

## Amendment 6 (9 Oct 2026, about 06:20 IST)

Measured runtimes: a seed takes about an hour on one Kaggle T4 (seed 28: 61 min; seed 33: 65 min) and about 2.5 hours on the first Mac in hybrid mode. Colab's first runtime lost its connection to the browser at about 05:12 IST and was later reclaimed; seed 25's result file was already on Drive when a new runtime started at 06:16 IST, and that runtime started seed 26. The remaining seeds are reassigned so that all 20 can finish well before the cutoff: Colab keeps 25-27; a second Kaggle run, started when the first one ends, takes 34-39 (GPU0: 34, 35, 36; GPU1: 39, 38, 37); the first Mac stops after seed 24, with claims on 25-39; the second Mac is not used. If the Colab runtime is lost again before 26 and 27 finish, those seeds move to Kaggle. The duplicate priority of Amendment 5 and the cutoff rule of "Seeds and stopping" are unchanged: the analysis runs at 10 Oct 2026, 12:00 IST, or earlier once all 20 seeds have result files.

Bookkeeping: the first Mac's runner stopped at 05:37 IST when its terminal window was closed. It was restarted at 05:49 IST under `nohup`; seed 23 resumed from its saved stages and finished at 06:03 IST. The reassignment uses runtimes and machine availability only. No hypothesis statistic has been computed or inspected beyond the interim looks at seeds 20 and 21 disclosed above.

## Amendment 7 (9 Oct 2026, about 09:10 IST)

The first Mac finished seed 24 at 09:02 IST; Colab and the first Kaggle run report seeds 26-27 and 28-33 finished, and their result files are being collected. The six remaining seeds are split so that they finish together: a second Kaggle run takes 34 and 35 (GPU0) and 39 and 38 (GPU1); Colab takes 36 and 37. The first Mac is idle and is the backup: if a cloud block fails, its seeds go to the first Mac. The duplicate priority of Amendment 5 and the cutoff rule of "Seeds and stopping" are unchanged.

Bookkeeping: when the first Mac's runner finished its last seed, it ran `aggregate_v4.py` on seeds 20-24 and printed the summary to `logs/runner.log`. A status check at 09:08 IST displayed the last two lines of that log: one descriptive number (resubmission union of zero-file attempts, pasture, full7: 5.8%) and the per-seed runtimes. No hypothesis statistic was displayed. Nothing in the seeds, the analysis or the cutoff changed because of it.

## Amendment 8 (9 Oct 2026, about 14:05 IST)

Colab's runtime was reclaimed after it started seed 36 (10:00 IST), and Colab now refuses a GPU (usage limits). Seeds 36 and 37 move to a third Kaggle run (GPU0: 36; GPU1: 37) and run from the start. Colab's partial stages for them are not carried over: resuming would mix two machines inside one seed and needs about 1 GB of checkpoints moved by hand, while a fresh seed takes about an hour on a T4. If a Colab result file for 36 or 37 turns up, the Kaggle copy is used (the priority of Amendment 5). Seeds 20-33 are now in `results_v4`: the Kaggle and Colab copies were merged from `results_kaggle_1.zip` and `results_colab_1.zip`, which are also kept unpacked in `results_v4/_incoming/`. The second Kaggle run reports 34, 35, 38 and 39 finished. The cutoff rule is unchanged. None of the merged result files was opened; only file names were listed.
