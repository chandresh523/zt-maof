# ZT-MAOF authorship ledger

Started 10 Oct 2026, 20:15 IST. Updated 11 Oct 2026, 05:20 IST (six-page trims and Council 5 appended at the end). Purpose: an exact, sentence-level record of who wrote what, for the AI-use statement to the conferences and for the college check. It records what happened. It is not edited to say anything else.

Scope of this version: Introduction, Related Work, Sections III to V, the four captions, the Proposition and proof, the tables and the reference list. Abstract, Conclusion, Acknowledgment and the v5 results are not written yet and are not in the counts.

## Categories

- **A**: text the author supplied in chat as their own writing; wording less than 60% similar to every Claude-written fact-sheet line in that section. Authorship is as stated by the author; Claude cannot verify it independently.
- **A\***: supplied by the author, but 60% to 79% similar to a line of the Claude-written fact sheet (a close paraphrase). Counted with A below, shown separately so the closeness is visible.
- **F**: 80% or more similar to a Claude-written fact-sheet line. The fact sheet was written by Claude in earlier sessions; the author made light edits only. Counts as Claude-written wording.
- **C**: wording drafted by Claude. Counts as AI-written text.
- **G**: a Claude edit limited to typos, grammar, spelling, typography, citation numbers, acronym expansion, term locks (D1), banned-word removal, class-name capitalisation, or filling a `[v4]` marker with a number from the results files. Every G edit is listed in the row it touches.
- **Approved edit (Group 1, Group 2)**: an edit to meaning or wording that Claude proposed and the author approved in a popup on 10 Oct 2026. Words Claude wrote inside such an edit count as C; deletions count as nothing.
- **T**: typeset or fixed material that is not prose: equations, tables, Proposition 1 and its proof, the reference list.
- **Decision**: a content or word choice made by the author in a popup or in chat. Not prose.

Similarity method: difflib sequence ratio on lower-cased word lists; citation macros, numbers and math removed; best match against every sentence and bullet of the matching fact-sheet section. Threshold 0.80 for F, 0.60 for A\*. The ratio is a rough measure of closeness, not proof of origin in either direction. This ledger cannot promise any AI-detector score.

Claude's other roles (not prose, not counted as AI-written text): reading sources, finding facts and numbers, checking numbers, citations, length and banned words, typesetting equations, tables, figures and references.

## Decisions (author, popups and chat, 10 Oct 2026; D9 to D12 answered in one popup after the 22:40 IST summary)

| # | Section | Decision | Author's choice |
|---|---|---|---|
| D1 | Terminology | Word for the seven voters (A1 to A7) | "agents" |
| D2 | Terminology | Word for a false credit that gets through | "fraudulent mint" |
| D3 | I, para 1 | Optional extra sentence | West et al. 2023 [21] (not written) |
| D4 | I, sentence 1.3 | Number to include | 56 to 95 percentage points [6] (not used in the text the author then supplied) |
| D5 | Process | Route for the rest of the paper | the author supplies the prose; Claude files, fixes and flags |
| D6 | Captions | Who writes the four captions | first Claude (Fig. 1, logged C); then the author supplied all four and asked to log them as A (about 21:17 IST). The Fig. 1 draft by Claude is no longer in the file. |
| D7 | Process | Edits to meaning | only author-approved ones are applied (D9, D10) |
| D8 | III-D | Proposition 1 and proof | the template's typeset block was kept by default; the author's own wording of both is not filed (see D12) |
| D9 | Group 1 | 13 edits that fix claims conflicting with the results files (table below) | "Apply all 13" |
| D10 | Group 2 | intensifiers (87 found) | "Cut them": 85 cut, 2 kept because they are exact inequalities |
| D11 | Length | 8 pages against a six-page target, before Abstract and Conclusion | "Leave the length" |
| D12 | III-D | Which Proposition 1 and proof stay | "Template's typeset block" |

## Sentence log (text as filed in the working copy)

Columns: sentence ID (".L" = italic run-in label), category, similarity to the fact sheet, words (citation numbers excluded), edits Claude made in that sentence. "G" edits are typos, grammar, citation numbers, acronyms, term locks, banned-word swaps and number fills. "author-approved" edits changed meaning or wording and were approved by the author on 10 Oct 2026 (Group 1 and Group 2 below); where I wrote new words in one, the row says how many. Category and similarity are measured on the author's sentence as supplied, before those edits; the word count is the filed sentence. Introduction rows come from the earlier log.

### I. Introduction

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| P1.1 | F | 1.00 | 14 | "digital MRV" expanded to "digital measurement, reporting and verification (dMRV)" |
| P1.2 | A* | 0.70 | 14 | cite keys to [1], [2] |
| P1.3 | F | 0.92 | 7 | none |
| P1.4 | A* | 0.73 | 16 | cite key to [3] |
| P1.5 | F | 0.83 | 20 | cite keys to [4]-[6], [7]; "one single" to "a single" |
| P1.6 | F | 0.83 | 15 | noneauthor-approved (Group 2): "can easily turn" to "can turn" |
| P1.7 | A | 0.27 | 7 | "attack channel" to "attack" (author-approved) |
| P1.8 | A* | 0.68 | 26 | math markup; clause "The financial incentive is massive:" deleted and "a" capitalised (author-approved) |
| P2.1 | A | 0.39 | 26 | cite key to [8]; "verifiers" to "agents" (D1); "defence" to "defense" (US spelling) |
| P2.2 | A | 0.52 | 17 | cite keys to [9]-[12]; "verifiers" to "agents" (D1) |
| P2.3 | A* | 0.70 | 11 | cite keys to [13]-[15] |
| P2.4 | F | 0.85 | 18 | cite key to [16]; "verifiers" to "agents" (D1) |
| P2.5 | F | 0.85 | 14 | cite key to [17] |
| P3 | F | 0.80 | 25 | "AI-verifier" to "AI-agent" (D1) |
| C1 | F | 0.86 | 25 | "verifier" to "agent" (D1) |
| C2 | F | 0.81 | 58 | "verifiers" to "agents" (D1) |
| C3 | F | 0.86 | 33 | "verifiers" to "agents" (D1); author-approved (Group 2): "explained mathematically by" to "explained by" |
| C4 | F | 0.86 | 23 | none |

### II. Related Work

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| II.1.L | F | 1.00 | 3 | none |
| II.1.2 | A* | 0.78 | 26 | cite keys to [n]; symbols typeset as Word math; en dash in range |
| II.1.3 | A | 0.47 | 12 | none |
| II.1.4 | F | 0.84 | 11 | cite keys to [n] |
| II.1.5 | A | 0.56 | 12 | none |
| II.1.6 | F | 0.86 | 13 | cite keys to [n] |
| II.1.7 | A* | 0.67 | 14 | cite keys to [n] |
| II.1.8 | A* | 0.61 | 16 | none |
| II.2.L | F | 1.00 | 4 | none |
| II.2.2 | F | 0.89 | 10 | cite keys to [n]; author-approved (Group 2): "transfer seamlessly across" to "transfer across" |
| II.2.3 | A* | 0.76 | 16 | cite keys to [n]; author-approved (Group 2): "backbone easily reach" to "backbone reach" |
| II.2.4 | A* | 0.75 | 14 | cite keys to [n]; author-approved (Group 2): "aggressively raise these transfer rates" to "raise these transfer rates" |
| II.2.5 | A* | 0.73 | 13 | cite keys to [n] |
| II.2.6 | A* | 0.64 | 16 | cite keys to [n]; symbols typeset as Word math; author-approved (Group 2): "guarantees strictly in" to "guarantees only in"; Claude-drafted words: 1 |
| II.3.L | G | n/a | 2 | run-in label "The gap." added from the template note |
| II.3.1 | A* | 0.72 | 24 | "verifier(s)" to "agent(s)" (D1); author-approved (Group 2): "and strictly enforces the protective result" to "and enforces the protective result" |

### III-A. Threat model and FMV

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| III-A.1.1 | F | 0.83 | 18 | none |
| III-A.1.2 | A* | 0.69 | 24 | symbols typeset as Word math; L2 / L-infinity typeset |
| III-A.1.3 | A* | 0.73 | 13 | none |
| III-A.1.4 | A* | 0.62 | 25 | symbols typeset as Word math; "verifier(s)" to "agent(s)" (D1); author-approved (Group 2): "remains a completely separate act" to "remains a separate act" |
| III-A.1.5 | A | 0.22 | 8 | none |
| III-A.1.6 | A | 0.55 | 25 | "a non-forest tile to Forest" to "a non-Forest tile to Forest": class name capitalised |
| III-A.2.1 | A | 0.43 | 12 | none |
| III-A.2.2 | A* | 0.68 | 20 | none |
| III-A.2.3 | F | 0.95 | 11 | none |
| III-A.2.4 | F | 0.86 | 12 | none |
| III-A.2.5 | F | 0.98 | 23 | none |
| III-A.2.6 | A | 0.42 | 12 | none |
| III-A.3.1 | A* | 0.62 | 13 | cross-reference style (Eq., Fig.); "the fraudulently mintable value detailed in" to "the fraudulently mintable value (FMV) detail…": acronym FMV defined |
| III-A.4.1 | A | 0.44 | 7 | symbols typeset as Word math |
| III-A.4.2 | A* | 0.79 | 20 | symbols typeset as Word math |
| III-A.4.3 | A | 0.53 | 14 | symbols typeset as Word math |
| III-A.5.1 | A | 0.42 | 15 | cite keys to [n]; "targeted projected gradient descent toward" to "targeted projected gradient descent (PGD) to…": acronym PGD defined |
| III-A.5.2 | A | 0.14 | 5 | cross-reference style (Eq., Fig.) |
| III-A.6.1 | A* | 0.67 | 7 | symbols typeset as Word math |
| III-A.6.2 | A | 0.59 | 14 | symbols typeset as Word math |
| III-A.6.3 | A* | 0.60 | 7 | none |
| III-A.6.4 | A* | 0.67 | 12 | none |

### III-B. Committee

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| III-B.1.1 | A | 0.15 | 13 | none |
| III-B.1.2 | A* | 0.71 | 11 | cite keys to [n] |
| III-B.1.3 | A | 0.38 | 25 | none |
| III-B.1.4 | A | 0.19 | 19 | "by three thirteenths" to "by $3/13$": fraction typeset as math |
| III-B.1.5 | A* | 0.69 | 16 | cite keys to [n]; author-approved (Group 2): "to successfully break ancestral" to "to break ancestral" |
| III-B.1.6 | A* | 0.67 | 33 | "across NDVI, NDWI, BSI, and raw band means" to "across the normalized difference vegetation …": acronyms expanded at first use |
| III-B.1.7 | A | 0.47 | 16 | none |
| III-B.1.8 | A | 0.35 | 16 | none |
| III-B.1.9 | A | 0.50 | 20 | author-approved (Group 2): "to rigorously isolate hidden lineage" to "to isolate hidden lineage" |

