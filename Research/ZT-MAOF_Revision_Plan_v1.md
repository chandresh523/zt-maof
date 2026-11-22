# ZT-MAOF Revision Plan v1 (post-Council)

> **Status, 5 Oct 2026.** Decisions: D1 = re-run on EuroSAT-MS; D3 = quantity-inflation as one scoped sentence; D4 = add the external must-cites; D2 (venue rules) still open.
> **Checkpoint (PoC v2, seed 0, EuroSAT-MS):** with properly trained agents (79-83% clean accuracy) the targeted-to-Forest pairwise transfer is at most 0.10 (upper bound 0.17), so $K = 6$ and CFA-BFT does not halt. The v1 "$K \approx 2$" does not replicate. Transfer-only green-spoofing fails (Forest spoofs stay at the clean level), but a joint white-box attack on all five CNN voters mints Forest on 152 of 900 non-forest tiles while the pairwise audit gave no warning; the non-differentiable A6 held. Details: `poc_v2/results/SEED0_SUMMARY.md`. Next step awaits the author's decision.

Prepared 4 Oct 2026. Planning phase only. No manuscript text, figure script or experiment code has been written or changed. Execution starts only after your approval.

---

## 0. What the pre-council audit found

### 0.1 The circulated draft has no LaTeX source

`ZT_MAOF_Research.pdf` is `ZT_MAOF.pdf` (compiled from `ZT_MAOF_6Page_Condensed.tex` on 15 Aug) with its prose rewritten inside the PDF on 20 Aug (macOS Quartz append). The in-PDF edits caused most of the typographic damage on your list:

- Table II caption renders as "(N = 7 A GENTS , K = 5 M EASURED CLUSTERS)". That is the "7 4 GENTS" artifact; the caption in the `.tex` is intact.
- Table I rows collapsed into one paragraph. References [15]-[16] lost their formatting; [16] lost its year (ICDM 2023). The L5 box in Fig. 1 overprints.
- Meaning changed in several places: the admission rule ("more than $\tau$ agents are added to the cluster"), the G1 gate ('cur("rent key set ...'), the G3 gate, the slashing sentence ("loses the stake in the form of the stake"), and the claim that [6] coined green-spoofing.

The `.tex` is `\documentclass[journal]`. Recompiled as `[conference]` it is still 6 pages, with about 0.28 page free (measured on page 6, right column). That slack belongs to the old prose and will be re-measured.

### 0.2 The evaluation text does not describe the run behind its numbers

Read from `src/simulation/*.py` and `output/consensus_log.json`:

| The paper says | The code and log did |
|---|---|
| EuroSAT-MS, 13 bands, min-max scaling on the training split | `torchvision.datasets.EuroSAT`: the RGB release (3 bands, JPEG), `/255` scaling |
| CDI from NDVI via Eq. (1) | class constant / 50 + $\mathcal{N}(0, 0.03^2)$, clipped to $[0,1]$, times 50, in tCO$_2$e per tile. No NDVI exists in RGB |
| Green-spoofing targeted at a high-stock class | untargeted FGSM, $\|\delta\|_\infty \le \epsilon = 8/255$, white-box on agent_0, which also votes; most wrong-but-agreed outcomes are "Residential" |
| Quantity-inflation on the consensus CDI, class-invariant (Eq. 3) | white-box FGSM ascent on a separate single regressor; invariance never enforced (16 of 38 "fooled" tiles also changed the committee label; 221 of 500 individual votes flipped) |
| FMV on the consensus output | two different accounting rules (below) |
| (silent) | one seed; the PoC README admits run-to-run variation |

Recomputed from the existing log (no new experiments):

