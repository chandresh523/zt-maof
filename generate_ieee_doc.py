#!/usr/bin/env python3
"""
PHASE 2 — Native Microsoft Word (.docx) builder for the ZT-MAOF paper.

Parses the IEEE-structured Markdown (ZT_MAOF_IEEE_Format.md) and emits
ZT_MAOF_IEEE_Paper.docx with strict IEEE styling: centered title + author
block, bolded Abstract and Index Terms, Roman-numeral primary sections,
capital-letter subheadings, numbered tertiary headings, bordered tables, and
embedded figures (the conceptual framework diagrams plus the newly generated
data-visualisations) each with an IEEE caption placed BELOW the image.

Content is parsed from the Markdown so prose stays byte-identical to the
verified source; only figures/captions are inserted programmatically.
"""
import os
import re

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from PIL import Image

ROOT = "/Users/divyanshi/Desktop/Research (Carbon Credits)"
SRC = next(p for p in (f"{ROOT}/ZT_MAOF_IEEE_Format.md",
                       f"{ROOT}/Research/ZT_MAOF_IEEE_Format.md")
           if os.path.exists(p))
FIGDIR = f"{ROOT}/paper_assets/figures"
OUT = f"{ROOT}/ZT_MAOF_IEEE_Paper.docx"

BLACK = RGBColor(0x00, 0x00, 0x00)
NOTE_FILL = "F1EDE6"       # blockquote note shading
CODE_FILL = "F2F3F5"       # code block shading
HDR_FILL = "1B2A4A"        # table header shading (navy)

# Figures inserted at the END of the named section (heading text -> [(file, caption)])
FIGURE_PLAN = {
    "A. System Overview": [
        ("fig1_architecture.png",
         "Fig. 1. ZT-MAOF six-layer pipeline (L0–L5) spanning off-chain perception/"
         "consensus and on-chain settlement, with the trust boundary drawn after the "
         "Verifiable Robustness Attestation.")],
    "C. Adversarial Noise Injection (FGSM)": [
        ("fig3_attack_pipeline.png",
         "Fig. 2. L1 adversarial threat simulation: the green-spoofing (classification-"
         "level) and quantity-inflation (regression-level) objectives derived from a "
         "single FGSM perturbation step.")],
    "D. Heterogeneous Multi-Agent Consensus": [
        ("fig2_committee_clusters.png",
         "Fig. 3. L2 heterogeneous verifier committee: N = 7 agents grouped into K = 5 "
         "correlation clusters produced by the empirical Correlated-Failure Audit.")],
    "2) Standard BFT vs. CFA-BFT—Design-Basis Expected Outcome:": [
        ("fig3_bft_vs_cfabft.png",
         "Fig. 4. Design-basis comparison of standard BFT vs. CFA-BFT: votes flipped by "
         "one transferable perturbation against Cluster C1 (43% of raw votes vs. 20% of "
         "cluster votes).")],
    "E. Smart Contract Oracle Binding": [
        ("fig5_minting_flow.png",
         "Fig. 5. L4–L5 VRA-gated smart-contract minting flow, from the signed attestation "
         "payload through the mint() precondition check to minting or dispute resolution.")],
    "G. Evaluation Plan": [
        ("fig4_epsilon_sweep.png",
         "Fig. 6. Illustrative (hypothetical) adversarial ε-sweep: an undefended model's "
         "accuracy decays as the L∞ budget grows while the CFA-BFT cluster quorum is "
         "designed to remain stable. Design-basis schematic, not a measured result.")],
    "B. Real PoC Results Summary": [
        ("fig1_fmv_comparison.png",
         "Fig. 7. Fraudulently Mintable Value by attack vector (real PoC): green-spoofing "
         "$1,002 vs. quantity-inflation $2,359, at $15/tCO2e."),
        ("fig2_consensus_breakdown.png",
         "Fig. 8. Consensus-outcome shares by condition (real PoC): clean vs. green-"
         "spoofing, over 100 test tiles.")],
    "D. Quantity-Inflation (Regression-Level)": [
        ("fig5_quantity_inflation_shift.png",
         "Fig. 9. Quantity-inflation shift on the 38 successful-attack tiles (real PoC): "
         "mean +4.14 tCO2e, maximum +8.02 tCO2e.")],
}

# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------
INLINE_RE = re.compile(r"(\*\*.+?\*\*|`.+?`|\*.+?\*)")


def shade(elem, fill):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    elem.append(shd)