### III-C. Correlated-failure audit

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| III-C.1.1 | A | 0.39 | 19 | "verifier(s)" to "agent(s)" (D1) |
| III-C.1.2 | A | 0.26 | 37 | symbols typeset as Word math; "verifier(s)" to "agent(s)" (D1) |
| III-C.1.3 | A | 0.20 | 9 | symbols typeset as Word math; cross-reference style (Eq., Fig.) |
| III-C.2.1 | A | 0.31 | 29 | symbols typeset as Word math; "verifier(s)" to "agent(s)" (D1); author-approved (Group 2): "the attack successfully misclassified" to "the attack misclassified" |
| III-C.2.2 | A | 0.38 | 28 | symbols typeset as Word math; "verifier(s)" to "agent(s)" (D1); en dash in Clopper–Pearson |
| III-C.2.3 | A | 0.26 | 21 | symbols typeset as Word math; "verifier(s)" to "agent(s)" (D1) |
| III-C.2.4 | A | 0.33 | 13 | symbols typeset as Word math |
| III-C.2.5 | A | 0.19 | 16 | none |
| III-C.2.6 | A | 0.25 | 23 | symbols typeset as Word math; "verifier(s)" to "agent(s)" (D1) |
| III-C.2.7 | A | 0.53 | 11 | author-approved (Group 2): "Committee admission strictly requires" to "Committee admission requires" |

### III-D. Voting

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| III-D.1.1 | A* | 0.60 | 43 | symbols typeset as Word math; "verifier(s)" to "agent(s)" (D1); author-approved (Group 2): "architecture rapidly secures" to "architecture secures" |
| III-D.1.2 | A | 0.50 | 27 | symbols typeset as Word math; author-approved (Group 2): "that successfully maintains" to "that maintains" |
| III-D.1.3 | A | 0.36 | 23 | "from CFA-BFT, which" to "from Correlated-Failure-Adjusted Byzantine F…": acronym expanded at first use |
| III-D.1.4 | A | 0.21 | 26 | none |
| III-D.4.1 | A | 0.13 | 10 | none |
| III-D.4.2 | A | 0.47 | 24 | none |
| III-D.4.3 | A | 0.36 | 14 | none |
| III-D.4.4 | A | 0.40 | 20 | "verifier(s)" to "agent(s)" (D1) |
| III-D.4.5 | A | 0.17 | 15 | symbols typeset as Word math |

### III-E. Attestation and the contract

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| III-E.1.1 | A | 0.19 | 17 | author-approved (Group 2): "We trace the rigorous lifecycle" to "We trace the lifecycle" |
| III-E.1.2 | A | 0.43 | 17 | "verifier(s)" to "agent(s)" (D1); "using a Boneh-Lynn-Shacham signature" to "using a Boneh-Lynn-Shacham (BLS) signature": acronym BLS defined at first use |
| III-E.1.3 | A* | 0.63 | 27 | none |
| III-E.1.4 | A | 0.54 | 15 | cite keys to [n]; author-approved (Group 2): "then mathematically combines" to "then combines" |
| III-E.1.5 | A | 0.40 | 19 | none |
| III-E.1.6 | A* | 0.69 | 20 | cite keys to [n] |
| III-E.1.7 | A | 0.56 | 22 | author-approved (Group 2): "while instantly halting execution" to "while halting execution" |
| III-E.1.8 | A | 0.44 | 11 | L2 / L-infinity typeset |
| III-E.1.9 | A* | 0.67 | 10 | none |
| III-E.1.10 | A* | 0.63 | 11 | author-approved (Group 2): "Gate G5 ruthlessly enforces" to "Gate G5 enforces" |
| III-E.2.1 | A | 0.43 | 13 | author-approved (Group 2): "this formidable gauntlet successfully mint" to "this gauntlet mint" |
| III-E.2.2 | A | 0.19 | 18 | author-approved (Group 1): "The protocol deducts a non-refundable fee for every single …" to "The protocol keeps a non-refundable fee whenever a submissi…"; Claude-drafted words: 4 |
| III-E.2.3 | A | 0.28 | 17 | none |
| III-E.2.4 | A | 0.49 | 27 | "verifier(s)" to "agent(s)" (D1); author-approved (Group 1): "We penalize honest network nodes by slashing a verifier onl…" to "We spare honest network nodes: a verifier is slashed only u…"; Claude-drafted words: 3; author-approved (Group 2): "only upon undeniable proof" to "only upon proof" |
| III-E.3.1 | A | 0.27 | 9 | none |
| III-E.3.2 | A | 0.50 | 19 | none |
| III-E.3.3 | A | 0.36 | 24 | author-approved (Group 2): "could mathematically cancel out" to "could cancel out" |

### IV-A. Data and protocol

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| IV-A.1.1 | A* | 0.62 | 19 | cite keys to [n] |
| IV-A.1.2 | A | 0.52 | 11 | cite keys to [n] |
| IV-A.1.3 | A | 0.24 | 18 | "spatial centre offset" to "spatial center offset": spelling (US) |
| IV-A.1.4 | A | 0.42 | 15 | cite keys to [n] |
| IV-A.1.5 | A | 0.47 | 14 | none |
| IV-A.1.6 | A | 0.56 | 26 | none |
| IV-A.1.7 | A | 0.40 | 29 | none |
| IV-A.1.8 | A* | 0.69 | 20 | none |
| IV-A.1.9 | A | 0.48 | 17 | none |
| IV-A.2.1 | A | 0.29 | 26 | symbols typeset as Word math; "with a step size of $\epsilon/4$" to "with a step size $\alpha = \epsilon/4$": step size named alpha to match Eq. (2) |
| IV-A.2.2 | A | 0.57 | 11 | none |
| IV-A.2.3 | A | 0.39 | 23 | none |
| IV-A.2.4 | A* | 0.67 | 33 | none |
| IV-A.2.5 | A | 0.52 | 16 | author-approved (Group 2): "agreed nearly perfectly with" to "agreed with" |
| IV-A.2.6 | A | 0.24 | 13 | author-approved (Group 2): "seed to dramatically improve" to "seed to improve" |
| IV-A.2.7 | A | 0.57 | 36 | author-approved (Group 1): "accelerating each step by a factor of 4.7" to "accelerating each step by a factor of 4.3" |
| IV-A.2.8 | A | 0.58 | 29 | none |
| IV-A.2.9 | A* | 0.72 | 23 | none |
| IV-A.2.10 | A | 0.51 | 17 | author-approved (Group 2): "we report mathematically represents" to "we report represents" |
| IV-A.2.11 | A* | 0.71 | 18 | none |

### IV-B. Study 1 (v3)

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| IV-B.1.1 | A | 0.54 | 27 | none |
| IV-B.1.2 | A | 0.42 | 19 | none |
| IV-B.2.L | A* | 0.67 | 8 | none |
| IV-B.2.2 | A | 0.60 | 24 | "of non-forest test tiles as Forest" to "of non-Forest test tiles as Forest": class name capitalised; author-approved (Group 2): "The most formidable zero-file" to "The strongest zero-file"; Claude-drafted words: 1 |
| IV-B.2.3 | A | 0.19 | 23 | "23.7% fake forest" to "23.7% fake Forest": class name capitalised; author-approved (Group 2): "attacker successfully steals" to "attacker steals"; author-approved (Group 2): "plain voting fails catastrophically and mints" to "plain voting fails and mints" |
| IV-B.3.L | A | 0.55 | 8 | none |
| IV-B.3.2 | A | 0.20 | 17 | "percent" to "%" |
| IV-B.3.3 | A | 0.55 | 18 | author-approved (Group 2): "committee aggressively resisted" to "committee resisted" |
| IV-B.3.4 | A | 0.21 | 18 | author-approved (Group 2): "required merely two stolen files" to "required two stolen files" |
| IV-B.3.5 | A | 0.38 | 28 | none |
| IV-B.3.6 | A | 0.39 | 27 | none |
| IV-B.4.L | A | 0.57 | 6 | none |
| IV-B.4.2 | A* | 0.67 | 13 | author-approved (Group 2): "The audit successfully merged" to "The audit merged" |
| IV-B.4.3 | A | 0.35 | 30 | none |
| IV-B.4.4 | A | 0.24 | 18 | "a p-value of 1.9 times ten to the negative s…" to "a p-value of $1.9\times 10^{-6}$": verbalised number typeset |
| IV-B.4.5 | A | 0.10 | 5 | author-approved (Group 2): "Proposition 1 perfectly explains this phenomenon mathematically." to "Proposition 1 explains this phenomenon." |
| IV-B.4.6 | A | 0.33 | 21 | "verifier(s)" to "agent(s)" (D1) |
| IV-B.4.7 | A* | 0.71 | 15 | author-approved (Group 2): "Collapsing a cluster merely shifts" to "Collapsing a cluster shifts" |
| IV-B.5.L | F | 0.89 | 4 | none |
| IV-B.5.2 | A* | 0.70 | 29 | author-approved (Group 2): "pairwise test successfully identified identical clones but completely missed" to "pairwise test identified identical clones but missed" |
| IV-B.5.3 | A* | 0.60 | 25 | "an exploratory per-seed area under the curve…" to "an exploratory per-seed area under the curve…": acronym AUC defined at first use; author-approved (Group 1): "an exploratory per-seed area under the curve (AUC) of 0.98" to "an exploratory mean per-seed area under the curve (AUC) of …"; Claude-drafted words: 1; author-approved (Group 2): "ancestor decisively separated" to "ancestor separated" |
| IV-B.5.4 | A* | 0.74 | 14 | author-approved (Group 2): "Study 2 rigorously tests" to "Study 2 tests" |

