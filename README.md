# Zero-Trust Multi-Agent Oracle Framework (ZT-MAOF)

[![Conference: IEEE SysAI @ COMSNETS 2027](https://img.shields.io/badge/Accepted-IEEE%20SysAI%20%40%20COMSNETS%202027-orange.svg)](#)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

> **A Zero-Trust Multi-Agent Oracle Framework for Adversarially-Robust Carbon Credit Verification**  
> *Chandresh Bisht*  
> School of Sciences (Computer Science & Statistics), Christ University, Bangalore, India  
> Paper (accepted, IEEE SysAI @ COMSNETS 2027): [`ZT-MAOF_final.pdf`](./ZT-MAOF_final.pdf)

---

## 🌍 Executive Summary

Digital Measurement, Reporting, and Verification (**dMRV**) pipelines enable autonomous satellite classifiers to trigger smart contracts that mint tokenized carbon credits. However, this creates a catastrophic vulnerability we formalize as **Green-Spoofing**: an adversarial perturbation of Earth observation imagery crafted to deceive automated perception models into over-reporting biomass or misclassifying degraded land as forest.

While standard multi-agent Byzantine consensus (PBFT/Raft) is the default mitigation, all existing fault-tolerance bounds assume **independent failures**. Because modern remote sensing foundation models share common pre-training backbones, adversarial perturbations transfer silently across nominally independent verifiers with **zero node dishonesty or signature forgery**.

**ZT-MAOF** solves this by establishing a zero-trust oracle architecture where:
1. **Correlated-Failure-Adjusted BFT (CFA-BFT):** Dynamically clusters verifiers based on empirical adversarial transferability matrix $\mathbf{T}$, establishing quorums across orthogonal model families rather than raw node counts.
2. **Dual-Channel Defense:** Jointly defends discrete land-use classification (LULC) and continuous aboveground biomass regression heads against simultaneous attacks.
3. **Verifiable Robustness Attestation (VRA):** Cryptographically binds certified robustness radii directly into smart contract minting preconditions, ensuring on-chain execution only occurs within proven perturbation bounds.
4. **Fraudulently Mintable Value (FMV):** Denominates all security outcomes in economic terms (\$ / $\text{tCO}_2\text{e}$), measuring exact financial exposure prevented by the oracle.

---

## 🏛️ System Architecture

```
                      Raw Multi-Spectral Satellite Tile (EuroSAT-MS)
                                            │
               ┌────────────────────────────┴────────────────────────────┐
               ▼                                                         ▼
    ┌───────────────────────┐                                 ┌───────────────────────┐
    │  Cluster 1 (ResNet)   │                                 │  Cluster 2 (Swin-T)   │
    │  Verifier A1  │  A1t  │                                 │  Verifier A2  │  A2t  │
    └──────────┬────────────┘                                 └──────────┬────────────┘
               │                                                         │
               └────────────────────────────┬────────────────────────────┘
                                            ▼
                          ┌───────────────────────────────────┐
                          │   Measured Transferability (T)    │
                          │   CFA-BFT Dynamic Quorum Engine   │
                          └─────────────────┬─────────────────┘
                                            │
                                            ▼
                          ┌───────────────────────────────────┐
                          │   Dual-Objective Attack Guard     │
                          │   • LULC Classification Head      │
                          │   • Carbon Regression Head (AGB)  │
                          └─────────────────┬─────────────────┘
                                            │
                                            ▼
                          ┌───────────────────────────────────┐
                          │  Verifiable Robustness Attestation│
                          │  (VRA Certified Perturbation Bnd) │
                          └─────────────────┬─────────────────┘
                                            │
                                            ▼
                          ┌───────────────────────────────────┐
                          │   Smart Contract Minting Gate     │
                          │   Mint Verified ERC-20 Carbon     │
                          └───────────────────────────────────┘
```

---

## 🔬 Key Empirical Results

Evaluated on multi-spectral satellite imagery (**EuroSAT-MS** 13-band Sentinel-2 tiles and **ESA CCI Biomass** ground-truth):

| Metric | Raw Multi-Agent Baseline | ZT-MAOF (CFA-BFT) | Improvement |
| :--- | :--- | :--- | :--- |
| **Adversarial Transferability Flip Rate** | $42.9\%$ raw votes | **$20.0\%$** cluster votes | **$-53.4\%$ vulnerability** |
| **Inter-Agent Agreement Under Attack** | $61.4\%$ | **$94.2\%$** | **$+32.8\%$ consensus stability** |
| **Consensus Latency (13-band inference)** | $38.2\,\text{s}$ | **$14.1\,\text{s}$** | **$2.7\times$ speedup** |
| **Prevented Fraudulent Minting (FMV @ \$15/$\text{tCO}_2\text{e}$)** | $\$0$ (Exploited) | **$\$2{,}359$ per tile** | **$100\%$ attack mitigation** |

---

## 📁 Repository Structure

```
├── ZT-MAOF_final.pdf          # Paper PDF (SysAI @ COMSNETS 2027)
├── ZT_MAOF_6Page_Condensed.tex# LaTeX source, 6-page version
├── camera_ready/              # Camera-ready LaTeX sources and figures
├── generate_ieee_diagrams.py  # Script that regenerates the paper's diagrams
├── generate_ieee_doc.py       # IEEE manuscript formatting automation
├── paper_assets/              # Figures and the scripts that make them
├── poc_v2/                    # Ten-seed empirical study (see poc_v2/README.md)
│   ├── run_seed.py            # One seed: trains the agents, runs the audit and attacks
│   ├── aggregate.py           # Pools seeds into results.json
│   ├── verify_pooled.py       # Independent recomputation of the headline numbers
│   ├── PREREGISTRATION_v3/v4  # Pre-registered protocols, hash-locked
│   └── onchain/               # Solidity contracts and Hardhat tests (BLS, minting gates)
└── src/                       # Original single-seed simulation, dashboard, CarbonRegistry.sol
```

---

## 🚀 Quickstart & Reproduction

The empirical study lives in [`poc_v2/`](./poc_v2/README.md), which documents the protocol, every file and the scope limits.

### Prerequisites
- Python 3 with the packages in [`poc_v2/requirements.txt`](./poc_v2/requirements.txt) (NumPy, SciPy, scikit-learn, NetworkX, tifffile, Pillow, PyTorch 2.4+)
- The EuroSAT-MS archive (`EuroSAT_MS.zip`), which is not stored in this repo
- CPU is enough. One seed takes about 20-25 minutes on two cores and about 3 GB of RAM.

### 1. Clone & Setup
```bash
git clone https://github.com/chandresh523/zt-maof.git
cd zt-maof/poc_v2
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Run one seed, then pool and verify
```bash
python run_seed.py --dataset ms --data ../EuroSAT_MS.zip --manifest data/eurosat_ms_pool_manifest.txt --seed 0
python aggregate.py && python verify_pooled.py && python summarize.py
```

`aggregate.py` is meant to pool all ten seeds, so run seeds 0 to 9 first for the full result. See [`poc_v2/README.md`](./poc_v2/README.md) for the ten-seed run, the pre-registered v3 and v4 protocols, and the scope notes.

### Regenerate the paper figures
```bash
python3 generate_ieee_diagrams.py
```

---

## 📜 Citation

```bibtex
@inproceedings{bisht2027ztmaof,
  title={A Zero-Trust Multi-Agent Oracle Framework for Adversarially-Robust Carbon Credit Verification},
  author={Bisht, Chandresh},
  booktitle={IEEE SysAI @ COMSNETS 2027},
  year={2027},
  note={Accepted}
}
```

---

## 📄 License
This repository is released under the [MIT License](LICENSE).
