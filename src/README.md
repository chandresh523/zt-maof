# Zero-Trust Multi-Agent Oracle — Proof of Concept

This directory contains a working, end-to-end Proof of Concept built to operationalize the
core finding of the council gap analysis: that carbon-credit oracles need
**correlated-failure-aware consensus**, and that a classification committee can look
healthy while a **quantity/regression channel** it never inspects is being manipulated
("quantity inflation").

The PoC has four pieces that form one pipeline:

```
 ┌───────────────┐     ┌────────────────────┐     ┌─────────────────────┐     ┌──────────────────┐
 │  src/simulation │ --> │ consensus_log.json │ --> │ src/contracts       │     │  src/dashboard    │
 │  (attack +      │     │ (the interface)     │     │ CarbonRegistry.sol  │     │  Live monitor UI  │
 │   committee)    │     │                     │     │ (minting gate)      │ <-- │  (reads the log)  │
 └───────────────┘     └────────────────────┘     └─────────────────────┘     └──────────────────┘
```

1. **`src/simulation/`** — Loads EuroSAT satellite tiles (real, with a synthetic
   fallback), trains a small heterogeneous 5-agent committee (differing
   architecture/seed/input-preprocessing, standing in for differing sensor
   pipelines), then crafts two adversarial attacks against it:
   - **Green-spoofing** — an FGSM attack on the classifier, trying to flip the land-cover
     label the committee agrees on.
   - **Quantity-inflation** — a gradient-based attack on a regression head that predicts
     `tCO2e`, trying to inflate the claimed credit quantity without necessarily changing
     the (correct) classification.

   Each tile/condition is voted on by the committee under a ≥2/3 quorum rule and the
   outcome — including whether the committee suffered a **correlated failure** (majority
   fooled together) vs. had the attack surfaced by disagreement — is written to
   `src/simulation/output/consensus_log.json`.

2. **`consensus_log.json`** is the connecting interface between all the other pieces.
   Its schema (documented in full in the header comment of
   `src/simulation/run_simulation.py`) captures, per tile: the committee's individual
   votes (`agent_votes[]`), the resulting consensus label and `agreement_fraction`,
   whether `quorum_reached`, the `failure_mode`
   (`CORRELATED_FAILURE` / `ATTACK_CAUGHT_*` / normal), and the dollar exposure
   (`fraudulently_mintable_value_usd`) if the bad payload had been minted. The smart
   contract's design and the dashboard's charts are both direct readouts of this file.

3. **`src/contracts/CarbonRegistry.sol`** — A minimal Solidity contract that plays the role
   of the on-chain minting gate a real oracle network would sit behind. Verifiers
   (analogous to the committee agents) each submit a vote (`submitConsensus`); once
   ≥2/3 of the registered verifier set agrees byte-for-byte on the same claim payload
   (including a `robustnessAttestationHash` commitment), credits are minted exactly once.
   It enforces *quorum*, not *independence* — deliberately, and documented in NatSpec —
   which is why the `CORRELATED_FAILURE` cases in the simulation matter: a transferable
   attack that fools ≥2/3 of a real verifier set would still mint under this design.

4. **`src/dashboard/`** — A Dash app that polls `consensus_log.json` (by file mtime) and
   replays it as a "live" consensus monitor: KPI cards for tiles streamed / attack-success
   (correlated-failure) rate / fraud $ blocked vs. let through, a per-tile agreement-vs-quorum
   scatter plot, a cumulative fraud-exposure area chart, and a live feed table of the most
   recent tiles. It is explicitly a replay of a static log, not a live model — the footer
   says so — but the polling, incremental reveal, and reset-on-re-run logic are real.

---

## 1. Local setup

These instructions assume `python3` (3.10+ recommended; the PoC was last verified on
Python 3.14) and `pip` are available. Run everything from the repo root, i.e.
`Research (Carbon Credits)/`.

### 1.1 Create and activate a virtual environment

```bash
cd "Research (Carbon Credits)"
python3 -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
```

### 1.2 Install each component's requirements

