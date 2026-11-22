## Methodology

This section presents the design of the **Zero-Trust Multi-Agent Oracle Framework (ZT-MAOF)**, a systems contribution intended to close the composed gap identified by the six-persona council review of the 114-paper corpus: the absence of any system that (a) subjects a remote-sensing perception layer to a stated, realistic adversarial threat model, (b) runs the resulting verdicts through a multi-agent consensus mechanism whose fault-tolerance proof is explicit about *correlated* (transferability-induced) failure rather than only independent or intentionally colluding Byzantine behavior, and (c) binds the outcome to an on-chain minting decision via a verifiable robustness attestation rather than a bare node signature. Every subsection below traces back to a specific, named finding in the council's Research Gap / Innovation Vector analysis.

### System Overview

ZT-MAOF is organized as a six-layer pipeline spanning off-chain perception/consensus and on-chain settlement. It deliberately separates *sensing*, *adversarial stress-testing*, *heterogeneous verification*, *correlated-failure-aware consensus*, and *cryptographic oracle binding* into independently auditable stages. The diagram below marks the off-chain/on-chain trust boundary explicitly, because that boundary is exactly where the council's "oracle problem" — raised identically across all six personas — lives.

```
                              OFF-CHAIN (untrusted / adversarial environment)
 ┌────────────────────────────────────────────────────────────────────────────────┐
 │  L0: DATA INGESTION                                                            │
 │   EuroSAT-MS (13-band Sentinel-2, 10 LULC classes) + EuroSAT-SAR (Sentinel-1   │
 │   VV/VH) tiles  →  preprocessing (band scaling, cloud/shadow flag, NDVI proxy) │
 └───────────────────────────────────┬────────────────────────────────────────────┘
                                      ▼
 ┌────────────────────────────────────────────────────────────────────────────────┐
 │  L1: ADVERSARIAL THREAT SIMULATION ("green-spoofing" / "quantity-inflation")   │
 │   FGSM / I-FGSM / PGD / band-focused FGSM generator, ε-sweep, white-box +      │
 │   black-box (surrogate-transfer) + adaptive (voting-rule-aware) variants       │
 └───────────────────────────────────┬────────────────────────────────────────────┘
                                      ▼
 ┌────────────────────────────────────────────────────────────────────────────────┐
 │  L2: HETEROGENEOUS VERIFIER COMMITTEE (N=7 agents, K=5 correlation clusters)   │
 │   ┌─────────────┐ ┌─────────────┐ ┌──────────┐ ┌──────────┐ ┌───────────────┐ │
 │   │ C1: ImageNet-│ │ C2: ViT-B/16│ │C3: Mobile │ │C4: rule- │ │C5: Sentinel-1 │ │
 │   │ CNN family   │ │(Transformer)│ │NetV3 (edge│ │based NDVI│ │SAR classifier │ │
 │   │(ResNet-50,   │ │             │ │ CNN)      │ │/NDWI/BSI │ │(VV/VH, no     │ │
 │   │ DenseNet-121,│ │             │ │           │ │(non-diff-│ │ shared optical│ │
 │   │ EfficientNet-│ │             │ │           │ │erentiable│ │ backbone)     │ │
 │   │ B0)          │ │             │ │           │ │)         │ │               │ │
 │   └─────────────┘ └─────────────┘ └──────────┘ └──────────┘ └───────────────┘ │
 │   Each agent emits: {class, CDI regression estimate, confidence,               │
 │   certified-robustness radius r_i (randomized smoothing), model/weights hash}  │
 └───────────────────────────────────┬────────────────────────────────────────────┘
                                      ▼
 ┌────────────────────────────────────────────────────────────────────────────────┐
 │  L3: CORRELATED-FAILURE-ADJUSTED CONSENSUS (CFA-BFT)                           │
 │   Pairwise transferability audit → cluster collapse → Effective Independent    │
 │   Verifier Count (EIVC) → cluster-quorum vote → benign-shift disambiguation    │
 └───────────────────────────────────┬────────────────────────────────────────────┘
                                      ▼
 ┌────────────────────────────────────────────────────────────────────────────────┐
 │  L4: VERIFIABLE ROBUSTNESS ATTESTATION (VRA)                                   │
 │   t-of-n threshold-BLS aggregate signature over {consensus class, consensus    │
 │   CDI, min certified radius, cluster diversity, freshness epoch, content hash} │
 └───────────────────────────────────┬────────────────────────────────────────────┘
════════════════════════════════════ │ TRUST BOUNDARY ═════════════════════════════
                                      ▼                          ON-CHAIN (trusted-by-construction)
 ┌────────────────────────────────────────────────────────────────────────────────┐
 │  L5: SMART CONTRACT ORACLE BINDING                                            │
 │   VerifierRegistry (stake, cluster-id, admission credential)                   │
 │   → mint() precondition check (signature, cluster diversity, radius ≥ r_min,   │
 │     freshness, class/regression consistency)                                   │
 │   → on success: CarbonCreditToken.mint() ; on failure: DisputeResolution       │
 │     (Kleros/TrueBit-style staked-juror arbitration) + bond slashing to buffer  │
 │     pool                                                                        │
 └────────────────────────────────────────────────────────────────────────────────┘
```

