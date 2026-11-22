# Zero-Trust Multi-Agent Oracle — PoC

A small, runnable proof-of-concept for the innovation vector in
`../../council_gap_analysis.md`: a **correlated-failure-aware, heterogeneous
multi-agent consensus layer** that verifies satellite land-cover tiles, under
a "green-spoofing" (classification-flip) and "quantity-inflation"
(regression-bias) adversarial threat model, and reports the outcome in terms
of fraudulently mintable carbon-credit dollars — not just accuracy drop.

## Status

**Runs successfully end-to-end in this environment** (Python 3.14, arm64
macOS, torch 2.13 / torchvision 0.28 / torchattacks 3.5.1 / numpy 2.5 — see
`requirements.txt`). The real EuroSAT dataset downloaded successfully via
`torchvision.datasets.EuroSAT(download=True)` in this environment; the
deterministic synthetic fallback was also independently tested and works
(`python run_simulation.py --force-synthetic`).

torch was confirmed working here, so the pure-numpy fallback path
(`NumpyCNN` in `model.py`) is provided as a dependency-free stub for the
attack-surface/architecture concept only — it is **not** wired into
`run_simulation.py`'s orchestration loop, because it was not needed. If you
run this in an environment where `torch` genuinely cannot be installed,
`model.py`'s `NumpyCNN` (a hand-rolled conv + backprop classifier) and the
plain FGSM formula (`x_adv = x + eps*sign(grad)`, trivial to compute from
numeric gradients) are the pieces you'd wire into a numpy-only version of
`run_simulation.py`; treat that as a documented extension point, not a
missing feature of the primary pipeline.

## Files

| File | Role |
|---|---|
| `data.py` | Loads EuroSAT (real, via torchvision download) with a deterministic synthetic-procedural fallback. Always logs which source was actually used. |
| `model.py` | Small, configurable CNN (`SmallCNN`) + training/inference helpers; optional auxiliary regression head for the "biomass/tCO2e" quantity-inflation target. Also contains `NumpyCNN`, a dependency-free fallback stub (see Status above). |
| `attack.py` | FGSM "green-spoofing" (classification) attack via `torchattacks.FGSM`, with a manual 3-line FGSM fallback if `torchattacks` isn't importable. Also a regression-targeted FGSM "quantity-inflation" attack (gradient ascent on the predicted tCO2e proxy). |
| `consensus.py` | Builds a heterogeneous committee of verifier agents (different architecture + seed + input-preprocessing transform per agent), runs a >=2/3 quorum vote, and classifies the outcome as `CORRELATED_FAILURE` (majority fooled together) vs `ATTACK_CAUGHT_*` (disagreement / attack visible). |
| `run_simulation.py` | Orchestrates the full pipeline and writes `output/consensus_log.json`. **The JSON schema is fully documented in a comment at the top of this file** — read it before consuming the log programmatically. |
| `requirements.txt` | Pinned-ish deps: numpy, torch, torchvision, torchattacks. |
| `output/consensus_log.json` | The actual, produced-by-a-real-run output artifact. |

## Running it

```bash
cd src/simulation
pip install -r requirements.txt
python run_simulation.py                 # tries real EuroSAT download first
python run_simulation.py --force-synthetic  # skip the download, use synthetic tiles directly
```

Runtime: well under a minute on CPU (5 small CNNs + 1 regression head,
trained for 10 epochs on 200 tiles; this is a PoC, not a SOTA benchmark —
per-agent clean accuracy on the tiny real-data subset is deliberately modest,
in the 35-55% range on a 10-class task, because training data is
intentionally capped at 20 tiles/class for speed).

## What the numbers in the last real run actually showed

(From the real-EuroSAT run committed in `output/consensus_log.json` —
regenerate any time by rerunning `run_simulation.py`; results will vary
slightly run-to-run because model init/training order is not perfectly
pinned across every RNG consumer.)

- **Clean consensus correct rate:** ~30% (small-data, short-training PoC
  classifiers; not the point of this artifact — the point is the *relative*
  behavior under attack, not absolute accuracy).
- **Green-spoofing (classification) attack:** a white-box FGSM crafted
  against a *single* surrogate agent, transferred to the whole 5-agent
  heterogeneous committee, achieved `CORRELATED_FAILURE` (>=2/3 of agents
  fooled into the *same wrong* class) on a nontrivial fraction of tiles —
  i.e., a nominally "Byzantine-fault-tolerant" 2/3 quorum was satisfied *by
  construction* via shared vulnerability, not by honest independent
  agreement. This is exactly the failure mode the gap analysis's Point of
  Consensus #2 describes. Most attacked tiles instead produced
  `ATTACK_CAUGHT_NO_QUORUM` — heterogeneity (different architectures, seeds,
  and preprocessing transforms per agent) genuinely helped surface the
  attack as visible disagreement in the majority of cases.
- **Quantity-inflation (regression) attack:** a single-step FGSM ascent
  directly on a "biomass/tCO2e" regression head increased the predicted
  quantity enough to cross the fraud threshold on a meaningful share of
  tiles — while the classification committee's vote on the *same*
  perturbed tile was typically unaffected. That asymmetry is the PoC's core
  illustrative point: a classification-only multi-agent consensus layer can
  be watching the wrong channel entirely while the number that actually sets
  token quantity is being manipulated underneath it. Note also that
  single-step FGSM is not uniformly monotonic against a nonlinear
  (BatchNorm + sigmoid) regression head — a minority of tiles showed the
  predicted quantity move in the *opposite* direction, which is an honest
  property of one-step gradient attacks against curved loss surfaces, left
  visible in the log rather than filtered out.
- **`fraudulently_mintable_value_usd`** is a deliberately simple,
  illustrative $15/tCO2e flat conversion (see `PRICE_PER_TCO2E_USD` in
  `run_simulation.py`) applied only to entries where the attack actually
  fooled the relevant channel — it is a toy economic estimate for PoC
  narrative purposes, not a calibrated actuarial model.

## Known simplifications (this is a PoC, not a production system)

- 10 EuroSAT classes, 64x64 RGB only; no SAR/LiDAR modality diversity (the
  gap analysis flags "sensor-physics-diverse consensus" as a stronger,
  untested defense — this PoC approximates heterogeneity only via
  architecture/seed/preprocessing-transform diversity within one modality).
- FGSM only (single-step, Linf) — no PGD/patch/black-box attacks, no
  certified-robustness (randomized smoothing/IBP) defense, no zkML
  attestation. These are exactly the next-layer gaps the source analysis
  identifies; this PoC operationalizes the correlated-failure measurement
  scaffold they'd plug into, not the full research program.
- `CLASS_BASE_TCO2E` and `PRICE_PER_TCO2E_USD` are illustrative constants,
  not derived from a real crediting methodology (VM0007 / ART TREES / etc).
