#!/usr/bin/env python3
"""build_tex.py -- convert the final Word manuscript (via pandoc's LaTeX body) into an IEEEtran conference paper.

Usage: python3 build_tex.py pandoc_body.tex zt_maof_final.tex
The prose is the Word file's, unchanged except for:
  (1) the G5 numbers recomputed without seeds 38-39, whose stock regressor failed to train, plus one disclosure sentence;
  (2) references to the two new figures (audit heat map, G5 bars); figure numbers become \\ref labels.
Equations (images in Word) are typeset; Table I, Proposition 1 and the proof use LaTeX environments.
Every change to wording is printed and written to _tex_changes.txt.
"""
import re
import sys

SRC, OUT = sys.argv[1], sys.argv[2]
body = open(SRC, encoding="utf-8").read()
CHANGES, FAIL = [], []


def sub_once(text, old, new, tag):
    n = text.count(old)
    if n != 1:
        FAIL.append(f"{tag}: {n} matches for {old[:70]!r}")
        return text
    CHANGES.append(f"[{tag}] {old!r} -> {new!r}")
    return text.replace(old, new)


# ------------------------------------------------------------------ 1. wording changes (logged)
# G5: seeds 38-39 left out (regressor collapsed); numbers from fig_g5_v4.py over the other 18 seeds
body = sub_once(body, "extract 2.03 megatonnes per 1,000 test tiles", "extract 2.25 megatonnes per 1,000 test tiles", "G5-abs")
body = sub_once(body, "We now evaluate this defense using ESA CCI biomass data. ",
                "We now evaluate this defense using ESA CCI biomass data. The stock regressor failed to train in seeds 38 "
                "and 39 (clean MAE about 2,150 tCO\\textsubscript{2}e, others about 1,030), so G5 figures use the other 18 seeds. ", "G5-disclose")
body = sub_once(body, "1.9\\% compared to 2.0\\% under a true-stock band, so on real biomass the two bands reject the same share",
                "1.9\\% compared to 2.2\\% under a true-stock band, so on real biomass the two bands reject a similar share", "G5-fr")
body = sub_once(body, "ungated baseline of 9.75 megatonnes", "ungated baseline of 10.84 megatonnes", "G5-blind")
body = sub_once(body, "down to 0.25 under a gate-blind attack", "down to 0.27 under a gate-blind attack", "G5-blindG5")
body = sub_once(body, "still extracts 2.03 megatonnes (2.06 without the gate)", "still extracts 2.25 megatonnes (2.28 without the gate)", "G5-aware")
body = sub_once(body, "analytic cap of 2.72 megatonnes.", "analytic cap of 3.02 megatonnes (Fig.~\\ref{fig:g5}).", "G5-cap")
body = sub_once(body, "inflation from 9.75 down to 0.25 megatonnes", "inflation from 10.84 down to 0.27 megatonnes", "G5-concl")
body = sub_once(body, "pass 2.03 megatonnes of fake carbon", "pass 2.25 megatonnes of fake carbon", "G5-concl2")
# new audit figure reference
body = sub_once(body, "to measure their transfer, while", "to measure their transfer (Fig.~\\ref{fig:audit}), while", "fig-audit-ref")
# figure numbers become labels (the two new figures change the numbering of the old Figs. 2 and 3)
body = sub_once(body, "end to end (Fig. 1)", "end to end (Fig.~\\ref{fig:pipeline})", "ref1")
body = sub_once(body, "evidence in Fig. 2(a)", "evidence in Fig.~\\ref{fig:kcurves}(a)", "ref2")
body = sub_once(body, "oracle-fetched radar (Fig. 3)", "oracle-fetched radar (Fig.~\\ref{fig:radar})", "ref3")
body = sub_once(body, "the curves in Fig. 3 as exploratory", "the curves in Fig.~\\ref{fig:radar} as exploratory", "ref3b")
# v5 (exploratory) attack-strength check, after the radar-veto paragraph (Claude-drafted, logged)
body = sub_once(body, "against 96.15\\% for full7.",
                "against 96.15\\% for full7.\n\n\\emph{Attack-strength check (v5, post hoc, seeds 20--25 on CUDA).} "
                "Margin PGD-200 with two restarts moved A4 on 13.8\\% of calibration tiles, no more than CE PGD-100, with "
                "nonzero gradients and 98\\% at $64/255$: A4's resistance is not an attack artifact. The strongest transfer "
                "attack (margin loss) minted 5.0\\% of Pasture tiles against 4.7\\% under the v4 protocol. Under margin-loss "
                "coalitions, $k^{*}$ still rose from 0 (full7) to 3 (remediated7). Re-run on CUDA, seeds 20--24 gave 4.6\\% "
                "against 5.6\\% on Apple, within seed 25's 1.0-point re-run noise.",
                "v5-paragraph")