Two design choices here map directly onto the council's convergent findings. First, L2's committee is partitioned into **correlation clusters**, not just individual models, because the Adversarial ML, Remote Sensing, Blockchain Oracle, and Multi-Agent Systems personas independently identified that nominally independent verifier nodes sharing a pretrained backbone (or a satellite provider) collapse to a single point of failure under transferable perturbations. Second, the trust boundary is drawn *after* a cryptographically-bound attestation (L4) rather than after a raw model output, because four personas separately named "no verifiable/attestable proof that a robustness property was actually satisfied before minting" as the single most load-bearing missing artifact.

### Data Ingestion (EuroSAT)

**Dataset.** We use EuroSAT (Sentinel-2, 13 spectral bands, 64×64 px tiles at 10 m/px, 10 land-cover classes, 27,000 labeled tiles) and its companion EuroSAT-SAR release (co-registered Sentinel-1 GRD, VV/VH polarization) as a controlled, open, and fully reproducible stand-in for a real digital-MRV (dMRV) satellite pipeline. The ten EuroSAT classes are: `AnnualCrop`, `Forest`, `HerbaceousVegetation`, `Highway`, `Industrial`, `Pasture`, `PermanentCrop`, `Residential`, `River`, `SeaLake`.

For carbon-MRV purposes we partition these into three tiers by carbon relevance:

| Tier | Classes | Carbon-MRV role |
|---|---|---|
| High-stock (spoof target) | `Forest`, `PermanentCrop` | Stand-in for REDD+/afforestation "compliant" classes that credit issuance depends on |
| Transitional (spoof origin) | `HerbaceousVegetation`, `Pasture` | Stand-in for degraded/regenerating land whose classification determines additionality |
| Baseline / non-forest (negative control) | `AnnualCrop`, `Industrial`, `Residential`, `Highway`, `River`, `SeaLake` | Ground truth for "no credit" land use; used to construct green-spoofing pairs |

**Preprocessing.** Tiles are min–max scaled per band to [0, 1] using band-wise statistics computed on the training split only, to avoid test-set leakage. We keep the full 13-band Sentinel-2 tensor for the multispectral agents rather than collapsing to an RGB composite, specifically so that band-focused attacks (below) stay representable; a false-color RGB rendering is generated separately, only for the human-auditable dispute-resolution interface, never for a verifier agent's decision path. Tiles split 70/15/15 (train/val/test), stratified by class, across five random seeds for statistical reporting. For the SAR agent, EuroSAT-SAR tiles are co-registered to the same geographic footprints where available. Where no matched SAR tile exists, we synthesize a coarse SAR-physics proxy — speckle-noise injection plus a backscatter-intensity transform calibrated to Sentinel-1 statistics — so that Cluster C5 in Figure L2 always has a non-optical member. This operationalizes the "sensor-physics-diverse consensus" the Remote Sensing persona flagged as untested, since existing ensembles diversify only architecture within a single modality.

