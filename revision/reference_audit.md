# Reference audit: 134-PDF library -> ZT-MAOF bibliography

Built 5 Oct 2026 from `papers/` (titles from `reference_metadata.json`, DOIs read from each PDF's first two pages). Tier A = cite; Tier B = cite only if the venue's page rule leaves room; Tier C = do not cite. Bracketed numbers are the draft's current reference numbers.

**Counts.** Tier A: 22 library papers. Tier B: 20. Tier C: 92 (including 1 retracted article, 3 duplicate pairs, theses, grey literature and off-topic items). The 100-paper ScienceDirect zip adds one Tier B item (hybrid blockchain-AI-IoT low-cost dMRV, Next Energy 2026); the other 99 are off-topic.

**Budget.** Tier A (library) plus the external must-cites below gives about 32 entries. If references count against the 6 pages, cut to about 27 by moving #17, #119 or #123, one ReFi source and Athalye to the cut list; if references sit outside the limit, add Tier B items by claim priority.

## Integrity fixes carried into the manuscript

- [6] (#29) never uses "green-spoofing" or "carbon": the term is the paper's own coinage.
- [2] (#9): OA gap 56-95 pp (not 60-95); cite IEEE TGRS 60:5619815 (2022), doi:10.1109/TGRS.2022.3156392.
- [16] (#56): $1/\sqrt{N}$ holds only at zero gradient correlation; Theorem 1 ties vulnerability to $\sigma^2(1+2\sum\mathrm{Corr})/N$.
- [10] (#12): "LED jamming" not found in the PDF; drop that clause.
- [16] needs its year (ICDM 2023); [15]-[16] need their formatting restored.
- [5] (#70): the draft's author names are wrong. The PDF lists "Hemashree P" and "Padmavathi G"; cite as P. Hemashree and G. Padmavathi (the draft has "H. Prakash and P. Gopalakrishnan").
- #2 (Tier B): the catalog DOI 10.25397/eur.24586983 is the dataset; the article is Int. Rev. Econ. Finance 91:720-733 (2024), doi:10.1016/j.iref.2024.01.012.
- Verified as cited: [3] 84.24%, [4] 96.72->80.04%, [5] 97.88/54.14%, [7] N >= 3f+1, [8] 40%, [9] 36/64%, [10] 12 robots / 2/3 quorum / one-third limit, [11] 63->92%, [14] R^2 0.91 + ERC-1155, [15] C < (N-1)/2.

## External must-cites (not in the library)

| Authors | Title | Venue | ID | Supports |
|---|---|---|---|---|
| Goodfellow, Shlens, Szegedy | Explaining and harnessing adversarial examples | ICLR 2015 | arXiv:1412.6572 | FGSM, used in Sec. IV |
| Madry et al. | Towards deep learning models resistant to adversarial attacks | ICLR 2018 | arXiv:1706.06083 | PGD-20, used in Sec. IV |
| Szegedy et al. | Intriguing properties of neural networks | ICLR 2014 | arXiv:1312.6199 | transfer between independently trained networks |
| Liu, Chen, Liu, Song | Transferable adversarial examples and black-box attacks (ICLR 2017 title) | ICLR 2017 | arXiv:1611.02770 | targeted examples rarely transfer; explains the weak pairwise transfer |
| Helber, Bischke, Dengel, Borth | EuroSAT: a novel dataset and deep learning benchmark for land use and land cover classification | IEEE JSTARS 12(7):2217-2226, 2019 | verify DOI | dataset |
| Castro, Liskov | Practical Byzantine fault tolerance | USENIX OSDI 1999 | - | n >= 3f+1, quorum intersection |
| Boneh, Drijvers, Neven | Compact multi-signatures for smaller blockchains | ASIACRYPT 2018 | verify DOI | BLS multisignature with signer bitmap (replaces threshold-BLS) |
| West et al. | Action needed to make carbon offsets from forest conservation work for climate change mitigation | Science 381(6660):873-877, 2023 | 10.1126/science.ade3535 (verified) | real-world over-crediting is procedural |
| Cohen, Rosenfeld, Kolter | Certified adversarial robustness via randomized smoothing | ICML 2019 | PMLR 97 | current [19] |
| Athalye, Carlini, Wagner | Obfuscated gradients give a false sense of security | ICML 2018 | PMLR 80 | optional: A6 gradient-masking caveat |

## Full library decisions

| # | Tier | Draft | Title | Venue / year | DOI | Reason |
|---|---|---|---|---|---|---|
| 1 | C |  | Leveraging blockchain technology to enhance transparency and efficiency in carbon trading marke | International Journal of Electrical Po 2024 | 10.1016/j.ijepes.2024.110225 | general blockchain-carbon trading; covered by One Earth 2022 and IJC 2025 |
| 2 | B |  | Trading carbon credit tokens on the blockchain | International Review of Economics and  2024 | 10.1016/j.iref.2024.01.012 | empirical study of carbon-credit tokens; optional ReFi support |
| 3 | C |  | Enhancing blockchain consensus mechanisms: A comprehensive survey on machine learning applicati | Blockchain: Research and Applications 2025 | 10.1016/j.bcra.2025.100302 | survey of ML for consensus; tangential |
| 4 | C |  | Blockchain and tokenized carbon markets: Empirical evidence on market efficiency and transactio | Sustainable Futures 2025 | 10.1016/j.sftr.2025.101109 | tokenized-market efficiency; redundant |
| 5 | C |  | Heterogeneous Architecture Search Approach within Adversarial Dynamic Defense Framework | Association for the Advancement of Art 2022 | - | dynamic ensemble defense; tangential |
| 6 | C |  | Adversarial Examples in Remote Sensing | arXiv preprint arXiv:1805.10997 2018 | - | duplicate (arXiv) of SIGSPATIAL version, cite #17 |
| 7 | C |  | Blockchain Oracle Design Patterns | arXiv preprint arXiv:2106.09349 2021 | - | grey literature; oracle patterns covered elsewhere |
| 8 | C |  | A Blockchain-based Carbon Credit Ecosystem | arXiv preprint arXiv:2107.00185 2021 | - | grey literature |
| 9 | A | [2] | Universal Adversarial Examples in Remote Sensing: Methodology and Benchmark | arXiv preprint arXiv:2202.07054 2022 | - | RS universal attacks; cite the IEEE TGRS 2022 version (60:5619815); OA gap is 56-95 pp |
| 10 | C |  | Multi-Agent Diagnostics for Robustness via Illuminated Diversity | Proceedings of the 23rd International  2024 | - | MARL diagnostics; tangential |
| 11 | C |  | Global Mapping of Exposure and Physical Vulnerability Dynamics in Least Developed Countries usi | ICLR 2024 Machine Learning for Remote  2024 | - | off-topic (exposure mapping) |
| 12 | A | [10] | Swarm Oracle: Trustless Blockchain Agreements through Robot Swarms | arXiv preprint arXiv:2509.15956 2025 | - | closest physical Byzantine oracle (Table I); preprint, no peer-reviewed alternative |
| 13 | C |  | Proxy Robustness in Vision Language Models is Effortlessly Transferable | Frontiers of Computer Science 2026 | 10.1007/sxxxxx-yyy-zzzz-1 | off-topic (VLMs) |
| 14 | C |  | The Agent Economy: A Blockchain-Based Foundation for Autonomous AI Agents | arXiv preprint arXiv:2602.14219 2026 | - | off-topic (agent economy) |
| 15 | C |  | Self-Evolving Multi-Agent Network for Industrial IoT Predictive Maintenance | arXiv preprint arXiv:2602.16738 2026 | - | off-topic (IIoT maintenance) |
| 16 | C |  | SolarChain: Bridging Physical Law, Verifiable Trust, and Sustainable Markets for Urban Energy R | arXiv preprint arXiv:2605.23162 2026 | - | off-topic, preprint |
| 17 | A | [20] | Adversarial Examples in Remote Sensing — duplicate cataloging of the same Czaja et al. work as  | Proceedings of the 26th ACM SIGSPATIAL 2018 | 10.1145/3274895.3274904 | physically realizable attacks across revisits (G4 freshness gate) |
| 18 | C |  | Research on Remote Sensing Data Sharing Model Based on Blockchain Technology | Proceedings of ICBTA 2019 (ACM) 2019 | 10.1145/3376044.3376047 | tangential RS data sharing |
| 19 | A | [15] | Certifiably Robust Policy Learning Against Adversarial Multi-Agent Communication | Proceedings of the International Confe 2023 | - | certified defense against a corrupted minority (Sec. II) |
| 20 | C |  | Collective Anomaly Perception During Multi-Robot Patrol: Constrained Interactions Can Promote A | Proceedings of the 39th ACM/SIGAPP Sym 2024 | 10.1145/3605098.3635975 | tangential multi-robot |
| 21 | C |  | PROSPECT: Learn MLPs on Graphs Robust against Adversarial Structure Attacks | Proceedings of the 33rd ACM Internatio 2024 | 10.1145/3627673.3679857 | off-topic (graph MLPs) |
| 22 | B |  | Adversarial Machine Learning Attacks and Defences in Multi-Agent Reinforcement Learning | ACM Computing Surveys 2025 | 10.1145/3708320 | ACM CSUR survey of adversarial MARL; optional |
| 23 | A | [11] | AI-Enhanced Blockchain Networks for Climate Change Monitoring and Carbon Credit Verification | Proceedings of the 2025 4th Internatio 2025 | 10.1145/3748382.3748389 | closest four-way prior art (Table I); 63->92% fraud detection verified |
| 24 | C |  | Autonomous Threat Detection Using Multi-Agent AI and LLM-Assisted Network Traffic Analysis | Journal of Engineering and Computation 2026 | - | off-topic |
| 25 | C |  | EMCIS 2023 Proceedings (LNBIP 501) — "Blockchain-Powered NFTs: A Paradigm Shift in Carbon Credi | Information Systems: 20th European, Me 2024 | - | weak venue, tangential NFTs |
| 26 | C |  | Distributed Ledger Technology and Climate Finance (Chapter 13, Green Digital Finance and Sustai | Green Digital Finance and Sustainable  2022 | 10.1007/978-981-19-2662-4_13 | book chapter, superseded |
| 27 | C |  | Robust Multi-Agent Reinforcement Learning with Stochastic Adversary | Proceedings of the 42nd International  2025 | - | tangential MARL |
| 28 | B | [18] | Formalizing Multi-Agent Systems in Multiblockchain Architectures via Oracles | MathAI 2026 2026 | - | anti-replay/freshness via oracles; weak venue, drop if space is short |
| 29 | B | [6] | AI Security for Geoscience and Remote Sensing: Challenges and Future Trends | IEEE Geoscience and Remote Sensing Mag 2023 | 10.1109/MGRS.2023.3272825 | general AI-security survey for RS; does NOT coin green-spoofing, cite only for threat-class context |
| 30 | A | [14] | A Decentralized Blue-Carbon MRV System and Tokenized Carbon Credit Marketplace with Gasless Tra | Proceedings of the 6th International C 2025 | 10.1109/ICICNIS66685.2025.11315559 | blue-carbon dMRV with untested estimator (Table I); R^2 up to 0.91 verified |
| 31 | B |  | A Decentralized Oracle Architecture for a Blockchain-Based IoT Global Market | IEEE Communications Magazine 2023 | 10.1109/MCOM.007.2200906 | IEEE ComMag oracle architecture; optional |
| 32 | B |  | A Novel Architecture Combining Oracle With Decentralized Learning for IIoT | IEEE Internet of Things Journal 2023 | 10.1109/JIOT.2022.3150789 | ML-based oracle for IIoT; optional |
| 33 | C |  | A Novel Oracle-Aided Industrial IoT Blockchain: Architecture, Challenges, and Potential Solutio | IEEE Network 2023 | 10.1109/MNET.103.2100395 | redundant oracle architecture |
| 34 | C |  | Adversarial Robust Scene Classification based on Proactive-Reactive Deep Ensemble Defenses | 2023 IEEE 6th International Conference 2023 | 10.1109/PRAI59366.2023.10331941 | weak venue; RS ensemble defense redundant |
| 35 | C |  | Adversary-resilient Inference and Machine Learning: From Distributed to Decentralized | arXiv preprint arXiv:1908.08649 2019 | - | grey, tangential |
| 36 | C |  | An Endogenous Security Defense Strategy for Adversarial Robustness in UAV Target Recognition | The 2025 IEEE International Conference 2025 | 10.1109/CRESS68073.2025.11452554 | tangential UAV defense |
| 37 | B |  | Application of Blockchain Technology in Carbon Trading Market: A Systematic Review | IEEE Access 2025 | 10.1109/ACCESS.2024.3523672 | IEEE Access systematic review of blockchain carbon trading; optional |
| 38 | B |  | Assessing the Threat of Adversarial Examples on Deep Neural Networks for Remote Sensing Scene C | IEEE Transactions on Geoscience and Re 2021 | 10.1109/TGRS.2020.2999962 | authoritative TGRS attack/defense study for RS scene classification; alternative to #70 |
| 39 | C |  | Asynchronous Decentralized Consensus ADMM for Distributed Machine Learning | 2019 International Conference on High  2019 | - | off-topic |
| 40 | A | [9] | BIVO — A Decentralized Oracle Solution for Data Authenticity in Blockchain-Based IoT Networks | IEEE Internet of Things Journal 2025 | 10.1109/JIOT.2024.3495563 | decentralized oracle tolerance 36-64% verified (Sec. I) |
| 41 | A | [4] | Band-Focused Adversarial Attacks on Multispectral Images Exposing Hidden Vulnerabilities in Lan | IGARSS 2025 (IEEE International Geosci 2025 | 10.1109/IGARSS55030.2025.11242253 | single-band attack 96.72->80.04% verified |
| 42 | C |  | Blockchain-Assisted Verifiable and Secure Remote Sensing Image Retrieval in Cloud Environment | IEEE Journal of Selected Topics in App 2023 | 10.1109/JSTARS.2022.3231890 | tangential RS retrieval |
| 43 | C |  | Blockchain-Based Carbon Credit Tokenization Model: Enhancing Market Transparency and Trust | 2025 International Conference on Advan 2025 | 10.1109/ICADEIS65852.2025.10933427 | weak venue |
| 44 | C |  | Blockchain-Based Secure Trading of Remote Sensing Images With Privacy-Preserving Retrieval and  | IEEE Transactions on Geoscience and Re 2025 | 10.1109/TGRS.2025.3620860 | tangential RS trading |
| 45 | C |  | Bridging Decentralized AI and Blockchain: Challenges and Solutions | 2024 19th International Workshop on Se 2024 | 10.1109/SMAP63474.2024.00046 | tangential |
| 46 | C |  | Comparative Analysis of Defense Approaches against Adversarial Attacks on Remote Sensing Applic | 2025 International Conference on Machi 2025 | 10.1109/ICMLA66185.2025.00092 | redundant defenses |
| 47 | C |  | Democratized Carbon Credit Trading on a Blockchain Platform | Technology and Innovation 2025 | 10.1080/19498241.2025.2611313 | weak, tangential |
| 48 | C |  | Dual-Domain Adversarial Purification for Robust Remote Sensing Scene Classification | IEEE Transactions on Geoscience and Re 2026 | 10.1109/TGRS.2026.3715638 | defense method, tangential |
| 49 | C |  | Dynamic Credible ESG Valuation and Accounting Synchronization via Permissioned Blockchains and  | Proceedings of the 2026 International  2026 | 10.1109/BTFM69084.2026.11484113 | tangential ESG |
| 50 | C |  | The Metabolic Ledger: Assetizing agricultural waste through IoT and Blockchain for circular bio | Engineering Science & Technology Journ 2026 | 10.51594/estj.v7i7.2318 | weak venue |
| 51 | C |  | Efficient Ensemble Pruning for Robust Adversarial Defense in SAR-ATR — duplicate PDF of [55] | Proceedings of the 22nd European Radar 2025 | - | duplicate PDF of #52 |
| 52 | C |  | Efficient Ensemble Pruning for Robust Adversarial Defense in SAR-ATR | Proceedings of the 22nd European Radar 2025 | - | SAR ensemble pruning, tangential |
| 53 | C |  | Entropy-Based Bayesian Model Averaging for Enhancing Classification Resilience Against Adversar | URSI AP-RASC 2025 (Asia-Pacific Radio  2025 | - | tangential SAR |
| 54 | C |  | Eroding Trust In Aerial Imagery: Comprehensive Analysis and Evaluation Of Adversarial Attacks I | 2023 IEEE Applied Imagery Pattern Reco 2023 | 10.1109/AIPR60534.2023.10440720 | redundant geospatial attack analysis |
| 55 | C |  | Evaluation of Ensemble Learning for Mitigating Adversarial Attacks in Industrial Object Detecti | IECON 2024 - 50th Annual Conference of 2024 | 10.1109/IECON55916.2024.10905684 | tangential |
| 56 | A | [16] | Exploring Model Learning Heterogeneity for Boosting Ensemble Robustness | 2023 IEEE International Conference on  2023 | 10.1109/ICDM58522.2023.00074 | Theorem 1: ensemble vulnerability grows with gradient correlation (1/sqrt(N) only at zero correlation) |
| 57 | C |  | From Adversarial Competition to Iterative Refinement: A Critical Review of Generative AI for Re | IEEE Journal of Selected Topics in App 2026 | 10.1109/JSTARS.2026.3670966 | tangential review |
| 58 | C |  | From Coarse to Fine: A Training-Free Framework for Hierarchical Traceability of Adversarial Att | IEEE Transactions on Geoscience and Re 2025 | 10.1109/TGRS.2025.3597275 | tangential traceability |
| 59 | C |  | GeoRecover: Recovery From Poisoning Attacks for LDP-Enabled Spatial Density Aggregation | IEEE Transactions on Knowledge and Dat 2025 | 10.1109/TKDE.2025.3593289 | tangential poisoning |
| 60 | C |  | Speculative Carbon Cultures: Blockchain, Regenerative Finance (ReFi), and the Cultural Politics | PhD Thesis, RMIT University 2024 | - | PhD thesis |
| 61 | C |  | Integrated Taxonomy of Blockchain-Based Carbon Credit Tokenization and Frontiers Exploration | 2025 4th International Conference on C 2025 | 10.1109/ICCIT65724.2025.11167788 | weak venue |
| 62 | C |  | Heterogeneous Model Combinatorial Defense Framework (HMCDF) for Adversarial Attacks | International Journal of Intelligent S 2025 | 10.1155/int/7868904 | tangential |
| 63 | A | [17] | Lattice-Based Threshold Signcryption for Blockchain Oracle Data Transmission | IEEE Transactions on Intelligent Trans 2023 | 10.1109/TITS.2023.3276920 | content-oblivious cryptographic oracle transport (Sec. II) |
| 64 | C |  | Leveraging Blockchain and AI for Efficient Carbon Credit Tracking and Management | 2025 IEEE 2nd International Conference 2025 | 10.1109/ICITEICS64870.2025.11341143 | weak venue |
| 65 | B |  | Multifeature Collaborative Adversarial Attack in Multimodal Remote Sensing Image Classification | IEEE Transactions on Geoscience and Re 2022 | 10.1109/TGRS.2022.3208337 | attacks on multimodal RS fusion; supports sensor-diversity caveat |
| 66 | C |  | GUARDIAN: Safeguarding LLM Multi-Agent Collaborations with Temporal Graph Modeling | 39th Conference on Neural Information  2025 | - | off-topic (LLM agents) |
| 67 | A | [3] | On the Adversarial Vulnerabilities of Transfer Learning in Remote Sensing | IEEE Transactions on Geoscience and Re 2025 | 10.1109/TGRS.2025.3614488 | gray-box attack through a public pretrained backbone, up to 84.24% verified; core of the shared-backbone thesis |
| 68 | B |  | On the Defense Against Adversarial Examples Beyond the Visible Spectrum | MILCOM 2018 (IEEE Military Communicati 2018 | - | adversarial examples beyond the visible spectrum; multispectral support |
| 69 | C |  | Reconstruction-Assisted and Distance-Optimized Adversarial Training: A Defense Framework for Re | IEEE Transactions on Geoscience and Re 2023 | 10.1109/TGRS.2023.3328889 | defense method, tangential |
| 70 | B | [5] | Resilience in Remote Sensing Image Classification: Evaluating Deep Learning Models Against Adve | 2024 15th International Conference on  2024 | 10.1109/ICCCNT61001.2024.10724534 | benchmark numbers verified (97.88->54.14%) but weak venue; replace by #119 if space is short |
| 71 | C |  | Review On Adversarial Attack Defense Mechanism In Machine Learning Models | 2026 3rd International Conference on E 2026 | 10.1109/ICETEMS66917.2026.11469404 | weak venue review |
| 72 | C |  | Secure Remote Sensing Data With Blockchain Distributed Ledger Technology: A Solution for Smart  | IEEE Access 2024 | 10.1109/ACCESS.2024.3401591 | tangential |
| 73 | C |  | Securing the Metaverse: The Intersection of ML-Based Oracles and Blockchain Technology | 2024 2nd International Conference on I 2024 | 10.1109/IMETA62882.2024.10807869 | duplicate pair with #74; tangential |
| 74 | C |  | Securing the Metaverse: The Intersection of ML-Based Oracles and Blockchain Technology — duplic | 2024 2nd International Conference on I 2024 | 10.1109/IMETA62882.2024.10807869 | duplicate pair with #73; tangential |
| 75 | A | [7] | SenFEED: Dynamic Decentralized Oracle Services for Accurate and Real-Time Sensor Data | IEEE INFOCOM 2025 - IEEE Conference on 2025 | 10.1109/INFOCOM55648.2025.11044714 | dynamic BFT oracle, N >= 3f+1 verified (Sec. I) |
| 76 | C |  | Shielding Object Detection: Enhancing Adversarial Defense through Ensemble Methods | 2024 5th Information Communication Tec 2024 | 10.1109/ICTC61510.2024.10601992 | tangential |
| 77 | C |  | Stochastic Modeling of the Physical-Digital Continuum: Assessing Feasibility in Decentralized E |   | 10.1109/SysCon66367.2026.11503582 | tangential feasibility model |
| 78 | C |  | Survey on Blockchain-Enhanced Machine Learning |   | 10.1109/ACCESS.2023.3344669 | tangential survey |
| 79 | C |  | TAP-FL: Trust-Aware and Privacy-Preserving Federated Learning under Adversarial and Heterogeneo |   | 10.1109/IAICT71158.2026.11620953 | tangential FL |
| 80 | C |  | The Application of Blockchain Technology in the Area of Satellite Remote Sensing Data |   | 10.1109/Agro-Geoinformatics262780.2024.106610 | tangential |
| 81 | A |  | The Governance of the ReFi Ecosystem: Integrity in Voluntary Carbon Markets as a Common Resourc |   | 10.5334/ijc.1410 | ReFi governance and VCM integrity (Int. J. Commons); regenerative-finance claim |
| 82 | C |  | Towards Transparent Blue Carbon Markets: A Blockchain-Enabled Digital MRV Framework with ML-bas |   | 10.1109/ICSSAS68835.2026.11559531 | same authors as #30, redundant |
| 83 | B |  | Transferable Adversarial Attacks for Remote Sensing Object Recognition via Spatial- Frequency C |   | 10.1109/TGRS.2024.3443403 | transferable attacks in RS (TGRS 2024); optional transfer support |
| 84 | A |  | Energy Research & Social Science 126 (2025) 104177 Contents lists available at ScienceDire |   | 10.1016/j.erss.2025.104177 | blockchain for VCM transparency (Energy Res. Soc. Sci. 2025); regenerative-finance claim |
| 85 | C |  | Vulnerabilities in AI-Generated Image Detection: The Challenge of Adversarial Attacks | IEEE Transactions on Multimedia 2026 | 10.1109/TMM.2026.3682154 | off-topic |
| 86 | B |  | Vulnerabilities of Multimodal Fusion Models in Remote Sensing: Analyzing the Impact of Adversar | IGARSS 2025 (IEEE International Geosci 2025 | 10.1109/IGARSS55030.2025.11243102 | multimodal fusion vulnerabilities (IGARSS 2025); optional |
| 87 | A | [8] | ZONIA: A Zero-Trust Oracle System for Blockchain IoT Applications | IEEE Internet of Things Journal 2025 | 10.1109/JIOT.2025.3591301 | zero-trust oracle, 40% malicious tolerance verified (Sec. I) |
| 88 | C |  | Applications of Machine Learning to Cheminformatics and Biomedical Informatics by Mahi Zak |   | - | off-topic MSc thesis |
| 89 | B |  | Regenerative finance: a crypto-based approach for a sustainable future | The Elgar Companion to Decentralized F 2024 | - | ReFi definition (book chapter); optional |
| 90 | B |  | The Blockchain Oracle Problem in Decentralized Finance — A Multivocal Approach | Applied Sciences 2021 | 10.3390/app11167572 | oracle problem in DeFi (multivocal); optional |
| 91 | C |  | A Blockchain Solution for Remote Sensing Data Management Model | Applied Sciences 2023 | 10.3390/app13179609 | tangential |
| 92 | A | [1] | ChainLink: A Decentralized Oracle Network | Preprint 2017 | - | oracle problem (canonical whitepaper) |
| 93 | C |  | Blockchain-based carbon footprint tracking and circular network construction for the sharing ec | International Journal of Information a 2026 | 10.1504/IJICT.2026.10076626 | tangential |
| 94 | C |  | Blockchain-Enabled Decentralized Secure Big Data of Remote Sensing | Electronics 2022 | 10.3390/electronics11193164 | tangential |
| 95 | C |  | LoRaTRUST: Blockchain-Enabled Trust and Accountability Service for IoT Data | Electronics 2023 | 10.3390/electronics12091996 | tangential |
| 96 | C |  | Research on the Blue Carbon Trading Market System under Blockchain Technology | Energies 2022 | 10.3390/en15093134 | tangential |
| 97 | B |  | Blockchain and regenerative finance: charting a path toward regeneration | Frontiers in Blockchain 2023 | 10.3389/fbloc.2023.1165133 | ReFi definition (Frontiers in Blockchain 2023); optional |
| 98 | A |  | Tokenized carbon credits in voluntary carbon markets: the case of KlimaDAO | Frontiers in Blockchain 2024 | 10.3389/fbloc.2024.1474540 | tokenized carbon credits case (KlimaDAO); regenerative-finance claim |
| 99 | C |  | The ReFi movement in Web3: implications for the Global Commons | Frontiers in Blockchain 2025 | 10.3389/fbloc.2025.1564073 | redundant with #81 |
| 100 | B |  | An evaluation of the regenerative claims of Web3's ReFi movement | Frontiers in Blockchain 2025 | 10.3389/fbloc.2025.1564083 | critical evaluation of ReFi claims; optional rigor |
| 101 | A | [13] | A hybrid IoT-Hadoop-blockchain architecture for decentralized MRV and carbon data governance | Frontiers in Climate 2026 | 10.3389/fclim.2026.1776972 | IoT-Hadoop-blockchain MRV (Table I) |
| 102 | C |  | Adversarial robustness of LLM-based multi-agent systems for engineering problems | Frontiers in Artificial Intelligence 2026 | 10.3389/frai.2026.1784484 | off-topic |
| 103 | C |  | Global Virtual Prosumer Framework for Secure Cross-Border Energy Transactions Using IoT, Multi- | Information 2026 | 10.3390/info17040396 | off-topic |
| 104 | C |  | OracleTrust: A Dual-Layer Provenance-Based Signature Verification Scheme for Preventing Transac | PLOS One 2026 | 10.1371/journal.pone.0348864 | redundant oracle signature scheme |
| 105 | C |  | Consensus Control for Decentralized Deep Learning |   | - | off-topic |
| 106 | A |  | Blockchain solutions for carbon markets are nearing maturity | One Earth 2022 | 10.1016/j.oneear.2022.06.004 | blockchain carbon-market maturity (One Earth 2022); regenerative-finance claim |
| 107 | C |  | Revolutionizing Carbon Credit and Blockchain Solutions for Sustainability and Climate Stabiliza | Grassroots Journal of Natural Resource 2025 | 10.33002/nr2581.6853.080227 | weak venue |
| 108 | C |  | Decentralized AI Agents and Blockchain: Architectures, Coordination Mechanisms, and Governance  | Future Internet 2026 | 10.3390/fi18070352 | tangential survey |
| 109 | C |  | Review Not peer-reviewed version Dromellar (Andromeda Stellar): A Regenerative AI–Blockcha |   | 10.20944/preprints202603.1273.v1 | not peer-reviewed, off-topic |
| 110 | B |  | Targeted Universal Adversarial Examples for Remote Sensing |   | 10.3390/rs14225833 | targeted universal attacks in RS; supports targeted-to-Forest setting |
| 111 | C |  | Adversarial Robustness Enhancement of UAV-Oriented Automatic Image Recognition Based on Deep En |   | 10.3390/rs15123007 | tangential |
| 112 | C |  | Adversarial Examples in Visual Object Tracking in Satellite Videos: Cross-Frame Momentum Accumu |   | 10.3390/rs15133240 | tangential |
| 113 | C |  | Adversarial Robust Aerial Image Recognition Based on Reactive-Proactive Defense Framework with  |   | 10.3390/rs15194660 | tangential |
| 114 | B |  | Integrity Authentication Based on Blockchain and Perceptual Hash for Remote-Sensing Imagery |   | 10.3390/rs15194860 | perceptual-hash integrity for RS imagery; supports the injection-channel scoping |
| 115 | C |  | A Novel Urban Heat Vulnerability Analysis: Integrating Machine Learning and Remote Sensing for  |   | 10.3390/rs16163032 | off-topic |
| 116 | C |  | Improve Adversarial Robustness of AI Models in Remote Sensing via Data-Augmentation and Explain |   | 10.3390/rs16173210 | tangential |
| 117 | C |  | MTFM: Multi-Teacher Feature Matching for Cross-Dataset and Cross-Architecture Adversarial Robus |   | 10.3390/rs18010008 | tangential |
| 118 | C |  | Towards a Better Characterization of Adversarial Attacks in Geospatial Imagery |   | 10.3390/rs18122041 | redundant characterization |
| 119 | A |  | A Comprehensive Study on the Robustness of Deep Learning-Based Image Classification and Object  |   | 10.34133/remotesensing.0219 | comprehensive RS robustness benchmark (J. Remote Sens.); authoritative vulnerability claim |
| 120 | C |  | Multi-consensus decentralized primal-dual fixed point algorithm for distributed learning | Machine Learning 2024 | 10.1007/s10994-024-06537-8 | off-topic |
| 121 | C |  | Temporal deep learning enhanced remote sensing for environmental degradation monitoring with bl | Environmental Sciences Europe 2025 | 10.1186/s12302-025-01252-0 | tangential dMRV |
| 122 | A |  | Digital Measuring, Reporting, and Verification (dMRV) for Decarbonization | Business & Information Systems Enginee 2025 | 10.1007/s12599-025-00953-3 | dMRV for decarbonization (BISE 2025); dMRV framing |
| 123 | B |  | CHMv2: Improvements in Global Canopy Height Mapping using DINOv3 | Scientific Data 2026 | 10.1038/s41597-026-07882-0 | canopy-height mapping on a public foundation model (DINOv3); illustrates shared-backbone drift |
| 124 | C |  | Forest pest monitoring and early warning using UAV remote sensing and computer vision technique | Scientific Reports 2025 | 10.1038/s41598-024-84464-3 | RETRACTED article, never cite |
| 125 | C |  | Universal attention guided adversarial defense using feature pyramid and non-local mechanisms | Scientific Reports 2025 | 10.1038/s41598-025-89267-8 | tangential |
| 126 | C |  | Blockchain and sustainable finance as enablers of regenerative finance: a bibliometric and them | Discover Sustainability 2025 | 10.1007/s43621-025-02036-5 | bibliometric, redundant |
| 127 | C |  | Blockchain for the carbon market: a literature review | Discover Environment 2025 | 10.1007/s44274-025-00260-4 | redundant review |
| 128 | C |  | SDOA: A Scalable and Trustworthy Oracle Architecture for Heterogeneous Blockchains | Journal of King Saud University - Comp 2026 | 10.1007/s44443-026-00918-w | redundant oracle |
| 129 | C |  | Blockchain-Based Method for Spatial Retrieval and Verification of Remote Sensing Images | Sensors 2024 | 10.3390/s24072078 | tangential |
| 130 | C |  | Improved Scheme for Data Aggregation of Distributed Oracle for Intelligent Internet of Things | Sensors 2024 | 10.3390/s24175625 | tangential |
| 131 | A | [12] | Trust-Aware Environmental State Consensus for Smart Agriculture with TEE-Enabled Sensing and By | Sensors 2026 | 10.3390/s26144577 | TEE-backed trust-aware consensus (Table I) |
| 132 | C |  | INATBA REPORT Report Artificial DAC8: on Feedback Intelligence and Blockchain Convergences |   | - | grey report |
| 133 | C |  | Akhilesh Daljeet Bacchoo Dr. Prashant Kumar Mishra ev ABSTRACT iew ed THE RISE OF REGENERA |   | - | SSRN, not peer-reviewed |
| 134 | C |  | Voluntary Carbon Market iew ed Blockchain and Double Auction for Credible and Efficient Xi |   | - | SSRN preprint |
