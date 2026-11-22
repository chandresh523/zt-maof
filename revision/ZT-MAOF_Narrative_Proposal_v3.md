# ZT-MAOF after v3: proposed narrative, for approval

6 Oct 2026. Evidence: `PoC_v3_findings.md` (20 pre-registered seeds, verified by script). Nothing below is manuscript text. No figure script is written until this is approved.

## What changed

The primary pre-registered test came back null. At matched clean liveness, collapsing a correlated cluster never beat a plain supermajority, even for identical clones, and it lost on every seed against coalitions of independent agents. The pre-registration says what follows: the design claim fails in its best case, and the paper says so. CFA-BFT cannot stay a contribution as "a better quorum".

What the evidence does carry is sharper than the draft's thesis:

- transfer alone does not break a trained committee ($\le 2.3\%$ fake mints, even with ensemble and EOT attacks at PGD-100);
- stolen weights do (about 23% with every CNN's weights);
- a shared public backbone cuts the attacker's cost from five stolen weight files to two for a 5% fake-mint rate;
- the audit finds identical lineage (19/20 seeds) but input transforms hide fine-tuned lineage (8/20);
- G5 caps quantity inflation (86% cut against a gate-aware attacker, 4.8% honest false rejections), while empirical bands fail (66% false rejections).

## Recommended direction (1): count keys, not votes

**Thesis.** In AI-verifier oracles for dMRV, adversarial transferability does not defeat a Byzantine quorum by itself. It changes the attacker's price. The security parameter is the number of verifier weight files the attacker holds, and a shared public backbone lowers it. Measuring correlated failure tells an operator which verifiers to exclude, retrain or hand to a different operator. Re-weighting votes by measured clusters buys no safety at fixed liveness.

**Contributions, as they would be claimed.**

1. A threat model for minting decisions: green-spoofing and quantity-inflation, priced in Fraudulently Mintable Value, with the injection channel scoped to developer-supplied imagery. (Unchanged.)
2. A stolen-weight fault model with a measured security parameter: the fewest weight files that reach a target fake-mint rate. Five for independently trained verifiers, two when verifiers share a public backbone.
3. The Correlated-Failure Audit as an *admission* instrument, with its measured sensitivity: clones found in 19/20 seeds, transform-masked fine-tunes in 8/20, independent CNNs never merged.
4. A pre-registered negative result: cluster-weighted BFT (CFA-BFT) against a liveness-matched plain quorum, with the arithmetic that explains it and an exploratory trade-off analysis clearly labelled post hoc.
5. G5 as a cap with a measured false-rejection cost.

**Operator guidance the paper ends on.** Train verifiers independently or treat any shared backbone as already stolen; separate operators and guard weights like signing keys; use the audit to refuse or diversify, not to re-weight; set the plain supermajority from measured liveness; size the G5 band wider than the estimator's error.

## Alternatives

- **Direction 2: trade-off framing.** Keep cluster weighting as a deployment choice: it helps when the dominant threat rides a shared backbone and hurts when it is key theft from independent verifiers. This leans on the exploratory exact-liveness analysis, which was not pre-registered. Reviewers will notice.
- **Direction 3: keep CFA-BFT central.** Not supportable after a pre-registered null. Not recommended.

## Title options

1. Keep the current title, minus "Adversarially-Robust", which the data no longer support.
2. *Counting Keys, Not Votes: Correlated Failure in AI Oracles for Carbon Credit Verification*
3. *Measured Independence for AI-Verified Carbon Credits: A Pre-Registered Study of Multi-Agent Oracles*

## Section plan (6 pages including ~27 references, double-blind)

| Sec. | Content | Pages |
|---|---|---|
| I | Problem; the cost-model question; contributions; results in one paragraph | 0.75 |
| II | Related work and the composition gap; Table I compacted | 0.6 |
| III | Threat model and FMV; reference deployment vs PoC stand-ins (table); audit definition; voting rules as tested (plain $t$-of-$n$, CFA-BFT with $w_i = 1/|\mathcal{C}(i)|$, $W_k = 1$, both quorums); attestation, gates G1-G5 and disputes, labelled specified-only | 1.3 |
| IV | A setup and pre-registration (20 seeds, amendments, device check); B transfer vs coalitions; C stolen-file fault model (Fig. 2); D audit sensitivity; E H3 null, its arithmetic, the exploratory trade-off (Fig. 3); F quantity channel and G5 (Table III); G A6, certificates, attack ceiling; H scope table, 7-agent design vs PoC | 2.2 |
| V | Operator guidance; limits led by the missing SAR agent | 0.35 |

## Figures (standalone Python: matplotlib, seaborn, networkx; vector PDF and EPS; tested on macOS)

| Fig. | Content | Script |
|---|---|---|
| 1 | Pipeline L0-L5 with gates and disputes; exercised parts solid, specified-only parts hatched | `fig1_pipeline.py` |
| 2 | Stolen weight files vs best Forest spoof rate, one step line per committee, 5% and 10% reference lines | `fig2_fault_model.py` |
| 3 | (a) H3 per-seed $\Delta$, C1-anchored and cross-cluster, zero line; (b) exploratory exact-liveness comparison, labelled post hoc | `fig3_h3.py` |

Tables: I positioning; II committee roles and stand-ins; III G5 bands (false rejection, gate-aware residual, cap).

## Dropped from the draft

The "3 of 7 vs 1 of 5" design figure; CFA-BFT as an improvement; "the audit sets the quorum" (H5 null, $p = 0.12$); v2's 96.2% G5 figure; the "2.35x" FMV claim; the 5-agent pilot; "EIVC"; "Adversarially-Robust" in the title.

## Decisions needed

1. Direction: 1 (recommended), 2 or 3.
2. A Council pass on this narrative before any manuscript text (recommended, since the thesis changed).
3. Title.
4. The plain-language book: replace the v2 numbers with v3, or keep v2 as the earlier round and add v3.
