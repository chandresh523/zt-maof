# ZT-MAOF v4: build plan for the full framework and a confirmatory study

6 Oct 2026. For approval. Nothing is built, trained or written until this plan is approved.

The author's decisions after Council 3: keep the title *A Zero-Trust Multi-Agent Oracle Framework for Carbon Credit Verification* and make it true by building the missing parts; build the seven-agent committee as specified; run everything needed to complete the thesis. This plan does that. It also carries the v3 results forward unchanged: the pre-registered CFA-BFT null stays in the paper whatever v4 finds.

## What "complete" means

| Gap named by the councils | How v4 closes it |
|---|---|
| Attestation, gates G1-G5, contract and disputes never built | Solidity contracts on a local Ethereum devnet with BLS12-381 aggregate verification (EIP-2537 precompiles, live on mainnet since Pectra, 7 May 2025); end-to-end mints from real committee outputs; gas measured |
| Seven-agent committee replaced by stand-ins | Real A1-A7: ImageNet ResNet-50, DenseNet-121, EfficientNet-B0; ImageNet-21k ViT-B/16; MobileNetV3-Small from scratch; the spectral forest; a Sentinel-1 SAR CNN |
| No radar data | EuroSAT-SAR: 27,000 Sentinel-1 VV/VH tiles matched to EuroSAT by coordinates (Wang et al., 2024; IEEE DataPort, also on Hugging Face) |
| Synthetic carbon makes G5 circular | ESA CCI Biomass (100 m above-ground biomass with per-pixel uncertainty) sampled over each tile; our EuroSAT tiles carry UTM georeferencing, so footprints are exact |
| Exploratory ancestry findings | Pre-registered as confirmatory hypotheses on new seeds |
| Coarse attack grid, no 4-file or ancestor-free coalitions | An adaptive attacker picks its best coalition for every file budget $k = 0, \dots, 6$ |
| $\epsilon = 8/255$ unjustified | $\epsilon \in \{4, 8, 16\}/255$ sweep on the main conditions |
| A6 never attacked as a stolen model | Score-based search on a stolen A6 (CMA-ES over per-band shifts, 20 restarts) |
| Spoof-then-inflate not priced | Joint attack: Forest consensus plus maximal carbon, judged against the Forest band |
| Resubmission | Per-tile union over attempts; a per-submission fee in the contract |
| Pooled classes | Per-class reporting, led by Pasture and HerbaceousVegetation |

## Phase A: data

1. **Radar.** Download EuroSAT-SAR; pair every tile of our 12,000-tile pool by coordinates; rebuild the pool from paired tiles only if any are missing.
2. **Biomass.** Sample CCI Biomass AGB (Mg/ha) and its standard deviation over each 640 m footprint for 2017. Carbon $= 0.47 \times$ AGB; CO$_2$e $= \tfrac{44}{12} \times$ carbon; above-ground only, stated as such. Eq. (1) stays only as a sensitivity check.
3. **Splits.** As v3 (200 / 50 / 100 / 200 per class), new seeds from 20 upward so v4 is independent of v3.

## Phase B: the committee

| Agent | Model | Start | Notes |
|---|---|---|---|
| A1 | ResNet-50 | ImageNet-1k | first conv widened to 13 bands (RGB filters on B4/B3/B2, others from their mean) |
| A2 | DenseNet-121 | ImageNet-1k | same widening |
| A3 | EfficientNet-B0 | ImageNet-1k | same widening |
| A4 | ViT-B/16 | ImageNet-21k | 13-band patch embedding; ViT-S/16 fallback if memory fails, fixed in advance |
| A5 | MobileNetV3-Small | random init | |
| A6 | spectral-index forest | random init | as v3 |
| A7 | small CNN on VV/VH | random init | the oracle fetches radar itself (primary); developer-supplied radar as a sensitivity run |

Attacker's free resources (0 stolen files): the public checkpoints of A1-A4, its own fine-tunes of them on the public split, and a surrogate trained on the public split. From-scratch twins of A1-A3 are trained too, so the audit's remediation can be measured.

## Phase C: attacks

