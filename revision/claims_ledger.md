# Claims ledger: every cited claim in the draft, checked against the PDF

Built 5 Oct 2026 from `ZT_MAOF_6Page_Condensed.tex` and the PDFs in `papers/`. One row per sentence that carries a `\cite`. "Check" is what the source actually says. "Action" is what the conference version does. Keys match `references.bib`.

| # | Draft claim (short) | Key | Check against the source | Action |
|---|---|---|---|---|
| 1 | Oracle problem: a contract cannot verify off-chain data | chainlink | Whitepaper's framing of the problem | Keep |
| 2 | Black-box attack degrades OA by **60--95 pp** | uaers | Tables give OA gaps of **56--95 pp** | Fix to "56--95 percentage points"; cite TGRS 60:5619815 |
| 3 | Gray-box attack via a public backbone degrades scene classification **by up to 84.24%** | anm | Abstract: "ANM-M ... reduces accuracy by up to 84.24% in scene classification" | Keep; wording "reduces scene-classification accuracy by up to 84.24%" |
| 4 | One Sentinel-2 band: **96.72% -> 80.04%** on EuroSAT | band | "overall accuracy, 96.72% in the absence of attacks, can drop by 2.59% up to 16.68% depending on the targeted band" (FGSM) | Keep; add "FGSM" so the attack is named |
| 5 | Five-architecture benchmark: **97.88% -> 54.14%** | rescollapse | Numbers verified | Keep only if page rule allows (Tier B); **author names were wrong in the draft** (PDF: Hemashree P, Padmavathi G) |
| 6 | "green-spoofing" as the carbon instance of the threat class | aisec | The survey never uses "green-spoofing" or "carbon" | Keep the term as the paper's own coinage; cite aisec only for the threat class, or drop |
| 7 | Published oracle tolerances: floor((n-1)/3), 40%, 36--64%, 2/3 quorum | senfeed, zonia, bivo, swarm | All four verified | Keep |
| 8 | One perturbation on a shared public backbone defeats several "independent" verifiers | anm | anm measures attacks crafted on the public model transferring to fine-tuned models (our probe P), not pairwise transfer between verifiers | Keep the citation for the mechanism; add our measured numbers (Sec. IV) |
| 9 | Swarm Oracle: 12 robots, 1/3 fault tolerance | swarm | Verified | Keep |
| 10 | Swarm Oracle sensing "defeated by occlusion and **LED jamming**" | swarm | "LED jamming" does not appear in the PDF | Drop "LED jamming" |
| 11 | AI-Enhanced Blockchain Networks: satellite CNNs, IoT, PBFT, tokens, **three-country pilot**, 92% fraud detection, **U-Net/ResNet-50**, no attack tested | aienh | U-Net with pre-trained ResNet-50 encoder (Sec. 3); pilot over 50,000 ha in three countries; 63% -> 92% | Keep |
| 12 | Trust-Aware State Consensus: integrity vs. truth, TEE, **greenhouse** sensor adversary | trustaware | Greenhouse IoT platform verified | Keep |
| 13 | Hybrid MRV **concedes "coordinated manipulation prior to anchoring remains possible"**; rotates authority by **enterprise credit score** | hybridmrv | Quote verbatim (limitations); rotation is by "composite credit score" of **institutions** | Keep quote; change "enterprise" to "institutional" |
| 14 | Blue-carbon MRV: R^2 about 0.91, ERC-1155, no adversarial test | bluecarbon | Verified | Keep |
| 15 | Action certificate against an arbitrary corrupted minority | ame | C < (N-1)/2 corrupted messages | Keep |
| 16 | "a proof that ensemble vulnerability scales as **1/sqrt(N)**" | hetens | Theorem 1 ties vulnerability to sigma^2(1 + 2 sum Corr)/N; 1/sqrt(N) only at zero correlation | Rewrite: "vulnerability falls with ensemble size only when gradient correlation is low" |
| 17 | Cryptographic oracle transport is mature but content-blind | bcodt, novikov | bcodt verified; novikov is a weak venue | Keep bcodt; novikov only if page rule allows |
| 18 | Agents sharing a public ImageNet backbone exhibit **rho >= 0.6** | anm | anm reports no pairwise rho between fine-tuned agents | Replace with our measured transfer (shared arm, Sec. IV) and cite anm for the mechanism only |
| 19 | Cross-modality pairs approach rho = 0 (SAR vs optical) | none | Design argument; untested here (no co-registered Sentinel-1 in EuroSAT-MS) | Keep as an explicit untested assumption |
| 20 | Randomized smoothing radius, M = 1,000, sigma = 0.25 | smoothing | Method verified | Keep; add that the certificate is L2 and our attack is L_inf (radius about 0.62 vs. attack L2 norms of 5.5--7.2) |
| 21 | Weights hash closes the content-blindness of crypto oracles | bcodt | Our argument, citing bcodt for the gap | Keep |
| 22 | Freshness gate: "**physically realizable patch attacks** optimized to survive repeated revisits" | czaja | Czaja et al. design physically realizable examples digitally and study classifiers that see a location several times; "experiments to date are purely digital"; no patches | Rewrite: "examples designed to be physically realizable and to persist across repeated observations of the same location" |
| 23 | Scoped claim: transfer-based capability needs no access to the deployed model | uaers, anm | Both verified | Keep |

## New claims the conference version adds (with their support)

| Claim | Support |
|---|---|
| FGSM and PGD-20 definitions | goodfellow2015, madry2018 |
| Targeted examples transfer far less than untargeted ones between independently trained models | liu2017, szegedy2014 |
| EuroSAT-MS, 13 bands, 27,000 tiles | helber2019 |
| n >= 3f + 1 and quorum intersection | castro1999 |
| BLS multisignature with signer bitmap (replaces threshold-BLS) | bdn2018 (LNCS pages flagged for confirmation) |
| Real over-crediting comes mostly from baselines, not attacks | west2023 |
| A6 is never attacked directly; non-differentiability is not robustness | athalye2018 (optional) |
| ReFi and VCM integrity framing | refigov, kan2025, klimadao, sipthorpe |
| dMRV framing | korner2025 |
| RS robustness benchmark (alternative to rescollapse) | mei2024 |

## Titles kept verbatim

Two cited titles contain words the manuscript's own prose avoids ("Delving", liu2017; "Unlocking", kan2025). They are other authors' titles and stay as published.