- Wrong-but-agreed rises 16 -> 26 on the same 100 tiles. Exact McNemar: $b = 21$, $c = 11$, $p = 0.11$. Wilson 95% CIs: 16% [10.1, 24.4]; 26% [18.4, 35.4].
- Green-spoofing FMV is scored against ground truth, so it absorbs the clean committee's own errors. The clean run's 16 wrong-but-agreed tiles score \$2,925 under the same formula, more than the attacked \$1,002. The attack-attributable gross increase is \$492 over 13 tiles.
- Quantity-inflation FMV ignores whether the committee would mint. Requiring 4-of-5 quorum on the attacked tile gives \$507 (10 tiles); also requiring an unchanged label gives \$203 (5 tiles). The "2.35x" headline does not survive one consistent rule.
- The log already holds one row of the Correlated-Failure Audit (surrogate agent_0, conditional on agent_0 fooled and $A_j$ correct on the clean tile), Clopper-Pearson 95%:
  - $\rho_{01} = 9/24 = 0.38$ [0.19, 0.59]
  - $\rho_{02} = 8/35 = 0.23$ [0.10, 0.40]
  - $\rho_{03} = 24/38 = 0.63$ [0.46, 0.78]
  - $\rho_{04} = 19/25 = 0.76$ [0.55, 0.91]

  At $\tau = 0.35$ with single linkage: $K \le 2$ on point estimates, $K = 1$ on upper bounds. CFA-BFT needs $K \ge 4$, so it would halt this committee. Post hoc, evaluation tiles, one row.
- Certificate arithmetic. An FGSM step has $\|\delta\|_2 \approx \epsilon\sqrt{d}$: 3.48 on a $3 \times 64 \times 64$ tile, 7.24 on $13 \times 64 \times 64$. With $\sigma = 0.25$, $M = 1{,}000$, $\alpha = 0.001$ the largest certifiable $L_2$ radius is 0.62 (0.80 at $M = 10^4$; 0.95 at $M = 10^5$). The certificate cannot reach the attack the paper evaluates.

### 0.3 Reference integrity (spot-checked against your PDFs)

Verified: [3] 84.24%; [4] 96.72 -> 80.04%; [5] 97.88% / 54.14%; [7] $N \ge 3f + 1$; [8] 40% malicious; [9] 36% / 64%; [10] 12 robots, 2/3 reputation quorum, one-third attack limit; [11] fraud detection 63% -> 92%; [14] $R^2$ up to 0.91, ERC-1155; [15] $C < (N-1)/2$.

Problems:

- [6] (Xu et al., GRSM 2023) contains neither "spoof" nor "carbon". The term is yours; claim it.
- [2] reports OA gaps of 56-95 pp (not 60-95) and is published: IEEE TGRS 60, art. 5619815, 2022, doi:10.1109/TGRS.2022.3156392.
- [16] Theorem 1 ties ensemble vulnerability to $\sigma^2(1 + 2\sum \mathrm{Corr})/N$. "$1/\sqrt{N}$" holds only at zero gradient correlation, which is the paper's point anyway; say it that way.
- [10] "LED jamming" not found in the PDF.
- Never cited: FGSM, PGD, EuroSAT, PBFT, any BLS scheme. None of them is in the library.

Library: 134 PDFs (110 catalogued in `reference_metadata.json`, 24 not). One retracted article (Sci. Rep. 2025, forest-pest monitoring). Three duplicate pairs. Off-topic items (cheminformatics MSc thesis, Dromellar preprint, urban heat vulnerability, PROSPECT, Kong et al. ICML 2021). A 100-paper "Next Energy" ScienceDirect zip with one relevant item (hybrid blockchain-AI-IoT low-cost dMRV, 2026).

---

## 1. Council verdict

Five advisors (Contrarian, First Principles, Expansionist, Outsider, Executor) answered independently; five reviewers ranked them blind; a chairman synthesized. Every sub-agent ran under the Humanizer Protocol. All five reviewers ranked the Contrarian strongest and the Expansionist weakest.

### Where the Council Agrees

- The measured transfer row is the paper. Five from-scratch CNNs, built to differ, still transfer at $\rho_{03} = 0.63$ and $\rho_{04} = 0.76$. CFA-BFT would refuse to certify them.
- "2.35x" goes. Under one accounting rule it falls to about 1x or reverses.
- "4-of-5 equals $\lceil 2K/3 \rceil$ at $K = 5$" is special pleading. The PoC is the raw-vote baseline the audit exists to reject.
- The attack that ran was not green-spoofing: untargeted, mostly landing on Residential, McNemar $p = 0.11$. Quantity-inflation hit a separate regressor.