### IV-C. Study 2 (v4)

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| IV-C.1.1 | A | 0.17 | 16 | none |
| IV-C.1.2 | A | 0.56 | 21 | fill: seed means of A1-A7 and twins, V4_RESULTS.json clean_test_acc |
| IV-C.1.3 | A | 0.29 | 21 | none |
| IV-C.1.4 | A | 0.22 | 18 | fill: K = 6, t* = 5 in 20 of 20 seeds, committees.full7 |
| IV-C.2.1 | A | 0.44 | 21 | none |
| IV-C.2.2 | A | 0.38 | 28 | none |
| IV-C.2.3 | A | 0.30 | 10 | "percent" to "%" |
| IV-C.2.4 | A | 0.42 | 18 | fill: H6 Pasture rates and 95% seed-bootstrap intervals (vHsixFull, vHsixTwin) |
| IV-C.2.5 | A* | 0.69 | 16 | fill: H6 paired sign test (5 ties dropped, one-sided exact p = 0.0592) |
| IV-C.2.6 | A | 0.32 | 28 | "percent" to "%"; author-approved (Group 1): "Our pre-registered threshold required the full7 rate to equ…" to "Our pre-registered threshold required the full7 rate to equ…"; Claude-drafted words: 8 |
| IV-C.2.7 | A | 0.33 | 5 | fill: H6 verdict |
| IV-C.2.8 | A | 0.32 | 18 | "If the hypothesis remains unsupported, we no…" to "We note that the five-out-of-seven": template conditional removed; the verdict sentence above already says not supported |
| IV-C.3.1 | A | 0.58 | 21 | none |
| IV-C.3.2 | A | 0.29 | 19 | "percent" to "%" |
| IV-C.3.3 | A | 0.34 | 24 | "percent" to "%"; fill: H7 mean 0.984, minimum 0.875, 19 of 20 seeds at or above 0.9; author-approved (Group 2): "meeting our rigorous benchmark" to "meeting our benchmark" |
| IV-C.3.4 | A | 0.36 | 7 | fill: H7 verdict |
| IV-C.3.5 | A | 0.33 | 27 | author-approved (Group 1): "The probe reliably flags the fine-tuned DenseNet and Effici…" to "At the 0.04 threshold the probe flags the fine-tuned Effici…"; Claude-drafted words: 8 |
| IV-C.3.6 | A | 0.45 | 23 | fill: A4 per-seed probe scores, H7.probe_scores |
| IV-C.4.1 | A | 0.52 | 30 | "verifier(s)" to "agent(s)" (D1); "percent" to "%" |
| IV-C.4.2 | A | 0.34 | 29 | "percent" to "%"; fill: k* full7 = 2, remediated7 = 4 (H8) |
| IV-C.4.3 | A | 0.33 | 8 | cross-reference style (Eq., Fig.) |
| IV-C.4.4 | A | 0.27 | 7 | fill: H8 verdict |
| IV-C.5.1 | A | 0.40 | 15 | "verifier(s)" to "agent(s)" (D1) |
| IV-C.5.2 | A | 0.13 | 15 | none |
| IV-C.5.3 | A* | 0.64 | 16 | fill: H9 median 0.1512; 20 of 20 seeds positive, p = 0.5^20 (one-sided) |
| IV-C.5.4 | A | 0.36 | 12 | author-approved (Group 2): "impact is stark when" to "impact is large when"; Claude-drafted words: 1 |
| IV-C.5.5 | A | 0.45 | 21 | fill: Pasture, six optical files stolen; full6 0.9683, full7 0.1333 (V4_RESULTS.json); author-approved (Group 2): "In that catastrophic scenario" to "In that scenario"; author-approved (Group 2): "Pasture tiles successfully mint as Forest" to "Pasture tiles mint as Forest" |
| IV-C.5.6 | A | 0.37 | 10 | author-approved (Group 2): "radar represents merely one vote" to "radar represents one vote" |
| IV-C.5.7 | A | 0.17 | 10 | author-approved (Group 2): "acts as a powerful brake" to "acts as a brake" |
| IV-C.6.1 | A | 0.33 | 10 | none |
| IV-C.6.2 | A | 0.47 | 17 | fill: A6 Forest-vote rate 2.7% (CMA-ES), 2.6% (band shift); citation [40] added for CMA-ES; author-approved (Group 1): "Stolen forest A6 models" to "Stolen random-forest A6 models"; Claude-drafted words: 1 |
| IV-C.6.3 | A | 0.50 | 15 | fill: A7 Forest-vote rate with developer-supplied radar (vRadarWhite, vRadarTransfer) |
| IV-C.6.4 | A | 0.33 | 27 | none |
| IV-C.6.5 | A | 0.21 | 9 | fill: union of all zero-file attacks, Pasture, full7 (vResub) |
| IV-C.6.6 | A | 0.14 | 7 | "revealed crucial systemic behaviors" to "revealed systemic behaviors": banned word "crucial" removed |
| IV-C.6.7 | A | 0.49 | 24 | fill: COALITION_LIFT_v4.md, full7 at k = 2 |
| IV-C.6.8 | A* | 0.63 | 28 | fill: new post hoc script radar_veto_v4.py (20 seeds, RADAR_VETO_v4.json), six-file attack, full6 with A7 veto: fake mints 2.6% [2.1, 3.1]; honest Forest tiles lost 17.25% (82.75% still mint; the deployed full7 mints 96.15%); class name capitalised; "sacrificed" read as the share of honest Forest tiles the veto rejects, to confirm; author-approved (Group 1): "down to 2.6% but sacrificed 17.3% of honest Forest tiles" to "down to 2.6% under the six-file attack but sacrificed 17.3%…"; Claude-drafted words: 3 |

### IV-D. Quantity inflation and G5

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| IV-D.1.1 | A | 0.51 | 27 | author-approved (Group 2): "remains completely stationary" to "remains stationary" |
| IV-D.1.2 | A | 0.35 | 21 | author-approved (Group 2): "label check completely misses" to "label check misses" |
| IV-D.1.3 | A | 0.24 | 10 | none |
| IV-D.1.4 | A* | 0.71 | 22 | none |
| IV-D.1.5 | A* | 0.72 | 21 | none |
| IV-D.2.1 | A | 0.26 | 20 | author-approved (Group 2): "experiments starkly demonstrated" to "experiments demonstrated" |
| IV-D.2.2 | A | 0.51 | 22 | "percent" to "%"; author-approved (Group 1): "spanning a 63 to 74 percent rejection rate across different…" to "spanning a 63 to 74 percent rejection rate across band perc…"; Claude-drafted words: 2; author-approved (Group 2): "stock disastrously rejected" to "stock rejected"; author-approved (Group 2): "of completely honest tiles" to "of honest tiles" |
| IV-D.2.3 | A | 0.44 | 26 | none |
| IV-D.2.4 | A* | 0.68 | 23 | "percent" to "%"; author-approved (Group 2): "percentile surgically reduced" to "percentile reduced" |
| IV-D.3.1 | A | 0.24 | 11 | none |
| IV-D.3.2 | A | 0.40 | 33 | "percent" to "%"; fill: vGfiveFR 1.9, vGfiveTrueFR 2.0; author-approved (Group 1): "compared to a devastating 2.0 percent under a true-stock ba…" to "compared to 2.0 percent under a true-stock band, so on real…"; Claude-drafted words: 12; author-approved (Group 2): "yields a highly practical honest" to "yields a practical honest" |
| IV-D.3.3 | A | 0.27 | 28 | fill: vGfiveBlindUngated, vGfiveBlind |
| IV-D.3.4 | A | 0.26 | 20 | fill: vGfiveAware, vGfiveCap; unit added to the cap; author-approved (Group 1): "A gate-aware adversary extracts only 2.03 megatonnes" to "A gate-aware adversary still extracts 2.03 megatonnes (2.06…"; Claude-drafted words: 3; author-approved (Group 2): "by a rigorous analytic cap" to "by an analytic cap" |
| IV-D.3.5 | A | 0.45 | 16 | fill: spoof-then-inflate, 20 seeds x 90 tiles; author-approved (Group 2): "tiles successfully mint as Forest" to "tiles mint as Forest" |
| IV-D.3.6 | A | 0.51 | 22 | fill: 88 pass G5; 813.5 kt = fmv_regression_tco2e summed over the 20 seeds (key meaning to be confirmed by the author) |
| IV-D.3.7 | A | 0.47 | 18 | fill: vRegMAE |

### IV-E. On-chain cost and end-to-end mint

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| IV-E.1.1 | A | 0.26 | 22 | author-approved (Group 2): "verification heavily dominates" to "verification dominates" |
| IV-E.1.2 | A | 0.55 | 15 | none |
| IV-E.1.3 | A | 0.24 | 20 | none |
| IV-E.1.4 | A | 0.15 | 29 | none |
| IV-E.1.5 | A | 0.15 | 41 | author-approved (Group 2): "Rejected submissions successfully retain" to "Rejected submissions retain" |
| IV-E.1.6 | A | 0.42 | 15 | none |
| IV-E.1.7 | A | 0.45 | 28 | none |
| IV-E.1.8 | A | 0.33 | 10 | "verifier(s)" to "agent(s)" (D1); author-approved (Group 2): "equivocation proof successfully slashes" to "equivocation proof slashes" |
| IV-E.1.9 | A | 0.32 | 16 | "verifier(s)" to "agent(s)" (D1); "Furthermore, registering" to "In addition, registering": banned word "Furthermore" replaced |
| IV-E.2.1 | A | 0.28 | 23 | none |
| IV-E.2.2 | A | 0.33 | 12 | none |
| IV-E.2.3 | A | 0.33 | 20 | none |
| IV-E.2.4 | A | 0.35 | 17 | none |
| IV-E.2.5 | A | 0.46 | 7 | author-approved (Group 2): "The contract flawlessly minted" to "The contract minted" |
| IV-E.2.6 | A | 0.33 | 14 | none |
| IV-E.2.7 | A | 0.31 | 13 | author-approved (Group 2): "aligned perfectly with" to "aligned with" |
| IV-E.2.8 | A | 0.38 | 11 | author-approved (Group 2): "averaged a highly efficient 420" to "averaged an efficient 420" |

