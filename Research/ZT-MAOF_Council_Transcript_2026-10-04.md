# LLM Council transcript: ZT-MAOF revision plan (4 Oct 2026)

Process: 5 advisors (independent) -> 5 anonymous peer reviews -> chairman synthesis. All sub-agents ran under the Humanizer Protocol.

## Framed question

CONTEXT
ZT-MAOF ("A Zero-Trust Multi-Agent Oracle Framework for Adversarially-Robust Carbon Credit Verification"), single author (C. Bisht), is a 6-page IEEE-style paper headed for a top-tier IEEE conference with a hard 6-page limit. The author wants four revisions: (1) a rewritten evaluation section that explicitly states the EuroSAT-MS dataset, the synthetic Canopy Density Index (CDI), that the 5-agent proof of concept (PoC) was tested on 100 tiles against FGSM, and that justifies the gap between this PoC and the theoretical 7-agent framework; (2) all figures re-made as standalone Python scripts (matplotlib, seaborn, networkx) that emit IEEE-compliant vector PDF/EPS on macOS; (3) a reference list cut from a 134-PDF library to the most authoritative subset that fits 6 pages; (4) structural and typographical fixes: the missing $L_\infty$ threshold symbol ($\epsilon = 8/255$), LaTeX math throughout, the CFA-BFT static cluster weighting and how a slashed cluster interacts with its individual agents in DisputeResolution, global hyphenation of green-spoofing, the garbled Table II header ("7 4 GENTS"), and bounding/defining the noise term in Eq. (1).

WHAT THE CURRENT DRAFT CLAIMS
- Threat: green-spoofing = an adversarial perturbation of satellite inputs that makes a dMRV pipeline mint credits for a false environmental state (wrong land-cover class, or inflated carbon quantity).
- Core thesis: BFT thresholds assume independent failures; adversarial transferability through a shared public backbone makes several "independent" verifiers fail together with no dishonest node and no forged signature.
- Framework: $N = 7$ agents (A1-A3 ImageNet CNNs: ResNet-50, DenseNet-121, EfficientNet-B0; A4 ViT-B/16; A5 MobileNetV3 trained from scratch; A6 NDVI/NDWI/BSI threshold rules, non-differentiable; A7 Sentinel-1 SAR CNN). A Correlated-Failure Audit measures pairwise transfer $\rho_{ij}$ (white-box FGSM/PGD-20 crafted on $A_i$, fraction that also fools $A_j$), clusters on $1-\rho_{ij}$, and admits a pair as independent iff $\rho \le \tau = 0.35$. Expected result: $K = 5$ clusters (A1-A3 collapse into C1). CFA-BFT: $w_i = 1/|\mathcal{C}(i)|$, $W_k = 1$, EIVC $= K$, quorum $|\{k : v_k = v^\star\}| \ge \lceil 2K/3 \rceil = 4$. Headline arithmetic: one transferable perturbation flips 3/7 = 42.9% of raw votes (exceeds $f = 2$) but only 1/5 = 20% of cluster votes.
- Certified radius by randomized smoothing ($\sigma = 0.25$, $M = 1{,}000$, Clopper-Pearson bound): $r_i = \sigma \Phi^{-1}(\underline{p_A})$. Verifiable Robustness Attestation: $t$-of-$n$ threshold-BLS aggregate over {class, CDI, $\min_i r_i$, cluster diversity, freshness epoch, content hash, weights hash}; mint() gates G1-G5 (signature; $\ge$4-of-5 cluster diversity; $\min_i r_i \ge r_{\min}$; freshness $\Delta t$; CDI plausibility band for the class). Failures go to a staked-juror DisputeResolution with bond slashing to the buffer pool. The draft never says how a slash maps from a cluster vote to individual agents, nor how an intra-cluster vote is formed.
- Eq. (1): $\mathrm{CDI} = \mathrm{clip}(\mathrm{NDVI}, 0, 1) \times \beta(\text{class}) + \epsilon$, with $\beta \approx 250/80/60/40/5$ tC/ha (Forest/PermanentCrop/HerbaceousVegetation/Pasture/other) and "$\epsilon$ heteroscedastic Gaussian noise" (variance undefined; same glyph family as the attack budget). CDI is converted to tCO2e/ha via 3.67.
- FMV (Eq. 4): $\mathrm{FMV} = \sum_{t \in T_{succ}} \max(0, \hat{C}_{adv}(t) - \hat{C}_{true}(t)) \cdot A(t) \cdot p$, where $\hat{C}$ is the carbon stock implied by the CONSENSUS output.
- Evaluation as written: "5 agents trained on 200 EuroSAT-MS tiles, tested on 100; two-thirds agreement; FGSM at $\epsilon \approx 0.031$ (8/255)". Clean: individual accuracy 34-54%; committee 30% correct / 54% no quorum / 16% wrong-but-agreed (WBA). Under green-spoofing FGSM: 7% / 67% / 26%. Green-spoofing FMV \$1,002 (26 WBA tiles) vs quantity-inflation FMV \$2,359 (38 tiles above a 2 tCO2e threshold) at \$15/tCO2e, i.e. "2.35x more damaging". That ratio is in the abstract.