The simulation and the dashboard have separate `requirements.txt` files (kept
independent so the dashboard doesn't need to pull in `torch`). Install both into the
same venv:

```bash
pip install -r src/simulation/requirements.txt
pip install -r src/dashboard/requirements.txt
```

- `src/simulation/requirements.txt` → `numpy`, `torch`, `torchvision`, `torchattacks`.
- `src/dashboard/requirements.txt` → `dash`, `plotly`, `pandas`.

### 1.3 Run the simulation first — it produces `consensus_log.json`

The dashboard has nothing to display until this file exists, so run it before starting
the dashboard:

```bash
python src/simulation/run_simulation.py
```

This will:
- attempt to download real EuroSAT via `torchvision.datasets.EuroSAT(download=True)`
  (requires internet access on first run; cached locally after that), and
- fall back to a deterministic synthetic dataset automatically if that download is
  unavailable (see fallback notes below), and
- train the 5-agent committee, run both attacks, tally consensus, and write
  `src/simulation/output/consensus_log.json`.

To force the offline synthetic path explicitly (e.g. no internet, or for a fast/
reproducible run) instead of relying on the automatic fallback:

```bash
python src/simulation/run_simulation.py --force-synthetic
```

Either way, check the console log line `DATA SOURCE IN USE: real:EuroSAT` or
`DATA SOURCE IN USE: synthetic:procedural` to confirm which path was actually used —
this also gets recorded into `metadata.data_source` in the output JSON, and is
surfaced in the dashboard's header badge.

### 1.4 Run the dashboard

See section 2 below.

---

## 2. Running the dashboard locally

```bash
python src/dashboard/app.py
```

The app binds via **`app.run(debug=True, host="127.0.0.1", port=8050)`** — the modern
Dash entry point — **not** the deprecated `app.run_server(...)` alias. (`run_server` does
not appear anywhere in `app.py`.) Once running, open:

```
http://127.0.0.1:8050
```

The app resolves the log file's path relative to its own location
(`src/dashboard/../simulation/output/consensus_log.json`), so keep the `src/dashboard/`
and `src/simulation/` directories in the same relative layout shown in this repo — don't
move `app.py` on its own without also passing/adjusting that path.

If `consensus_log.json` doesn't exist yet, the dashboard loads and shows a
"waiting for consensus_log.json …" state rather than crashing — run step 1.3 above to
populate it (or re-run it any time; the dashboard detects the new mtime and restarts its
replay automatically).

---

## 3. Deployment

Both platforms below run the Dash app as a WSGI process (`app.server`, the underlying
Flask instance Dash wraps) rather than via `app.run(...)`'s development server. **Neither
platform trains a model or crafts attacks at request time** — `run_simulation.py` is a
`torch`/`torchvision` job that downloads a dataset and trains a small CNN, which is far
too slow and heavyweight to run inside an HTTP request or a cold serverless start. So for
both deployments, treat `consensus_log.json` as a **build-time artifact**:

- **Preferred**: run `python src/simulation/run_simulation.py` locally (or in CI) and
  **commit `src/simulation/output/consensus_log.json`** to the repo, so the deployed app
  just reads a static file that's already there.
- **Alternative**: run the simulation as an explicit **build step** on the platform (see
  below) — acceptable since it's a few minutes of CPU-only training on a small CNN, but
  commit the output as a fallback in case the build-time download of EuroSAT is blocked
  by the platform's network egress rules (use `--force-synthetic` in that case to
  guarantee the build step succeeds offline).

You will also need a small production entry point, since `app.run(debug=True, ...)` is a
dev server. Dash exposes the underlying Flask server as `app.server`; add this once,
either at the bottom of `app.py` or in a tiny `wsgi.py` next to it:

```python
# in app.py, alongside the existing `app = Dash(__name__, ...)`
server = app.server   # WSGI entry point for gunicorn/production hosting
```

### 3.1 Deploying on Render

Render supports long-running Python web services with a normal build/start command
model, which fits this app well (no cold-start-per-request concerns).

1. Add a `gunicorn` line to `src/dashboard/requirements.txt` (or a separate
   `requirements-prod.txt`), e.g. `gunicorn>=21`.
2. Add a `render.yaml` at the repo root:

   ```yaml
   services:
     - type: web
       name: zero-trust-oracle-dashboard
       runtime: python
       plan: free
       buildCommand: >
         pip install -r src/simulation/requirements.txt &&
         pip install -r src/dashboard/requirements.txt &&
         python src/simulation/run_simulation.py --force-synthetic
       startCommand: gunicorn --chdir src/dashboard app:server --bind 0.0.0.0:$PORT
       envVars:
         - key: PYTHON_VERSION
           value: 3.11.9
   ```

   If you've already committed `consensus_log.json`, drop the
   `python src/simulation/run_simulation.py ...` line from `buildCommand` entirely — no
   need to regenerate it on every deploy.