### V. Discussion and limits

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| V.1.1 | A | 0.46 | 9 | none |
| V.1.2 | A | 0.46 | 34 | symbols typeset as Word math |
| V.1.3 | A | 0.59 | 22 | symbols typeset as Word math; author-approved (Group 2): "proved this starkly when" to "proved this when" |
| V.1.4 | A | 0.59 | 22 | fill: H6; author-approved (Group 1): ", as powerfully demonstrated by H6 comparing 2.9% against 1…" to ". The v3 evidence supports this, whereas the pre-registered…"; Claude-drafted words: 15 |
| V.1.5 | A | 0.18 | 23 | none |
| V.1.6 | A | 0.39 | 23 | symbols typeset as Word math; fill: H8 k* full7 = 2, remediated7 = 4; author-approved (Group 2): "must aggressively fix this" to "must fix this"; author-approved (Group 2): "completely from scratch" to "from scratch"; author-approved (Group 2): "which successfully pushes" to "which pushes" |
| V.1.7 | A* | 0.76 | 12 | author-approved (Group 2): "acts as a vital screen" to "acts as a screen" |
| V.1.8 | A* | 0.65 | 19 | fill: A4 flagged in 2 of 20 seeds at tau_P = 0.04 (H7.flags); fill: H7; author-approved (Group 2): "It completely missed" to "It missed" |
| V.1.9 | A* | 0.69 | 33 | author-approved (Group 2): "must strictly silo" to "must silo"; author-approved (Group 2): "the exact same paranoia afforded" to "the same care afforded"; Claude-drafted words: 1; author-approved (Group 2): "instantly upgrades a transfer attack into a devastating white-box" to "upgrades a transfer attack into a white-box" |
| V.1.10 | A* | 0.61 | 29 | symbols typeset as Word math; author-approved (Group 2): "cluster weighting mathematically cannot" to "cluster weighting cannot" |
| V.1.11 | A | 0.47 | 30 | author-approved (Group 2): "must absolutely originate" to "must originate"; author-approved (Group 2): "from a crippling 63" to "from 63" |
| V.1.12 | A | 0.59 | 27 | none |
| V.1.13 | A | 0.24 | 21 | symbols typeset as Word math; fill: H9 |
| V.1.14 | A | 0.44 | 18 | fill: A7 Forest-vote rates (vRadarWhite, vRadarTransfer) |
| V.2a.L | G | n/a | 6 | run-in label "What a stolen file is worth." added from the template note |
| V.2a.1 | A | 0.37 | 25 | symbols typeset as Word math; author-approved (Group 2): "curves rigorously price" to "curves price" |
| V.2a.2 | A | 0.55 | 11 | none |
| V.2a.3 | A* | 0.69 | 22 | none |
| V.2a.4 | A | 0.50 | 22 | none |
| V.2a.5 | A | 0.34 | 25 | author-approved (Group 2): "if a tile successfully mints" to "if a tile mints" |
| V.2a.6 | A | 0.48 | 29 | author-approved (Group 2): "Gate G5 firmly caps" to "Gate G5 caps" |
| V.2a.7 | A* | 0.73 | 13 | symbols typeset as Word math |
| V.2a.8 | A | 0.29 | 22 | symbols typeset as Word math; "combined cost of the fee and the gas. An ope…" to "combined cost of the fee and the gas.⟦EQ4⟧ A…": Eq. (4) placed where the template puts it, after the profitability sentence; author-approved (Group 2): "becomes highly profitable" to "becomes profitable" |
| V.2b.1 | A | 0.56 | 27 | symbols typeset as Word math |
| V.2b.2 | A | 0.47 | 11 | none |
| V.2b.3 | A | 0.58 | 18 | none |
| V.2b.4 | A* | 0.65 | 20 | none |
| V.2b.5 | A* | 0.67 | 23 | none |
| V.2b.6 | A* | 0.67 | 24 | symbols typeset as Word math |
| V.2b.7 | A* | 0.79 | 23 | none |
| V.3.L | G | n/a | 1 | run-in label "Limits." added from the template note |
| V.3.1 | A | 0.23 | 26 | none |
| V.3.2 | A | 0.59 | 16 | none |
| V.3.3 | A | 0.44 | 30 | "The crop and pasture tiles" to "The AnnualCrop and Pasture tiles": class names |
| V.3.4 | A | 0.30 | 12 | none |
| V.3.5 | A | 0.22 | 6 | author-approved (Group 2): "remain completely untested" to "remain untested" |
| V.3.6 | A* | 0.62 | 35 | none |
| V.3.7 | A* | 0.62 | 27 | author-approved (Group 2): "in the tropics seamlessly and unchanged" to "in the tropics unchanged" |
| V.3.8 | A | 0.32 | 23 | cite keys to [n]; L2 / L-infinity typeset |
| V.3.9 | A | 0.53 | 17 | none |
| V.3.10 | A | 0.45 | 16 | none |
| V.3.11 | A* | 0.60 | 12 | none |
| V.3.12 | A* | 0.61 | 21 | none |
| V.3.13 | A | 0.55 | 19 | none |
| V.3.14 | A* | 0.61 | 16 | "non-monotone [v4 confirm], which" to "non-monotone, which": marker removed: non-monotone confirmed in v4 (full7 Pasture 1.4%, 2.9%, 0.9% across the three budgets) |
| V.3.15 | A | 0.55 | 36 | fill: vRuntime; author-approved (Group 1): "with a mean of 1.9 hours" to "with a mean of 1.9 hours per seed across all machines"; Claude-drafted words: 5; author-approved (Group 2): "architecture firmly set" to "architecture set" |
| V.3.16 | A* | 0.64 | 10 | fill: vNSeeds; author-approved (Group 2): "This massive compute cost strictly capped" to "This compute cost capped" |
| V.3.17 | A* | 0.69 | 20 | none |

### Captions (Fig. 1, Fig. 2, Table I, Table II)

| ID | Cat | Sim | Words | Claude edits |
|---|---|---|---|---|
| Fig.1.1 | A* | 0.63 | 8 | "verifier(s)" to "agent(s)" (D1); cross-reference style (Eq., Fig.); "Figure 1 illustrates how the verifiers run o…" to "The agents run off chain under strictly sepa…": self-reference removed (the "Fig. 1." label precedes the caption); D1; author-approved (Group 2): "under strictly separate operators" to "under separate operators" |
| Fig.1.2 | A | 0.57 | 13 | none |
| Fig.1.3 | A | 0.31 | 15 | "gates G1 through G5" to "gates G1–G5": range typeset; author-approved (Group 2): "tile successfully mints a token" to "tile mints a token"; author-approved (Group 2): "through the rigorous gauntlet" to "through the gauntlet" |
| Fig.2.1 | A | 0.33 | 13 | "verifier(s)" to "agent(s)" (D1); cross-reference style (Eq., Fig.); "Figure 2 displays the committee names and us…" to "The committee names are displayed, and the v…": self-reference removed; k typeset; D1 |
| Fig.2.2 | A | 0.57 | 9 | "percent" to "%"; "the critical k star metric" to "the critical $k^{*}$ metric": symbol typeset |
| Fig.2.3 | A* | 0.74 | 11 | "percent" to "%"; fill: vNSeeds |
| Fig.2.4 | A | 0.22 | 12 | "the threshold tau subscript P equals 0.04" to "the threshold $\tau_P = 0.04$": symbol typeset |
| Tab.I.1 | A | 0.31 | 7 | "verifier(s)" to "agent(s)" (D1); "Table I details the seven verifiers and thei…" to "The seven agents and their input structures.": self-reference removed (the table label precedes the caption); D1 |
| Tab.I.2 | A* | 0.71 | 12 | none |
| Tab.II.1 | A | 0.51 | 20 | "verifier(s)" to "agent(s)" (D1); "Table II outlines the gas costs per operatio…" to "Gas costs per operation, measured in kgas, u…": self-reference removed; D1 |

Fig. 1 caption: sentence-by-sentence similarity to the Claude draft that was removed from the file: [0.67, 0.52, 0.39]. The author wrote the caption after seeing that draft; the first sentence is a rewording of the draft's.

## Summary: words by category and section

| Section | A | A* | F | C | G (labels) | Total |
|---|---|---|---|---|---|---|
| I. Introduction | 50 | 67 | 252 | 0 | 0 | 369 |
| II. Related Work | 24 | 138 | 41 | 1 | 2 | 206 |
| III-A. Threat model and FMV | 112 | 141 | 64 | 0 | 0 | 317 |
| III-B. Committee | 109 | 60 | 0 | 0 | 0 | 169 |
| III-C. Correlated-failure audit | 206 | 0 | 0 | 0 | 0 | 206 |
| III-D. Voting | 159 | 43 | 0 | 0 | 0 | 202 |
| III-E. Attestation and the contract | 221 | 68 | 0 | 7 | 0 | 296 |
| IV-A. Data and protocol | 301 | 113 | 0 | 0 | 0 | 414 |
| IV-B. Study 1 (v3) | 288 | 103 | 4 | 2 | 0 | 397 |
| IV-C. Study 2 (v4) | 573 | 57 | 0 | 21 | 0 | 651 |
| IV-D. Quantity inflation and G5 | 257 | 66 | 0 | 17 | 0 | 340 |
| IV-E. On-chain cost and end-to-end mint | 313 | 0 | 0 | 0 | 0 | 313 |
| V. Discussion and limits | 600 | 358 | 0 | 21 | 7 | 986 |
| Captions (Fig. 1, Fig. 2, Table I, Table II) | 89 | 31 | 0 | 0 | 0 | 120 |
| **Total** | 3302 | 1245 | 361 | 69 | 9 | 4986 |

Share of filed prose words (labels added by Claude excluded, 4977 words): author-supplied A and A* **91%** (A 66%, A* 25%); 80% or more similar to the Claude-written fact sheet (F) **7%**; drafted by Claude (C) **1%** (69 words, all inside edits the author approved: the new wording of the Group 1 fixes and a few single-word swaps in Group 2; before those approvals C was 0). Counts exclude the typeset blocks and the reference list. The F and A* shares mean much of the author's wording stays close to the fact sheet Claude wrote earlier; rewording a sentence in the author's own words moves it toward A.

## Typeset and fixed blocks (T, not prose)

- Equations (1) to (4): present in the template as typeset pictures, from the formulas in `zt_maof.tex`. Eq. (4) is the profitability condition r(k) V > F + g. This ledger does not track who drafted the formulas in that source file.
- Proposition 1 and its proof: typeset by Claude into the template; "verifiers" changed to "agents" (D1).
- Table I and Table II bodies: from `zt_maof.tex`, `gas_report.json` and the contract README, typeset by Claude. Row "register verifier" in Table II changed to "register agent" (D1). The Table II numbers in the author's gas paragraph were checked against the table: all agree.
- Reference list [1] to [40]: made by Claude from `references.bib`. Reference [50] (Forest Trends, cited in the Introduction) and [41] to [57] are not in the list yet.

## Author text supplied and not filed

- III-D, the author's statement of Proposition 1 and the author's proof paragraph (about 96 words): the template already carries a typeset Proposition 1 and proof (category T, typeset by Claude from the paper source, "verifiers" changed to "agents" under D1). The author's wording is the same mathematics. The author chose the template's block (D12), so the author's paragraphs stay out of the file.
- Chat remarks mixed into some pastes ("ur too slow..."): not manuscript text.

## Number fills made by Claude (every `[v4]` marker, with its source)

| Where | What was filled | Source |
|---|---|---|
| IV-C.1 | spans a robust 80.4% to 93.9% (seed means) | seed means of A1-A7 and twins, V4_RESULTS.json clean_test_acc |
| IV-C.1 | yields exactly six clusters and sets our operational quorum threshold at five o… | K = 6, t* = 5 in 20 of 20 seeds, committees.full7 |
| IV-C.2 | allowed 2.9% [1.9, 3.9] fake mints compared to 1.9% [1.2, 2.6] for the twin7 co… | H6 Pasture rates and 95% seed-bootstrap intervals (vHsixFull, vHsixTwin) |
| IV-C.2 | yielded 11 positive and 4 negative results with a p-value of 0.059 | H6 paired sign test (5 ties dropped, one-sided exact p = 0.0592) |
| IV-C.2 | The verdict is not supported. | H6 verdict |
| IV-C.3 | a mean per-seed area under the curve of 0.98 and a minimum of 0.88, with 95 per… | H7 mean 0.984, minimum 0.875, 19 of 20 seeds at or above 0.9 |
| IV-C.3 | a verdict of supported. | H7 verdict |
| IV-C.3 | in the range of 0.008 to 0.042. | A4 per-seed probe scores, H7.probe_scores |
| IV-C.4 | a threshold of two files for the full7 committee and four files for the remedia… | k* full7 = 2, remediated7 = 4 (H8) |
| IV-C.4 | a verdict of supported. | H8 verdict |
| IV-C.5 | reached 15.12 percentage points with a sign test p-value of $9.5\times 10^{-7}$. | H9 median 0.1512; 20 of 20 seeds positive, p = 0.5^20 (one-sided) |
| IV-C.5 | 96.8% of Pasture tiles successfully mint as Forest without radar, whereas only … | Pasture, six optical files stolen; full6 0.9683, full7 0.1333 (V4_RESULTS.json) |
| IV-C.6 | attacked via CMA-ES \cite{hansen2016} and band shifts yielded a 2.6% to 2.7% su… | A6 Forest-vote rate 2.7% (CMA-ES), 2.6% (band shift); citation [40] added for CMA-ES |
| IV-C.6 | produced compromise rates of 83.9% (white-box) and 37.0% (transfer) | A7 Forest-vote rate with developer-supplied radar (vRadarWhite, vRadarTransfer) |
| IV-C.6 | allowed 3.5% of Pasture tiles to mint | union of all zero-file attacks, Pasture, full7 (vResub) |
| IV-C.6 | yielding factors of 13.7 and 1.3 at two stolen files | COALITION_LIFT_v4.md, full7 at k = 2 |
| IV-C.6 | down to 2.6% but sacrificed 17.3% of honest Forest tiles | new post hoc script radar_veto_v4.py (20 seeds, RADAR_VETO_v4.json), six-file attack, full6 with A7 veto: fake mints 2.6% [2.1, 3.1]; honest Forest tiles lost 17.25% (82.75% still mint; the deployed full7 mints 96.15%); class name capitalised; "sacrificed" read as the share of honest Forest tiles the veto rejects, to confirm |
| IV-D.3 | honest false rejection rate of 1.9 percent compared to a devastating 2.0 percent | vGfiveFR 1.9, vGfiveTrueFR 2.0 |
| IV-D.3 | baseline of 9.75 megatonnes of carbon dioxide equivalent down to 0.25 under | vGfiveBlindUngated, vGfiveBlind |
| IV-D.3 | extracts only 2.03 megatonnes, safely bounded by a rigorous analytic cap of 2.7… | vGfiveAware, vGfiveCap; unit added to the cap |
| IV-D.3 | sees 114 out of 1,800 manipulated tiles | spoof-then-inflate, 20 seeds x 90 tiles |
| IV-D.3 | Only 88 of these manage to stay inside the Forest band to steal 813.5 kilotonnes | 88 pass G5; 813.5 kt = fmv_regression_tco2e summed over the 20 seeds (key meaning to be confirmed by the author) |
| IV-D.3 | error of 1,146 tonnes | vRegMAE |
| V.1 | H6 comparing 2.9% against 1.9% with a verdict of not supported | H6 |
| V.1 | from 2 to 4 under H8 | H8 k* full7 = 2, remediated7 = 4 |
| V.1 | in 18 of 20 seeds | A4 flagged in 2 of 20 seeds at tau_P = 0.04 (H7.flags) |
| V.1 | H7 mean AUC of 0.98 | H7 |
| V.1 | a median difference of 15.12 percentage points with a p-value of $9.5\times 10^… | H9 |
| V.1 | success rates of 83.9% and 37.0% respectively | A7 Forest-vote rates (vRadarWhite, vRadarTransfer) |
| V.2a | when comparing full7 versus full6: 13.3 percent against 96.8 percent on Pasture… | numbers added (H9 headline; the sentence had none) |
| V.3 | with a mean of 1.9 hours | vRuntime |
| V.3 | at 20. | vNSeeds |
| Fig.2 | calculated over 20 distinct seeds | vNSeeds |