WHAT THE CODE AND THE LOGGED RUN ACTUALLY DID (verified by reading src/simulation/*.py and output/consensus_log.json)
F1. Dataset: torchvision.datasets.EuroSAT, i.e. the RGB release (3 bands, 64x64, JPEG), not EuroSAT-MS. 20 train + 10 test tiles per class (200/100). Scaling is ToTensor (/255), not min-max on a training split. The PoC README says "64x64 RGB only".
F2. CDI in the PoC: target = class constant / 50 + N(0, 0.03^2), clipped to [0, 1], times 50, giving tCO2e per tile. Constants: Forest 45, PermanentCrop 15, HerbaceousVegetation 12, Pasture 8, AnnualCrop 5, River 3, SeaLake 2, Residential 1, Highway 0.5, Industrial 0.2. No NDVI (impossible without NIR). Eq. (1) was never executed.
F3. Committee: 5 small from-scratch CNNs (widths 8-20, 2-3 conv layers, ReLU/GELU), different seeds and input transforms (identity, horizontal flip, 3x3 box blur, channel-gain jitter); 10 epochs; quorum $\ge 2/3$ of 5, i.e. 4-of-5.
F4. Green-spoofing attack: UNTARGETED $L_\infty$ FGSM, $\epsilon = 8/255$, white-box on agent_0 (itself a voter), transferred to agents 1-4. The paper says targeted toward a high-stock class. Most WBA outcomes landed on "Residential", a low-carbon class.
F5. Quantity-inflation attack: white-box FGSM ascent on a SEPARATE single regression model (not the committee; no consensus CDI exists in the code). Eq. (3)'s class-invariance constraint was never enforced: 16 of the 38 "fooled" tiles also changed the committee's label; 221 of 500 individual votes flipped.
F6. FMV accounting differs between channels. Green-spoofing FMV is scored against ground truth, so it absorbs the clean committee's own errors: the same formula applied to the 16 clean WBA tiles gives \$2,925, more than the attacked \$1,002. Attack-attributable gross increase: \$492 over 13 tiles (net change -\$1,923). Quantity-inflation FMV ignores whether the committee would mint at all; gated on the committee reaching 4-of-5 quorum on the attacked tile it is \$507 (10 tiles); also requiring an unchanged consensus label, \$203 (5 tiles). Under consistent accounting the "2.35x" ratio collapses to about 1x or reverses.
F7. Statistics: single seed (the README admits run-to-run variation). WBA 16 -> 26 on the same tiles: exact McNemar b = 21, c = 11, p = 0.11. Wilson 95% CIs: 16% [10.1, 24.4]; 26% [18.4, 35.4]; quantity-inflation 38% [29.1, 47.8]. Bootstrap FMV CIs: green-spoofing \$1,002 [\$364, \$1,766]; quantity-inflation \$2,359 [\$1,671, \$3,049].
F8. A measured audit row already sits in the log. Transfer from the surrogate agent_0 (conditional on A0 fooled and A_j correct on clean): $\rho_{01} = 0.38$ (9/24), $\rho_{02} = 0.23$ (8/35), $\rho_{03} = 0.63$ (24/38), $\rho_{04} = 0.76$ (19/25). With $\tau = 0.35$ the five "heterogeneous" from-scratch agents collapse to $K \approx 2$, and CFA-BFT (which needs $K \ge 4$ to tolerate one faulty cluster) would refuse to certify the committee. Caveats: post hoc, computed on the evaluation tiles, one row only, small denominators.
F9. Source files: the 6-page PDF the author circulates (ZT_MAOF_Research.pdf) is the compiled LaTeX (ZT_MAOF_6Page_Condensed.tex) whose prose was later rewritten directly inside the PDF ("humanized"). No LaTeX source exists for that prose. The in-PDF edits broke Table I (rows collapsed into a paragraph), the Table II caption ("A GENTS", "M EASURED"), references [15]-[16], and the Fig. 1 L5 box, and introduced meaning errors ("more than tau agents are added to the cluster", "the signer loses the stake in the form of the stake", 'cur("rent key set...'). The .tex uses \documentclass[journal]; compiled as [conference] it is still 6 pages with about 0.28 page of slack.
F10. Reference audit (spot-checked against the PDFs): [6] (Xu et al., IEEE GRSM 2023) contains neither "spoof" nor "carbon", yet the draft attributes the term green-spoofing to it. [2]'s accuracy gap is 56-95 percentage points, not 60-95, and the cited arXiv version was later published in IEEE TGRS. [16]'s Theorem 1 ties ensemble vulnerability to $\sigma^2(1 + 2\sum \mathrm{Corr})/N$, so "$1/\sqrt{N}$" holds only under zero gradient correlation. The bibliography has only 20 entries and cites neither FGSM (Goodfellow 2015), PGD (Madry 2018), EuroSAT (Helber 2019), PBFT (Castro & Liskov 1999) nor any BLS/threshold-signature source; none of these is in the 134-PDF library. The library holds duplicates, one RETRACTED article (Sci. Rep. 2025, forest-pest monitoring), off-topic items, and a 100-paper bulk ScienceDirect zip ("Next Energy") with one relevant item.
F11. The Solidity contract implements only a flat 2/3 ECDSA multi-signature over individual verifiers: no clusters, no staking, no DisputeResolution, no slashing.

PROPOSED PLAN v0 (this is what the council must pressure-test)
P0. Rebuild from the .tex; switch to [conference]; port the humanized voice paragraph by paragraph with a semantic diff against the .tex so the voice survives and the meaning errors and broken math do not; keep a claims ledger mapping every number to a log entry, an equation, or a reference page.
P1. Evaluation, three options.
  A (re-run, about 2-3 days): make the code match the paper: EuroSAT-MS 13-band, CDI from real NDVI per Eq. (1) with defined noise, targeted FGSM toward Forest at $L_\infty$ $\epsilon = 8/255$, consensus CDI (median of agent regression heads), class-invariance enforced, mint-gated attack-attributable FMV, at least 10 seeds, a larger training set, a full 5x5 transfer matrix on a disjoint calibration split; rewrite Sec. IV around the new numbers.
  B (text-only, same day): keep the existing run but describe exactly what ran (RGB, untargeted, separate oracle, single seed); re-label EuroSAT-MS and Eq. (1) as the specification of the full evaluation; replace the FMV headline with a two-row table (as-logged vs mint-gated and attack-attributable); report McNemar and CIs; add the post-hoc $\rho_{0j}$ row as a first instance of the audit; drop "2.35x" and "real EuroSAT-MS" from the abstract.
  C (hybrid): B plus a 10-seed rerun of the existing RGB pipeline (about 1 hour of CPU) for confidence intervals.
  5-vs-7 justification, in every option: (i) the PoC's 4-of-5 rule is numerically the CFA-BFT cluster quorum at $K = 5$, so the PoC is the cluster-level vote with the independence assumption left untested, and F8 shows that assumption failing; (ii) the missing agent types are scope exclusions with stated reasons (EuroSAT has no co-registered Sentinel-1; 13-band pretrained backbones need first-layer surgery; A6 needs BPDA or transfer-only attacks); (iii) a claims-ledger table: Measured / Specified only / Design-basis arithmetic; (iv) a three-sentence pre-registered protocol for the 7-agent evaluation.
P2. Figures as code: one figures/ package with a shared ieee_style.py (pdf.fonttype = ps.fonttype = 42, STIX/Times serif at 8 pt, 3.5 in / 7.16 in widths, colour-blind-safe palette plus hatching, no alpha in EPS), a results.json generated from consensus_log.json by script (no hand-typed numbers), and scripts for: Fig. 1 pipeline (networkx DiGraph, fixed manual layout, PoC-exercised vs specified-only components visually distinguished); Fig. 2 audit (7-to-5 cluster graph plus a measured $\rho_{0j}$ panel with CIs); a merged two-panel results figure (outcome shares with Wilson CIs; FMV under both accounting rules with bootstrap CIs); make_all.py; a pdffonts check that fails on Type 3 fonts. The current Fig. 3 (42.9% vs 20% design-basis bars) becomes one sentence.
P3. References: target 28-32. A reference stays only if it supports a specific sentence; rank by venue authority; no retracted, duplicate or grey items; fix the F10 errors; add 5-6 must-cite externals (FGSM, PGD, EuroSAT, PBFT, threshold BLS, and West et al., Science 2023 for the currently uncited claim that real-world carbon fraud has been procedural); add 4-6 ReFi/VCM sources from the library (One Earth 2022 "Blockchain solutions for carbon markets are nearing maturity"; Frontiers in Blockchain 2024 KlimaDAO case; Diaz-Valdivia & Poblet-Balcell on ReFi governance and VCM integrity; Kan & Delina, Energy Res. Soc. Sci. 2025; BISE 2025 on dMRV).
P4. Fixes: write the budget as $L_\infty$ with $\epsilon = 8/255$ in min-max-normalized units everywhere; one epsilon glyph; rename the CDI noise to $\eta$ and define it right under Eq. (1) with its variance, truncation, units and tile area (64x64 px x 100 m^2 = 40.96 ha); make the $L_2$/$L_\infty$ gap explicit ($\|\delta\|_2 \le \epsilon\sqrt{d}$, $d = 53{,}248$, so 7.24 at 8/255, versus $r_i \le 0.25\,\Phi^{-1}(0.9931) \approx 0.62$ at $M = 1{,}000$, $\alpha = 0.001$). CFA-BFT: intra-cluster majority (abstain on a tie); weights static within an audit epoch; quorum stated through quorum intersection, $q = \lceil (K + f_c + 1)/2 \rceil$ with $f_c = \lfloor (K-1)/3 \rfloor$ (= 4 at $K = 5$); operate only if $K \ge 4$. Slashing: per-agent bonds; slash only members whose own signed vote matched the fraudulent cluster vote, pro rata to $w_i$, so a cluster never loses more than one cluster-bond; full slash plus ejection for provable misbehaviour (weights-hash mismatch, equivocation, forged certificate) versus no slash but a forced re-audit for honest-but-fooled agents holding valid certificates; re-audit on any membership change; halt minting if $K < 4$. Hyphenate green-spoofing and quantity-inflation globally; fix the Table II caption; remove the two banned-list hits; US spelling; consistent "Fig." and tCO$_2$e.
P5. Page budget in [conference] mode: slack about 0.28 page; additions about 0.55 page; cuts from dropping Fig. 3, merging the results figures, compressing Related Work and the Conclusion.
P6. QA gates: at most 6 pages; no Type 3 fonts; zero banned words; terminology lint; every number traced; DOIs verified; IEEE policy requires disclosure of AI-generated text in the Acknowledgments; check the venue's blind-review rule.

QUESTIONS FOR THE COUNCIL
1. Which evaluation option (A, B or C) should the author take, given a top-tier IEEE venue and a single author?
2. Is the 5-vs-7 justification defensible, or does it read as special pleading? What would make it hold?
3. Should the post-hoc $\rho_{0j}$ audit (F8) go into the paper?
4. Is the slashing/cluster design in P4 sound? What breaks it?
5. Is 28-32 references the right budget, and is adding external must-cites legitimate when the author asked to select from the library?
6. What in this plan is wrong, missing, or wasted effort?

# Advisor responses (round 1)

Anonymization map for peer review: A = Expansionist, B = Outsider, C = First Principles Thinker, D = Contrarian, E = Executor

## The Contrarian (D)
Q1. None as written. Neither named attack ran as defined: green-spoofing was untargeted, and quantity-inflation hit a separate regressor. B and C keep that hole. A never tests CFA-BFT. Run the thesis test on the RGB pipeline: targeted FGSM and PGD-20 toward Forest, the asymmetric $\rho_{ij}$ matrix on a disjoint calibration split, CFA-BFT versus raw 4-of-5, at least 10 seeds. F8 says the audit would have halted the committee behind the 26 wrong-but-agreed tiles. Replicate it held-out, with the liveness cost: your only measured evidence for CFA-BFT.

Q2. Special pleading. Point (i) fails on F8: a committee at $K \approx 2$ is no cluster vote at $K = 5$. Call the PoC the naive baseline it is. Point (ii) drops A6 and A7, which the expected $K = 5$ leans on hardest, and A6's low transfer would be gradient masking. Pre-register an attacker that crafts jointly on one model per cluster. Single-surrogate $\rho$ is blind to it.

Q3. Yes. It backs your threat and hurts your defense: agents sharing no backbone still transfer at $\rho_{04} = 0.76$. The thesis cannot blame the backbone alone.

Q4. A weights hash proves which model ran, not that it is benign. A backdoored agent fed a trigger in the developer's imagery can vote Forest with a valid certificate, because smoothing certifies stability around whatever tile arrives. No slash follows; a transfer re-audit cannot see backdoors. And $\tau$ measures failure independence, not control: one operator can own several clusters.

Missing: where $\delta$ enters. On public Sentinel-2, the attested content hash, checked against the Copernicus archive, rejects any edit however small. Scope the threat to developer-supplied imagery.

Q5. Fine; externals are mandatory. [6] never says green-spoofing: claim the term or cite its real source.

## The First Principles Thinker (C)
Wrong question. CFA-BFT never consumes $N$; it consumes $K$. The 5-vs-7 debate misses that the log measures $K \approx 2$ while the design assumes $K = 5$.

The log does not show green-spoofing. The FGSM was untargeted, and most wrong-but-agreed tiles landed on Residential. Their rise from 16 to 26 is not significant (McNemar $p = 0.11$). The bigger shift was in no-quorum, from 54% to 67%. Most of the damage was blocked minting, not fraud.

What the log does show is F8. Five from-scratch CNNs, varied on purpose, still give $\rho_{04} = 0.76$ (19/25) and $K \approx 2$. They fail together with no dishonest node. That is the thesis. Make it the headline and label it exploratory (Q3).

Cut P1(i). Calling 4-of-5 "the CFA-BFT quorum at $K = 5$" presents a raw vote as a five-cluster vote, and F8 refutes the five clusters. That is special pleading. Turn it around: the PoC is the naive committee the Correlated-Failure Audit exists to reject, and the audit rejects it.

F8 also hits the 7-agent design. Its expected $K = 5$ gives A5 its own cluster. A5 is a from-scratch CNN, separated by the same kind of diversity F8 watched fail. Suppose independence comes only from A6's non-differentiable rules and A7's separate sensor. Then $K$ falls to 3 and CFA-BFT halts. Pre-register that prediction.

Q1: none as framed. Retarget C. Run the full $5 \times 5$ matrix on a disjoint calibration split over 10 seeds and test whether measured $K$ tracks WBA. Add a targeted-to-Forest attack, or stop calling the result green-spoofing. Option A's 13-band rebuild spends days polishing FMV, a side result. Drop "2.35x".

$\tau = 0.35$ has no null baseline. Calibrate it against $A_j$'s fooling rate under random-sign noise at the same $L_{\infty}$ budget.

P4 breaks on deniability. Take a model with a planted backdoor trigger that FGSM/PGD never probes. It keeps its certificate, and the honest-but-fooled exemption shields it.

Who writes the pixels? If tiles come from Copernicus with verified provenance, a hash beats smoothing. Name the injection channel.

## The Expansionist (A)
F8 is the real contribution; the plan files it as a caveat. Five from-scratch CNNs with different seeds and input transforms. The Correlated-Failure Audit still measures $\rho_{03} = 0.63$ and $\rho_{04} = 0.76$; at $\tau = 0.35$ the committee collapses to $K \approx 2$ and CFA-BFT would refuse to certify it. No shared public backbone was needed, so the thesis gets wider. This result, not "2.35x", leads the abstract.

**Q1.** C, extended. Rotate the white-box surrogate through every agent; one FGSM pass each yields the full $\rho$ matrix per seed on a disjoint calibration split. A post-hoc row becomes a measured distribution over $K$. Most of Option A's days buy evidence for the weaker story. Journal version.

**Q2.** The 4-of-5 coincidence is the thinnest argument. The PoC is an ablation whose diversity sits inside one differentiable optical modality. Pre-register a number: if A1-A5 reproduce the PoC's $K \approx 2$, A6 and A7 must each form a singleton cluster to reach the $K \ge 4$ floor. A falsifiable threshold is not special pleading.

**Q3.** Yes: main panel of Fig. 2.

**Q4.** $w_i = 1/|\mathcal{C}(i)|$ already prices correlation, and P4 slashes pro rata to it. Pay rewards the same way and operators earn more by fielding verifiers that land in singleton clusters: a fault-tolerance rule becomes an incentive for decorrelated verification.

**Q5.** Yes to both. Add Szegedy et al. (ICLR 2014): its transfer between networks trained from scratch makes F8 a known ML effect breaking a BFT assumption, the bridge this paper owns.

**Q6.** Missing: F6 hides a second finding. Clean wrong-but-agreed tiles already score \$2,925; the attack adds \$492 gross. At PoC accuracy, benign correlated error mints more false credit than green-spoofing, and the logged votes support the same clustering on clean error co-occurrence.

## The Outsider (B)
A skimming reviewer stops at the clean baseline. Your committee is right on 30% of clean tiles and wrong-but-agreed on 16%: it mints false credits with no adversary. The attack lifts that to 26%, McNemar $p = 0.11$. No fraud effect is demonstrated. Option B reports this accurately and dies in review; C adds error bars to the same weak models. Run a cut-down A: declared RGB, far more than 20 training tiles per class, FGSM targeted toward Forest so the spoof is actually green (most wrong-but-agreed outcomes now land on Residential, a low-carbon class), the full $5 \times 5$ transfer matrix on a disjoint split, 10 seeds. Eq. (1) and 13-band input stay specified-only.

Argument (i) reads as special pleading. That 4-of-5 equals $\lceil 2K/3 \rceil$ at $K = 5$ is arithmetic, and your own audit finds about two clusters. Drop the "cluster-level vote" label. The PoC is the raw-vote BFT baseline the paper attacks; the Correlated-Failure Audit shows why it breaks, $\rho_{04} = 0.76$ between agents built to differ, and CFA-BFT would refuse to certify it. Report it, zero liveness included. It is your strongest result. Open Sec. IV with it, denominators printed.

P4 slashes members whose vote matched the fraudulent cluster vote, then exempts honest-but-fooled agents holding valid certificates. Under your own thesis every minted green-spoofing failure comes from exactly those agents. Pick one. If the exemption wins, slashing never fires and nobody pays. The contract has none of it; give it two sentences, marked specified-only.

External must-cites are legitimate; FGSM without Goodfellow reads as unfamiliarity. But 28-32 entries cost space P5 does not budget.

A 7-to-5 cluster graph beside a measured panel looks measured; mark it hypothesized in the figure. ZT-MAOF, dMRV, CFA-BFT, EIVC, CDI, WBA and FMV in six pages is a wall.

## The Executor (E)
Take C, reordered. Option A's 2-3 days is fiction for one author: 13-band loader, NDVI-driven CDI, regression heads, targeted green-spoofing, class-invariant quantity-inflation. Each one is a debugging sink, and each resets every figure. Worse, single-step targeted FGSM that has to push a 4-of-5 quorum to Forest may produce almost no wrong-but-agreed tiles.

About a week:

1. Read the CFP (five minutes). If references sit outside the six pages, most of P5 goes away.
2. Patch the code before any rerun (half a day). Add mint-gated, attack-attributable FMV for both channels; the full $5 \times 5$ transfer matrix on tiles the PoC never touched; a larger training split, because agents at 34-54% accuracy draw fire and compute is cheap; and a seed loop that writes results.json.
3. Launch the 10 seeds. Hours, not days.
4. Meanwhile, port the humanized prose into the .tex, applying P4 as you go. A full day, and it will slip. Recompile in [conference] and re-measure; the 0.28-page slack came from the old .tex prose.
5. Sec. IV from results.json (a day). Answer 5-vs-7 with the Correlated-Failure Audit, now a full matrix: if the committee collapses below $K = 4$ at $\tau = 0.35$, say CFA-BFT would refuse to certify it. That reads as a finding, not special pleading.
6. Figures (a day). Draw Fig. 1 with matplotlib patches. networkx trims arrows to node markers, not text boxes, so keep it for the cluster graph.
7. References last (a day): 28-32 is fine, and the final compile decides. Triage the 134 PDFs by DOI metadata. Adding the external must-cites is legitimate: FGSM without Goodfellow gets flagged on sight.

Slashing breaks on attribution. A threshold-BLS aggregate is identical whichever $t$ signers produced it, so per-member slashing has no evidence and G2's cluster count is self-reported. Use a signer-bitmap multisignature. Leave the Solidity alone.

# Peer reviews (anonymized round; A = Expansionist, B = Outsider, C = First Principles Thinker, D = Contrarian, E = Executor)

## Reviewer 1
**1. D, narrowly over C.** Only D asks whether the Correlated-Failure Audit survives an adaptive attacker. Single-surrogate $\rho$ misses joint crafting on one model per cluster, so A6's singleton may be an artifact. It also notes one operator can own several clusters, which $\tau$ cannot see. Its slip: a weights hash binds weights, not execution.

**2. A.** Asked whether P4 is sound, it alone finds no break. It adds rewards pro rata to $w_i = 1/|\mathcal{C}(i)|$, which pays for low measured transfer; cheap input randomization fakes that against non-adaptive FGSM and loses it under EOT. Threshold-BLS cannot even say who signed (E).

**3.** All five lean on F8. None checked how $K$ is computed. Neither the draft nor P4 fixes a linkage rule or a symmetrization for asymmetric $\rho$. Only $\rho_{03}$ and $\rho_{04}$ clear $\tau$; $\rho_{01}$ and $\rho_{02}$ ($9/24$, $8/35$) sit inside sampling noise of it. Under single linkage on $\max(\rho_{ij},\rho_{ji})$, the conservative pairing, those two links alone force $K < 4$, while complete linkage passes the verdict to unmeasured pairs such as $\rho_{34}$. Specify both. Headline the halt, not $K \approx 2$.

## Reviewer 2
**1. Strongest: D.** D criticizes the defense itself, while most of the others criticize the bookkeeping. A $\rho_{ij}$ measured from one surrogate cannot see an attacker who crafts jointly on one model per cluster. Security reviewers ask for that adaptive test first, and no P1 option runs it. D also separates failure independence from control. One operator can own several clusters. What D misses: B's McNemar $p = 0.11$ and E's threshold-BLS attribution problem.

**2. Biggest blind spot: A.** A still calls an untargeted attack green-spoofing, even though its wrong-but-agreed tiles landed mostly on Residential. Worse, A pays agents by $w_i$. An agent that always outputs Forest is never fooled: $\rho_{ij} = 0$, a singleton cluster, $w_i = 1$, top pay. Two such agents agree on every tile and still pass the Correlated-Failure Audit as independent.

**3. Missed by all five:** P4's $L_2$/$L_{\infty}$ line needs more than a wording fix. An FGSM step sits on a corner of the $L_{\infty}$ ball, so on a EuroSAT tile $\|\delta\|_2 \approx \epsilon\sqrt{d}$. That is far beyond any radius that smoothing with $\sigma = 0.25$ and $M = 1{,}000$ can certify. Every fooled agent keeps a valid certificate. The fooled-agent exemption always applies, so B's objection that slashing never fires now follows from arithmetic alone. The robustness attestation certifies nothing the paper evaluates. Match the norms: certify in $L_{\infty}$ or attack in $L_2$.

## Reviewer 3
**1. D.** It alone sees that neither named attack ran as defined. And only D pits the Correlated-Failure Audit against an adaptive adversary: single-surrogate $\rho_{ij}$ is blind to joint crafting on one model per cluster, and $\rho$ measures failure independence, not control, so one operator can own several clusters. C runs close: CFA-BFT consumes $K$, not $N$.

**2. A.** It trusts the probe behind $\rho$. It puts F8 in the abstract and ties verifier pay to singleton clusters, all measured by one non-adaptive FGSM pass per agent. Reward low transfer and operators will manufacture it with obfuscated-gradient agents, several apiece. Goodhart applies.

**3.** All five audited the classifier and the consensus. None asked who should pay for a false credit. Every fraudulent `mint()` enriches the developer, yet only agents and jurors post bonds; bond the developer above the credit value at stake and B's objection dissolves, since the beneficiary, not the fooled agents, pays. None asked what a credit is, either: issuance follows change against a baseline, while Eq. (4) prices single-date stock error as over-issuance. Also unflagged: `agent_0`, F4's white-box target, votes too, so the attack starts a vote ahead.

## Reviewer 4
**1. Strongest: D.** Only D attacks the Correlated-Failure Audit adaptively. Craft jointly on one model per cluster and single-surrogate $\rho$ never sees it. It also separates failure independence from operator control, and notes Option A never tests CFA-BFT against raw 4-of-5. Its miss, caught by A and B: 16 wrong-but-agreed tiles predate any attack.

**2. Biggest blind spot: A.** Paying pro rata to $w_i$ rewards low transfer, not correctness. An always-Forest verifier never flips, so it shows no transfer and draws singleton pay. A also keeps calling an untargeted attack green-spoofing.

**3. Missed by all.** The certificate cannot reach the attack. FGSM moves almost all $d$ input values by $\epsilon = 8/255$, so $\|\delta\|_2 \approx \epsilon\sqrt{d}$, far past any $L_2$ radius certifiable at $\sigma = 0.25$, $M = 1{,}000$ on a EuroSAT tile. Fooled agents can keep valid certificates, so an operator who leaks its gradients claims P4's exemption without C's backdoor.

RGB lacks NIR for A6 and Eq. (1), and no option supplies the Sentinel-1 tiles A7 needs. Registries credit change against a baseline. EuroSAT is single-date: FMV prices stock, and one understated baseline epoch inflates credits while every later reading stays untouched.

## Reviewer 5
**1. D.** It alone sees quantity-inflation never ran as defined either. It demands the attacker reviewers ask about first, crafting jointly on one model per cluster; single-surrogate $\rho_{ij}$ cannot see it. Then the BFT hole: $\tau$ measures failure independence, not control. One operator can own several clusters.

**2. A.** B, C, D and E all break P4; A extends it, paying singleton clusters more. Rewards are attack surface (see 3). It also takes green-spoofing at face value, though the untargeted attack mostly landed on Residential.

**3.** Transfer counts flips. A verifier voting Forest on every tile never flips: $\rho_{ij} = 0$ against everyone. It becomes a full-weight singleton, earns the largest radius $M = 1{,}000$ samples can certify, collects A's bonus, and P4's certificate exemption shields it. Two copies count as two clusters. Admission needs a clean-accuracy floor, and $\rho_{ij}$ must correlate errors, not count flips.

Everyone adds seeds; nobody enlarges the 100-tile test set. Seeds shrink model variance, not sampling error. The audit turns on one tile: $\rho_{01} = 9/24$ sits above $\tau = 0.35$; one flip fewer, below. A zero-trust audit tests the upper confidence bound on $\rho_{ij}$, not the point estimate.

# Chairman verdict

## Where the Council Agrees

- F8 is the paper. Five from-scratch CNNs, built to differ, still transfer at $\rho_{03} = 0.63$ and $\rho_{04} = 0.76$. At $\tau = 0.35$, CFA-BFT would refuse to certify them. Every advisor builds the revision around this result.
- "2.35x" goes. Once both channels use the same accounting (F6), it falls to about 1x or reverses.
- Argument (i) is special pleading. A 4-of-5 quorum matches $\lceil 2K/3 \rceil$ at $K = 5$ only as arithmetic, and the Correlated-Failure Audit finds about two clusters. The PoC is the raw-vote baseline that the audit exists to reject.
- The attack that ran was not green-spoofing. It was untargeted FGSM, most wrong-but-agreed tiles landed on Residential, and the rise from 16 to 26 gives McNemar $p = 0.11$. Quantity-inflation was run against a separate regression model.
- All five reviewers ranked the Contrarian strongest, because it tested the defense against an adaptive attacker. I agree.

## Where the Council Clashes

The A/B/C split is mostly labels. Strip them and all five advisors propose nearly the same rerun. Nobody defends Option A as written.

**What F8 does to the thesis.** The Expansionist sees a wider claim, since no shared backbone was needed. The Contrarian sees a weaker defense. Both are right. I side with the First Principles Thinker, who alone pushes this further: A5 is a from-scratch CNN, the same kind of diversity F8 watched collapse. So the 7-agent design's expected $K = 5$ is unearned.

**Targeted or not.** Three advisors want the attack aimed at Forest so it earns the name green-spoofing. The Executor warns that targeted single-step FGSM may produce almost no wrong-but-agreed tiles against a 4-of-5 quorum. Run it anyway. A null is a result. It leaves green-spoofing as a threat model, not a measured effect.

**Rewards pro rata to $w_i$.** Only the Expansionist wants this, and every reviewer attacked it. Rejected.

## Blind Spots the Council Caught

- **The certificate never reaches the attack.** An FGSM step sits on a corner of the $L_\infty$ ball, so $\|\delta\|_2 \approx \epsilon\sqrt{d}$, far beyond $r_i \le 0.62$. Fooled agents keep valid certificates. The exemption for fooled agents therefore always applies, and slashing never fires.
- **Counting flips rewards useless agents.** An always-Forest verifier never flips, so it scores $\rho_{ij} = 0$ and becomes a full-weight singleton. Two copies count as two clusters. Input randomization also fakes low transfer, until it meets an EOT attack.
- **$K$ is underspecified.** Asymmetric $\rho$ has no symmetrization rule, and the draft's average linkage and pairwise admission rule can disagree. $\rho_{01} = 9/24$ is one tile away from $\tau$.
- **Seeds reduce model variance, not sampling error.** Grow the 100-tile test set.
- **Threshold-BLS hides who signed.** Per-member slashing therefore has no evidence, and G2's cluster count is self-reported.
- **The developer posts no bond.** The developer profits from every fraudulent `mint()` and puts nothing at stake. Only one reviewer saw this, and I side with it. It resolves the Outsider's demand to choose between slashing agents and exempting them.
- **Credits are issued for change against a baseline.** One understated baseline epoch inflates every later credit. Eq. (4) prices single-date stock error.
- **`agent_0` is both surrogate and voter,** so every attack starts one vote ahead.

## The Recommendation

1. **Evaluation: Option C, retargeted.**
   - Declare the data as RGB, never "EuroSAT-MS", and use far more tiles for training and test.
   - Run targeted-to-Forest FGSM and PGD-20 at $\epsilon = 8/255$ from a held-out surrogate.
   - Build the full $5 \times 5$ transfer matrix by rotating the surrogate, on a disjoint calibration split, over 10 seeds.
   - Compare CFA-BFT against raw 4-of-5, including the liveness cost.
   - The PoC committee outputs no CDI, so quantity-inflation never touched it. Move it to the threat model and use one mint-gated, attack-attributable FMV rule.
   - Report that clean wrong-but-agreed tiles already out-mint the attack: \$2,925 against a \$492 gross increase.
   - Eq. (1) stays specified-only. Rename its noise $\eta$ and state its variance. Print the CDI the PoC actually used: class constant$/50 + \mathcal{N}(0, 0.03^2)$, clipped to $[0,1]$, times 50.
2. **5-vs-7.** Drop (i). Keep (ii), with the real reason: RGB has no NIR band for A6, and nothing supplies Sentinel-1 data for A7. Pre-register the prediction. If A1-A5 reproduce $K \approx 2$, reaching $K \ge 4$ needs A6 and A7 as singletons. If A1-A5 merge into one cluster, $K \le 3$ and the design halts under its own rule.
3. **Include the $\rho_{0j}$ row.** Open Sec. IV with it, with denominators and Clopper-Pearson bounds, labeled post hoc. Headline the halt, not $K \approx 2$. Mark the 7-to-5 cluster graph as hypothesized. Rewrite the thesis: a shared backbone is one route to correlated failure, not the only one.
4. **Slashing and clusters.**
   - Match the norms: certify in $L_\infty$ or attack in $L_2$. Agents must vote with the smoothed classifier their certificate covers.
   - Replace threshold-BLS with a multisignature that records which agents signed (a signer bitmap).
   - Bond the developer above the credit value at stake. Slash agents only for provable misbehavior, such as equivocation or a certificate that fails re-execution. A fooled agent triggers a re-audit, not a slash.
   - Specify single linkage on $\max(\rho_{ij}, \rho_{ji})$. Test the upper confidence bound on $\rho_{ij}$ against $\tau$. Calibrate $\tau$ against random-sign noise at the same $L_\infty$ budget.
   - Measure correlated errors, not flips, and set a clean-accuracy floor for admission.
   - Audit with adaptive attacks, crafting jointly on one model per cluster. A6's low transfer may be gradient masking.
   - Require distinct staked operators per cluster, because $\tau$ measures failure independence, not control. Halt if $K < 4$.
   - Declare backdoors and execution integrity out of scope. Leave the Solidity alone and label all of this specified-only.
5. **References: the low end of 28-32.** The CFP decides whether references count against the six pages.
   - Add the original FGSM, PGD, EuroSAT, PBFT and BLS papers, plus Szegedy et al. (ICLR 2014).
   - [6] never uses the term, so claim green-spoofing as your own coinage.
   - Fix [2]: the gap is 56-95 pp, and it was published in IEEE TGRS.
   - Fix [16]: its $1/\sqrt{N}$ holds only at zero correlation, which supports your thesis.
   - Remove the retracted paper and the duplicates.
6. **Cut and add.**
   - Cut Option A's 13-band rebuild and argument (i).
   - Drop EIVC, which only renames $K$.
   - Draw Fig. 1 with matplotlib patches and use networkx for the cluster graph.
   - Add the injection channel. Public Sentinel-2 imagery checked against the Copernicus archive needs a content hash, not smoothing, so scope the threat to developer-supplied imagery.

## The One Thing to Do First

Before touching prose, figures or references, write the audit script and run it on one seed. It needs:
- a disjoint calibration split;
- the surrogate rotated through all five agents;
- targeted FGSM toward Forest at $\epsilon = 8/255$;
- the full asymmetric $\rho$ matrix with upper confidence bounds;
- single linkage.

If the halt replicates, that is your abstract. If not, every later step changes.