Targeted to Forest, $L_\infty$, PGD-100 as v3, with ensemble (momentum and input diversity) and EOT variants through the public ancestors. New: the adaptive coalition (greedy choice of the $k$ stolen verifiers that maximise calibration spoofs, for every $k$), the $\epsilon$ sweep, the stolen-A6 search, the joint spoof-then-inflate attack, and developer-supplied radar.

## Phase D: audit and voting, fixed in advance

- **Audit:** the pairwise test with the bidirectional rule at $\tau = 0.10$ (v3 exploratory ROC: 88% of lineage pairs found, no false links) and a public-ancestor probe at $\tau_P = 0.04$ (v3: 83% of fine-tunes flagged, 3.3% false flags). Flagged verifiers are replaced by their from-scratch twins.
- **Voting:** a plain supermajority with its threshold set from measured clean liveness, the both-quorums rule as a floor, CFA-BFT reported as a baseline. Proposition 1 says why CFA-BFT cannot beat the plain rule when $t \ge n - K + \lceil 2K/3 \rceil$; v3's null stands.

## Phase E: on-chain (runs in the cloud workspace, not on the Mac)

- Contracts: verifier registry (operators, weights hashes, admission flags), BLS aggregate-signature check with signer bitmap (G1), admission and diversity check (G2), certified-radius parameter (G3, labelled as covering $L_2$ threats only), freshness against a satellite-pass registry (G4), per-class carbon band (G5), ERC-1155 credit token, developer bond, submission fee, dispute window with staked jurors, slashing only for provable equivocation.
- Off-chain: a Python attestation library (keys, payload, aggregation).
- Tests: unit tests for every gate and dispute path; an end-to-end run that mints from one seed's real committee outputs; a gas report per mint.

## Phase F: pre-registration v4 and the runs

Hypotheses, fixed and hash-locked before any v4 outcome is seen:

- **H6, ancestry.** With A1-A4 fine-tuned from public checkpoints, transfer-only attacks reach at least 5% fake mints on Pasture; with their from-scratch twins in place, below 5%.
- **H7, audit.** The public-ancestor probe separates fine-tuned from from-scratch verifiers (per-seed AUC $\ge 0.9$ in at least 80% of seeds).
- **H8, remediation.** Replacing flagged verifiers raises the fewest stolen files for 5% Pasture fake mints by at least one.
- **H9, radar.** Adding the oracle-fetched A7 lowers coalition fake mints at matched liveness.
- **Descriptive:** the stolen-A6 search; G5 with real biomass (false rejection, gate-aware residual, cap); the spoof-then-inflate bound; the $\epsilon$ sweep; gas per mint.

A one-seed pilot on the Mac times the run before the seed count is fixed.

## Phase G: analysis, Council 4, then the manuscript gate

Independent re-derivation of every number, as for v3. Council 4 on the results. Then the manuscript and figure-script plan comes back for approval.

## Compute and risk

- **Mac time.** Large-model attacks dominate. Rough estimate before the pilot: 3-6 hours per seed, so about 1.5-2.5 days for 10 seeds and 3-5 days for 20, run overnight in stages. The pilot replaces this guess with a measurement.
- **Memory.** 8 GB of unified memory: attacks on ensembles that include ViT-B/16 and ResNet-50 must run model by model in small batches. ViT-S/16 is the pre-registered fallback.
- **Biomass.** CCI Biomass is uncertain in temperate Europe, and crop or pasture tiles carry little above-ground biomass. Its per-pixel uncertainty is reported with every carbon number.
- **Pages.** Two studies (v3 and v4), a built framework and gas measurements will not fit six pages with references. Options: a supplement, or a longer venue.

## Decisions needed

1. The voting rule inside the built framework (recommended: liveness-set plain supermajority with the both-quorums floor; CFA-BFT reported as a baseline).
2. Real biomass from CCI instead of Eq. (1) (recommended: yes).
3. Seeds after the pilot: 10 or 20.
4. Venue and page budget, and any deadline.

## Decisions taken (6 Oct 2026)

1. Voting rule in the built framework: plain supermajority with the threshold set from measured clean liveness, the both-quorums rule as a floor, CFA-BFT reported as the tested baseline (Proposition 1; the v3 null stays in the paper).
2. Carbon: real ESA CCI Biomass replaces Eq. (1); Eq. (1) kept only as a sensitivity check.
3. Seeds: decided after a one-seed timing pilot (10 or 20; new seeds from 20 upward).
4. Venue: the 6-page IEEE conference, with the full build and extra analyses in supplementary material.
5. Title kept: "A Zero-Trust Multi-Agent Oracle Framework for Carbon Credit Verification", made accurate by building the specified-only parts.