Source files: `poc_v2/results_v4/V4_RESULTS.json`, `paper_v4/v4_numbers.tex`, `COALITION_LIFT_v4.md`, `PREREGISTRATION_v4.md`. Claude read them in earlier sessions and checked each number again for this table.

## Approved edits to meaning (Group 1): applied; the author approved all 13 on 10 Oct 2026

The wording in the "After" column is mine (Claude-drafted, counted as C in the summary); the author approved each edit. They are in the filed text.

| Where | Before | After | Why |
|---|---|---|---|
| III-E.2 | The protocol deducts a non-refundable fee for every single submission attempt | The protocol keeps a non-refundable fee whenever a submission fails a gate | Contract README: only gate failures keep the fee; four conditions (short fee, caller not developer, bond below minimum, K<4 halt) revert and refund it |
| III-E.2 | We penalize honest network nodes by slashing a verifier only upon presenting undeniable proof of equivocation | We spare honest network nodes: a verifier is slashed only upon undeniable proof of equivocation | As written, the sentence says honest nodes are penalized; the contract slashes only on proof of equivocation |
| IV-A.2 | accelerating each step by a factor of 4.7 | accelerating each step by a factor of 4.3 | bench_devices.txt: 4.3x faster than all-GPU (47.14 vs 11.01 ms per tile-step); 4.7x is in no source file; it came from the Claude-written fact sheet |
| IV-B.5 | an exploratory per-seed area under the curve (AUC) of 0.98 | an exploratory mean per-seed area under the curve (AUC) of 0.98 | V3F post hoc: mean per-seed AUC 0.98, minimum 0.69, perfect in 17 of 20 seeds; "per-seed 0.98" reads as every seed |
| IV-C.2 | Our pre-registered threshold required the full7 rate to equal or exceed five percent while the twin7 rate remained strictly below five percent. | Our pre-registered threshold required the full7 rate to equal or exceed five percent, the twin7 rate to remain strictly below five percent, and a one-sided paired sign-test p-value below 0.05. | PREREGISTRATION_v4.md line 38 has three conditions; the sentence states two |
| IV-C.3 | The probe reliably flags the fine-tuned DenseNet and EfficientNet architectures. | At the 0.04 threshold the probe flags the fine-tuned EfficientNet A3 in 20 of 20 seeds, the ResNet A1 in 13 and the DenseNet A2 in 9. | H7.flags in V4_RESULTS.json; the original sentence came from the Claude-written fact sheet and is wrong for DenseNet (9 of 20) and ResNet (13 of 20) |
| IV-C.6 | Stolen forest A6 models | Stolen random-forest A6 models | "forest A6" reads as the Forest class |
| IV-C.6 | down to 2.6% but sacrificed 17.3% of honest Forest tiles | down to 2.6% under the six-file attack but sacrificed 17.3% of honest Forest tiles | the sentence gives no attack scope; the 2.6% is the six-file attack (full6 without radar: 74.0%, deployed full7: 5.7%) |
| IV-D.2 | spanning a 63 to 74 percent rejection rate across different committees | spanning a 63 to 74 percent rejection rate across band percentiles | PoC_v3_findings section 6: 66.2% is the 1st-99th percentile band; 63-74% covers percentile variants, not committees |
| IV-D.3 | compared to a devastating 2.0 percent under a true-stock band | compared to 2.0 percent under a true-stock band, so on real biomass the two bands reject the same share of honest tiles | v4 gives 1.9% against 2.0%: no difference, so "devastating" contradicts the number; the estimator-band argument rests on v3 only |
| IV-D.3 | A gate-aware adversary extracts only 2.03 megatonnes | A gate-aware adversary still extracts 2.03 megatonnes (2.06 without the gate) | G5 trims the gate-aware attacker by about 1.3% in v4; "only" hides that |
| V.1 | , as powerfully demonstrated by H6 comparing 2.9% against 1.9% with a verdict of not supported | . The v3 evidence supports this, whereas the pre-registered v4 test H6 (2.9% against 1.9%) did not reach its bar and is not supported | V4 H6 verdict is "not supported" (p = 0.059); the sentence says "powerfully demonstrated" with that verdict |
| V.3 | with a mean of 1.9 hours | with a mean of 1.9 hours per seed across all machines | the mean sits below the 2.5 to 2.9 hours quoted for the M5; it mixes Mac and Kaggle seeds (median 1.1 h) |

## Group 2: intensifiers, cut as the author approved on 10 Oct 2026

The project rule is no unwarranted enthusiasm. The author chose "Cut them". The filed text had 87 intensifier words (successfully, strictly, completely, mathematically, rigorous, perfectly, devastating, formidable and others). 85 were cut in 80 edits, listed below. 2 stay because they are exact inequalities, not emphasis. Words I chose in place of a cut word are counted as C in the summary: "only", "strongest", "large" and "care". Two a-to-an article fixes are grammar.

| Where | Before | After |
|---|---|---|
| II.2 | transfer seamlessly across | transfer across |
| II.2 | backbone easily reach | backbone reach |
| II.2 | aggressively raise these transfer rates | raise these transfer rates |
| II.2 | guarantees strictly in | guarantees only in |
| II.3 | and strictly enforces the protective result | and enforces the protective result |
| III-A.1 | remains a completely separate act | remains a separate act |
| III-B.1 | to successfully break ancestral | to break ancestral |
| III-B.1 | to rigorously isolate hidden lineage | to isolate hidden lineage |
| III-C.2 | the attack successfully misclassified | the attack misclassified |
| III-C.2 | Committee admission strictly requires | Committee admission requires |
| III-D.1 | architecture rapidly secures | architecture secures |
| III-D.1 | that successfully maintains | that maintains |
| III-E.1 | We trace the rigorous lifecycle | We trace the lifecycle |
| III-E.1 | then mathematically combines | then combines |
| III-E.1 | while instantly halting execution | while halting execution |
| III-E.1 | Gate G5 ruthlessly enforces | Gate G5 enforces |
| III-E.2 | this formidable gauntlet successfully mint | this gauntlet mint |
| III-E.2 | only upon undeniable proof | only upon proof |
| III-E.3 | could mathematically cancel out | could cancel out |
| IV-A.2 | agreed nearly perfectly with | agreed with |
| IV-A.2 | seed to dramatically improve | seed to improve |
| IV-A.2 | we report mathematically represents | we report represents |
| IV-B.2 | The most formidable zero-file | The strongest zero-file |
| IV-B.2 | attacker successfully steals | attacker steals |
| IV-B.2 | plain voting fails catastrophically and mints | plain voting fails and mints |
| IV-B.3 | committee aggressively resisted | committee resisted |
| IV-B.3 | required merely two stolen files | required two stolen files |
| IV-B.4 | The audit successfully merged | The audit merged |
| IV-B.4 | Proposition 1 perfectly explains this phenomenon mathematically. | Proposition 1 explains this phenomenon. |
| IV-B.4 | Collapsing a cluster merely shifts | Collapsing a cluster shifts |
| IV-B.5 | pairwise test successfully identified identical clones but completely missed | pairwise test identified identical clones but missed |
| IV-B.5 | ancestor decisively separated | ancestor separated |
| IV-B.5 | Study 2 rigorously tests | Study 2 tests |
| IV-C.3 | meeting our rigorous benchmark | meeting our benchmark |
| IV-C.5 | impact is stark when | impact is large when |
| IV-C.5 | In that catastrophic scenario | In that scenario |
| IV-C.5 | Pasture tiles successfully mint as Forest | Pasture tiles mint as Forest |
| IV-C.5 | radar represents merely one vote | radar represents one vote |
| IV-C.5 | acts as a powerful brake | acts as a brake |
| IV-D.1 | remains completely stationary | remains stationary |
| IV-D.1 | label check completely misses | label check misses |
| IV-D.2 | experiments starkly demonstrated | experiments demonstrated |
| IV-D.2 | stock disastrously rejected | stock rejected |
| IV-D.2 | of completely honest tiles | of honest tiles |
| IV-D.2 | percentile surgically reduced | percentile reduced |
| IV-D.3 | yields a highly practical honest | yields a practical honest |
| IV-D.3 | by a rigorous analytic cap | by an analytic cap |
| IV-D.3 | tiles successfully mint as Forest | tiles mint as Forest |
| IV-E.1 | verification heavily dominates | verification dominates |
| IV-E.1 | Rejected submissions successfully retain | Rejected submissions retain |
| IV-E.1 | equivocation proof successfully slashes | equivocation proof slashes |
| IV-E.2 | The contract flawlessly minted | The contract minted |
| IV-E.2 | aligned perfectly with | aligned with |
| IV-E.2 | averaged a highly efficient 420 | averaged an efficient 420 |
| V.1 | proved this starkly when | proved this when |
| V.1 | must aggressively fix this | must fix this |
| V.1 | completely from scratch | from scratch |
| V.1 | which successfully pushes | which pushes |
| V.1 | acts as a vital screen | acts as a screen |
| V.1 | It completely missed | It missed |
| V.1 | must strictly silo | must silo |
| V.1 | the exact same paranoia afforded | the same care afforded |
| V.1 | instantly upgrades a transfer attack into a devastating white-box | upgrades a transfer attack into a white-box |
| V.1 | cluster weighting mathematically cannot | cluster weighting cannot |
| V.1 | must absolutely originate | must originate |
| V.1 | from a crippling 63 | from 63 |
| V.2a | curves rigorously price | curves price |
| V.2a | if a tile successfully mints | if a tile mints |
| V.2a | Gate G5 firmly caps | Gate G5 caps |
| V.2a | becomes highly profitable | becomes profitable |
| V.2a | which perfectly illustrates | which illustrates |
| V.3 | remain completely untested | remain untested |
| V.3 | in the tropics seamlessly and unchanged | in the tropics unchanged |
| V.3 | architecture firmly set | architecture set |
| V.3 | This massive compute cost strictly capped | This compute cost capped |
| Fig.1 | under strictly separate operators | under separate operators |
| Fig.1 | tile successfully mints a token | tile mints a token |
| Fig.1 | through the rigorous gauntlet | through the gauntlet |
| Intro | can easily turn | can turn |
| Intro | explained mathematically by | explained by |