**Continuous regression proxy label.** EuroSAT provides only discrete land-cover labels. The council's central, four-persona-endorsed gap is that no adversarial-robustness work targets the *continuous* regression outputs (AGB/SOC/canopy-height) that actually set token quantity — discrete labels alone cannot exercise that surface. To make the regression attack path testable without fabricating ground-truth biomass data, we construct a synthetic **Canopy Density Index (CDI)** proxy label per tile, following standard NDVI–biomass allometric-proxy practice in the remote-sensing literature: CDI = clip(NDVI, 0, 1) × β(class) + ε, where NDVI is computed from the red (B04) and near-infrared (B08) bands, β(class) is a class-conditional biomass coefficient set to plausible tC/ha ranges (`Forest` ≈ 250, `PermanentCrop` ≈ 80, `Pasture` ≈ 40, `HerbaceousVegetation` ≈ 60, all other classes ≈ 5), and ε is heteroscedastic Gaussian noise scaled to canopy heterogeneity within the class. CDI then converts to tCO2e/ha via the standard 3.67 C→CO2 mass ratio. We label this construction explicitly as a *proxy*, not ground truth, and flag the limitation again in the Evaluation Plan.

**Why EuroSAT is a reasonable proxy.** EuroSAT is not a carbon-MRV product. The Remote Sensing persona's caveat — that documented real-world carbon-market fraud to date has been overwhelmingly procedural (phantom credits, non-additionality, double registration) rather than pixel-level evasion — is taken seriously here, not dismissed. Three reasons, each supported by the council's own convergent findings, justify using it anyway. First, it is Sentinel-2-derived, 13-band, and land-cover-labeled, making it structurally the closest open, fully-reproducible benchmark to the imagery a real dMRV pipeline consumes — and it is the dataset on which the corpus's own most directly on-point green-spoofing evidence was already produced: band-focused FGSM [5], accuracy collapsing from 96.7% to as low as 54–80% under attack [5, 13]. Second, no paper in the 114-paper corpus formally composes *any* remote-sensing model — real or proxy — with a correlated-failure-aware consensus protocol and an on-chain minting precondition, so the marginal scientific contribution of this framework is the *composition*, not the fidelity of any one dataset; EuroSAT lets that composition be built, tested, and released as an open benchmark today. Third, using a synthetic, disclosed regression proxy (CDI) rather than a fabricated real-world biomass claim keeps the quantity-inflation experiments honest about what they are and are not evidence of. We do not claim that EuroSAT-FGSM attack rates represent the dominant real-world fraud vector. We do claim that the framework generalizes, by construction, to any Sentinel-2/Planet/Maxar-fed classification-plus-regression dMRV model once one is substituted in — which is the artifact the council found missing.

### Adversarial Noise Injection (FGSM)

**Threat model.** We instantiate two attacker objectives directly grounded in the council's naming of the threat:

1. **Green-spoofing (classification-level).** An attacker perturbs a tile whose true class is a Baseline/non-forest tier class (e.g., recently cleared land correctly imaged as `AnnualCrop`/`HerbaceousVegetation`) so that the verifier committee classifies it as a High-stock tier class (`Forest`/`PermanentCrop`), fabricating an afforestation or avoided-deforestation claim. The inverse direction — masking active clearance so a `Forest` tile continues to register as `Forest` — is modeled symmetrically, as a targeted attack toward the *same*-class label under a perturbed, partially-cleared image.
2. **Quantity-inflation (regression-level).** An attacker perturbs a tile *without changing its predicted class at all* — evading any classification-only defense — to push the CDI regression head's output upward, inflating the tCO2e estimate for a plot whose land-cover label is left correctly unchanged. This is exactly the attack surface the Adversarial ML, Remote Sensing, ReFi, and Skeptical-reviewer personas all separately flagged as entirely unstudied, and it is structurally cheaper for a real attacker than flipping a discrete label.

**FGSM formulation.** For a differentiable agent with parameters θ, loss L, input tile x (normalized to [0, 1] per band), and label y (class label for green-spoofing, or a sign-selected regression target for quantity-inflation), the single-step attack is:

x_adv = clip(x + ε · sign(∇_x L(θ, x, y)), 0, 1)