body = sub_once(body, " Oracle-fetched radar holds six-file fraud at 5.7\\%; developer-supplied radar allows 32.4\\% under transfer and 64.1\\% with A7 stolen.", "", "fig4-caption-trim")
# conclusion p-value typed as Unicode in Word
body = sub_once(body, "(p = 9.5 × 10⁻⁷)", "($p = 9.5 \\times 10^{-7}$)", "unicode-p")

# ------------------------------------------------------------------ 2. citations {[}n{]} and ranges -> \cite
def cites(m):
    a = int(m.group(1))
    b = int(m.group(2)) if m.group(2) else a
    return "~\\cite{" + ",".join(f"r{k}" for k in range(a, b + 1)) + "}"


refs_start = body.index("\nReferences\n")
main, refs = body[:refs_start], body[refs_start:]
main = re.sub(r"\s?\{\[\}(\d{1,2})\{\]\}(?:--\{\[\}(\d{1,2})\{\]\})?", cites, main)

# ------------------------------------------------------------------ 3. blocks
blocks = [b for b in re.split(r"\n\s*\n", main.strip()) if b.strip()]
EQ = {
    1: r"""\begin{equation}
\mathrm{FMV} = p \sum_{t\,\in\,\mathcal{M}} \max\!\big(0,\; \widehat{C}(t) - C(t)\big)
\label{eq:fmv}
\end{equation}""",
    2: r"""\begin{equation}
x^{(j+1)} \!=\! \Pi_{\varepsilon}\big(x^{(j)} \!-\! \alpha\,\mathrm{sign}\nabla_{\!x}{\textstyle\sum_{m \in E}}\mathcal{L}_{CE}(f_m(x^{(j)}), y_{F})\big)
\label{eq:pgd}
\end{equation}""",
    3: r"""\begin{equation}
\rho_{ij} = \frac{\#\{t : f_i(x_t{+}\delta_i){=}\mathrm{F},\, f_j(x_t){=}y_t,\, f_j(x_t{+}\delta_i){=}\mathrm{F}\}}{\#\{t : f_i(x_t{+}\delta_i){=}\mathrm{F},\, f_j(x_t){=}y_t\}}
\label{eq:rho}
\end{equation}""",
}
FIG = {
    "pipeline": ("fig1_pipeline.pdf", None),
    "kcurves": ("fig2_v4.pdf", None),
    "radar": ("fig3_radar_v4.pdf", None),
}
NEW_FIGS = {
    # placed after the paragraph that first cites them; captions drafted by Claude (logged)
    "audit": ("fig_audit_v4.pdf",
              "Correlated-failure audit on full7's optical agents (mean of 20 seeds): $U_{ij}-\\rho^{\\circ}_{j}$ for attacks "
              "crafted on $i$ and scored on $j$; $n$ is the mean number of tiles that the white-box attack moved in "
              "$i$. Only A4 and A6 (boxed) exceed $\\tau = 0.10$ both ways, because few attacks move them."),
    "g5": ("fig_g5_v4.pdf",
           "Over-issuance per seed over the 1,000 test tiles (18 seeds; seed-bootstrap 95\\% "
           "intervals). Dashed: honest stock; dotted: analytic cap."),
}


def figure(label, path, caption):
    width = "0.83\\columnwidth" if label == "pipeline" else "\\columnwidth"
    return ("\\begin{figure}[t]\n\\centering\n"
            f"\\includegraphics[width={width}]{{{path}}}\n"
            f"\\caption{{{caption}}}\n\\label{{fig:{label}}}\n\\end{{figure}}")