def add_runs(p, text, size=None, base_bold=False, base_italic=False, color=BLACK):
    """Render Markdown inline formatting (**bold**, *italic*, `code`) as runs."""
    for part in INLINE_RE.split(text):
        if not part:
            continue
        bold, italic, mono, inner = base_bold, base_italic, False, part
        if part.startswith("**") and part.endswith("**") and len(part) >= 4:
            bold, inner = True, part[2:-2]
        elif part.startswith("`") and part.endswith("`") and len(part) >= 2:
            mono, inner = True, part[1:-1]
        elif part.startswith("*") and part.endswith("*") and len(part) >= 2:
            italic, inner = True, part[1:-1]
        r = p.add_run(inner)
        r.bold = bold
        r.italic = italic
        r.font.color.rgb = color
        if size:
            r.font.size = Pt(size)
        if mono:
            r.font.name = "Consolas"
            r.font.size = Pt(size - 1 if size else 8.5)
    return p


# ---------------------------------------------------------------------------
# Document + base styles
# ---------------------------------------------------------------------------
doc = Document()

normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(10)
normal.paragraph_format.space_after = Pt(6)
normal.paragraph_format.line_spacing = 1.0

for hstyle, sz in [("Heading 1", 11), ("Heading 2", 10), ("Heading 3", 10)]:
    st = doc.styles[hstyle]
    st.font.name = "Times New Roman"
    st.font.size = Pt(sz)
    st.font.color.rgb = BLACK

sec = doc.sections[0]
sec.top_margin = Inches(0.8)
sec.bottom_margin = Inches(0.8)
sec.left_margin = Inches(0.9)
sec.right_margin = Inches(0.9)


def para(text="", align=None, size=None, space_after=6, space_before=0):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(space_before)
    if text:
        add_runs(p, text, size=size)
    return p


def heading(level, text):
    if level == 1:                                   # primary: centered, caps, bold
        p = doc.add_paragraph(style="Heading 1")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(6)
        r = p.add_run(text)
        r.bold = True
        r.font.color.rgb = BLACK
        r.font.size = Pt(11)
    elif level == 2:                                 # secondary: flush-left italic
        p = doc.add_paragraph(style="Heading 2")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(4)
        r = p.add_run(text)
        r.bold = True
        r.italic = True
        r.font.color.rgb = BLACK
        r.font.size = Pt(10)
    else:                                            # tertiary: numbered italic
        p = doc.add_paragraph(style="Heading 3")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(text)
        r.italic = True
        r.font.color.rgb = BLACK
        r.font.size = Pt(10)
    return p


def add_figure(filename, caption):
    path = f"{FIGDIR}/{filename}"
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    w_px, h_px = Image.open(path).size
    aspect = h_px / w_px
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run()
    if 6.0 * aspect > 7.2:                            # tall figure: cap by height
        run.add_picture(path, height=Inches(7.2))
    else:
        run.add_picture(path, width=Inches(6.0))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(10)
    m = re.match(r"(Fig\.\s*\d+\.)\s*(.*)", caption, re.S)
    lead, rest = (m.group(1), m.group(2)) if m else ("", caption)
    r1 = cap.add_run(lead + " ")
    r1.font.size = Pt(9)
    r1.font.color.rgb = BLACK
    r2 = cap.add_run(rest)
    r2.font.size = Pt(9)
    r2.font.color.rgb = BLACK


def add_table(rows):
    header, data = rows[0], rows[1:]
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hcells = t.rows[0].cells
    for i, cell in enumerate(hcells):
        shade(cell._tc.get_or_add_tcPr(), HDR_FILL)
        cell.paragraphs[0].paragraph_format.space_after = Pt(1)
        add_runs(cell.paragraphs[0], header[i] if i < len(header) else "",
                 size=8, base_bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
    for drow in data:
        cells = t.add_row().cells
        for i in range(len(header)):
            txt = drow[i] if i < len(drow) else ""
            cp = cells[i].paragraphs[0]
            cp.paragraph_format.space_after = Pt(1)
            add_runs(cp, txt, size=8)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def add_blockquote(text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.15)
    p.paragraph_format.right_indent = Inches(0.15)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    shade(p._p.get_or_add_pPr(), NOTE_FILL)
    add_runs(p, text, size=9, base_italic=True)


def add_codeblock(lines):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.15)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(8)
    shade(p._p.get_or_add_pPr(), CODE_FILL)
    for j, ln in enumerate(lines):
        if j:
            p.add_run().add_break()
        r = p.add_run(ln)
        r.font.name = "Consolas"
        r.font.size = Pt(8.5)
        r.font.color.rgb = BLACK


def add_list_item(marker, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.30)
    p.paragraph_format.first_line_indent = Inches(-0.18)
    p.paragraph_format.space_after = Pt(3)
    add_runs(p, f"{marker} {text}", size=10)


