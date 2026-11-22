# LLM Council 3 transcript: ZT-MAOF narrative after the v3 null (6 Oct 2026)

## Framed question

CONTEXT. ZT-MAOF is a 6-page IEEE conference paper (double-blind; references count toward the 6 pages; about 27 references) by a single author on AI-verified carbon credits. Digital MRV (dMRV) pipelines let satellite classifiers drive smart contracts that mint tradable credits. The paper names green-spoofing (an adversarial perturbation of satellite input that makes the pipeline report a high-carbon class such as Forest) and quantity-inflation (perturbing input so the carbon regression rises while the class vote stays the same), priced in Fraudulently Mintable Value (FMV). Documented carbon fraud so far is procedural (inflated baselines), not pixel-level; the threat is scoped to developer-supplied imagery.

ORIGINAL THESIS (the draft). Byzantine fault-tolerant quorums assume each faulty verifier costs the attacker a separate compromise; adversarial transferability breaks that cost model. So ZT-MAOF (i) runs a Correlated-Failure Audit: measure targeted transfer rho_ij between verifiers on a held-out calibration set, take the one-sided 95% Clopper-Pearson upper bound minus a random-sign noise null, link i and j if it exceeds tau = 0.35, single linkage gives K clusters, plus a 60% balanced-accuracy admission floor; (ii) votes with CFA-BFT: w_i = 1/|C(i)|, W_k = 1, strict majority inside a cluster, mint iff ceil(2K/3) clusters agree, halt if K < 4; a later "both quorums" rule also requires ceil(2n/3) agents; (iii) binds evidence into minting: a Verifiable Robustness Attestation (BLS multisignature with signer bitmap; weights hash, image hash, certified radius, satellite pass), contract gates G1 signature, G2 cluster diversity, G3 certified radius, G4 freshness, G5 carbon plausibility band, and a dispute ladder with a developer bond. The framework specifies 7 agents in 5 expected clusters: C1 = three ImageNet CNNs (ResNet-50, DenseNet-121, EfficientNet-B0), C2 = ViT-B/16, C3 = MobileNetV3 from scratch, C4 = NDVI/NDWI/BSI rules, C5 = Sentinel-1 SAR CNN.

EVIDENCE BASE. Proof of concept on EuroSAT-MS (13-band Sentinel-2, 64x64 tiles). Carbon is synthetic, Eq. (1): CDI = clip(NDVI,0,1) * beta(c) + eta, eta ~ N(0, (0.1 * beta(c) * clip(NDVI,0,1))^2); EuroSAT has no biomass labels. Each seed redraws disjoint per-class splits (200 train, 50 calibration, 100 test, 200 public) and retrains every model. Stand-ins: five small from-scratch CNNs A0-A4 (different widths, depths, activations, input transforms: identity, flip, blur, gain jitter); A6 = random forest on spectral indices; P = a small public CNN standing in for the ImageNet backbone (the attacker holds it); A1s/A2s/A3s = fine-tunes of P (head / full / partial) behind flip / blur / gain transforms; B1-B3 = fine-tunes of P with no transform (identical-lineage clones); S = the attacker's surrogate. No ViT, no SAR (EuroSAT-MS has no co-registered Sentinel-1), one operator, nothing on-chain built. Committees: independent (A0-A4 + A6), shared (A0, A1s, A2s, A3s, A4, A6), bigc = experiment B (B1-B3 + A0, A1, A4, A6). Attacks: targeted to Forest, L_inf, eps = 8/255, PGD-100 (step eps/4), a momentum + input-diversity ensemble on S+P, EOT through P over the verifiers' public transforms, a direct +/-eps band shift on A6, and coalitions crafted jointly on stolen models. Attacker cost is counted in stolen weight files (P and S free).

