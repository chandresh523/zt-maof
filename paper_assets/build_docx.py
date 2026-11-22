"""
Assembles the final .docx research paper from:
  - Academic_Draft_LitRev_Methodology.md (source of truth for References,
    and fallback for any section not yet humanized)
  - paper_assets/humanized_abstract_intro_litreview.md (if present)
  - paper_assets/humanized_methodology_conclusion.md (if present)
  - paper_assets/results_section.md
  - paper_assets/figures/*.png
Run this LAST, once all inputs exist. Prints a citation-integrity check before
writing so a broken merge is caught before it reaches the .docx.
"""
import re
import os
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE

ROOT = "/Users/divyanshi/Desktop/Research (Carbon Credits)"
ASSETS = f"{ROOT}/paper_assets"
FIGDIR = f"{ASSETS}/figures"
ORIGINAL_DRAFT = f"{ROOT}/Academic_Draft_LitRev_Methodology.md"
OUT_DOCX = f"{ROOT}/Zero_Trust_Multi_Agent_Oracle_Framework_Paper.docx"

HUMANIZED_A = f"{ASSETS}/humanized_abstract_intro_litreview.md"
HUMANIZED_B = f"{ASSETS}/humanized_methodology_conclusion.md"
RESULTS_MD = f"{ASSETS}/results_section.md"

NAVY = RGBColor(0x1b, 0x2a, 0x4a)

FIGURES = [
    ("fig1_architecture.png", "Figure 1. ZT-MAOF six-layer pipeline, off-chain (L0-L4) and on-chain (L5) trust boundary."),
    ("fig2_committee_clusters.png", "Figure 2. Heterogeneous verifier committee (N=7 agents) collapsed into K=5 correlation clusters by the Correlated-Failure Audit."),
    ("fig3_attack_pipeline.png", "Figure 3. Adversarial threat simulation: green-spoofing (classification) and quantity-inflation (regression) as two objectives from one FGSM step."),
    ("fig4_bft_vs_cfabft.png", "Figure 4. Design-basis comparison of standard BFT vs. CFA-BFT under a correlated (cluster-C1) attack."),
    ("fig5_minting_flow.png", "Figure 5. VRA-gated smart-contract minting flow (L4-L5), including the dispute-resolution fallback."),
    ("fig6_results.png", "Figure 6. Real proof-of-concept results: consensus outcomes and Fraudulently Mintable Value under clean, green-spoofing, and quantity-inflation conditions (n=100 tiles per condition)."),
]


def read(path, required=True):
    if not os.path.exists(path):
        if required:
            raise FileNotFoundError(path)
        return None
    with open(path) as f:
        return f.read()


FIGURE_CALLOUTS = {
    "### System Overview": "*(See Figure 1 for the full six-layer pipeline.)*",
    "### Heterogeneous Multi-Agent Consensus": "*(See Figure 2 for the committee's correlation-cluster structure.)*",
    "### Adversarial Noise Injection (FGSM)": "*(See Figure 3 for the two attacker objectives derived from a single perturbation step.)*",
    "### Evaluation Plan": "*(See Figure 4 for the design-basis comparison between standard BFT and CFA-BFT under a correlated attack.)*",
    "### Smart Contract Oracle Binding": "*(See Figure 5 for the VRA-gated minting flow.)*",
}


def inject_figure_callouts(md_text, mapping):
    lines = md_text.split("\n")
    out = []
    for line in lines:
        out.append(line)
        stripped = line.strip()
        if stripped in mapping:
            out.append("")
            out.append(mapping[stripped])
    return "\n".join(out)


def check_citations(full_text, refs_text):
    defined = set(int(m) for m in re.findall(r'^\[(\d+)\]', refs_text, re.MULTILINE))
    cited = set()
    for c in re.findall(r'\[(\d+(?:\s*,\s*\d+)*)\]', full_text):
        nums = [n.strip() for n in c.split(',') if n.strip().isdigit()]
        if any(n == "0" for n in nums):
            # a real citation list never contains 0 (references start at [1]) --
            # this is a numeric range/interval like "[0, 1]", not a citation.
            continue
        cited.update(int(n) for n in nums)
    missing = sorted(cited - defined)
    return defined, cited, missing


def add_heading(doc, text, level):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = NAVY
    return h