# ---------------------------------------------------------------------------
# Parse the Markdown
# ---------------------------------------------------------------------------
with open(SRC) as f:
    lines = f.read().split("\n")

pending_figs = []          # figures to flush at the next heading


def flush_figs():
    global pending_figs
    for fn, cap in pending_figs:
        add_figure(fn, cap)
    pending_figs = []


# --- Front matter (until first '## ' heading) ---
i = 0
while i < len(lines) and not lines[i].startswith("## "):
    ln = lines[i].rstrip()
    s = ln.strip()
    if s.startswith("# "):                                   # title
        p = para(align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10, space_before=4)
        r = p.add_run(s[2:].strip())
        r.bold = True
        r.font.size = Pt(18)
        r.font.color.rgb = BLACK
    elif s.startswith("**Arjun"):                            # author name
        p = para(align=WD_ALIGN_PARAGRAPH.CENTER, space_after=1)
        r = p.add_run(s.strip("*"))
        r.bold = True
        r.font.size = Pt(12)
    elif s in ("Department of Economics, Mathematics and Statistics", "Christ University"):
        p = para(align=WD_ALIGN_PARAGRAPH.CENTER, space_after=1)
        r = p.add_run(s)
        r.font.size = Pt(11)
    elif s.startswith("*Abstract*"):                         # abstract
        body = s.split("—", 1)[1].strip()
        body = re.sub(r"^\*\*(.*)\*\*$", r"\1", body)         # unwrap outer bold
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(6)
        lead = p.add_run("Abstract—")
        lead.bold = True
        lead.italic = True
        lead.font.size = Pt(9)
        add_runs(p, body, size=9, base_bold=True)
    elif s.startswith("*Index Terms*"):                      # index terms
        body = s.split("—", 1)[1].strip()
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(10)
        lead = p.add_run("Index Terms—")
        lead.bold = True
        lead.italic = True
        lead.font.size = Pt(9)
        add_runs(p, body, size=9)
    i += 1

# --- Body ---
n = len(lines)
while i < n:
    ln = lines[i]
    s = ln.strip()

    if not s or s == "---":
        i += 1
        continue

    # headings ------------------------------------------------------------
    hm = re.match(r"^(#{2,4})\s+(.*)$", ln)
    if hm:
        flush_figs()
        level = len(hm.group(1)) - 1          # ## ->1, ### ->2, #### ->3
        htext = hm.group(2).strip()
        heading(level, htext)
        if htext in FIGURE_PLAN:
            pending_figs = list(FIGURE_PLAN[htext])
        i += 1
        continue

    # code block ----------------------------------------------------------
    if s.startswith("```"):
        block = []
        i += 1
        while i < n and not lines[i].strip().startswith("```"):
            block.append(lines[i])
            i += 1
        i += 1                                   # skip closing fence
        add_codeblock(block)
        continue

    # skip Markdown image + its caption (figures inserted programmatically)
    if s.startswith("!["):
        i += 1
        continue
    if s.startswith("**Fig."):
        i += 1
        continue

    # table ---------------------------------------------------------------
    if s.startswith("|"):
        tbl = []
        while i < n and lines[i].strip().startswith("|"):
            tbl.append(lines[i].strip())
            i += 1
        rows = []
        for r_idx, row in enumerate(tbl):
            if re.match(r"^\|[\s:|-]+\|?$", row):    # separator row
                continue
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            rows.append(cells)
        if rows:
            add_table(rows)
        continue

    # blockquote ----------------------------------------------------------
    if s.startswith(">"):
        buf = []
        while i < n and lines[i].strip().startswith(">"):
            buf.append(lines[i].strip()[1:].strip())
            i += 1
        add_blockquote(" ".join(x for x in buf if x))
        continue

    # ordered list item ---------------------------------------------------
    om = re.match(r"^(\d+)\.\s+(.*)$", s)
    if om:
        add_list_item(f"{om.group(1)}.", om.group(2))
        i += 1
        continue

    # bullet list item ----------------------------------------------------
    if s.startswith("- "):
        add_list_item("•", s[2:])
        i += 1
        continue

    # normal paragraph ----------------------------------------------------
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    add_runs(p, s, size=10)
    i += 1

flush_figs()

# ---------------------------------------------------------------------------
# Save + report
# ---------------------------------------------------------------------------
doc.save(OUT)

n_tables = len(doc.tables)
n_pics = len(doc.inline_shapes)
print("Saved:", OUT)
print("Paragraphs:", len(doc.paragraphs))
print("Tables:", n_tables)
print("Embedded images:", n_pics)