ε is swept over an L∞ grid ε ∈ {0.01, 0.03, 0.05, 0.07, 0.10, 0.15} (≈ {2.5, 7.7, 12.8, 17.9, 25.5, 38.3} in 8-bit terms), consistent with the perturbation ranges the corpus's own on-point evidence already uses — e.g., ε = 0.04 in the black-box ensemble-surrogate study [14], and multi-epsilon sweeps in the band-focused FGSM [5] and DenseNet-collapse [13] studies. For the quantity-inflation objective, L is replaced with a signed regression loss L_reg = −ŷ_CDI(x), i.e., gradient ascent on the predicted CDI, subject to a **classification-invariance constraint**: the attack is rejected from the "successful quantity-inflation" set if it also flips the predicted class, which keeps the two attack families measurably distinct. Four variants extend this baseline. (a) **Iterative FGSM/PGD-20** serves as a stronger white-box baseline. (b) A **band-focused variant** perturbs only a single one of the 13 Sentinel-2 bands, holding the other 12 clean — replicating the corpus's demonstrated finding that Blue/Green (B02/B03) are disproportionately vulnerable while Red-Edge-2/SWIR2 (B06/B12) are comparatively robust [5], and exploiting this to build perturbations invisible in the standard true/false-color composite a human auditor would review. (c) A **black-box surrogate-transfer variant** crafts the perturbation on a held-out surrogate architecture and evaluates transfer onto each committee agent, testing the transferability assumption directly rather than only under white-box access. (d) An **adaptive, voting-rule-aware variant** (described in the next subsection) optimizes jointly against the known cluster-quorum rule rather than against a single victim model — since the aggregation logic of a smart-contract oracle is public (Kerckhoffs's principle), this is a scenario the Multi-Agent Systems persona flagged as untested.

**Measuring attack success.** Following the single most repeated, all-six-persona-endorsed gap — that attack success must be denominated in fraudulently mintable value, not accuracy drop — every attack condition is reported in three parallel units:

- *Model-centric*: top-1 accuracy / F1 (classification) and RMSE / MAE in tC·ha⁻¹ (regression), for comparability with prior corpus results.
- *Carbon-centric*: mean and 95th-percentile overclaim in tCO2e/ha for successful attacks.
- *Value-centric* — the primary metric — **Fraudulently Mintable Value (FMV)**:

FMV = Σ_{tiles t successfully attacked} max(0, Ĉ_adv(t) − Ĉ_true(t)) × A(t) × p

Here Ĉ is the estimated carbon stock (tCO2e/ha) implied by the *consensus* output, not any single agent; A(t) is the nominal plot area associated with a tile (an illustrative 1 ha/tile convention, adjustable to real project geometries); and p is the credit price, swept over p ∈ {$5, $15, $30, $50}/tCO2e to span the range the ReFi persona identified as realistic for voluntary carbon markets. For classification-level green-spoofing, an analogous conversion applies a stand-in per-hectare issuance rate in the range typical of REDD+/avoided-deforestation methodologies (e.g., VM0007-class defaults) — explicitly flagged as illustrative, not a specific project's real issuance rate. FMV is computed **before and after** each layer of defense (single model → heterogeneous ensemble → CFA-BFT consensus → full VRA-gated smart contract), so every reported number is legible as "how many dollars of fraud does this specific defense layer actually prevent." That is the Skeptical Reviewer's demand for a falsifiable, quantitative claim, answered directly rather than restated as awareness of the oracle problem.

### Heterogeneous Multi-Agent Consensus

**Core problem being addressed.** Every Byzantine fault-tolerance threshold cited in the corpus — SenFEED's ⌊(n−1)/3⌋ proof [32], BIVO's 36–64% adversarial-tolerance range [30], ZONIA's 40% malicious-node tolerance [31], Chainlink's aggregation-under-faulty-sources model [25], Swarm Oracle's 2/3-token quorum [33] — is derived under an **independent-failure assumption**: each faulty node fails for its own, uncorrelated reason, whether bribery, hardware fault, or dishonesty. The council's most repeated substantive finding, named independently by five of six personas, is that adversarial transferability silently violates this assumption. A single transferable perturbation — as the corpus's own UAE-RS black-box attack [9] and Adversarial Neuron Manipulation results [10] demonstrate, degrading accuracy by up to 84% purely via a shared public pretrained backbone — can simultaneously defeat multiple "independent" verifier agents at once, with zero node behaving dishonestly and zero identity corrupted. CFA-BFT exists to make that correlation *measured*, not assumed away.

**Committee composition.** The verifier committee has N = 7 agents:

| Agent | Architecture | Modality | Correlation cluster |
|---|---|---|---|
| A1 | ResNet-50 (ImageNet-pretrained) | Optical, 13-band | C1 |
| A2 | DenseNet-121 (ImageNet-pretrained) | Optical, 13-band | C1 |
| A3 | EfficientNet-B0 (ImageNet-pretrained) | Optical, 13-band | C1 |
| A4 | ViT-B/16 (patch-embedding, distinct pretraining corpus) | Optical, 13-band | C2 |
| A5 | MobileNetV3-Small (edge-trained from scratch, no shared backbone) | Optical, 13-band | C3 |
| A6 | Rule-based NDVI/NDWI/BSI threshold classifier (non-differentiable, hand-crafted features) | Optical, spectral indices | C4 |
| A7 | Compact CNN trained on Sentinel-1 VV/VH backscatter | SAR (radar) | C5 |

Clusters C1–C5 are not asserted a priori; they are the *output* of an empirical **Correlated-Failure Audit**, run before any agent is admitted and re-run periodically thereafter.

**Correlated-Failure Audit and verifier-admission precondition.** On a held-out calibration set, we craft a white-box FGSM/PGD-20 perturbation against each agent A_i individually and measure the fraction of those adversarial examples that also fool agent A_j, for every pair (i, j) — producing an N×N transferability matrix ρ_ij. Average-linkage hierarchical clustering on the distance (1 − ρ_ij) yields the cluster assignment. C1's three ImageNet-pretrained CNNs are expected, consistent with the corpus's own Adversarial Neuron Manipulation findings [10], to show ρ ≳ 0.6; cross-modality pairs such as any optical agent vs. A7 are expected to show ρ ≈ 0, since an L∞-bounded perturbation on Sentinel-2 reflectance has no defined mapping onto Sentinel-1 backscatter statistics. This operationalizes the "proof of model heterogeneity" primitive the Blockchain Oracle persona named as missing: **a candidate verifier agent is only admitted to the on-chain registry, and only receives signing/staking rights, if its measured pairwise correlation with every already-admitted agent is ≤ τ = 0.35; agents exceeding τ against an existing member are placed inside that member's cluster rather than being rejected.** The committee's raw agent count n and its number of independent clusters K are therefore always kept visibly distinct. New public geospatial foundation models (e.g., Prithvi, Clay, SatMAE, Presto) can silently create new shared-backbone correlation over time, even among agents admitted independently — so the audit is re-run on a fixed cadence and upon any registry update, not once at deployment.

**Correlated-Failure-Adjusted quorum (CFA-BFT).** Standard BFT over n = 7, f = ⌊(n−1)/3⌋ = 2 would require a 5-of-7 (≈71%) raw supermajority. CFA-BFT instead computes an **Effective Independent Verifier Count (EIVC)** by collapsing each cluster to one representative vote weighted by 1/|cluster| — C1's three agents jointly contribute one effective vote, not three — giving EIVC = K = 5 for the committee above. Three conditions must then hold:

1. a correlation-adjusted weighted supermajority of ≥ 2/3 of total voting weight, where each cluster's weight is capped at ⌊n/K⌋ so no single correlated cluster can, by construction, supply more than its proportional share of quorum; **and**
2. representation and agreement from at least ⌈2K/3⌉ = 4-of-5 independent clusters, not merely 5-of-7 raw agents — so an attacker who fools all of Cluster C1 via one transferable perturbation has flipped only 1 of 5 cluster-votes, not 3 of 7 raw votes, closing exactly the gap the corpus's own BFT proofs silently leave open; **and**
3. a benign-shift disambiguation check: inter-agent disagreement is compared against a null distribution calibrated on a benign-nuisance set (Gaussian blur, brightness/contrast jitter approximating BRDF/atmospheric variation, synthetic cloud-shadow occlusion, seasonal NDVI perturbation), not a clean set. Only disagreement exceeding the null distribution's 95th percentile is flagged as "possible adversarial" and routed to dispute resolution — directly addressing the Skeptical Reviewer's gap that no mechanism lets multi-agent RS verifiers distinguish genuine domain shift from attack.

Any agent's certified-robustness radius (Section "Smart Contract Oracle Binding") comes from randomized smoothing: M = 1,000 Gaussian noise draws at σ = 0.25 are added to the input, the agent's plurality class is estimated, and a Clopper–Pearson lower confidence bound on the top-class probability yields a certified L2 radius r_i = σ·Φ⁻¹(p̲_A). The **composed robustness property** the framework targets — to be empirically validated in the Evaluation Plan, not asserted as a closed-form theorem — is this: *if every agent contributing to a satisfied 4-of-5 cluster quorum has a certified radius r_i ≥ ‖δ‖₂ for the actual attack norm, the consensus output for those clusters provably cannot be flipped by that attack*. That gives the framework's target end-to-end statement the same shape the Adversarial ML persona specified: "no perturbation of bounded norm, combined with correlated failure across fewer than the required number of clusters, can flip the minting decision."

### Smart Contract Oracle Binding

**Verifiable Robustness Attestation (VRA).** Each verifier agent A_i, after producing its verdict, signs a structured attestation payload rather than a bare classification result:

```
{
  agent_id, cluster_id, admission_credential_hash,
  model_id, weights_hash,                     // binds *which* model actually ran
  image_content_hash,                         // raw 13-band tensor hash (anti-substitution)
  predicted_class, predicted_CDI, confidence,
  certified_radius_r_i, smoothing_params: {sigma, M, alpha},
  revisit_epoch_id, satellite_pass_id, timestamp,
  partial_signature                            // t-of-n threshold-BLS share
}
```

The `model_id`/`weights_hash` field exists specifically because the Blockchain Oracle persona flagged that existing cryptographic oracle-security mechanisms (BCODT-LTSC [34], OracleTrust [35], SDOA [36]) are *content-blind*: they secure who sent data, not whether a correctly-signed node actually ran the claimed defense pipeline rather than a cheap substitute. Binding the weights hash into the signed payload — optionally extended to a zkML proof-of-inference commitment in a hardened deployment — closes that gap: a verifier has no way to claim it ran the certified pipeline while actually running an unaudited model.

**Aggregation and on-chain binding.** Once the CFA-BFT quorum condition (§ Heterogeneous Multi-Agent Consensus) is satisfied off-chain, the t = 4-of-5-cluster-equivalent partial BLS signatures combine into a single aggregate signature over a canonical VRA record: `{consensus_class, consensus_CDI, min(r_i) among quorum-contributing agents, cluster_diversity_count, freshness_epoch, image_content_hash}`. This follows the threshold-signcryption pattern the corpus already shows is feasible (lattice-based BCODT-LTSC [34]; ZONIA's VRF-committee design [31]), and gives the on-chain contract a single, cheap pairing-check verification rather than N separate signature checks.

**Minting precondition.** A `mint()` function on the carbon-credit token contract accepts a submitted VRA only if all of the following hold:

1. the aggregate signature verifies against the on-chain `VerifierRegistry`'s current public-key set for the claimed (t, n, cluster) configuration;
2. `cluster_diversity_count ≥ 4-of-5`;
3. `min(r_i) ≥ r_min(ε_assumed)` — i.e., the weakest certified radius among quorum-contributing agents must still cover the attacker L∞/L2 budget the deployment is designed to resist, making the certified-robustness bound an explicit, on-chain, checkable smart-contract precondition rather than an off-chain claim (the exact primitive four personas separately named as the missing artifact connecting certified-defense literature to on-chain trust);
4. `timestamp` is within `Δt_max` of the current block, keyed to the claimed `revisit_epoch_id` and `satellite_pass_id` — an anti-replay/anti-staleness gate adapted from the corpus's formal oracle freshness treatment [37], sized to Sentinel-2's ~5-day revisit cadence so that an attacker cannot mint against a stale, previously-attested image;
5. `consensus_CDI` falls within a plausible band conditioned on `consensus_class` (e.g., a `Forest` classification paired with a CDI far below the class-typical range is flagged rather than silently minted), which is the concrete cross-check against the quantity-inflation attack family, since that attack is defined precisely to decouple class and quantity.

If any condition fails, the contract does **not** hard-revert by default. Instead it routes the claim to a `DisputeResolutionContract` implementing a Kleros/TrueBit-style staked-juror challenge game — the Multi-Agent Systems persona specifically flagged that no formalized arbitration exists for adjudicating "possible adversarial spoofing" versus "legitimate model disagreement," and a hard-revert-only design would misclassify every benign edge case (cloud cover, genuine domain shift) as a rejected claim. Agents whose signed attestation is later shown, through dispute resolution or retroactive re-analysis, to have been fraudulent forfeit their staked bond into the project's buffer pool. This ties the framework's economic security directly to its measured cluster-correlation parameters — the connection the ReFi persona identified as missing between adversarial-ML risk and actuarial buffer-pool sizing.

### Evaluation Plan

The evaluation is structured so every experiment answers one of the specific, named gaps in the council analysis. Every headline number is reported in the fraud-denominated units defined above.

**1. Correlated-failure-aware consensus vs. standard BFT (Gap: independent- vs. correlated-failure assumption).** We report the empirical N×N transferability matrix ρ_ij, the resulting Effective Independent Verifier Count (5 vs. the raw n = 7), and — critically — the **minimum attacker budget required to flip the minting decision** under (a) standard 5-of-7 raw-majority BFT and (b) CFA-BFT's 4-of-5 cluster quorum. The expected result, reported as a falsifiable, quantified finding rather than an assumption: a single transferable perturbation crafted against Cluster C1 defeats 3 of 7 raw votes (43%, exceeding the nominal f = 2/7 ≈ 28.6% BFT tolerance in one shot) while flipping only 1 of 5 cluster votes under CFA-BFT. That gap is the exact silent threshold violation the Adversarial ML, Remote Sensing, Blockchain Oracle, and Multi-Agent Systems personas each independently predicted. We additionally re-run this comparison against the specific published thresholds of Swarm Oracle (2/3 token quorum) [33], SenFEED (⌊(n−1)/3⌋) [32], BIVO (36–64%) [30], and ZONIA (40%) [31] under the same correlated-attack condition, so that "these thresholds don't survive correlated transferability" becomes a quantified, reproducible claim rather than an assertion.

**2. Regression-output robustness (Gap: quantity-inflation on continuous outputs, unstudied).** We report clean vs. attacked RMSE/MAE on the CDI proxy, per agent and per consensus, and the targeted maximum-inflation attack's mean/95th-percentile overestimation in tC/ha at each ε in the sweep — with and without the classification-invariance constraint, and with and without the class/CDI consistency check at the smart-contract layer. This isolates exactly how much of the quantity-inflation attack surface each defense layer closes.

**3. Fraud-denominated benchmark artifact (Gap: no carbon-fraud-denominated benchmark exists).** We release the perturbed-tile set, CDI proxy labels, per-agent verdict logs, CFA-BFT consensus logs, and minting/dispute outcomes as an open **EuroSAT Green-Spoofing & Quantity-Inflation Benchmark (GS-QI Bench)**, with residual FMV reported at each defense layer and each price point ($5/$15/$30/$50 per tCO2e). This directly instantiates the missing artifact five of six personas named: a dataset pairing perturbed multi-temporal-style imagery with a smart-contract minting outcome.

**4. On-chain attestation cost, latency, and effectiveness (Gap: no verifiable robustness attestation binds a minting decision).** On a local Anvil/Hardhat testnet (and, for realism, a public testnet such as Sepolia), we measure gas cost and latency for aggregate-BLS VRA verification vs. naïve N-of-N signature verification, end-to-end latency from tile ingestion to mint/dispute decision relative to Sentinel-2's revisit cadence, and — the central falsifiable claim of the framework — the residual FMV that survives the full pipeline (perception → CFA-BFT → VRA-gated mint) under every attack condition in (1)–(2), reported as: *"no attacker with L∞ budget ε ≤ ε_max, exploiting correlated failure across fewer than 2 of 5 clusters, mints more than $X / Y tCO2e."*

**5. Adaptive, voting-rule-aware attacker (Gap: no adaptive evaluation against the specific fusion rule).** Since the aggregation logic is a public smart contract, we additionally evaluate an attacker who optimizes a single perturbation jointly against the known cluster-quorum rule, rather than independently per agent, testing whether cluster-aware weighting still holds under a Kerckhoffs's-principle-compliant adversary. This is the specific condition the Multi-Agent Systems persona flagged as untested.

**6. Benign-shift disambiguation (Gap: no attack-vs-domain-shift disambiguation mechanism).** We report an ROC-style curve of true adversarial-detection rate vs. false-positive rate on the benign-nuisance calibration set (cloud-shadow, BRDF jitter, seasonal NDVI variation), validating that CFA-BFT's null-distribution-calibrated disagreement threshold does not systematically reject legitimate revisit-to-revisit variance.

**7. Ablations.** Heterogeneous (5-cluster) vs. homogeneous (all-ImageNet-CNN) committee; with vs. without cluster-aware quorum weighting; optical-only vs. optical+SAR+rule-based committee — isolating the marginal FMV reduction attributable to architectural heterogeneity, modality heterogeneity, and correlation-aware weighting individually. All reported metrics use five random seeds with 95% confidence intervals, and McNemar's test is used to assess whether consensus-level robustness improvements over the strongest single agent are statistically significant rather than incidental.

Taken together, these experiments are designed to produce the specific class of result the council's Skeptical Reviewer concluded does not yet exist anywhere in the 114-paper corpus: an end-to-end, falsifiable, dollar- and tCO2e-denominated statement of residual fraud risk under a stated attacker budget, composed across all three legs — adversarially-tested perception, correlated-failure-aware consensus, and cryptographically-verifiable oracle binding — rather than a demonstration of any one leg in isolation.

## Conclusion

This paper set out to determine whether any existing work already composes the three defenses a trustworthy carbon-credit dMRV oracle requires — adversarially-stress-tested remote-sensing perception, correlated-failure-aware multi-agent consensus, and cryptographically verifiable on-chain minting preconditions. Through a direct textual synthesis of 110 papers spanning four otherwise disconnected literatures, it found that no such work exists. Adversarial-ML papers on remote sensing repeatedly demonstrate that classifiers, segmenters, and detectors can be defeated at every modality and access level, yet never discuss an oracle or a minting decision. Blockchain-oracle papers formalize and quantify Byzantine-tolerance thresholds in detail, but define "malicious" only as identity-level, independently-acting corruption — never as a correlated, zero-corruption failure induced by shared model backbones. Multi-agent-systems papers supply real certified guarantees and real hardware-validated consensus; none tests those guarantees against transferable, shared-backbone perturbations. The ReFi/dMRV literature, for its part, names "the oracle problem" as its own open constraint again and again without ever coupling that acknowledgment to an adversarially-tested pipeline. The gap, then, is not a lack of awareness in any one field. It is the absence of anyone joining the fields together and testing the joint failure mode.

The Zero-Trust Multi-Agent Oracle Framework (ZT-MAOF) is proposed as a methodological answer to that specific composition gap, not as a claim to have solved carbon-market fraud broadly. Its contribution is threefold: a Correlated-Failure Audit that makes inter-agent transferability a measured, empirical precondition for consensus admission rather than an assumed-independent identity count; a regression-aware threat model that targets the continuous biomass/carbon-quantity outputs that determine token quantity, not only discrete land-cover labels; and a Verifiable Robustness Attestation that binds a certified-robustness radius directly into a smart contract's minting precondition, replacing "trust the signature" with "verify the certificate." By reporting every experimental result in a shared, fraud-denominated unit — Fraudulently Mintable Value — the framework is designed to produce the specific class of falsifiable, quantitative evidence that this review's synthesis shows is currently absent from the literature: an end-to-end statement of residual fraud risk under a stated attacker budget, rather than an accuracy benchmark, a Byzantine-tolerance proof, or a cryptographic primitive considered in isolation.