Kept on purpose:

- IV-C.2: "the twin7 rate to remain strictly below 5%": pre-registered strict inequality (twin7 below 5%, not at or below).
- V.2a: "r(k) V strictly exceeds the combined cost of the fee and the gas": the strict inequality in Eq. (4).

## Open flags raised by Claude (the author decides)

Resolved on 10 Oct 2026. The author approved all 13 Group 1 edits (table above): the DenseNet and EfficientNet probe sentence, "powerfully demonstrated" next to a not-supported verdict, the "devastating" G5 sentence and "extracts only 2.03 megatonnes", the 4.7 speed-up (now 4.3), "63 to 74 percent across different committees", "per-seed AUC of 0.98", the missing third pre-registration condition, "penalize honest network nodes" and "a fee for every attempt", the 1.9-hour mean, "Stolen forest A6", and the missing scope of the radar-veto sentence. The author's "Cut them" removed the intensifiers. I changed Fig. 1's "fee per attempt" box to "fee kept on gate failure".

Still open:

1. IV-C.6 and V: the A6 "success rate" (2.6% to 2.7%) and the developer-radar "compromise rate" (83.9% white-box, 37.0% transfer) are the rates at which that one agent votes Forest, not mint rates. The full7 mint rates with six files stolen and developer radar are 64.1% white-box and 32.4% transfer (all classes).
2. IV-C.6, radar veto: the numbers had no source in the results files. I computed them on 10 Oct from the saved v4 votes with a new post hoc script (`poc_v2/radar_veto_v4.py`, 20 seeds, output `results_v4/RADAR_VETO_v4.json` and `.md`). Under the six-file attack the veto (full6 mints Forest only if A7 also votes Forest) cuts fake mints to 2.6% [2.1, 3.1] (full6 without radar 74.0%, deployed full7 5.7%). It rejects 17.25% of honest Forest tiles (82.75% still mint; the deployed full7 mints 96.15%, so the added loss over the deployed rule is 13.4 points). The text now says "sacrificed 17.3%". Confirm that is the figure you mean. The script is exploratory and not in the pre-registration.
3. IV-D.3: 813.5 kt is `fmv_regression_tco2e` summed over the 20 seeds (credited minus true stock on the 88 tiles that mint as Forest and sit inside the band). I read the key from `aggregate_v4.py`; please confirm it is the number you mean.
4. V paragraph 2: the sentence about the v4 example had no numbers; I added "13.3 percent against 96.8 percent on Pasture tiles" (full7 against full6, six optical files stolen). Confirm. Those words are mine and are counted as C.
5. IV-A: not verifiable from the files: "16 GB", whether any final seed ran on Colab, and "10 calibration tiles per class" for the greedy search (the config default is 20).
6. Sign tests: the v3 p-values (0.016, 1.9e-6) are two-sided; the v4 ones (0.059, 9.5e-7) are one-sided exact. Say so once in IV-A.
7. v3 ran at tau = 0.35; v4 and III-C use tau = 0.10. III-C states only 0.10.
8. Apple against CUDA: H6 full7 is 5.6% over seeds 20 to 24 (Apple) against 2.0% over seeds 25 to 39; 18 of the 30 files of H8 gain come from seeds 20 to 24. This belongs in Limits.
9. The Proposition 1 example in III-D (K = 5, bound t >= 6) is the v3 committee. In v4 full7 has K = 6 in 20 of 20 seeds, so the bound is t >= 5 and t* = 5: the cluster clause never binds in v4 for full7.
10. Terms that vary: lineage / ancestry / ancestral; "channel" (injection channel against attack route); regressor / estimator; spectral forest / random forest; plain voting / plain threshold. Undefined in the text: alpha, y_F, L_CE, f_m in Eq. (2); "cluster-riding", "cross-cluster coalition", "gate-blind", "peak transfer rate".
11. Citations: reference [50] (Forest Trends, the credit price in the Introduction) is cited but the list ends at [40]; [41] to [57] are not in the list. [40] (CMA-ES) was added in IV-C.6; there is no reference for Clopper-Pearson or single linkage; [39] does not supply the 0.47 carbon fraction or 44/12; [34] supports the signer bitmap, not the proof-of-possession defense; the quoted sentence from [20] and the oracle tolerances (40%, 36-64%) are unverified because Claude did not fetch the sources.
12. Introduction flags still open: P3 "entirely"; C2 "live" and "validated"; C4 "real" CCI biomass; P1.8 needs "illustrative" and the price year; "oracle" is not defined for the audience; C1 says "class spoofing" where the rest says "green-spoofing".
13. Table II's caption does not say K: the gas report was measured with seven singleton clusters, the replay with K = 6.
14. Length (D11): the author chose to leave it. The file is 8 pages against a six-page target, and the Abstract and Conclusion are still to add.

## Errors that started in the Claude-written fact sheet (Claude owns these)

"Probe reliably flags DenseNet and EfficientNet"; "4.7x faster"; "63 to 74% across committees"; the "devastating" framing of G5 and the "true stock" wording for CCI biomass; the Proposition example taken from the v3 committee (open flag 9); "every attempt pays a fee". Where the author's text copied these, the approved Group 1 edits correct them, except the Proposition example and the "true stock" wording, which stay open.

## Not written yet

- Abstract, VI Conclusion, Acknowledgment: empty slots with their writing notes. The author said to leave them. The Acknowledgment's AI-disclosure wording is the author's call; the totals above are the data for it.
- v5 results: a marked empty slot after the v4 results (the v5 run is not complete).
- Figures: Fig. 1 is in the template and was regenerated from `fig1_pipeline.py` with "agents" and a corrected fee box ("fee kept on gate failure"). Fig. 2 is still the template's placeholder frame; `fig2_v4.py` now says "agents" and its PDF and EPS are in the folder.

## Council pass, 10 Oct 2026 23:40-23:46 IST (Claude edits, logged as Claude-written where words were added)

Five-advisor council review (no peer-review round, for time). Corrections to numbers and claims, filler deletions, five paragraphs deleted. Added wording (Claude-written): [59] artifact clause; [62] sign-test sentence; [64] developer-radar and radar-veto clauses; [71] honest-stock and per-seed clauses; [82] ViT lower-bound sentence.

