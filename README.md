# Zero-Trust Multi-Agent Oracle Framework (ZT-MAOF)

[![Preprint: TechRxiv](https://img.shields.io/badge/Preprint-TechRxiv-blue.svg)](https://www.techrxiv.org)
[![Conference: IEEE SysAI @ COMNETS 2027](https://img.shields.io/badge/Conference-IEEE%20SysAI-orange.svg)](#)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

> **A Zero-Trust Multi-Agent Oracle Framework for Adversarially-Robust Carbon Credit Verification**  
> *Chandresh Bisht*  
> School of Sciences (Computer Science & Statistics), Christ University, Bangalore, India  
> Paper Preprint: [`ZT-MAOF_final.pdf`](./ZT-MAOF_final.pdf)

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
├── ZT-MAOF_final.pdf          # Full IEEE camera-ready conference paper
├── ZT_MAOF_6Page_Condensed.tex# LaTeX source for SysAI @ COMNETS 2027
├── generate_ieee_diagrams.py  # Reproduction script for paper figures
├── generate_ieee_doc.py       # IEEE manuscript formatting automation
├── paper_assets/              # Vector diagrams, ROC curves, consensus graphs
├── poc_v2/                    # Core Python proof-of-concept pipeline
│   ├── src/                   # CFA-BFT quorum logic, oracle client, VRA engine
│   └── tests/                 # Unit & integration test suites
└── src/                       # Simulation engine & adversarial attack drivers
```

---

## 🚀 Quickstart & Reproduction

### Prerequisites
- Python 3.11+
- PyTorch 2.1+
- GDAL / Rasterio

### 1. Clone & Setup
```bash
git clone https://github.com/chandresh523/zt-maof.git
cd zt-maof
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt # or install torch, torchvision, rasterio, numpy, scipy
```

### 2. Run the Consensus & Attack Evaluation
```bash
python3 generate_ieee_diagrams.py
```

---

## 📜 Citation

```bibtex
@inproceedings{bisht2027ztmaof,
  title={A Zero-Trust Multi-Agent Oracle Framework for Adversarially-Robust Carbon Credit Verification},
  author={Bisht, Chandresh},
  booktitle={IEEE International Conference on Systems and Artificial Intelligence (SysAI @ COMNETS)},
  year={2027},
  note={Preprint available on TechRxiv}
}
```

---

## 📄 License
This repository is released under the [MIT License](LICENSE).
