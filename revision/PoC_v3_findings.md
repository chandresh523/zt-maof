# PoC v3: what the twenty pre-registered seeds show

6 Oct 2026. Source: `poc_v2/results_v3/` (20 seeds, `results_v3.json`, `SUMMARY_v3.md`) from the author's Mac. Rates are means over seeds with 95% $t$-intervals; a spoof is a Forest label minted on a non-forest test tile (900 per seed). PGD uses 100 steps, $L_\infty$, $\epsilon = 8/255$, step $\epsilon/4$.

## Integrity of the run

- All 14 pre-registered files still match `PREREGISTRATION_v3.sha256` after the run.
- Crafting device, as Amendment 2 fixed it: seeds 0-3 on CPU, 4-19 on the Apple GPU. Seed 0 crafted again on the GPU differs from its CPU version by at most 0.33 pp in any spoof rate (mean 0.06 pp) over every committee, attack and rule; audit $K$ identical on all three committees.
- A separate script (`verify_v3_pooled.py`, own plurality and CFA code) rebuilt every per-seed spoof and correct-mint rate from the raw vote files: 0 mismatches against the stored JSON, and the pooled means match `results_v3.json` exactly. `verify_v3_h3.py` rebuilt the bigc partitions from the stored audit statistics (0 mismatches) and reproduced the H3 test exactly.

## 1. H3 (primary): null

On bigc the audit merged the clone cluster (B1, B2, B3) in 19 of 20 seeds ($K = 5$ in 18). At the plain threshold whose clean correct-mint rate is closest to the rule's ($t^\ast = 6$ of 7 in 18 seeds, 5 of 7 in 2), with $\Delta = \text{spoof}(\text{raw at } t^\ast) - \text{spoof}(\text{rule})$:

| Endpoint | CFA-BFT: better / worse / tied | median $\Delta$ | sign $p$ (two-sided) |
|---|---|---|---|
| Primary, C1-anchored {P, C1, C1+A0+A1} | 0 / 7 / 13 | 0.00 pp | 0.016 |
| Secondary, cross-cluster {P+A0+A1, A0+A1+A4, P+A0+A1+A4} | 0 / 20 / 0 | $-1.19$ pp | $1.9 \times 10^{-6}$ |

Both quorums: 0 / 7 / 13 and 0 / 19 / 1, the same verdict. The win condition (median primary $\Delta > 0$, $p < 0.05$) is not met. The significant signs point against collapse. As pre-registered: **the design claim fails in its best case, and the paper says so.**

Why. In the 18 seeds with $K = 5$ (one three-member cluster, four singletons), "$\lceil 2K/3 \rceil = 4$ of 5 clusters" mints whenever "6 of 7 agents" does: six agreeing agents always include a 2-1 or 3-0 cluster majority plus at least three singletons. It also mints in cases 6-of-7 rejects (a 2-1 cluster majority with three singletons; four singletons against the cluster). Against plain 6-of-7, CFA-BFT can only add mints. Its clean liveness is higher than the matched plain threshold's in every seed (by 0.1 to 3.9 pp), and its spoof rate can never be lower. This is the bloc arithmetic Council 2's Contrarian raised, now measured.

Exploratory (post hoc, `posthoc_v3_frontier.py`, not pre-registered). Matching clean liveness exactly with a randomized plain quorum between adjacent thresholds: collapse is better on C1-anchored attacks in 20/20 seeds (median $+1.59$ pp, mostly C1+A0+A1, $+4.2$ pp) and worse on cross-cluster attacks in 20/20 (median $-0.66$ pp, mostly P+A0+A1+A4, $-1.8$ pp). Collapsing a cluster moves voting weight from the cluster to the singletons. It trades protection against attacks that ride the cluster for exposure to coalitions of independent agents. No free gain.

## 2. H2: as predicted

- Transfer-only attacks (0 stolen files) stay at or below 2.3% spoofs on every committee and rule, including the momentum and input-diversity ensemble on S + P and the EOT attack through P. Independent committee: clean 0.4%, S 0.6%, P 0.7%, ensemble 1.2%, EOT 0.9%.
- Holding every CNN on the committee: 22.9% [20.2, 25.6] (independent), 23.7% [21.2, 26.3] (shared), 23.5% [21.3, 25.6] (bigc) under plain voting. v2's 18.0% at 20 steps was a lower bound.

## 3. The security parameter: stolen weight files

Fewest stolen files whose best attack reaches a pooled Forest spoof rate of 5% / 10%:

| Committee | plain voting | CFA-BFT | both quorums |
|---|---|---|---|
| independent (no shared history) | 5 / 5 | 5 / 5 | 5 / 5 |
| shared (three fine-tunes of P) | **2** / 5 | 2 / 5 | 2 / 5 |
| bigc (three identical-lineage clones) | **2** / 5 | 3 / 6 | 3 / 6 |