out = []
i = 0
fig_queue = []          # images waiting for their caption block
eq_no = 0
abstract = keywords = None
while i < len(blocks):
    b = blocks[i].strip()
    if b.startswith("A Zero-Trust Multi-Agent Oracle Framework") or b in ("Anonymous Author(s)", "Submission under double-blind review"):
        i += 1
        continue
    if b.startswith("\\emph{\\textbf{Abstract---}}"):
        abstract = b.replace("\\emph{\\textbf{Abstract---}}", "").strip()
        i += 1
        continue
    if b.startswith("\\emph{\\textbf{Index Terms---}}"):
        keywords = b.replace("\\emph{\\textbf{Index Terms---}}", "").strip()
        i += 1
        continue
    m = re.match(r"^(I|II|III|IV|V|VI|VII)\. (.+)$", b)
    if m and "\n" not in b:
        out.append(f"\\section{{{m.group(2)}}}")
        i += 1
        continue
    m = re.match(r"^([A-H])\. (.+)$", b)
    if m and "\n" not in b and len(b) < 70:
        out.append(f"\\subsection{{{m.group(2)}}}")
        i += 1
        continue
    if b == "Acknowledgment":
        out.append("\\section*{Acknowledgment}")
        i += 1
        continue
    if b.startswith("\\begin{enumerate}"):
        items = re.findall(r"\\begin\{quote\}\s*(.*?)\s*\\end\{quote\}", b, flags=re.S)
        out.append("\\begin{enumerate}\n" + "\n".join(f"\\item {t}" for t in items) + "\n\\end{enumerate}")
        i += 1
        continue
    if b.startswith("\\includegraphics"):
        mm = re.search(r"\((\d)\)\s*$", b)
        if mm:                                   # display equation image + (n)
            eq_no = int(mm.group(1))
            out.append(EQ[eq_no])
        else:
            fig_queue.append(b)
        i += 1
        continue
    m = re.match(r"^Fig\. (\d)\. (.+)$", b, flags=re.S)
    if m:
        n = int(m.group(1))
        label = {1: "pipeline", 2: "kcurves", 3: "radar"}[n]
        fig_queue.pop(0)
        out.append(figure(label, FIG[label][0], m.group(2).strip()))
        i += 1
        continue
    if b == "TABLE I":
        cap = blocks[i + 1].strip()
        out.append("\\begin{table}[t]\n\\caption{" + cap + "}\n\\label{tab:agents}\n\\centering\n\\footnotesize\n"
                   "\\begin{tabular}{@{}llll@{}}\n\\toprule\nAgent & Model & Start & Input\\\\\n\\midrule\n"
                   "A1 & ResNet-50 & ImageNet-1k & S2, 13 bands\\\\\nA2 & DenseNet-121 & ImageNet-1k & S2, 13 bands\\\\\n"
                   "A3 & EfficientNet-B0 & ImageNet-1k & S2, 13 bands\\\\\nA4 & ViT-B/16 (16 patches) & ImageNet-21k & S2, 13 bands\\\\\n"
                   "A5 & MobileNetV3-Small & random & S2, 13 bands\\\\\nA6 & spectral-index forest & -- & S2 indices\\\\\n"
                   "A7 & 8-layer CNN & random & S1 VV/VH (oracle)\\\\\n\\bottomrule\n\\end{tabular}\n\\end{table}")
        i += 2
        if blocks[i].strip().startswith("\\begin{longtable}"):
            i += 1
        continue
    if b.startswith("\\textbf{Proposition 1.}"):
        out.append("\\begin{proposition}\\label{prop:incl}\nPartition $n$ agents into $K$ clusters. If at least $t$ agents vote $y$ "
                   "and $t \\ge n - K + \\lceil 2K/3\\rceil$, then at least $\\lceil 2K/3\\rceil$ clusters vote $y$ by strict majority.\n"
                   "\\end{proposition}")
        i += 1
        continue
    if b.startswith("\\emph{Proof.}"):
        out.append("\\begin{IEEEproof}\nA cluster without a strict majority for $y$ holds at least one agent that did not vote $y$, "
                   "and these agents are distinct across clusters. At most $n - t$ agents did not vote $y$, so at least "
                   "$K - (n - t) \\ge \\lceil 2K/3\\rceil$ clusters vote $y$.\n\\end{IEEEproof}")
        i += 1
        continue
    out.append(b)
    # new figures go right after the paragraph that first cites them
    for lab, (path, cap) in NEW_FIGS.items():
        if f"\\ref{{fig:{lab}}}" in b:
            out.append(figure(lab, path, cap))
    i += 1

if fig_queue:
    FAIL.append(f"unplaced images: {len(fig_queue)}")

# ------------------------------------------------------------------ 4. references
items = re.findall(r"\{\[\}(\d+)\{\]\}\s(.+)", refs)
bib = ["\\begin{thebibliography}{99}"]
for n, txt in items:
    bib.append(f"\\bibitem{{r{n}}} {txt.strip()}")
bib.append("\\end{thebibliography}")
if [int(n) for n, _ in items] != list(range(1, len(items) + 1)):
    FAIL.append("reference numbering is not 1..N")

pre = r"""\documentclass[conference]{IEEEtran}
\IEEEoverridecommandlockouts
\usepackage[T1]{fontenc}
\usepackage{cite}
\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{url}
\usepackage[hidelinks]{hyperref}
\newtheorem{proposition}{Proposition}

\begin{document}

\title{A Zero-Trust Multi-Agent Oracle Framework\\for Carbon Credit Verification}

\author{\IEEEauthorblockN{Anonymous Author(s)}
\IEEEauthorblockA{Submission under double-blind review}}

\maketitle

\begin{abstract}
""" + abstract + "\n\\end{abstract}\n\n\\begin{IEEEkeywords}\n" + keywords + "\n\\end{IEEEkeywords}\n\n"
tex = pre + "\n\n".join(out) + "\n\n" + "\n".join(bib) + "\n\n\\end{document}\n"
# non-ASCII left over (pdflatex handles accented Latin letters with T1; flag anything else)
odd = sorted({c for c in tex if ord(c) > 127 and not c.isalpha()})
if odd:
    FAIL.append("non-ASCII symbols left: " + " ".join(odd))
open(OUT, "w", encoding="utf-8").write(tex)
open("_tex_changes.txt", "w").write("\n".join(CHANGES + ["FAILURES:"] + FAIL))
print("\n".join(CHANGES))
print("FAILURES:" if FAIL else "no failures", *FAIL, sep="\n")
print("references:", len(items), "| equations placed:", eq_no)
