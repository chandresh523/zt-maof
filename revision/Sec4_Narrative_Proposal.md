# ZT-MAOF: proposed narrative and figure list after the ten-seed PoC

5 Oct 2026. For approval before any manuscript text or figure script is written. Numbers: `poc_v2/results/TEN_SEED_FINDINGS.md`, `results.json`, `posthoc_votes.json`, `posthoc_extra.json`.

## Recommended direction (Option A): the measured threat is coalitions, and the quorum must follow the audit

The draft argues by design basis: one transferable perturbation on a shared backbone flips 3 of 7 raw votes but 1 of 5 cluster votes. The measurements say something different, and more defensible:

1. **Transfer-only green-spoofing fails** against a trained, diverse committee at eps = 8/255, even when three verifiers share a public backbone (transfer attacks move Forest spoofs from 0.4-0.5% clean to at most 1.6%).
2. **Coalition access is the real attack.** Jointly attacking the committee's CNNs mints Forest on 18-20% of non-forest tiles, and the pairwise audit gives no warning. The security parameter that matters is how many verifiers' weights an attacker can obtain, which is what operator separation and the weights-hash attestation protect.
3. **A shared backbone couples failures, but weakly and unevenly** (A2 -> A3 transfer 0.30; the audit merges agents in 5 of 10 seeds; input transforms decorrelate).
4. **CFA-BFT's measured value is threshold calibration.** It raises the bar from 4-of-6 to the equivalent of 5-of-6 when the audit finds a correlated pair, and leaves it at 4-of-6 when it finds none, so liveness is only spent where correlation was measured. It does not beat a raw quorum at the same bar, and at K = 4 it needs the "both quorums" rule (specified as part of the protocol).
5. **G5 is the strongest single defense measured**: quantity-inflation over-issuance down 70% (Eq. (1) band) to 96% (empirical band).
6. **G3 certificates do not reach the L_inf attack** (L2 0.62 vs 5.95); G3 is scoped to L2 threats and labelled specified-only.

Alternatives: **B** adds a 3-member-cluster experiment (remove A1's flip, or add fine-tuned agents) to test whether collapsing a larger cluster beats a matched raw quorum; about one more Mac run plus code. **C** keeps the draft's CFA-BFT-centred thesis; not recommended, since the design-basis figure contradicts the measurements.

## Section plan (Option A)

- **Abstract / Sec. I.** Lead with the audit and the coalition result; claim green-spoofing as the paper's own term; drop "42.9% vs 20.0%", "$2,359 vs $1,002" and "2.35x".
- **Sec. II.** Table I kept (compacted); claims fixed per `claims_ledger.md` (56-95 pp, 1/sqrt(N) only at zero correlation, no "LED jamming", "institutional" credit score, Czaja wording).
- **Sec. III.** Definitions as approved in plan v1: static partition per audit epoch, w_i = 1/|C(i)|, W_k = 1, strict-majority cluster votes, mint iff ceil(2K/3) clusters AND ceil(2n/3) agents agree, K >= 4; DisputeResolution ladder (developer bond, cluster suspension W_k := 0, individual slashing only on provable faults; ejection re-weights the survivors; empty cluster leaves the partition; K < 4 halts); BLS multisignature with signer bitmap; Eq. (1) with eta defined and bounded under the equation; eps = 8/255 written $\epsilon = 8/255$ ($L_\infty$) everywhere.
- **Sec. IV** (order): A setup (data, Eq. (1), agents mapped to framework roles, access levels, metrics, 10 seeds with resampled splits); B audit (independent K = 6 always; shared: transfer, merge rate, transforms, retraining sensitivity); C consensus under escalating access (transfer fails, one insider fails, coalitions succeed; CFA-BFT vs raw with the threshold-matched control and the K = 4 fix); D quantity channel and G5; E certificate arithmetic; F scope: the 7-agent framework vs the 6-agent PoC (SAR agent absent: no co-registered Sentinel-1 in EuroSAT-MS; P is a small CNN, not ImageNet scale; A6 never attacked directly; single operator; the earlier 5-agent, 100-tile untargeted-FGSM pilot is superseded and reported in one sentence).
- **Sec. V.** Short; what an operator should do (separate operators and weights, audit-set quorum with the both-quorums rule, G5 band, freshness).
- **Acknowledgments.** IEEE AI-use disclosure.

## Figures (standalone Python, vector PDF + EPS, macOS)

| Fig. | content | script | size |
|---|---|---|---|
| 1 | pipeline: L0-L5, gates G1-G5, DisputeResolution; solid = exercised in the PoC, hatched = specified only | `fig1_pipeline.py` (networkx DAG, matplotlib patches) | single column if legible, else double |
| 2 | audit: (a) mean rho heatmap, shared committee; (b) audit graph, edge width = share of seeds with that edge, K distribution printed | `fig2_audit.py` (seaborn + networkx) | single column, 2 panels |
| 3 | consensus: (a) Forest spoof rate vs attacker access, raw vs CFA-BFT, 95% CIs; (b) safety-liveness: raw quorum at t = 4, 5, 6 vs CFA-BFT and both-quorums points | `fig3_results.py` | single column, 2 panels |

Shared `ieee_style.py` (Times-compatible serif, 8 pt, Type 42 fonts, Okabe-Ito plus hatching), `data.py` (reads only the JSON outputs), `make_all.py` (builds all, fails on Type 3 fonts), README with macOS steps. The draft's design-basis bar chart and hypothesized committee graph are dropped.

## Tables

I (positioning, compacted); II (committee: framework role, PoC stand-in, cluster share over seeds; caption fixed); III (consensus and quantity results, if Fig. 3 does not carry them).

## Decisions needed

1. Direction: A (recommended), B or C.
2. Optional Council pass on the new narrative before writing.
3. D2: do references count toward the 6 pages, and is review double-blind?
