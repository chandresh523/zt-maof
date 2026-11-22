# ZT-MAOF: where everything stands (resume here)

Saved 6 Oct 2026, when the author put the work on hold. Read this first when work resumes.

## Status in one paragraph

PoC v3 (20 pre-registered seeds) is finished and independently verified. Its primary test, H3, came back null: at matched clean liveness, CFA-BFT never beat a plain supermajority, which follows from set inclusion (Proposition 1). Council 3 recommended a measurement paper; exploratory analyses on the saved votes then showed that the weakness is shared ancestry (transfer alone mints fake forest on 7.0% of pasture tiles when verifiers are fine-tuned from a public model, 2.6% when they are trained independently). The author decided to keep the title and build the full framework (seven real agents, real biomass, on-chain gates and disputes), with a new pre-registered confirmatory study (v4). The v4 build plan is approved with decisions recorded; no v4 code has been written yet.

## Where things are

| What | Project doc | Author's folder ("Research (Carbon Credits)") |
|---|---|---|
| v3 results, verified, plus exploratory analyses | `claude/PoC_v3_findings.md` | `poc_v2/results_v3/V3_FINDINGS.md`, `revision/PoC_v3_findings.md` |
| v3 raw outputs | | `poc_v2/results_v3/` (20 seed JSONs, vote files, `results_v3.json`, `SUMMARY_v3.md`), `poc_v2/results_v3_gpucheck/` |
| Verification and exploratory scripts | | `poc_v2/verify_v3_h3.py`, `verify_v3_pooled.py`, `posthoc_v3_frontier.py`, `posthoc_v3_council3.py`, `posthoc_v3_council3b.py`; outputs in `poc_v2/logs/` |
| Narrative after v3 (count stolen models, not votes) | `claude/ZT-MAOF_Narrative_Proposal_v3.md` | `revision/` |
| Council 3 transcript and verdict | `claude/ZT-MAOF_Council3_Transcript_2026-10-06.md` | `revision/` |
| v4 build plan, decisions, environment facts | `claude/ZT-MAOF_Build_Plan_v4.md` | `revision/` |
| Pre-registration v3 with amendments | `claude/PoC_v3_Preregistration.md` | `poc_v2/PREREGISTRATION_v3.md` (+ `.sha256`) |
| Bibliography and claims checks | | `revision/references.bib`, `claims_ledger.md`, `reference_audit.md` |
| Plain-language book | `claude/ZT-MAOF_Book_Index.md` | Claude Doc https://claude.ai/code/artifact/c06f294b-ffc9-4fad-b053-a8009547728f |

## Decisions on record

- Storyline after v3: "count keys, not votes" was approved, then superseded by the decision to build the full framework; the v3 null stays in the paper either way.
- Title: "A Zero-Trust Multi-Agent Oracle Framework for Carbon Credit Verification" (kept; the missing parts will be built).
- Scope: build the seven-agent committee (ImageNet ResNet-50, DenseNet-121, EfficientNet-B0; ImageNet-21k ViT-B/16; MobileNetV3 from scratch; spectral forest; Sentinel-1 radar CNN).
- Voting: liveness-set plain supermajority, both-quorums floor, CFA-BFT as tested baseline.
- Carbon: real ESA CCI Biomass; Eq. (1) only as a sensitivity check.
- Seeds for v4: decided after a one-seed pilot. Venue: 6-page conference + supplement.
- Book: replace the v2 numbers with v3 (not yet done).

## Next steps, in order

1. Write `setup_v4.sh` for the author's macOS Terminal: install torchvision 0.29.1, timm 1.0.30, rasterio 1.5.2; download the four pretrained checkpoints (record SHA-256); download and unpack EuroSAT-SAR and pair it with the 12,000-tile pool; discover, download and sample CCI Biomass 2017 (AGB and SD) over every tile footprint into `data/biomass_cci_2017.csv`.
2. Write the v4 code (data, zoo, attacks, audit, runner, aggregator) and smoke-test it in the cloud on CPU with random weights.
3. Build the on-chain layer in the cloud (solc-js + Hardhat EDR, Prague): registry, BLS aggregate check, gates G1-G5, ERC-1155 token, bond, fee, disputes; unit and end-to-end tests; gas report.
4. One-seed pilot on the Mac; choose 10 or 20 seeds.
5. Write and hash-lock PREREGISTRATION_v4 (H6 ancestry, H7 audit, H8 remediation, H9 radar, descriptives); the author runs the study.
6. Verify independently, Council 4, then the manuscript and figure-script plan for approval.
7. Book: update Chapters 9, 10 and 13 with v3 (and later v4) results.

## Points the author should keep in mind

- The draft's Eq. (2) shows a plus sign for the targeted step; the code correctly descends the target loss. Fix in the manuscript.
- v2's "96.2% G5 cut" is withdrawn (that band rejected about two-thirds of honest tiles).
- Pooled "5 vs 2 stolen files" is fragile (held-out 3 vs 2); lead with the paired two-model contrast and per-class rates.