Status: **on hold at the author's request (6 Oct 2026)**, before any v4 code was written.

## Environment facts found while planning (so the build does not repeat them)

- **Network.** The cloud workspace and the Mac's sandboxed shell reach PyPI and npm only. Hugging Face, CEDA, download.pytorch.org, GitHub releases and binaries.soliditylang.org are blocked from both, so every download (weights, EuroSAT-SAR, CCI Biomass) must run in the author's own macOS Terminal through a setup script.
- **Package versions for the Mac .venv (torch 2.14.1):** torchvision 0.29.1 (requires torch >= 2.14.0, so no torch upgrade), timm 1.0.30, rasterio 1.5.2.
- **EuroSAT-MS tiles are georeferenced:** e.g. `Pasture_1.tif` is WGS 84 / UTM zone 32N, tiepoint (546010.25, 5583837.76), pixel 9.985 m. Footprints for biomass sampling and radar pairing come straight from the files.
- **EuroSAT-SAR:** 27,000 Sentinel-1 VV/VH tiles matched to EuroSAT by coordinates (Wang et al., 2024; DOI 10.21227/q820-h314; MIT licence). Hugging Face dataset `wangyi111/EuroSAT-SAR`, file `EuroSAT-SAR.zip` (924 MB). Tile naming inside the zip still to check; pair by name first, by coordinates if names differ.
- **CCI Biomass:** 10 x 10 degree GeoTIFF tiles named by the upper-left corner, e.g. `N60E040_ESACCI-BIOMASS-L4-AGB-MERGED-100m-2017-fv3.0.tif` and `..._AGB_SD-...`; uint16 Mg/ha; EPSG:4326; pixel 0.0008888 degrees. Archive root `https://data.ceda.ac.uk/neodc/esacci/biomass/data/agb/maps/` (open access; v5.01 confirmed there, newer v6/v7 exist; the folder layout under each version must be discovered by the setup script). Europe needs about 15-20 tiles (about 1-2 GB with SD layers). Carbon = 0.47 x AGB; CO2e = 44/12 x carbon; tile area 40.96 ha.
- **Ethereum:** Pectra (mainnet 7 May 2025) includes EIP-2537 BLS12-381 precompiles. In the cloud, compile with solc-js from npm (Hardhat's own compiler download is blocked) and run on Hardhat's EDR network with the Prague hardfork, or an equivalent npm-only EVM.

## Design details settled while planning (proposed defaults for the pre-registration)

- Pretrained models: torchvision ResNet-50 (IMAGENET1K_V2), DenseNet-121 (V1), EfficientNet-B0 (V1); timm `vit_base_patch16_224.augreg_in21k` at img_size 64 (16 tokens), fallback `vit_small_patch16_224.augreg_in21k`. First conv / patch embedding widened to 13 bands: RGB filters copied to B04/B03/B02, other bands get the mean RGB filter, all scaled by 3/13; inputs normalised inside the model as (x - 0.5)/0.25.
- Training on the Apple GPU if it passes the v3 gradient check, evaluation on CPU, crafting on the GPU. Full fine-tune with AdamW (backbone 1e-4, new layers 1e-3), 8 epochs; from-scratch models 30 epochs.
- Attacker's free models: its own fine-tunes of the same public checkpoints on the public split (the realistic shared-ancestry threat), plus a from-scratch surrogate.
- Ensemble PGD must accumulate gradients model by model (8 GB memory); the greedy coalition is selected with PGD-20 on calibration tiles and run with PGD-100 on test tiles.
- Committees: full7 (A1-A7); full6 (no radar) for H9; twin7 (A1-A3 replaced by from-scratch twins) for H6; remediated7 (twins only where the audit flags) for H8.
- G5 band: per-class ceiling from the regressor's own clean predictions on calibration tiles (99th percentile), so honest false rejection is controlled; the true-biomass percentile band reported alongside.
- Rough time per seed before the pilot: 4-6 hours on the Mac.