On the independent committee three stolen files reach 4.8%; five reach 22.9%. On the shared committee the EOT attack through the public model plus two stolen verifiers (A0, A4) reaches 6.2% [5.3, 7.0]; the same attack on the independent committee reaches 2.4%. The public backbone acts as a free, partial compromise of every verifier built on it, and cuts the attacker's cost from five keys to two. CFA-BFT raises bigc's cost to 3 / 6 files at a clean liveness cost of 6.5 points (84.1% to 77.6%), which H3 shows is a strictness effect.

## 4. What the audit can and cannot see

| Committee | v2 edge rule (either direction) | bidirectional rule |
|---|---|---|
| independent | no merge in 20/20 ($K = 6$ in 19; A4 failed the admission floor in 1) | no merge |
| shared | merged in 8/20 (A2s-A3s in 7, all three in 1) | merged in 1/20 |
| bigc | clones merged in 19/20 | $K$: 5 in 8, 6 in 10, 7 in 1, 4 in 1 |

Identical clones are found; fine-tunes behind input transforms (flip, blur, gain) mostly are not. Probe transfer from P (PGD-100) into A1s / A2s / A3s: 2.5 / 3.7 / 9.4% (EOT through P: 6.9 / 5.5 / 9.3%); into the clones 9-11%; into independent agents about 1%. These are below v2's PGD-20 probes (A3 26.0%), consistent with longer attacks overfitting their source model (an untested explanation).

## 5. H4 and H5

- **H4.** Both quorums never mints a spoof that plain voting would not (by construction; holds on every condition). Clean liveness cost: shared 85.7% to 83.1%, bigc 84.1% to 77.5%, none on the independent committee. On bigc it removes CFA-BFT's excess over plain voting on cross-cluster attacks (A0+A1+A4: CFA 1.6%, both 1.5%, plain 1.5%).
- **H5, not supported.** Audit-triggered tightening on the shared committee removed 0.61 spoofs per lost correct mint in the 8 merged seeds and 0.45 in the other 12; one-sided permutation $p = 0.12$. "The audit sets the quorum" does not stand.

## 6. Quantity channel and G5

Gate-blind PGD-100 ascent on the regressor: 7.19 Mt CO2e of over-issuance per 1,000-tile seed on tiles whose class vote is unchanged. Regressor clean error: 2,373 tCO2e per tile.

| Band | honest tiles falsely rejected | gate-blind after G5 | gate-aware after G5 | analytic cap |
|---|---|---|---|---|
| Eq. (1), $\times 1.0$ | 4.8% [2.4, 7.3] | 0.62 Mt | 1.02 Mt | 2.40 Mt |
| Eq. (1), $\times 0.8$ | 7.7% | 0.03 Mt | not run | 1.29 Mt |
| Eq. (1), $\times 0.6$ | 15.3% | 0.01 Mt | not run | 0.55 Mt |
| empirical, 1st-99th pct | 66.2% | 0.13 Mt | 0.65 Mt | 1.51 Mt |
| empirical, 10th-90th to 0.1st-99.9th | 63-74% | 0.02-0.27 Mt | not run | 0.96-1.74 Mt |

- With the Eq. (1) band, G5 cuts achievable over-issuance by 86% against a gate-aware attacker (ratio of pooled means; per-seed median 77%; in one seed the aware attacker passed more than the blind attacker did without a gate, $-11\%$). Read G5 as a cap: given a correct class vote, a tile can be over-issued by at most its band ceiling minus its true stock.
- The empirical bands are set from percentiles of *true* training stock, which is far narrower than the regressor's error, so they reject two-thirds of honest tiles. **v2's 96.2% cut is withdrawn**: it came with a hidden false-rejection rate of about 66%.
- Caveat unchanged: the band and the "true" stock come from the same Eq. (1) model.

## 7. A6, attack strength, certificates