V3 RESULTS (pre-registered, hash-locked code, 20 seeds on the author's Mac, every number re-derived from raw votes by an independent script with 0 mismatches):
- H3, primary (experiment B): at the plain threshold t* whose clean correct-mint rate is closest to CFA-BFT's (t* = 6 of 7 in 18 seeds, 5 of 7 in 2), Delta = spoof(plain at t*) - spoof(CFA). C1-anchored attacks {P, C1, C1+A0+A1}: CFA better/worse/tied in 0/7/13 seeds, median 0.00 pp, two-sided sign p = 0.016 against CFA. Cross-cluster attacks {P+A0+A1, A0+A1+A4, P+A0+A1+A4}: 0/20/0, median -1.19 pp, p = 1.9e-6. Both quorums: same. Pre-registered verdict: null, "the design claim fails in its best case". Arithmetic: with one 3-member cluster and 4 singletons, 4-of-5 clusters mints whenever 6-of-7 agents does, plus extra cases, so its spoof rate can never be below 6-of-7's. Exploratory, post hoc: against a randomized plain quorum interpolated between thresholds to match liveness exactly, CFA is better on C1-anchored attacks (20/20 seeds, median +1.59 pp) and worse on cross-cluster attacks (20/20, median -0.66 pp).
- H2: transfer-only attacks (0 files) stay at or below 2.3% fake mints on every committee and rule (independent: clean 0.4%, S 0.6%, P 0.7%, ensemble 1.2%, EOT 0.9%). All CNN weights stolen: 22.9% (independent), 23.7% (shared), 23.5% (bigc) under plain voting.
- Fewest stolen files whose best attack reaches 5% / 10% pooled fake mints: independent 5/5 (3 files reach 4.8%); shared 2/5 (EOT through P + stolen A0 + A4: 6.2%; the same attack gives 2.4% on the independent committee); bigc plain 2/5, CFA 3/6 at 6.5 pp lower clean liveness.
- Audit sensitivity: independent committee never merged (20/20); shared merged in 8/20 (either-direction rule), 1/20 (bidirectional rule); clones merged in 19/20. Transfer from P (PGD-100) into A1s/A2s/A3s: 2.5/3.7/9.4% (EOT: 6.9/5.5/9.3%); into the clones 9-11%; into independent agents about 1%. v2's PGD-20 probes were higher (A3 26%).
- H5 (audit-triggered tightening more efficient in merged seeds): one-sided permutation p = 0.12, not supported. H4: both quorums never mints a spoof plain voting would not; clean liveness cost 2.6 pp (shared), 6.6 pp (bigc).
- G5: gate-blind quantity attack gives 7.19 Mt CO2e over-issuance per 1,000-tile seed. Eq. (1) band: 4.8% honest false rejection; a gate-aware attacker still passes 1.02 Mt after G5 (-86% pooled; per-seed median -77%; one seed +11%); analytic cap 2.40 Mt. Empirical percentile bands reject 63-74% of honest tiles (v2's "96% cut" withdrawn).
- A6 under the direct band shift: 2.6% Forest (clean 0.4%). White-box PGD-100 success 39-60% across agents; ceiling is physical (SeaLake 3%; 94% overall at 16/255). Certificates: smoothing radius ceiling 0.62 vs attack L2 5.85. GPU-vs-CPU device check: at most 0.33 pp.
- v2 (10 seeds, PGD-20) showed the same pattern at lower attack strength (all-CNN 18.0%).

PROPOSED NARRATIVE ("count keys, not votes"; direction approved by the author, pending this council). Thesis: transferability alone does not defeat a trained committee; it changes the attacker's price. The security parameter is the number of verifier weight files the attacker holds, and a shared public backbone lowers it from 5 to 2 (for 5% fake mints). The audit is an admission instrument (find and exclude, retrain or re-operate correlated verifiers), not a vote-weighting scheme; cluster-weighted voting buys no safety at fixed liveness (pre-registered null). Contributions: (1) threat model + FMV; (2) stolen-weight fault model with a measured security parameter; (3) the audit as an admission instrument with measured sensitivity; (4) a pre-registered negative result on CFA-BFT with its arithmetic and an exploratory trade-off; (5) G5 as a cap with measured false rejection. Title chosen by the author: "A Zero-Trust Multi-Agent Oracle Framework for Carbon Credit Verification" (dropping "Adversarially-Robust"). Section plan: I intro 0.75 p; II related work 0.6 p with positioning table; III framework 1.3 p (threat model, reference deployment vs stand-ins, audit, voting rules as tested, attestation/gates/disputes labelled specified-only); IV evaluation 2.2 p (setup + pre-registration; transfer vs coalitions; fault-model figure; audit sensitivity; H3 null + arithmetic + exploratory panel; G5 table; A6, certificates, attack ceiling; scope table); V 0.35 p. Figures as standalone Python scripts: Fig. 1 pipeline; Fig. 2 stolen files vs best spoof rate per committee; Fig. 3 H3 per-seed deltas plus the exploratory panel.

THE QUESTION. Is this narrative defensible at a top-tier IEEE venue, and what must change before any manuscript text is written? Specifically: (a) Does the paper still carry a publishable contribution once CFA-BFT is a null, and is "count keys, not votes" the right framing? (b) Is the "5 files vs 2 files" claim sound (coarse attack-condition grid, EOT through P counted as free, max over pooled means), and is a stolen-weights threat realistic for dMRV verifiers? (c) How should the paper handle the gap between the 7-agent framework (ImageNet CNNs, ViT, SAR) and the PoC stand-ins without overclaiming: keep the framework as a "reference deployment", or shrink the paper to what was tested? (d) Is "Zero-Trust Multi-Agent Oracle Framework" in the title honest when attestation, gates G1-G4 and the contract are specified-only? (e) What will a hostile reviewer attack first, and is there any cheap analysis on the saved votes and JSON files (no new training) that should run before writing?

STAKES. The paper's central mechanism failed its own pre-registered test. A wrong framing either buries a solid negative result or overclaims and gets rejected.

# Advisor responses

## The Contrarian
What survives: one paired effect and one proposition. Neither matters unless you answer this. EuroSAT is Sentinel-2, and Sentinel-2 is free. If the verifier downloads the tile from Copernicus itself, every pixel attack fails, with no ML defense needed. Your own VRA already binds an image hash and a satellite pass. Explain why the pipeline accepts imagery from the developer (commercial or drone data, or preprocessing the developer runs) or the paper has no adversary. Also justify $\epsilon = 8/255$. It is a habit carried over from ImageNet, and white-box success is 94% at $16/255$.

The audit cannot see your headline result. The shared cluster sets your security parameter, yet the audit merges it in only 8/20 seeds (1/20 under the bidirectional rule). The damage comes from $P$, which the audit never tests, at 2.5–9.4% transfer, far below $\tau = 0.35$. Your contribution (2) refutes your contribution (3). Sweep $\tau$ over the saved $\rho_{ij}$ values and the $P$-to-verifier rates to get a detection ROC.

Your own protocol leaks the keys. The BLS signer bitmap shows which verifiers agreed on each minted tile. That is a label oracle an attacker can use to extract each verifier. "Zero-Trust" cannot headline a result whose security depends on operators keeping weights secret. Drop it.

The "5 vs 2" gap is an artifact of the cutoff. Was 5% pre-registered? Three files already give 4.8% on the independent committee. Both counts are upper bounds from a coarse grid. And nobody deploys from-scratch CNNs trained on 200 tiles per class. Lead with the paired ablation instead: same seed, same stolen A0 and A4, 2.4% vs 6.2%, with a per-seed sign test.

The H3 null follows from set inclusion. At $t^* = 6/7$ the test had zero power in 18 of 20 seeds. State it as a proposition. Then use the saved votes to compare the adaptive attacker's best case under CFA against liveness-matched plain voting at equal file budget.

G5's 4.8% false rejection is just the tail of the model that generated the data. Bands fitted without that model reject 63–74% of honest tiles.

Cut the paper down to what was tested. Your reference C1, three ImageNet fine-tunes, is exactly what your data says to reject.

## The First Principles Thinker
The goal: stop a developer who controls the input from minting fraud. Security lives, in order, in pixel provenance, weight confidentiality and lineage. Voting comes last; at fixed liveness it only relocates risk. Your publishable claim inverts your premise: transfer alone barely dents BFT's per-compromise cost; a public backbone discounts it.

You skipped provenance. EuroSAT is open Sentinel-2. If the oracle checks the VRA image hash against the Copernicus product, pixel-level green-spoofing there is impossible and every committee number is moot; if not, the hash binds only the attacker's pixels. Say first why a verifier cannot re-derive the tile (developer-side compositing, commercial VHR, drone).

Confidentiality. 'Count keys' makes secret weights the security parameter: a trust assumption that contradicts 'Zero-Trust' more than the specified-only gates do. Your PoC has one operator: five files, one breach. The signer bitmap leaks per-verifier decisions: 0 files still means query access. Count independent trust domains. Drop 'Zero-Trust'.

Lineage. The 6.2% two-file attack steals A0 and A4 and reaches A1s/A2s/A3s through $P$. The audit graph omits $P$. Reference C1 is fine-tuned from public ImageNet checkpoints: free partial keys. Shrink to the tested committees.

Arithmetic decided H3 once nearest-threshold matching picked 6-of-7 in 18/20 seeds. Report it. The informative result is the exact-liveness trade, and the attacker chooses the coalition.

On saved data: (1) Envelope $b(k)$, the max fake-mint rate over attacks using $\le k$ files, per committee and rule including the matched randomized quorum, with seed-bootstrap intervals. At 10% the gap is 5 vs 5; three independent files give 4.8%, so '5 vs 2' may be '3 vs 2'. (2) Add $P$ as an audit node: does $P$-to-verifier transfer (2.5-9.4% vs $\approx$1%) separate fine-tunes from independents in all 20 seeds? If yes, audit against public checkpoints, not peers. If not, contribution (3) dies.

## The Expansionist
Publishable, and bigger than the draft claims.

**Name the parameter.** Define $\kappa_\alpha$: the fewest verifier weight files whose best attack reaches $\alpha$ pooled fake mints. BFT's $f$ counts machines; $\kappa_\alpha$ counts keys (weight files, never BLS signing keys) and ports to any ML oracle committee. The fall from $\kappa_{5\%} = 5$ to $2$ previews foundation-model monoculture: once every vendor fine-tunes Prithvi, the attacker's free surrogate is everyone's ancestor. Is the threat realistic? Yes. Leaks, insiders and open-sourced models hand over keys; query-API extraction approximates them.

**Generalize the null.** One dissenter sinks at most one cluster. So for any partition, plain $t$-of-$n$ acceptance implies CFA-BFT acceptance whenever $t \ge n - K + \lceil 2K/3 \rceil$ (bigc: $t \ge 6$). Stated as a proposition, the null sets a bar for every cluster-weighted oracle.

**A second thesis is hiding: anchor on what keys cannot buy.** A6 holds green-spoofing to 2.6% under a direct band shift. G5 caps quantity-inflation at 2.40 Mt per 1,000 tiles whatever the attacker holds. Tie the specified-only parts to measurements: weight hashes count keys on-chain, G2 admits audit-distinct lineages, FMV per stolen key sizes the bond. Keep the reference deployment; C5's SAR, if the oracle fetches it, sits beyond developer reach. But fix C1. Three verifiers on free public backbones are exactly the setup your data penalize.

Retitle: "Count Keys, Not Votes: Pricing Adversarial Fraud in AI-Verified Carbon Credits."

**Before writing, score every mechanism from saved votes in one currency, $\kappa_\alpha$ at matched liveness:**
1. Audit-gated remediation: in each seed, replace each verifier the audit merged (8/20 seeds, either-direction) with the saved votes of its from-scratch counterpart. Contribution (3) is missing exactly this number.
2. CFA-BFT against the randomized quorum across all $\alpha$, which puts H3 and the thesis on one axis.
3. An A6-veto rule.
4. Per-seed $\kappa_\alpha$ distributions instead of max-of-pooled-means.

Sweep $\tau$ against known lineage labels to get an ROC that registries could mandate. All of this is post hoc; label it exploratory.

## The Outsider
A cold reader hits the mismatch before any number. The title promises a zero-trust multi-agent framework; the abstract admits the core rule failed and nothing on-chain exists. That is the first attack. "Multi-agent" now signals LLM agents. Name the finding in the title.

A measurement paper survives. Its result: one 2-file attack yields 6.2% fake mints on the shared committee, 2.4% on the independent one. Lead with that. "5 versus 2" lives at one threshold; at 10%, both committees need 5 files, and 3 files already reach 4.8% on the independent one. Did 4-file coalitions run? Pick the best attack on 10 seeds; report it on the other 10.

"Count keys" collides with the BLS signing keys in your attestation. Say "count stolen models". Then answer every reader's question: why steal weights, not the signing key? Weights leak through publication, vendor reuse or audit disclosure without a compromised node. Without that sentence, the fault model reads as diluted node compromise.

The audit probes the wrong pair. The 2-file attack rides transfer from P, outside the committee: 2.5–9.4% into its fine-tunes, about 1% into independent ones. Pairwise $\rho_{ij}$ at $\tau = 0.35$ catches clones (19/20) and mostly misses this (8/20; 1/20 bidirectional). Test a public-ancestor probe on the saved runs.

The reference deployment contradicts the evidence. C1 is the shared-lineage configuration your thesis now excludes, and one P does not model three distinct ImageNet checkpoints. Cut it. Describe what ran.

The H3 null is set inclusion. With one 3-member cluster, $\lceil 2K/3 \rceil = 4$ of 5 clusters mints on a superset of 6-of-7, so 18 of 20 seeds could not favour CFA. Lead with that proposition; "best case" invites the reply that the test was unwinnable.

Report G5 relative to honest issuance; megatonnes from a synthetic $\beta(c)$ read as field estimates.

## The Executor
The framing holds up. The evidence behind it is not ready to write from yet. None of the steps below needs retraining.

1. **Headline.** Three stolen files already reach 4.8% on the independent committee. At 10%, both committees need all five. "5 vs 2" therefore holds only for cut-offs near 4.8–6.2%, and the coarse attack grid means "fewest files" is only an upper bound. Pick each committee's best attack on seeds 0–9 and report its rate on seeds 10–19. Open the abstract with the paired contrast at $k = 2$: the same attack gives 6.2% vs 2.4%, with a per-seed sign test. Fig. 2 should plot curves over $k$. Rerun the two-file coalition without EOT.

2. **Audit.** Sweep $\tau \in [0.05, 0.5]$ over the saved $\rho_{ij}$. Compare merges among clones and fine-tunes against false merges among independents. The shared committee merged in only 1/20 seeds under the bidirectional rule. Probe with your momentum + input-diversity attack, not PGD-100; v2's PGD-20 probe reached 26% on A3. Add an exploratory public-ancestor probe, $\rho_{P \to i}$, on calibration data.

3. **H3.** State the containment arithmetic as Proposition 1 with a three-line proof. It explains the 0/7/13 split and answers "why run 20 seeds?" before a reviewer asks it.

4. **G5.** The Eq. (1) band is circular, because the gate and the labels come from the same generator. Put both bands in one table. The empirical band rejects 63–74% of honest tiles. Take "−86%" out of the abstract.

5. **Clusters.** Delete "5 expected clusters." Your audit data suggest C1 would rarely merge at $\tau = 0.35$.

6. **Space.** The plan is already 5.2 pages before references.
   - Use one Sec. III table: component, reference, stand-in, tested or specified-only.
   - Make Fig. 1 single-column, with dashed boxes for the parts you did not build.
   - Cut the positioning and scope tables.
   - Trim to 22 references.

7. **Title.** "Zero-Trust … Framework" names the parts you did not build. Retitle on the finding, e.g. "Count Keys, Not Votes: Stolen-Weight Faults in AI-Verified Carbon Credits." ZT-MAOF stays as the system name in the text.

8. **Threat model.** One paragraph is enough. An insider or a vendor breach leaks weights. Verifiers fine-tuned from a published Earth-observation backbone give the attacker P for free.

A hostile reviewer will say first that "two files is a toy-CNN artifact." Concede the number. Defend the method and the direction of the effect.

# Peer reviews (anonymized: A = Expansionist, B = Outsider, C = Contrarian, D = Executor, E = First Principles Thinker)

## Reviewer 1
**1. Strongest: E.** It ranks where security lives: pixel provenance, weight confidentiality, lineage, then voting. Only E sees that one operator makes five files one breach; count trust domains, not files. Its audit test is falsifiable: if $\rho_{P\to i}$ does not separate fine-tunes from independents in all 20 seeds, contribution (3) dies. D plans execution better (5.2 pages before references) but ignores provenance.

**2. Biggest blind spot: A.** It pushes the overclaim the stakes warn against. Its "what keys cannot buy" thesis rests on the two weakest numbers. A6's 2.6% green-spoofing rate comes from a heuristic band shift, not an attack on its fitted trees. G5's 2.40 Mt cap uses a band cut from Eq. (1), the generator that made the labels. Its remediation test presumes detection; the audit fired in 8 of 20 seeds.

**3. Missed by all five.**
- G3 is vacuous: certified radius tops out at $r_{\max}=0.62$ against attacks of $\|\delta\|_2=5.85$. The "Robustness" in VRA certifies nothing at $\epsilon=8/255$.
- Every fake-mint rate pools nine source classes, SeaLake included. Fraudsters enroll pasture, not lakes. Report the worst class from saved votes. It should define $\kappa_{5\%}$, and transfer alone may clear $5\%$.

## Reviewer 2
**1. Strongest: E.** It rebuilds the argument instead of patching it: security sits in provenance, then weight confidentiality, then lineage; voting comes last. Only E sees that one operator makes five files one breach, so count trust domains, not files. Its $P$-node test says when contribution (3) dies. D alone checked the page budget: 5.2 pages before references.

**2. Biggest blind spot: A.** It overclaims. Its second thesis rests on A6's 2.6% and G5's 2.40 Mt cap. That cap is circular; Eq. (1) made both the labels and the band (C, D). It misses three files at 4.8% and half-raises provenance: if the oracle fetches SAR, why not Sentinel-2? Its proposition, $t \ge n-K+\lceil 2K/3\rceil$, holds. Keep it.

**3. Missed by all: A6.** It sits in every committee. Only a direct $\pm\epsilon$ band shift targeted it; its file never counts as stolen. Tree-ensemble evasion (Kantchelian et al., ICML 2016) on a stolen forest needs no training. On the saved votes, flip A6 to Forest and count failed green-spoofing attempts that then mint. A large share means A's $\kappa_\alpha$ prices one under-attacked forest, not stolen weights.

## Reviewer 3
**1. Strongest: E.** It is the only response that questions what the new security parameter counts: with one operator, five stolen files are one breach. That is BFT's error again, one level up. Its kill test for contribution (3): add $P$ as an audit node; the fine-tunes must separate from the independents in all 20 seeds. C is close.

**2. Biggest blind spot: A.** Its "second thesis" rests on the two weakest numbers. G5's 2.40 Mt cap is analytic under Eq. (1), the same equation that generated the labels. A6's 2.6% comes from a direct band shift, not from an attack on a stolen A6. A notes that oracle-fetched SAR is beyond developer reach. So is free Sentinel-2.

**3. All five missed composition.** Green-spoofing and quantity-inflation are scored apart, but an attacker chains them. G5's band is indexed by $\beta(c)$. Unless $c$ comes from outside the committee (a prior-year map), a spoofed tile faces the Forest band and the 2.40 Mt cap no longer applies. Price it from the saved votes: sum the Forest-band ceiling minus honest issuance over the fake mints, per stolen file. Every rate is also per attempt. If a rejected (tile, pass) can be resubmitted, even 2.4% compounds, and the randomized quorum collapses to its lenient threshold.

## Reviewer 4
**1. Strongest: E.** Only E sees the thesis repeat the error it diagnoses: the draft faults BFT for pricing each verifier as a separate compromise, then counts weight files the same way. One operator, five files, one breach. It also ranks provenance first and gives contribution (3) a kill test: $P$ as an audit node. D, the better checklist, misses provenance.

**2. Biggest blind spot: A.** It lets the oracle fetch SAR beyond developer reach, never the equally free Sentinel-2. Its "second thesis" stands on the weakest numbers: G5's 2.40 Mt cap needs a band built from the label generator (empirical bands reject 63–74% of honest tiles); A6's 2.6% never faced a tree-aware attack. Prithvi monoculture from one small CNN is overreach.

**3. Missed by all.** Every rate pools all source classes, SeaLake included, yet no developer attempts green-spoofing on a lake. From saved votes, recompute $\kappa_{5\%}$ and H2 on Pasture and HerbaceousVegetation; both could move. Rates are also single-shot. E's "query access" stops short: an attacker who resubmits gets the per-tile union over attacks, not the max of pooled means. Unless rejection forfeits bond, H2's 2.3% is a per-try rate, not a ceiling.

## Reviewer 5
**1. Strongest: E.** It attacks preconditions before numbers and orders the defenses: provenance, weight confidentiality, lineage, then voting. Only E sees that one operator makes five files one breach: count trust domains, not keys. Its decisive test: does $P$, as an audit node, separate fine-tunes from independents? If not, contribution (3) dies.

**2. Biggest blind spot: A.** It inflates where others audit. It extrapolates $\kappa_{5\%}: 5 \to 2$ to foundation-model monoculture, though three independent files reach 4.8%. It concedes oracle-fetched SAR escapes the developer, never asking the same of free Sentinel-2. Both "keys cannot buy" anchors fail: G5's cap inherits the Eq. (1) generator; A6 never faced green-spoofing with its model stolen.

**3. Missed by all five.** H4 is set inclusion too: both quorums is CFA plus plain $\lceil 2n/3 \rceil$ voting, so it cannot mint what plain rejects. Only its liveness cost is data. Pooled rates mix SeaLake and Highway with the Pasture and crop tiles a forestry developer would submit. Report $\kappa_\alpha$ and FMV per source class from saved votes. Knight and Leveson (1986) rejected failure independence in N-version software. Cite it before a reviewer does.

# Chairman verdict

## Where the Council Agrees

The H3 null comes from arithmetic, not from bad luck. With one three-member cluster and four singletons, any tile that $6$ of $7$ agents accept is also accepted by $4$ of $5$ clusters. So in the 18 seeds where matching picked $t^*=6$, CFA could not win. State this as Proposition 1, using the Expansionist's general form: plain $t$-of-$n$ acceptance implies CFA acceptance whenever $t\ge n-K+\lceil 2K/3\rceil$. Drop "fails in its best case."

"5 vs 2" is fragile. The cut-offs were pre-registered (fact note 1). But three independent files already reach 4.8%, and both committees need five files at 10%. No 4-file coalition ran, and no 2-file attack without $P$ ran, so every count is an upper bound. The paired 2-file contrast is the better headline.

The audit misses the mechanism behind the main result. The damage comes from transfer out of $P$, which sits outside the committee. Pairwise $\rho_{ij}$ at $\tau=0.35$ catches clones (19/20) but mostly misses fine-tunes (8/20; 1/20 under the bidirectional rule).

Reference C1 is exactly the setup the data penalize. The Eq. (1) G5 band is circular. "Zero-Trust" names parts that were never built and depends on weights staying secret, while the signer bitmap leaks how each verifier voted.

## Where the Council Clashes

**Scope.** The Expansionist keeps the reference deployment because SAR fetched by the oracle is out of the developer's reach. The others shrink the paper to what ran. Four reviewers caught the flaw: an oracle that can fetch Sentinel-1 can also fetch free Sentinel-2, and then there is no pixel-level adversary. Shrink.

**Size.** The Expansionist pitches $\kappa_\alpha$ (the fewest stolen files that reach $\alpha$ fake mints) as a parameter that carries over to other oracles and points toward foundation-model monoculture. The Contrarian thinks only one paired effect and one proposition survive. Keep the notation and drop the extrapolation.

**Unit.** Count files, trust domains (First Principles, backed by all five reviewers), or "stolen models" (the Outsider, because "keys" gets confused with BLS signing keys). The draft faults BFT for pricing each verifier as a separate compromise, then counts weight files the same way. With one operator, five files are one breach. Count stolen models per trust domain.

## Blind Spots the Council Caught

- The pooled rates include SeaLake. A developer would submit Pasture or HerbaceousVegetation, and transfer alone may clear 5% on those classes. That would break the first half of the thesis.
- A developer who resubmits gets the per-tile union over all attacks. A randomized quorum then falls back to its lenient threshold, unless a rejection forfeits the bond.
- A6 faced only a heuristic band shift. It never faced tree-ensemble evasion (Kantchelian et al., 2016) on a stolen copy.
- G5's band uses $\beta(c)$, where $c$ is the committee's own vote. After green-spoofing, the tile is judged against the Forest band, so chained quantity-inflation is not bounded by the 2.40 Mt cap.
- G3 certifies nothing: $r_{\max}=0.62$ against $\|\delta\|_2=5.85$.
- H4 also follows from set inclusion. Only its liveness cost is real data.

## The Recommendation

Defensible as a measurement paper with a pre-registered negative result. Not defensible as a framework paper.

**Claim:**
1. The threat model and FMV. Open by explaining why verifiers cannot download the tile themselves (compositing, commercial VHR, drones) and how weights leak (insiders, vendor reuse).
2. Transfer alone stays low, while a shared public ancestor raises one 2-file attack from 2.4% to 6.2% (per-seed sign test). Report $\kappa_\alpha$ as an upper bound, with the assumption of separate operators stated.
3. Proposition 1 and the null, with H4 as a corollary.
4. The audit as an admission check: it catches clones and misses lineage from a public ancestor.
5. G5 with both bands in one table, reported relative to honest issuance.

**Drop:** "Zero-Trust" and "Framework" from the title (the author decides; the council advises naming the finding), the word "keys", "5 expected clusters", reference C1, "−86%" in the abstract, any robustness claim for G3, and the monoculture extrapolation.

**Exploratory:** the liveness-matched randomized quorum, scored at the attacker's best coalition per file budget. Put the specified-only parts in one Sec. III table and draw them as dashed boxes in Fig. 1. Cut the positioning and scope tables; the plan already fills 5.2 pages before references.

A hostile reviewer will attack provenance first, then the 200-tile toy CNNs and $\epsilon=8/255$. Concede the numbers. Defend the method and the direction of the effect.

**Run before writing (exploratory, saved data only):**
1. Recompute H2, $\kappa_{5\%}$ and $\kappa_{10\%}$ per source class and as per-tile unions over attacks, with seed-bootstrap intervals. Pick each committee's best attack on seeds 0–9 and report it on seeds 10–19.
2. Add $P$ as an audit node. Does $\rho_{P\to i}$ separate fine-tunes from independents in 20/20 seeds? Sweep $\tau$. If it does, recompute $\kappa_\alpha$ with flagged verifiers swapped for their from-scratch counterparts. If not, the audit becomes a limitation.
3. Force A6 to vote Forest and count how many failed green-spoofing attempts then mint.
4. Compute the chained bound: Forest-band ceiling minus true stock over fake-minted tiles, per stolen file.

## The One Thing to Do First

Write one script over the saved votes that recomputes every fake-mint rate per source class and as a per-tile union over attacks, then re-derives H2 and both file counts. If transfer alone clears 5% on Pasture, the thesis inverts, and everything else waits until that is known.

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
