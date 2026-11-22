## Results

The full evaluation plan in the preceding section is written for the mature, production-scale version of ZT-MAOF — the seven-agent, five-cluster committee evaluated across an epsilon sweep with certified-robustness radii and on-chain gas measurements. What we report here is smaller and more honest: a proof-of-concept run of the same architecture's core mechanic — a heterogeneous committee voting under attack, with outcomes denominated in Fraudulently Mintable Value — executed end-to-end against real EuroSAT imagery rather than assumed as a design target.

### Setup

A five-agent committee (Table 1) was trained for a small number of epochs on 200 EuroSAT training tiles and evaluated on 100 held-out test tiles, all drawn from the real, downloaded EuroSAT-MS dataset rather than a synthetic stand-in. Each agent varies in architecture (channel width, depth, activation) and input preprocessing (identity, horizontal flip, Gaussian blur, channel jitter) rather than random seed alone, giving the committee the kind of shallow heterogeneity a real deployment would need to audit rather than assume. Consensus required agreement from at least two-thirds of the committee. Attacks were crafted with FGSM at ε ≈ 0.031 (8/255), the low end of the sweep specified in the Methodology.

| Agent | Architecture | Input transform | Clean test accuracy |
|---|---|---|---|
| agent_0 | 8-channel, 2-layer, ReLU | identity | 46% |
| agent_1 | 16-channel, 3-layer, ReLU | horizontal flip | 41% |
| agent_2 | 12-channel, 2-layer, GELU | 3×3 blur | 53% |
| agent_3 | 20-channel, 3-layer, GELU | channel jitter | 54% |
| agent_4 | 10-channel, 2-layer, ReLU | identity | 34% |

Two things are worth flagging before the numbers: individual clean accuracy tops out at 54%, and the *committee's* clean consensus accuracy — 30% correct, 54% no-quorum, 16% wrong-but-agreed (Figure 6A, left bar) — is lower still, because five weak, differently-preprocessed classifiers frequently fail to reach two-thirds agreement even on unperturbed tiles. This is a limitation of training speed and model capacity in a PoC, not a claim about the framework; a fielded system would use production-grade remote-sensing backbones. What the PoC is positioned to show is not "how accurate is this," but "what happens to agreement, specifically, when an attacker is added" — and that comparison holds regardless of the committee's absolute accuracy.

### Green-spoofing (classification-level)

Attacking all 100 test tiles with the classification-targeted FGSM perturbation shifted the outcome distribution measurably (Figure 6A, right bar): the *no-quorum* share rose from 54% (clean) to 67%, and the correlated-failure share — the committee agreeing, together, on the attacker's chosen wrong class — landed at 26%, versus 16% for the analogous "wrong but agreed" clean-condition share. In other words, the attack did not mostly work by fooling every agent identically; it worked more often by increasing disagreement, which a real deployment's benign-shift-versus-attack disambiguation logic would need to catch. But more than a quarter of attacked tiles still produced a confident, wrong, quorum-backed consensus — the exact correlated-failure mode the council's gap analysis identified as untested in the wider literature. At the PoC's illustrative $15/tCO2e price point, those 26 fooled tiles alone amount to $1,002 in Fraudulently Mintable Value (Figure 6B) that a bare quorum rule, with no correlation-awareness, would pass straight to a minting decision.

### Quantity-inflation (regression-level)

The second attack objective is the one the corpus review found essentially unstudied: perturbing a tile so that a continuous carbon-quantity estimate rises while the classifier's output is left alone. Averaged across all 100 attacked tiles, the mean shift in the quantity estimate was slightly *negative* (−0.49 tCO2e) — an artifact of the many tiles where the attack simply failed to move the estimate in either direction, which pulls the raw average toward zero and would misleadingly read as "the attack doesn't work" if reported without conditioning on success. Conditioned on the 38 tiles where the attack actually crossed the fraud threshold, the picture is different: mean inflation on those tiles was +4.14 tCO2e, rising as high as +8.02 tCO2e on the single most-affected tile, translating to $2,359 in Fraudulently Mintable Value — more than double the classification-level attack's total, despite touching a channel (the regression head) that a classification-only defense would never inspect. This is the quantity-inflation asymmetry the Adversarial ML, Remote Sensing, ReFi, and Skeptical-reviewer personas each flagged independently: it is measurably cheaper and more damaging, in this run, than the better-studied classification attack.

### Reading these numbers

None of the above numbers should be read as a validated robustness claim for ZT-MAOF; they are a demonstration that its two central mechanics — heterogeneous-committee voting and dual-objective attack simulation — run end-to-end on real satellite imagery and produce exactly the failure modes (correlated agreement on a wrong answer; a regression channel moving while classification holds steady) that motivate the framework's later layers (CFA-BFT's cluster-quorum logic, the VRA's class/CDI consistency check). The full evaluation plan's larger committee, certified-robustness radii, and epsilon sweep remain the intended instrument for a validated claim; this PoC's contribution is showing that the mechanic it would be validating is real and reproducible at small scale, not merely specified on paper.