- [8] ' It inherently trusts' -> ' It trusts'
- [8] ' [50]' -> ''
- [11] 'class spoofing' -> 'green-spoofing'
- [12] '63 tests' -> '62 tests'
- [12] 'one live minting from a seed’s real committee outputs' -> 'one minting from a seed’s committee outputs'
- [40] 'which represents our earlier protocol' -> 'an earlier protocol'
- [59] 'spans a robust 80.4%' -> 'spans 80.4%'
- [59] 'typically merges the ViT architecture A4 and the spectral forest A6' -> 'merged the ViT A4 and the spectral forest A6 in all 20 seeds, an artifact of too few successful attack tiles to measure their transfer,'
- [59] 'This structural reality yields exactly six clusters' -> 'This gives six clusters'
- [62] 'the critical file threshold' -> 'the file threshold'
- [62] 'This translates to a verdict of supported.' -> 'Per seed, 11 rose, 1 fell and 8 tied (sign test p = 0.003): supported.'
- [63] 'We must emphasize that radar represents one vote of seven.' -> 'Radar is one vote of seven.'
- [64] 'Scenarios exploring a developer-supplied radar input produced compromise rates of 83.9% (white-box) and 37.0% (transfer).' -> 'When the developer supplies the radar, A7 alone flips on 83.9% (white-box) and 37.0% (transfer) of tiles, and six-file fraudulent mints reach 64.1% and 32.4% over all nine classes, against 5.7% with oracle-fetched radar.'
- [64] 'eliminated fake mints down to 2.6% under the six-file attack but sacrificed 17.3% of honest Forest tiles in the process.' -> 'cut fake mints to 2.6% under the six-file attack but minted only 82.75% of honest Forest tiles, against 96.15% for full7.'
- [71] 'using actual ESA CCI' -> 'using ESA CCI'
- [71] '(2.06 without the gate), safely bounded by' -> '(2.06 without the gate) against 2.13 megatonnes of honest stock, bounded by'
- [71] 'Only 88 of these manage' -> 'Of these, 88 manage'
- [71] '813.5 kilotonnes of credited carbon above the true stock' -> '813.5 kilotonnes of credited carbon above the true stock across 20 seeds (40.7 kt per seed)'
- [78] 'count cryptographic keys rather than votes' -> 'count weight files rather than votes'
- [78] 'Our v3 evidence proved this' -> 'Our v3 evidence showed this'
- [78] 'is partially stolen before' -> 'may be partially stolen before'
- [82] ' This specific geographical reality keeps the local quantity inflation channel quite small.' -> ''
- [82] 'The critical tropical regions remain untested.' -> 'White-box PGD moved the ViT A4 on only 2–6% of tiles, so every attack rate reported here is a lower bound. Tropical regions remain untested.'
- [73] DELETED paragraph (196 w): Operating on the Prague hardfork within a Hardhat EDR environment reve...
- [70] DELETED paragraph (91 w): Our earlier v3 experiments demonstrated why we must extract this band ...
- [57] DELETED paragraph (72 w): What the audit saw. The pairwise test identified identical clones but ...
- [47] DELETED paragraph (52 w): Building the physical prototype forced two critical architectural upgr...
- [46] DELETED paragraph (75 w): Tiles surviving this gauntlet mint an ERC-1155 credit into a secure es...
## Abstract filed 23:55 IST (author's text; Claude edits: term lock, filler deletions, precision)
- 'class green-spoofing' -> 'green-spoofing'
- 'We can absolutely secure' -> 'We can secure'
- 'seven diverse AI verifiers' -> 'seven diverse AI agents'
- 'a rigorous correlated-failure audit' -> 'a correlated-failure audit'
- 'a massive pre-registered evaluation' -> 'a pre-registered evaluation'
- 'successfully identified' -> 'identified'
- 'with an area under the curve of 0.98' -> 'with a mean area under the curve of 0.98'
- 'for a catastrophic breach' -> 'for a 5% fraudulent-mint rate'
- 'by a median of 15.1 points.' -> 'by a median of 15.1 points at matched liveness.'
- 'extract 2.03 megatonnes against' -> 'extract 2.03 megatonnes per 1,000 test tiles against'
## Conclusion filed 23:57 IST (author's text; duplicate third paragraph dropped; Claude edits: filler deletions, term lock, notation, one factual fix: 32.4% is a transfer attack on the radar with six optical files stolen, not zero-file)
- 'We successfully built' -> 'We built'
- 'a formidable committee' -> 'a committee'
- 'We shatter shared vulnerabilities by pairing' -> 'We reduce shared vulnerabilities by pairing'
- 'The system actively protects' -> 'The system protects'
- 'the oracle securely fetches itself' -> 'the oracle fetches itself'
- 'Operating at a strict quorum' -> 'Operating at a quorum'
- 'successfully passed 62 rigorous tests' -> 'passed 62 tests'
- 'We define the absolute attacker cost as the critical metric k star which' -> 'We define the attacker cost as k*, which'
- 'Our findings emphatically prove that data provenance thoroughly eclipses' -> 'Our findings show that data provenance eclipses'
- 'an oracle-fetched radar effectively slashes fake mints' -> 'an oracle-fetched radar cuts fraudulent mints'
- 'with a p-value of 9.5 times ten to the negative seventh power' -> '(p = 9.5 × 10⁻⁷)'
- 'attackers completely steal' -> 'attackers steal'
- 'the oracle-fetched radar heroically suppresses' -> 'the oracle-fetched radar suppresses'
- 'to a mere 5.7 percent' -> 'to 5.7 percent'
- 'compared to a catastrophic 74.0 percent' -> 'compared to 74.0 percent'
- 'this spectacular protection' -> 'this protection'
- 'a 32.4 percent spoof rate under zero-file transfer attacks which skyrockets to 64.1 percent' -> 'a 32.4 percent fraudulent-mint rate when the radar is attacked by transfer, which rises to 64.1 percent'
## Conclusion paragraph 3 filed 23:59 IST (author's text; Claude edits: filler deletions, notation, last sentence restructured and its unsupported 'guarantee ... permanently outpace' clause deleted)
- 'Our empirical results strongly supported' -> 'Our empirical results supported'
- 'the ancestry hypothesis surprisingly failed' -> 'the ancestry hypothesis failed'
- 'achieved a brilliant mean area' -> 'achieved a mean area'
- '0.98 and this probe-guided remediation successfully raised the k star security parameter from two up to four with a p-value of 0.003.' -> '0.98, and probe-guided remediation raised k* from two to four (p = 0.003).'
- 'Shared ancestry unexpectedly did not' -> 'Shared ancestry did not'
- 'yielded a marginal 2.9 percent against 1.9 percent with a non-significant p-value of 0.059.' -> 'yielded 2.9 percent against 1.9 percent (p = 0.059).'
- 'Our first study proved conclusively that cluster weighting provides absolutely no advantage' -> 'Our first study showed that cluster weighting provides no advantage'
- 'because while it successfully crushed gate-blind inflation' -> 'because while it cut gate-blind inflation'
- 'at a cost of only 1.9 percent' -> 'at a cost of 1.9 percent'
- 'which confirms our calculated attack rates remain strictly as lower bounds.' -> 'so our attack rates remain lower bounds.'
- 'We must now channel our immense momentum toward unleashing much stronger adversarial attacks on entirely new regional seeds to test our audit against committees with known dependencies while integrating multi-date radar inputs to guarantee that our digital monitoring pipelines can permanently outpace the most sophisticated algorithmic fraud attempts in the vital fight to secure global carbon markets.' -> 'Next, we will run much stronger adversarial attacks on new seeds and regions, test our audit against committees with known dependencies, and integrate multi-date radar inputs.'
## Trim to six pages, round 1 (`trim_6p.py`, 11 Oct 2026, about 00:08 IST; input `ZT-MAOF_manuscript_council.docx`, output `ZT-MAOF_manuscript_6p.docx`, 7 pages)

Deletions of author text (no words added): Section IV-E and its paragraph, Table II (label, caption, table), the two fee-model paragraphs and Eq. (4), and 41 single sentences listed in `_trim_log.txt` (Related Work, III-A, III-B, III-D, III-E, IV-A, IV-B, IV-C, IV-D, V, Limits, Conclusion).

Claude-written additions (C):
- Hypothesis tags "(H6)", "(H7)", "(H8)", "(H9)" in IV-C (4 words).
- "(Fig. 3)" after "against 5.7% with oracle-fetched radar" (2 words).
- Limits: "regarding coalition lift, the radar-veto rule, and per-class rates as exploratory" → "regarding the radar-veto rule and the curves in Fig. 3 as exploratory" (about 6 new words).
- Fig. 2 caption: "critical" deleted (G).
- Fig. 2 placeholder table replaced by `fig2_v4.png` (from `fig2_v4.py`); Fig. 3 inserted (`fig3_radar_v4.png` from `fig3_radar_v4.py`). Figures are code output, not prose.
- Fig. 3 caption, Claude-written in full (46 words with the label).
- Acknowledgment (AI-use disclosure), Claude-written in full (71 words; one phrase changed on 11 Oct, see Council 5).

## Trim round 2 (`trim_6p_r2.py`, 11 Oct 2026, 00:13 IST; output 6 pages in the Mac LibreOffice render)

Deletions of author text: the v3 paragraph "Transfer alone fails whereas stolen weights do not." (61 words); Conclusion P1 sentences 3-4; Conclusion P3 "Our first study showed that cluster weighting provides no advantage over plain voting under Proposition 1."; the Limits sentence on tropical biomass and cloud cover; IV-A "The pipeline averages this biomass over each tile's 640-meter footprint using strict area weights."; IV-B "Collapsing a cluster shifts mathematical weight ..."; IV-C (H7) "This results in a verdict of supported."; IV-C "Unrestricted resubmissions allowed 3.5% of Pasture tiles to mint."; IV-D "The underlying regressor maintains a clean mean absolute error of 1,146 tonnes ...".

Claude-written addition (C): ": supported" after "with 95% of seeds meeting our benchmark" (1 word).

Not applied: the III-B mean-filter sentence was on the cut list, but its paragraph prefix did not match (the committed script carried the old prefix), so the sentence stayed. The page target was met without it, so it was left in.

## Council 5 (11 Oct 2026, 04:15-05:15 IST; `council_6p.py`; output `ZT-MAOF_manuscript_6p_council5.docx`, copied to `ZT-MAOF_6page_for_guide.docx`)

Full council: five advisors (Contrarian, First Principles, Expansionist, Outsider, Executor), five anonymous peer reviews, chairman synthesis. Every advisor inherited the Humanizer Protocol and the minimal-edit rule. Brief and transcripts: session scratchpad `council5/` (facts.md, responses_anon.md, peer_reviews_and_checks.md).

Checks Claude ran on the result files during the council:
- **H8 by platform.** Apple seeds 20-24: 4 up, 0 down, 1 tie, 18 files of gain; pooled $k^*$ 0 → 5. CUDA seeds 25-39: 7 up, 1 down, 7 tied, 12 files; one-sided exact $p = 0.035$; pooled $k^*$ 3 → 4.
- **H6 by platform.** full7 5.6% (Apple) against 2.0% (CUDA); paired signs 5+/0− (Apple) and 6+/4− (CUDA, $p = 0.38$).
- **H9 and H7 on CUDA seeds alone.** H9: median 14.9 pp, 15/15 seeds, $p = 3.1\times10^{-5}$. H7: mean AUC 0.983.
- **Greedy-search settings.** Every per-seed file records select_tiles 10, coal_tiles 30, coal_steps 50, steps 100. The "10 calibration tiles" in IV-A is correct, which closes open flag 5.
- **v3 audit.** It used the either-direction link rule at $\tau = 0.35$ (PoC_v3_Preregistration.md).
- **The IV-B "seed resampling" clause is supported.** PoC_v3_findings.md reports a seed bootstrap with independent $k^* = 3$ in 36% of resamples.

Edits applied. Drafted = new words Claude wrote; moved author words are not counted. In the original these are the C-words of each row; the rest is G or a deletion.