### Where the Council Clashes

- Labels A/B/C mostly dissolve: all five advisors proposed nearly the same re-run. Nobody defended the full Option A package.
- What the transfer row does to the thesis. Wider claim (no shared backbone needed) versus weaker defense. The chairman sided with First Principles: A5 is a from-scratch CNN, the very kind of diversity that collapsed, so the 7-agent design's expected $K = 5$ is unearned.
- Targeted attack. Three advisors want it aimed at Forest; the Executor warned single-step targeted FGSM may barely move a 4-of-5 quorum. Verdict: run it anyway; a null is a result, and green-spoofing then stays a threat model rather than a measured effect.
- Paying rewards pro rata to $w_i$ (Expansionist): rejected by every reviewer.

### Blind Spots the Council Caught

- The certificate never reaches the attack ($\|\delta\|_2 \approx \epsilon\sqrt{d} \gg 0.62$). Fooled agents keep valid certificates, so a "fooled agents are exempt" rule means slashing never fires.
- Counting flips rewards useless agents. An always-Forest verifier never flips, scores $\rho_{ij} = 0$, and becomes a full-weight singleton; two copies count as two clusters. Input randomization also fakes low transfer until an EOT attack.
- $K$ is underspecified: no symmetrization for asymmetric $\rho$, and the draft's average linkage disagrees with its pairwise admission rule. $\rho_{01}$ is one tile away from $\tau$.
- Seeds shrink model variance, not sampling error. Grow the test set.
- Threshold-BLS hides who signed. Per-agent slashing has no evidence, and G2's cluster count is self-reported.
- The developer posts no bond, yet profits from every false mint().
- Credits are issued for change against a baseline. Eq. (4) prices single-date stock; one understated baseline epoch inflates every later issuance.
- agent_0 is both surrogate and voter, so every attack starts one vote ahead.
- Threat injection channel unnamed. Public Sentinel-2 checked against the Copernicus archive is defended by a content hash, not by smoothing. Scope the threat to developer-supplied imagery.

### The Recommendation (chairman)

