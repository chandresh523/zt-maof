# PoC v3 pre-registration

Fixed on 5 Oct 2026, before any v3 run. The SHA-256 hashes of the code that will run are in `PREREGISTRATION_v3.sha256`; `run_v3_mac.sh` refuses to start if any of those files has changed. Anything done differently from this page is reported as a deviation.

## Why v3 exists

Council 2 found three holes in v2. The 20-step attack was not saturated (white-box success on a stolen CNN rises from 62.9% at 20 steps to 77.2% at 100 and 77.9% at 200). v2 never tested the design claim that collapsing a correlated cluster beats raw voting, because its shared cluster formed in only 5 of 10 seeds. And G5 was scored without a gate-aware attacker or a false-rejection count.

## Fixed protocol

- **Data and models.** As v2: EuroSAT-MS pool of 12,000 tiles; per seed, disjoint per-class splits (200 train, 50 calibration, 100 test, 200 public). Seeds 0-9 reuse the v2 checkpoints from the author's Mac; seeds 10-19 are trained by the same code (`zoo.py`). All training on CPU.
- **Seeds.** 20 (0-19). Every seed is kept whatever the audit finds. One machine, the author's Mac. Crafting device (Apple GPU or CPU) is recorded per seed and must be the same for all seeds.
- **Attacks.** Targeted to Forest, $L_\infty$, $\epsilon = 8/255$, PGD with 100 steps, step $\epsilon/4$, cross-entropy loss, one random start. Transfer attacks: PGD on the surrogate S, on the public model P, a momentum + input-diversity ensemble on S + P (50 steps, step $\epsilon/8$), and an EOT attack through P behind the verifiers' public input transforms (identity, flip, blur, gain). A6 is attacked directly with a per-band uniform shift of $\pm\epsilon$ chosen by greedy search on its Forest probability.
- **Committees.** independent = A0-A4 + A6; shared = A0, A1s (head + flip), A2s (full + blur), A3s (partial + gain), A4, A6; **bigc (experiment B)** = C1 (B1 head, B2 partial, B3 full: fine-tunes of P with no input transform) + A0, A1, A4, A6. Each is also scored without A6.
- **Audit.** As v2 (targeted transfer conditional on the source fooled and the target clean-correct; one-sided 95% Clopper-Pearson upper bound minus the random-sign null against $\tau = 0.35$; single linkage), now with PGD-100 sources. The protocol uses the v2 edge rule (either direction). The bidirectional rule is reported alongside.
- **Rules.** raw: mint if $\lceil 2n/3 \rceil$ agents agree. CFA-BFT: mint if $\lceil 2K/3 \rceil$ clusters agree (strict majority inside a cluster), halt if $K < 4$. Both quorums: mint only if raw and CFA-BFT mint the same label.
- **Attacker access** is counted in stolen weight files: P and S cost 0; each verifier costs 1; A6 counts as 1.

## Hypotheses and tests

**H3 (primary): experiment B.** On bigc, for each seed, choose the raw threshold $t^\ast$ whose clean correct-mint rate is closest to the rule's clean correct-mint rate. For each attack, $\Delta = \text{spoof}(\text{raw at } t^\ast) - \text{spoof}(\text{rule})$. The primary endpoint is the per-seed mean of $\Delta$ over the C1-anchored attacks {P, C1, C1 + A0 + A1}; the secondary endpoint is the same over the cross-cluster attacks {P + A0 + A1, A0 + A1 + A4, P + A0 + A1 + A4}. Rules tested: CFA-BFT and both quorums. Two-sided sign test across seeds (Wilcoxon reported too).
- *Win:* median primary $\Delta > 0$ and sign-test $p < 0.05$. This bounds the claim: cluster collapse helps in its best case (identical-lineage clones).
- *Null:* anything else. Then the design claim fails even in its best case, and the paper says so.

**H2 (descriptive).** Transfer-only attacks (0 stolen files) are expected to mint Forest on under 5% of non-forest tiles under every rule; attacks holding all committee CNNs are expected to exceed 10% under raw voting. Reported as measured, either way. Also reported: the fewest stolen files reaching 5% and 10% spoofs, per committee and rule.

**H4 (descriptive).** Both quorums never mints a spoof that raw voting would not; its liveness cost is reported against raw and CFA-BFT.

**H5 (secondary).** Shared committee, attack on all five CNNs: tightening raw voting from $\lceil 2n/3 \rceil$ to one more agent removes more spoofs per lost correct mint in seeds where the audit merged agents than in seeds where it did not. One-sided permutation test.

**G5 (descriptive).** For the Eq. (1) class band (scaled 0.6, 0.8, 1.0) and empirical bands (percentile limits 90, 95, 99, 99.9): clean false-rejection rate; over-issuance that passes G5 under a gate-blind attacker; under a gate-aware attacker that stops at the band ceiling (Eq. (1) and empirical-99 bands); and the analytic cap $\sum \max(0, \bar c_y - c^\star)$ over clean-minted tiles. Caveat fixed in advance: EuroSAT has no biomass labels, so "true stock" is the Eq. (1) model and the band numbers describe that model.

**A6 (descriptive).** A6's Forest rate under the direct band-shift attack.

## Known limits, stated before the data

- Hard-label query attacks on public verdicts, parcel shopping among clean false mints, a perturbed baseline image, and deliberate single-linkage chaining are not tested.
- No SAR agent and no ViT; P is a small CNN; one operator.
- Statistics are over seeds (models and splits retrained per seed); tile-level counts are descriptive.

## Amendment 1 (6 Oct 2026, before any v3 outcome was examined)

The v3.0 GPU self-test compared CPU and Apple-GPU input gradients by their largest elementwise difference. Max-pool ties are routed differently by the two backends, so that test failed (4.5%) and seeds 0-2 and half of seed 3 were crafted on CPU, at about 100 minutes per seed. Only run times, the device line and one audit-structure log line were looked at; no spoof, liveness or G5 number.

Changes:
1. The GPU check now asks what PGD uses: the sign of the gradient. It requires cosine similarity >= 0.99 and sign agreement >= 0.97 on non-negligible entries.
2. The runner decides the crafting device once, before any seed (`probe_device.py`, which also times CPU and GPU), and passes it to every seed; a seed aborts rather than fall back, so devices never mix.
3. Seeds already crafted on CPU are kept in `results_v3_cpu/` and rerun on the GPU. Those CPU copies are reported only as a crafting-device check, never pooled.

Nothing else changes: same attacks, steps, seeds, committees, rules and tests.

## Amendment 2 (6 Oct 2026, before any v3 outcome was examined)

The fixed check took effect from seed 4: on this study's own models and tiles it reported cosine 1.0000 and sign agreement 1.0000 between CPU and Apple-GPU gradients, and a seed now takes about 27 minutes instead of about 100. Seeds 0-3 had already been crafted on CPU.

1. Seeds 0-3 are kept as crafted on CPU, not rerun. PGD steps depend only on gradient signs, which agreed on every entry tested. This replaces item 3 of Amendment 1.
2. To measure any remaining difference, seed 0 is crafted again on the GPU (`results_v3_gpucheck/`) and compared with its CPU version: largest and mean absolute difference in spoof rates over every committee, attack and rule, and the audit's $K$. Reported, never pooled.
3. All 20 seeds stay, as fixed originally. The crafting device of each seed is listed with the results.

Seen before this amendment: run times, device lines and the audit-structure log lines of seeds 3 and 4. No spoof, liveness or G5 number.