3. Push to the branch Render is watching, or run `render deploy` — Render picks up
   `render.yaml` automatically (Blueprint deploy).

### 3.2 Deploying on Vercel

Vercel runs Python via serverless functions, which is a slightly awkward fit for a
long-lived Dash/Flask app but works for a PoC of this size using the community Python
runtime.

1. Add a `vercel.json` at the repo root:

   ```json
   {
     "version": 2,
     "builds": [
       {
         "src": "src/dashboard/app.py",
         "use": "@vercel/python"
       }
     ],
     "routes": [
       {
         "src": "/(.*)",
         "dest": "src/dashboard/app.py"
       }
     ]
   }
   ```

2. `@vercel/python` looks for a WSGI callable named `app` in the target file by
   convention on some setups and `server` on others depending on the builder version —
   this PoC exposes both `app` (the Dash object) and `server = app.server` (the Flask
   WSGI callable), so either resolves.
3. Since Vercel's Python builder has no persistent "build step" that runs arbitrary long
   jobs the way Render's `buildCommand` does, **commit
   `src/simulation/output/consensus_log.json` to the repo** before deploying — Vercel will
   simply bundle it as a static file alongside `app.py`. Do not rely on
   `run_simulation.py` running anywhere in the Vercel pipeline.
4. Deploy with the Vercel CLI or by connecting the repo:

   ```bash
   vercel --prod
   ```

**Recommendation**: given the app is a small Flask/Dash service with a background
polling loop reading a local file, Render (or any conventional always-on Python host)
is the simpler, better-fitting target. Vercel works but is really built for
stateless/serverless functions, not long-lived polling apps, and needs the log file
committed rather than generated at deploy time.

---

## 4. Fallbacks used in this PoC (so results aren't a surprise)

The engineering reports for each component are explicit about what actually ran vs. what
existed only as a fallback path. As built and last verified in this environment (Python
3.14, torch 2.13, torchvision 0.28, torchattacks 3.5.1, arm64 macOS, with internet
access available):

- **Data**: real **EuroSAT** (27,000 tiles) was downloaded via
  `torchvision.datasets.EuroSAT(download=True)` and used for the last confirmed run
  (`metadata.data_source = "real:EuroSAT"` in `consensus_log.json`). A deterministic
  **synthetic-procedural fallback** (per-class distinctive color+texture+noise on
  64×64×3 tiles) exists in `data.py` and was independently exercised end-to-end via
  `--force-synthetic` — use it if you don't have internet access or want a fast,
  fully reproducible run. Whichever path is used is always logged and recorded in the
  output JSON's `metadata.data_source`, and shown in the dashboard's header badge — check
  that field if you're unsure which data your `consensus_log.json` reflects.
- **Attack library**: the green-spoofing attack uses `torchattacks.FGSM`. A manual
  3-line FGSM fallback exists in `attack.py` in case `torchattacks` is unavailable, but
  was **not** the path exercised in the last confirmed run — `torchattacks` installed and
  worked natively.
- **Model backend**: `model.py` includes a dependency-free `NumpyCNN` fallback stub for
  environments without `torch`. It was **never invoked** in the confirmed runs — `torch`
  worked natively throughout — and should be treated as untested/experimental if you end
  up relying on it.
- **Quantity-inflation attack**: implemented as gradient ascent directly on the
  regression head's predicted `tCO2e` output (not a separate library), so there's no
  fallback path for it beyond torch itself.
- **Smart contract verification**: `CarbonRegistry.sol` was compiled with a real
  `solc@0.8.26` (installed via npm into a scratch directory for the check, then removed)
  and compiles cleanly with zero errors/warnings. It was **not** deployed to any testnet
  — only static compilation was verified, so gas costs and on-chain behavior are
  unverified beyond what `solc` checks.
- **Dashboard**: no fallback paths — it was exercised both by driving its callbacks
  directly across a full simulated poll replay and by booting the real server and
  hitting it over HTTP, against the real `real:EuroSAT`-sourced `consensus_log.json`.

**Headline results from the last confirmed real-data run** (100 test tiles × 3
conditions = 300 entries): clean-consensus correct rate ~30% (small/fast PoC training —
not the point of the artifact); green-spoofing attack produced `CORRELATED_FAILURE` on
26% of attacked tiles (vs. 67% caught via quorum disagreement); quantity-inflation
attack crossed the fraud threshold on 38% of tiles — illustrating that the classification
committee can stay correct while an unmonitored regression/quantity channel is
manipulated, which is the asymmetry this whole PoC exists to demonstrate.