def add_markdown_block(doc, md_text, base_level=2):
    """Very small markdown-to-docx converter: handles #/##/### headings,
    plain paragraphs, and simple tables (| a | b |) — enough for this document,
    which is entirely prose + a handful of tables, no nested lists beyond '-'."""
    lines = md_text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
            continue
        if line.startswith("### "):
            add_heading(doc, line[4:].strip(), level=base_level + 1)
        elif line.startswith("## "):
            add_heading(doc, line[3:].strip(), level=base_level)
        elif line.startswith("# "):
            add_heading(doc, line[2:].strip(), level=max(1, base_level - 1))
        elif line.strip().startswith("|"):
            # collect the table block
            table_lines = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i].strip())
                i += 1
            i -= 1
            rows = [[c.strip() for c in l.strip("|").split("|")] for l in table_lines]
            rows = [r for r in rows if not all(set(c) <= set("-: ") for c in r)]
            if rows:
                t = doc.add_table(rows=0, cols=len(rows[0]))
                t.style = "Light Grid Accent 1"
                for r in rows:
                    cells = t.add_row().cells
                    for j, val in enumerate(r):
                        if j < len(cells):
                            cells[j].text = re.sub(r'`([^`]+)`', r'\1', val)
        elif line.strip().startswith("```"):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            p = doc.add_paragraph("\n".join(code_lines))
            p.style = doc.styles["No Spacing"]
            for run in p.runs:
                run.font.name = "Consolas"
                run.font.size = Pt(9)
        else:
            # Source markdown is already one paragraph per line (verified: no
            # soft-wrapping), so each non-blank line is its own paragraph --
            # critical for the References list, where every entry is a separate
            # line with no blank line between them.
            text = re.sub(r'`([^`]+)`', r'\1', line.strip())
            p = doc.add_paragraph()
            add_inline_runs(p, text)
        i += 1


def add_inline_runs(paragraph, text):
    """Handles **bold** and *italic* inline markdown within a paragraph."""
    token_re = re.compile(r'(\*\*[^*]+\*\*|\*[^*]+\*)')
    parts = token_re.split(text)
    for part in parts:
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = paragraph.add_run(part[2:-2])
            r.bold = True
        elif part.startswith("*") and part.endswith("*"):
            r = paragraph.add_run(part[1:-1])
            r.italic = True
        else:
            paragraph.add_run(part)


def insert_figure(doc, filename, caption):
    path = f"{FIGDIR}/{filename}"
    if not os.path.exists(path):
        doc.add_paragraph(f"[MISSING FIGURE: {filename}]")
        return
    doc.add_picture(path, width=Inches(6.2))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = doc.add_paragraph(caption)
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in cap.runs:
        run.italic = True
        run.font.size = Pt(9.5)


def main():
    original = read(ORIGINAL_DRAFT)
    refs_match = re.search(r'^## References\s*\n(.*)$', original, re.DOTALL | re.MULTILINE)
    refs_text = refs_match.group(0) if refs_match else ""
    if not refs_text:
        raise RuntimeError("Could not locate '## References' section in original draft")

    part_a = read(HUMANIZED_A, required=False)
    part_b = read(HUMANIZED_B, required=False)
    results = read(RESULTS_MD)

    if part_a is None or part_b is None:
        print("WARNING: humanized sections not found — falling back to original draft text for missing parts.")
        # Fall back: slice original draft between known headings
        def slice_between(text, start_marker, end_marker=None):
            start = text.index(start_marker)
            if end_marker:
                end = text.index(end_marker, start)
                return text[start:end]
            return text[start:]
        if part_a is None:
            part_a = slice_between(original, "## Abstract", "## Methodology")
        if part_b is None:
            part_b = slice_between(original, "## Methodology", "## References")

    part_b = inject_figure_callouts(part_b, FIGURE_CALLOUTS)

    full_prose = part_a + "\n\n" + part_b + "\n\n" + results
    defined, cited, missing = check_citations(full_prose, refs_text)
    print(f"References defined: {len(defined)} (range {min(defined)}-{max(defined)})")
    print(f"Citations used in assembled prose: {len(cited)}")
    if missing:
        print(f"!!! BROKEN CITATIONS (cited, not defined): {missing} -- STOPPING, fix before building docx")
        return
    print("Citation integrity OK.")

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(11)

    title = doc.add_heading(
        "A Zero-Trust Multi-Agent Oracle Framework for Adversarially-Robust\nCarbon Credit Verification",
        level=0)
    for run in title.runs:
        run.font.color.rgb = NAVY
    sub = doc.add_paragraph("Literature Review, Methodology, and Proof-of-Concept Results")
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in sub.runs:
        run.italic = True
    doc.add_page_break()

    # Abstract + Introduction + Literature Review (humanized)
    add_markdown_block(doc, part_a, base_level=2)

    # Figures 1-3 belong conceptually after the Literature Review / before Methodology
    insert_figure(doc, *FIGURES[0])
    insert_figure(doc, *FIGURES[1])

    # Methodology + Conclusion (humanized)
    add_markdown_block(doc, part_b, base_level=2)
    insert_figure(doc, *FIGURES[2])
    insert_figure(doc, *FIGURES[3])
    insert_figure(doc, *FIGURES[4])

    # Results (real PoC data)
    add_markdown_block(doc, results, base_level=2)
    insert_figure(doc, *FIGURES[5])

    # References (verbatim, unedited)
    add_markdown_block(doc, refs_text, base_level=2)

    doc.save(OUT_DOCX)
    print("Wrote", OUT_DOCX)


if __name__ == "__main__":
    main()