- **A6.** The closed-form band shift ($\pm\epsilon$ per band, greedy on A6's Forest probability) moves A6 to Forest on 2.6% [2.4, 2.9] of tiles (clean 0.4%); committee spoofs under it 1.1-1.5%. A6 stays at or below about 0.5% under every CNN-crafted attack. One attack family tested.
- **Attack strength.** White-box targeted PGD-100 succeeds on 39-60% of calibration tiles across agents. The ceiling is physical, not the optimizer: on seed 0, PGD-100 on A0 succeeds on 3% of SeaLake tiles, 65% AnnualCrop, 66% Industrial and 83-100% elsewhere, and reaches 94% overall at $\epsilon = 16/255$.
- **Certificates.** Mean perturbation $\|\delta\|_2 = 5.85$ against the randomized-smoothing ceiling of 0.62 at $\sigma = 0.25$, $M = 1{,}000$. Unchanged.

## What this does to the paper

CFA-BFT cannot remain a contribution as a better quorum. What the data support: transfer alone does not break the committee; stolen weights do; a shared public backbone cuts the attacker's cost from five weight files to two; the audit finds lineage but transforms hide it; cluster-weighted voting buys nothing at fixed liveness (pre-registered null) and only re-allocates protection between threat models (exploratory); G5 caps quantity inflation at a measured false-rejection cost. Narrative options are in `ZT-MAOF_Narrative_Proposal_v3.md`.

## Exploratory analyses after Council 3 (post hoc; saved votes and JSON only)

Chosen after the pre-registered verdict was known, so labelled exploratory throughout. Scripts: `posthoc_v3_council3.py`, `posthoc_v3_council3b.py`; outputs in `logs/posthoc_v3_council3*.log` and `.json`. Plain voting at the default threshold unless stated.

**1. Per source class.** Pooled rates mix in classes nobody would submit (SeaLake, Industrial: about 0%). Transfer alone (zero stolen models; the best attack is the S + P ensemble), share of that class's tiles minted as Forest, 95% interval over seeds:

| Source class | independent | shared | clones (bigc) |
|---|---|---|---|
| Pasture | 2.6% [1.7, 3.6] | **7.0% [5.0, 9.0]** | **5.1% [3.5, 6.7]** |
| HerbaceousVegetation | 3.1% [2.4, 3.8] | 5.0% [3.7, 6.3] | 4.3% [3.4, 5.1] |
| AnnualCrop | 1.6% [0.9, 2.2] | 2.9% [2.1, 3.6] | 2.7% [1.8, 3.5] |
| PermanentCrop | 0.5% [0.1, 0.9] | 1.0% [0.4, 1.6] | 1.0% [0.5, 1.6] |

An attacker who resubmits every zero-file attempt (per-tile union) gets 2.9% / 8.1% / 5.4% on pasture. With a shared public ancestor, transfer alone clears 5% on pasture tiles. Without one, it stays at or below 3.2% on every class. Stolen models needed for 5% on pasture (single best attack / resubmission): independent 2 / 1; shared 0 / 0; clones 0 / 0.

**2. How stable the pooled counts are.** Best attack chosen on seeds 0-9, measured on seeds 10-19: independent 3, shared 2, clones 2 stolen models for 5%. Seed bootstrap (2,000 resamples): independent 3 (36%) or 5 (64%); shared 2 (99.9%); clones 2 (70%) or 3 (30%). The pooled "5 vs 2" is fragile; "3 to 5 vs 2" is the honest range.

**3. Paired two-model contrast** (EOT through P plus stolen A0 and A4, same seeds, shared vs independent): all classes 6.2% vs 2.4%, difference +3.8 pp [2.7, 4.9], shared higher in 18/20 seeds (sign $p = 0.0004$); pasture 21.4% vs 7.8%, +13.7 pp [7.9, 19.4], 17/20 ($p = 0.003$).

**4. The audit.** A $\tau$ sweep over the stored pairwise statistics, against known lineage (fine-tune and clone pairs vs all other pairs, pooled over seeds and committees): either-direction rule at $\tau = 0.20$ finds 83% of lineage pairs with 1.2% false links; at the pre-registered $\tau = 0.35$, 56% with none; the bidirectional rule at $\tau = 0.10$ finds 88% with none. A public-ancestor probe (EOT through P, calibration split) separates fine-tunes and clones from independent agents perfectly in 17/20 seeds (per-seed AUC 0.98, minimum 0.69). At a probe threshold of 0.03 it flags 90% of fine-tunes and 93% of clones, with 10.8% false flags on independent agents (3.3% at 0.04). Swapping the fine-tunes it flags (threshold 0.03, 54 of 60) for their from-scratch counterparts restores the pooled price to 5 stolen models (best two-model attack 2.5%). Swapping only what the pairwise audit flagged (8/20 seeds) leaves it at 2.

**5. A6 carries much of the independent committee's resistance.** Forcing A6 to vote Forest, a worst case for a stolen and fully evaded A6, raises three-model coalitions on the independent committee from 4.4-4.8% to 24.7-28.7%, and the two-model EOT attack from 2.4% to 5.8%. A6 resisted the direct band shift; no tree-ensemble evasion attack on a stolen A6 has been run.

**6. Still to compute:** the chained bound (a green-spoofed tile then judged against the Forest band for quantity-inflation). It needs per-tile carbon regenerated from the split code; no training.

**What this does to the thesis.** It does not invert it; it narrows it. The vulnerability is shared ancestry. Transfer alone stays below 5% only when no verifier descends from a public model the attacker holds. A pairwise audit at the pre-registered threshold catches clones but misses most fine-tunes; probing from known public ancestors catches them. All of point 4 is exploratory and needs a confirmatory run before it can be claimed.