1. Evaluation: re-run (Option C, retargeted). Far larger train/test splits; targeted-to-Forest FGSM and PGD-20 at $\epsilon = 8/255$ from a held-out surrogate; full $5 \times 5$ transfer matrix by rotating the surrogate, on a disjoint calibration split, 10 seeds; CFA-BFT versus raw 4-of-5 with the liveness cost; one mint-gated, attack-attributable FMV rule; report that clean wrong-but-agreed tiles already out-mint the attack. Chairman's call: declare the data as RGB and keep Eq. (1) specified-only.
2. 5-vs-7: drop the quorum-coincidence argument. Keep the scope exclusions with the real reasons (RGB has no NIR for A6; nothing supplies Sentinel-1 for A7). Pre-register: if A1-A5 reproduce $K \approx 2$, reaching $K \ge 4$ needs A6 and A7 as singletons; if A1-A5 merge into one cluster, $K \le 3$ and the design halts under its own rule.
3. Put the transfer row in, first thing in Sec. IV, with denominators and exact bounds, labelled post hoc. Headline the halt, not "$K \approx 2$". Mark the 7-to-5 cluster graph as hypothesized. Rewrite the thesis: a shared backbone is one route to correlated failure, not the only one.
4. Slashing and clusters: match the norms (certify in $L_\infty$ or attack in $L_2$; agents vote with the smoothed classifier their certificate covers); replace threshold-BLS with a multisignature plus signer bitmap; bond the developer above the credit value at stake; slash agents only for provable misbehavior; a fooled agent triggers a re-audit, not a slash; single linkage on $\max(\rho_{ij}, \rho_{ji})$, test the upper bound against $\tau$, calibrate $\tau$ against random-sign noise at the same budget; correlated errors plus a clean-accuracy floor; adaptive audit (joint crafting on one model per cluster; A6's low transfer may be gradient masking); distinct staked operators per cluster; halt if $K < 4$; backdoors and execution integrity out of scope; Solidity untouched, all of it labelled specified-only.
5. References: the low end of 28-32 (the CFP decides). Add FGSM, PGD, EuroSAT, PBFT, BLS, and Szegedy et al. (ICLR 2014). Claim green-spoofing as your coinage; fix [2] and [16]; remove the retracted paper and duplicates.
6. Cut Option A's 13-band rebuild, the quorum-coincidence argument and the EIVC acronym. Fig. 1 with matplotlib patches, networkx for the cluster graph. Add the injection channel.

### The One Thing to Do First

Write the audit script and run it on one seed: disjoint calibration split, surrogate rotated through all five agents, targeted FGSM toward Forest at $\epsilon = 8/255$, full asymmetric $\rho$ matrix with upper bounds, single linkage. If the halt replicates, that is the abstract. If not, every later step changes.

---

## 2. Where this plan departs from, or extends, the chairman

1. **EuroSAT-MS.** The council chose RGB for schedule reasons. You asked for EuroSAT-MS explicitly, and Sec. IV can only say "EuroSAT-MS" truthfully if the re-run loads the 13-band GeoTIFFs. The extra cost is the download (about 2 GB) and the loader, not Option A's whole package. In exchange, Eq. (1) runs with real NDVI and the non-differentiable A6 rule agent becomes testable, which narrows the 5-vs-7 gap with data instead of argument. Your call (decision D1).
2. **Quantity-inflation.** The chairman moves it to the threat model. Cheaper middle path: one scoped sentence with the mint-gated number. Costlier path: give every agent a CDI head and take the median as the consensus CDI, so contribution (2) is measured on the committee (decision D3).
3. **The "slashed cluster" question.** The chairman's ladder answers who pays. Section 3, Phase 2, step 2.10 adds the cluster-level rule you asked about.
4. **Quorum formula.** Keep $\lceil 2K/3 \rceil$. With $f_c = \lfloor (K-1)/3 \rfloor$ it equals the quorum-intersection bound $\lceil (K + f_c + 1)/2 \rceil$ for every $K$ (check $K = 3f_c + 1, 3f_c + 2, 3f_c + 3$), so the paper states the justification and the $K \ge 4$ floor without changing the formula.

---

## 3. Execution plan v1

### Phase 0. Decisions (yours)

- D1 Evaluation path: re-run on EuroSAT-MS, re-run on RGB, or text-only.
- D2 Venue: do references count against the 6 pages; is review double-blind?
- D3 Quantity-inflation: scoped sentence, or measured on the committee.
- D4 External must-cites not in your library: approve or refuse.

### Phase 1. PoC v2, the audit experiment (council's first step)

1. New folder `poc_v2/` beside `src/` (the original PoC and its log stay untouched).
2. Splits per class, stratified and disjoint: train / calibration / test, far above the current 20/10 (target about 200 / 50 / 100 per class; final sizes set by the one-seed timing run).
3. Committee: the same five architecture and transform recipes, retrained. On the MS path, A6 (NDVI/NDWI/BSI threshold rules) joins as a sixth, non-differentiable agent.
4. Attacks, all $L_\infty$ with $\epsilon = 8/255$ in $[0,1]$-normalized units: FGSM and PGD-20 (step $\epsilon/4$), targeted to Forest, from a held-out surrogate that does not vote (main condition) and from a voting member (secondary); random-sign noise at the same budget as the null; a joint attack crafted on one model per cluster (adaptive stress test).
5. Audit: $\rho_{ij} = k_{ij}/n_{ij}$, the share of tiles where $A_j$ goes wrong under the perturbation crafted on $A_i$, among tiles where $A_i$ is fooled and $A_j$ is correct when clean. Edge $(i,j)$ iff $\max(U_{ij} - \rho^{0}_{j},\, U_{ji} - \rho^{0}_{i}) > \tau$, where $U$ is the one-sided 95% Clopper-Pearson upper bound and $\rho^{0}$ the random-sign null. Clusters are connected components (single linkage; networkx). Admission floor: balanced accuracy on the calibration split $\ge a_{\min}$, which blocks constant voters.
6. Consensus: raw 4-of-5 versus CFA-BFT (cluster quorum, halt if $K < 4$). Report safety (wrong-but-agreed rate) and liveness (share of tiles minted).
7. FMV: one rule for both channels, mint-gated and attack-attributable against the same tile's clean counterfactual; clean-baseline FMV reported separately.
8. Statistics: 10 seeds; tile-level exact McNemar per seed and a stratified (Cochran-Mantel-Haenszel) test across seeds; Wilson/Clopper-Pearson intervals; bootstrap intervals for FMV.
9. Output: one `results.json`. Every number printed in the paper and every figure comes from it.
10. Checkpoint: after the one-seed run I report back before writing Sec. IV. If the halt does not replicate on held-out tiles, the abstract changes.

Where it runs: CPU PyTorch in my cloud workspace (EuroSAT RGB from your `data_cache`, or EuroSAT-MS downloaded), with code, logs and `results.json` committed to your folder so you can re-run them on your Mac.

### Phase 2. Manuscript

1. New file `ZT_MAOF_Conference.tex` from the condensed `.tex`: `\documentclass[conference]{IEEEtran}`, conference author block, no `\markboth`, no registration number; anonymized if D2 says double-blind.
2. Port the humanized wording from the PDF paragraph by paragraph; semantic diff against the `.tex`; repair every meaning error listed in 0.1. Voice stays raw and direct; Humanizer Protocol lint runs on every paragraph.
3. Abstract and introduction lead with the measured halt. "2.35x" and "real EuroSAT-MS" (unless D1 = MS) leave the abstract. Green-spoofing is claimed as the paper's own term. Thesis widened: a shared public backbone is one route to correlated failure; training on the same data is another (Szegedy et al. 2014 already showed transfer between independently trained networks).
4. Threat model: name the injection channel (developer-supplied imagery or a compromised preprocessing node; public Sentinel-2 is hash-checkable against the Copernicus archive). Backdoors and execution integrity declared out of scope.
5. Eq. (1), defined in full directly under the equation:
   - $\mathrm{CDI}(t) = \mathrm{clip}(\mathrm{NDVI}(t), 0, 1)\,\beta(c) + \eta(t)$, with $\eta \mid c, \mathrm{NDVI} \sim \mathcal{N}(0, \sigma_\eta^2)$, $\sigma_\eta = \kappa\,\beta(c)\,\mathrm{clip}(\mathrm{NDVI}, 0, 1)$, proposed $\kappa = 0.10$ (yours to confirm), and CDI truncated to $[0, \beta(c)]$.
   - Units: tC ha$^{-1}$; tCO$_2$e ha$^{-1}$ $= (44/12)\,\mathrm{CDI}$; per-tile stock uses $A = 64 \times 64 \times (10\,\mathrm{m})^2 = 40.96$ ha.
   - The noise symbol becomes $\eta$, so $\epsilon$ means only the attack budget. One glyph ($\epsilon$) everywhere.
   - On the RGB path, the proxy the PoC used is printed on its own line, with its constants.
6. Eq. (4): issuance follows change against a baseline over a monitoring period; FMV counts over-issuance of that change; one sentence on the baseline-epoch attack; mint-gating explicit.
7. CFA-BFT, Sec. III-C, written as definitions:
   - Partition $\mathcal{C}^{(e)}$ frozen for audit epoch $e$ (static weighting): $w_i = 1/|\mathcal{C}(i)|$, $W_k = \sum_{i \in \mathcal{C}_k} w_i = 1$.
   - Cluster vote: $v_k = y$ if a strict majority of $\mathcal{C}_k$ signed $y$, else abstain ($\perp$).
   - $f_c = \lfloor (K-1)/3 \rfloor$; mint iff $|\{k : v_k = v^\star\}| \ge \lceil 2K/3 \rceil$ and $K \ge 4$; one sentence on why (quorum intersection $2q - K \ge f_c + 1$, liveness $q \le K - f_c$).
   - Agents run by the same operator are merged before clustering (independence of failure is not independence of control).
   - EIVC is dropped; the confusing "per-cluster quota" parenthetical is deleted.
8. Certificate, gate G3: agents vote with the smoothed classifier their certificate covers; G3 certifies an $L_2$ threat only ($\|\delta\|_2 < r_{\min}$); the $L_\infty$ threat at $8/255$ is handled empirically by the audit and CFA-BFT, and the inclusion $\|\delta\|_2 \le \epsilon\sqrt{d}$ is printed with the numbers from 0.2. Optional: a matched $L_2$ PGD at $\epsilon_2 = r_{\min}$ in Phase 1 to show G3 holds where it claims to.
9. Attestation, Sec. III-D: threshold-BLS replaced by a BLS multisignature with a signer bitmap (Boneh-Drijvers-Neven, ASIACRYPT 2018). G2 is computed on-chain from the bitmap and the registry's cluster map, not self-reported. The garbled G1/G3 text is rewritten.
10. DisputeResolution, the cluster-agent interaction you asked about (specified-only; the contract still implements a flat 2/3 ECDSA multisig):
    - Developer: posts an issuance bond above the value of the credits requested; credits sit in escrow for the dispute window; a successful dispute burns them and slashes the bond into the buffer pool.
    - Cluster: every cluster whose collapsed vote backed the false verdict is suspended, $W_k := 0$, until a re-audit re-admits it; the members who signed (read from the bitmap) forfeit that epoch's rewards; stake is untouched. Members who did not sign keep their rewards.
    - Agent: stake slashed in full and the agent ejected only on a provable fault: equivocation, an attestation that re-execution under the committed weights hash and smoothing seed cannot reproduce, or an unregistered model hash. Being fooled is not a fault; it triggers a re-audit.
    - Knock-on effects: an ejection shrinks $\mathcal{C}_k$ and the survivors re-weight to $1/|\mathcal{C}_k|$ ($W_k$ stays 1); an emptied cluster leaves the partition ($K \to K - 1$); every membership change forces a re-audit; $K < 4$ halts mint().
11. Sec. IV, in this order: (a) the audit result (measured $\rho$ matrix, $K$, halt) with denominators and bounds; (b) exact setup (dataset release, splits, agents, attacks, surrogate, seeds); (c) raw 4-of-5 versus CFA-BFT, safety and liveness; (d) FMV under one rule, clean baseline beside it; (e) the 5-vs-7 paragraph: the PoC is the naive committee the audit rejects; A6/A7 exclusions with reasons; the pre-registered prediction; (f) a claims ledger table: Measured / Specified only / Design-basis arithmetic.
12. Typography: green-spoofing and quantity-inflation hyphenated everywhere (capitalized only at sentence start); Correlated-Failure Audit; inter-agent; non-forest; black-box; US spelling (color); "Fig." throughout; a `\tco` macro for tCO$_2$e; Table II caption restored; the two banned-list hits removed (Sec. III-D and Sec. IV); acronyms cut to dMRV, CDI, FMV, CFA-BFT; LaTeX math only, no Unicode math.
13. Acknowledgments: AI-use disclosure, which IEEE requires for AI-generated text regardless of style.

### Phase 3. Figures as standalone Python (vector PDF + EPS, macOS)

Package `figures/`:

- `ieee_style.py`: Times-compatible serif (Times New Roman -> Times -> STIXGeneral), `mathtext.fontset = 'stix'`, 8 pt text, 7 pt ticks, `pdf.fonttype = ps.fonttype = 42` (no Type 3), widths 3.5 in and 7.16 in, Okabe-Ito palette plus hatching for grayscale print, no transparency (EPS cannot hold it), one `save(fig, name)` that writes PDF and EPS.
- `data.py`: loads and schema-checks `results.json`. No hand-typed numbers anywhere.
- `fig1_pipeline.py` (double column): networkx DiGraph holds L0-L5, gates G1-G5 and DisputeResolution, with layers from topological generations; drawn with matplotlib patches and edge-to-edge arrows (networkx would clip arrows at node markers, not boxes). Solid fill = exercised in PoC v2; hatched outline = specified only. Trust boundary drawn explicitly.
- `fig2_audit.py` (single column, two panels): seaborn heatmap of the measured $\rho$ matrix with upper bounds and the $\tau$ cut; networkx transfer graph (edges where the bound clears $\tau$), components colored, $K$ printed. The 7-agent grouping appears only labelled "hypothesized".
- `fig3_results.py` (single column, two panels): outcome shares (correct / no quorum / wrong-but-agreed) for clean vs attacked under raw 4-of-5 and CFA-BFT, with 95% intervals; FMV under the single rule with bootstrap intervals and the clean baseline beside it.
- The old design-basis bar chart (42.9% vs 20%) becomes one sentence.
- `make_all.py` builds everything and runs `check_fonts.py` (calls `pdffonts`; fails on any Type 3 font). `README.md` gives the macOS steps (venv, pip install, one command). Optional `--usetex` when MacTeX is present.
- The `.tex` drops TikZ/PGFPlots and uses `\includegraphics` on the generated PDFs.

### Phase 4. References

- Budget: 26-28 if references count against the 6 pages, 30-32 if not (D2).
- Rule: an entry stays only if it supports a specific sentence; every kept entry gets a page-anchored claim check and a DOI check; BibTeX with `IEEEtran.bst`.
- Keep (prior art in Table I and core claims, with the fixes from 0.3): current [1], [3], [4], [5], [7]-[17], [19], [20]; [2] upgraded to TGRS 2022; [6] only if a general AI-security citation is still needed; [18] kept unless a stronger freshness/anti-replay source turns up.
- Add from outside the library (D4): Goodfellow et al., ICLR 2015 (FGSM); Madry et al., ICLR 2018 (PGD); Szegedy et al., ICLR 2014 (transfer); Helber et al., IEEE JSTARS 2019 (EuroSAT); Castro and Liskov, OSDI 1999 (PBFT); Boneh, Drijvers and Neven, ASIACRYPT 2018 (BLS multisignatures); West et al., Science 381(6660):873-877, 2023, doi:10.1126/science.ade3535 (over-crediting in forest offsets; supports the procedural-fraud sentence, which has no citation now). Optional: Athalye et al., ICML 2018, for the A6 gradient-masking caveat.
- Add from the library (ReFi / VCM support, 2-4 of): One Earth 2022 "Blockchain solutions for carbon markets are nearing maturity"; Frontiers in Blockchain 2024, KlimaDAO case; Diaz-Valdivia and Poblet-Balcell, ReFi governance and VCM integrity; Kan and Delina, Energy Research & Social Science 2025; BISE 2025 on dMRV.
- Exclude: the retracted article, the duplicate PDFs, off-topic items, SSRN/grey literature unless it is the only source, and the "Next Energy" zip except possibly the hybrid low-cost dMRV paper.
- Deliverable: `reference_audit.md` listing every library PDF as kept / excluded with the reason.

### Phase 5. Page budget and QA gates

- Compile in `[conference]` and measure after the port. Cut order if over: the old design-basis figure (about 0.2 page), Table I compaction, Related Work, Conclusion, Fig. 1 height.
- Gates before handing over: at most 6 pages; no Type 3 fonts in figures or the compiled PDF; zero banned-list words; terminology lint clean; every number in the PDF traced to `results.json`, an equation, or a page-anchored reference (`claims_ledger.md`); all DOIs resolve; final read-through against the `.tex` for meaning drift.

### Timeline (working days, estimates)

| Path | PoC v2 | Manuscript | Figures | References + fit + QA | Total |
|---|---|---|---|---|---|
| Re-run, RGB | 2-3 | 2 (parallel) | 1 | 1-2 | about 6-7 |
| Re-run, EuroSAT-MS | 3-4 | 2 (parallel) | 1 | 1-2 | about 7-9 |
| Text-only | 0 | 1-2 | 1 | 1 | about 2-3 |

### New files (nothing existing is overwritten)

`ZT_MAOF_Conference.tex`, `references.bib`, the compiled PDF, `figures/` (scripts + PDF/EPS), `poc_v2/` (code, logs, `results.json`), `claims_ledger.md`, `reference_audit.md`.