| # | Where | Before | After | Drafted |
|---|---|---|---|---|
| C1 | Abstract | seven diverse AI agents alongside a correlated-failure audit and a dedicated Sentinel-1 radar agent | seven diverse AI agents, one a dedicated Sentinel-1 radar agent, alongside a correlated-failure audit | 1 |
| C2 | Abstract | identified vulnerable models | identified fine-tuned models | 1 |
| C3 | Abstract | doubled the stolen files needed for a 5% fraudulent-mint rate | raised the stolen files needed for a 5% Pasture fraudulent-mint rate | 2 |
| C4 | Abstract | 5.7 percent even when | 5.7 percent over nine non-forest classes even when | 4 |
| C13 | III-B | Agents A1 through A4 originate | Agents A1 through A4 (Table I) originate | 2 |
| C5 | III-A | the attacker's ensemble. | the attacker's ensemble of models $f_m$; $y_F$ is the Forest label and $\mathcal{L}_{CE}$ the cross-entropy loss. | 13 |
| C6 | III-D | calibration correct-mint rate of at least | calibration correct-mint rate (liveness) of at least | 1 |
| C7 | III-D | an earlier protocol designed | a cluster-weighted voting rule designed | 4 |
| C8 | III-D | Operating anywhere above this calculated threshold ensures the cluster rule | Operating at or above this calculated threshold ensures CFA-BFT | 3 |
| C9 | IV-A | exactly by name and ensures | exactly by name, not by date, and ensures | 3 |
| C10 | IV-A | 50 steps discovered via | 50 steps, with coalitions discovered via | 2 |
| C11 | IV-B | The audit merged the identical clones | The audit (either-direction links, $\tau = 0.35$) merged the identical clones | 3 |
| C12 | IV-B | with a sign test p-value of 0.016 | with a two-sided sign test p-value of 0.016 | 1 |
| C14 | IV-C | This gives six clusters and sets our operational quorum threshold at five out of seven. | This gives six clusters, and $L_0$ sets our operational quorum threshold at five out of seven, where the cluster clause never binds (Proposition 1). | 9 |
| C15 | IV-C | A paired sign test yielded | A paired one-sided sign test yielded | 1 |
| C16 | IV-C | 8 tied (sign | 8 tied (one-sided sign | 1 |
| C17 | IV-C | points with a sign test p-value of | points with a one-sided sign test p-value of | 1 |
| C18 | IV-C | a 2.6% to 2.7% success rate | a 2.6% to 2.7% Forest-vote rate | 1 |
| C19 | V, Limits | The epsilon sweep proved non-monotone, which means rates at larger epsilons serve only as loose bounds. | Apple-GPU seeds 20–24 put H6's full7 rate at 5.6% (CUDA: 2.0%) and supply 18 of the 30 files of H8 gain, though H8 holds on the CUDA seeds alone (post hoc, one-sided p = 0.035). | 34 |
| C20 | VI | We built and deployed ZT-MAOF | We built ZT-MAOF | 0 |
| C21 | VI | a 32.4 percent fraudulent-mint rate | a 32.4 percent six-file fraudulent-mint rate | 1 |
| ACK | Acknowledgment | the few sentences it drafted | the sentences and phrases it drafted | 2 |
| PRICE | I | US$85,000 at US$6.53 a credit. | US$85,000 at the 2023 average of US$6.53 a credit [8]. | 4 |

Drafted words in this pass: about 94. A token-level difflib count, which also counts moved words and punctuation changes, gives 108. Net change: +66 words.

Other changes (not prose):
- **Citations (G).** The new price citation is [8]: Ecosystem Marketplace, "State of the voluntary carbon market 2024: On the path to maturity," Forest Trends, May 2024. That report gives US$6.53/tCO2e as the 2023 average; Claude checked it against the Forest Trends press release of 30 May 2024. Old [8]-[40] are renumbered [9]-[41] in the text and in the list (32 in-text citations, 33 list entries). A check confirms that all 41 are cited in order of first appearance.
- **Reference list (T).** New entry [8].
- **Layout.** Fig. 1 and its caption moved from after the contribution list to the end of Section II. Section II now fills the right column of page 1, which was half empty. Result: 6 pages, with about 0.45 of a column free on page 6 (Mac LibreOffice render).

Departures from the chairman's list (Claude's call, logged):
- **C13** goes in III-B (the first mention of the agents, next to Table I) instead of IV-C.
- **C5** has 4 more words ("the Forest label", "the cross-entropy loss") for clarity.
- **C19** adds the CUDA-only H8 result (13 drafted words). The chairman left this as an author question. Without it, the platform disclosure reads as if H8 were an Apple artifact, and the data do not show that. **The author can delete everything after "H8 gain"** to return to the chairman's wording.
- **PRICE and ACK** were added. The chairman had asked for a price source or the deletion of the clause, and the Acknowledgment now matches this ledger.

Proposals not applied:
- Coalition-lift and probe TPR/FPR numbers (post hoc additions).
- "a lower bound" in the Abstract.
- An "(exploratory)" tag on 32.4%: that rate comes from the pre-registered run's descriptive outputs.
- Deleting the IV-B seed-resampling clause: it is supported.
- "our earlier protocol": a double-blind leak.
- Placing $\tau = 0.35$ in III-C: III-C's rule is not the v3 rule.
- Glosses for cluster-riding, cross-cluster coalition, gate-blind, twin7 and peak transfer rate.

Open for the author and guide:
- **The Abstract's closing thesis.** "Who supplies an input matters far more than how many agents vote." H9 adds a seventh agent, which mixes agent count with provenance. At fixed $n = 7$, provenance dominates when A7 is stolen (64.1% → 5.7%). It does not dominate under transfer (74.0% → 32.4% from adding the radar, against 32.4% → 5.7% from moving its feed).
- **The 5.7% figure.** It holds only while A4 and A6 resist (the v5 D1 check).
- **CFA-BFT.** Keep the coined name uncited (current text) or drop it.

## Claude-drafted words present in `ZT-MAOF_6page_for_guide.docx` (11 Oct 2026)

| Source | Words |
|---|---|
| Council pass 10 Oct: [59] artifact clause | 12 |
| Council pass 10 Oct: [62] per-seed sign-test sentence | 15 |
| Council pass 10 Oct: [64] developer-radar clause | 34 |
| Council pass 10 Oct: [64] radar-veto clause | 21 |
| Council pass 10 Oct: [71] honest-stock clause | 6 |
| Council pass 10 Oct: Limits ViT lower-bound sentence | 21 |
| Round 1: H-tags, "(Fig. 3)", Limits phrase | about 12 |
| Round 1: Fig. 3 caption | 46 |
| Round 1: Acknowledgment | 71 |
| Round 2: "supported" | 1 |
| Council 5 (table above) | about 94 |
| **Total** | **about 333** |

The file holds 5,053 words of paragraph text, 1,166 of them in the reference list, so the body, captions and Acknowledgment come to about 3,887. Claude-drafted words are about 8.6% of that. Without the Acknowledgment and the Fig. 3 caption, they are about 5.7%.

Not included in these counts:
- The earlier F-category text (close to the Claude-written fact sheet).
- The G edits to the Abstract and Conclusion (deletions and term locks).

The category percentages in "Summary: words by category and section" above describe the 8-page file of 10 Oct and were not recomputed after the trims.

## LaTeX conversion, two new figures and a G5 correction (11 Oct 2026, about 19:45-20:30 IST)

The final submission is `paper_v4/latex_final/ZT-MAOF_final_submission.pdf`: IEEEtran conference class, 6 pages, every font embedded, no Type 3 fonts. Its source is `zt_maof_final.tex`, built by `build_tex.py` from the Word file (pandoc's LaTeX body). The author asked for this conversion and for more diagrams, and dropped v5.

**Typesetting (T).**
- Display equations (1)-(3) were images in Word. They are now typeset in LaTeX and match the images.
- Table I, Proposition 1 and the proof use LaTeX environments, with the same wording.
- Citations use `\cite`, and figure numbers are `\ref` labels.

**New figures (code output).**
- **Fig. 2** (`fig_audit_v4.py`): heat map of the audit statistic $U_{ij}-\rho^{\circ}_j$ for A1-A6, mean of the 20 seeds. Row labels give the mean number of moved tiles. A4-A6 is linked in 20/20 seeds and is the only linked pair.
- **Fig. 5** (`fig_g5_v4.py`): bars for G5 over-issuance.

**Renumbering.** The old Fig. 2 and Fig. 3 are now Fig. 3 and Fig. 4. To save space, figure heights changed: Fig. 3 is 1.42 in, Fig. 4 1.52 in, Fig. 1 shown at 0.83 of the column width.

**G5 correction (Claude found it while building Fig. 5).**
- **What was wrong.** In seeds 38 and 39 the stock regressor failed to train: clean MAE 2,146 and 2,162 tCO2e, against a mean of 1,034 in the other 18 seeds, and every per-class G5 ceiling fell to about 0. Their over-issuance values (about 0) had been averaged into the 20-seed means.
- **Corrected figures, over 18 seeds:**
  - Gate-blind ungated: 10.84 Mt (was 9.75).
  - Gate-blind with G5: 0.27 Mt (was 0.25).
  - Gate-aware: 2.25 Mt with G5 (was 2.03) and 2.28 Mt without (was 2.06).
  - Analytic cap: 3.02 Mt (was 2.72).
  - Honest false rejection: 1.9% (unchanged). The true-stock band's rate is 2.2% (was 2.0%).
  - Honest stock: 2.13 Mt (unchanged; it does not depend on the regressor).
- **Where it was changed.** Abstract, IV-D and Conclusion, in the LaTeX version only. The Word file `ZT-MAOF_6page_for_guide.docx` still has the 20-seed numbers and no new figures. It is superseded by the PDF.

**Claude-drafted words in this pass (C).**
- IV-D disclosure sentence, 36 words: "In seeds 38 and 39 the stock regressor failed to train (clean MAE about 2,150 tCO2e against about 1,030 in the other seeds) and its ceilings fell to zero, so the G5 figures use the other 18 seeds."
- "a similar share" in place of "the same share" (2 words).
- Two figure references, "(Fig. 2)" and "(Fig. 5)" (4 words).
- Fig. 2 caption (45 words) and Fig. 5 caption (24 words).
- Total: about 111 words.

**Number edits (G).** The nine G5 number changes listed above.

**Running total.** About 444 Claude-drafted words in the submitted PDF, roughly 11% of the body text (with the Acknowledgment and captions). The Acknowledgment's wording ("the sentences and phrases it drafted are recorded in the authors' revision log") still holds.

## v5 results filed (11 Oct 2026, evening; `analyze_v5.py`, `results_v5_kaggle/V5_RESULTS.json`)

The Kaggle commit run finished all six seeds (20-25, CUDA). The code hashes match V5_PLAN.md. D1-D5 were applied exactly as written; v5 is exploratory and post hoc.

**D1/D2: A4 instrument check.** D1 does not fire; the outcome is D2.
- A4 under CE PGD-100: 13.8% (43/312). Under margin PGD-200 with two restarts: 13.8%, a gain of 0 pp.
- A4 at 32/255: 82.1%. At 64/255: 98.1%. Zero-gradient share: 0.
- A2t: margin gain +2.7 pp; 98.8% at 64/255.
- Controls: A1 100% and A2 100% under margin, so the check is conclusive.

**D3: transfer.** The claim survives.
- The strongest transfer attack is M300 (margin loss): full7 Pasture 5.0% (30/600), against 4.7% (28/600) for the v4 protocol. That is not twice the v4 rate, so the rule's condition fails.
- Descriptive ancestry contrast under M300: full7 − twin7 +1.7 pp (5+/1−); full7 − remediated7 +1.3 pp (5+/0−, p = 0.031).

**D4: platform.** Seed-block effect.
- Seeds 20-24: 5.6% on Apple (v4) against 4.6% on the CUDA re-run, exactly 1.0 pp apart, which is within 1.0 pp.
- Reference: seed 25 re-run CUDA-to-CUDA differs by 1.0 pp (6% against 5%).

**D5: H8 under a stronger attack.** The direction survives.
- Pooled Pasture k*: full7 0 (M300 at k = 0 reaches 5.0%), remediated7 3 (7.5% at k = 3).
- Per seed: 4 up, 0 down, 2 ties (one-sided p = 0.0625).

**Paper changes (LaTeX PDF only; Claude-drafted, C):**
- New IV-C paragraph "Attack-strength check (v5, post hoc, seeds 20-25 on CUDA)", about 80 words, with the numbers above.
- G5 disclosure sentence shortened to 25 words.
- Fig. 4 caption: second sentence deleted (it repeated the text).
- Fig. 5 caption: "whose stock regressor trained" cut.
- Fig. 2 caption: "per target" cut.
- Figure heights trimmed to stay at 6 pages.

The previous PDF and .tex are kept as `*_pre_v5`. Running total of Claude-drafted words in the PDF: about 510, roughly 12.5% of the body text.

## COMSNETS SysAI final (24 Oct 2026)
- Author block: 1st Chandresh Bisht, 2nd Rajesh Kanna R (Dept. of CS), 3rd Deepthi Das (School of Sciences), CHRIST (Deemed to be University), Bangalore, India; first author's email only. IEEE conference-template ordinals.
- Wording fixes (C): Introduction "we saw this same failure" -> "the same failure ... was documented"; v5 paragraph names the tile set ("Pasture and HerbaceousVegetation calibration tiles").
- Layout: \setcounter{topnumber}{1} (one figure per column top).
- New Fig. 5 (v5 attack strength, `fig_v5_attack.py`, data V5_RESULTS.json) with a Claude-written caption (27 words) and "(Fig. 5)" in the v5 paragraph. G5 figure is now Fig. 6.
- To keep 6 pages, three Conclusion sentences that repeated results stated elsewhere were deleted: the 32.4%/64.1% developer-radar sentence, the "Regarding the audit ..." sentence, and "Retraining flagged agents ... can make now." Abstract and Acknowledgment unchanged.
