#!/usr/bin/env python3
"""council_6p.py -- apply the Council 5 edit list (11 Oct 2026) to the 6-page manuscript, cite the credit price,
renumber the references, and move Fig. 1 below Section II so page 1 has no empty half-column.

Every changed span is printed and written to _council5_log.txt for the authorship ledger.
Usage: python3 council_6p.py IN.docx OUT.docx
"""
import copy
import re
import sys

import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.run import Run

SRC, OUT = sys.argv[1], sys.argv[2]
d = docx.Document(SRC)
LOG, FAIL = [], []


# ------------------------------------------------------------------ helpers (same as trim_6p.py)
def para(prefix):
    hits = [p for p in d.paragraphs if p.text.startswith(prefix)]
    if len(hits) != 1:
        FAIL.append(f"paragraph '{prefix[:40]}': {len(hits)} matches")
        return None
    return hits[0]


def items(p):
    out, off = [], 0
    for el in p._p.iterchildren():
        if el.tag == qn("w:r"):
            t = Run(el, p).text
            out.append([el, "r", off, t])
            off += len(t)
        elif el.tag in (qn("m:oMath"), qn("m:oMathPara")):
            out.append([el, "m", off, ""])
        elif el.tag == qn("w:hyperlink"):
            t = "".join(Run(r, p).text for r in el.iter(qn("w:r")))
            out.append([el, "h", off, t])
            off += len(t)
    return out


def cut(p, s, e, insert=""):
    done = False
    for el, kind, off, t in items(p):
        end = off + len(t)
        if kind == "m":
            if s < off < e:
                el.getparent().remove(el)
            continue
        if not t or end <= s or off >= e:
            continue
        if kind == "h":
            raise RuntimeError("hyperlink inside an edit span")
        a, b = max(s, off) - off, min(e, end) - off
        new = t[:a] + ("" if done else insert) + t[b:]
        done = True
        if new:
            Run(el, p).text = new
        else:
            el.getparent().remove(el)


def find_unique(old):
    hits = [p for p in d.paragraphs if old in p.text]
    if len(hits) != 1 or hits[0].text.count(old) != 1:
        FAIL.append(f"'{old[:60]}': {len(hits)} paragraphs / not unique")
        return None
    return hits[0]


def replace(old, new, tag):
    p = find_unique(old)
    if p is None:
        return None
    s = p.text.index(old)
    cut(p, s, s + len(old), insert=new)
    LOG.append(f"[{tag}] '{old}' -> '{new}'")
    return p


# ------------------------------------------------------------------ inline math (OMML, same structure as the file's own)
def m_run(text, plain=False):
    r = OxmlElement("m:r")
    if plain:
        rpr = OxmlElement("m:rPr")
        sty = OxmlElement("m:sty")
        sty.set(qn("m:val"), "p")
        rpr.append(sty)
        r.append(rpr)
    t = OxmlElement("m:t")
    t.text = text
    r.append(t)
    return r


def m_sub(base, sub, sub_plain=False):
    s = OxmlElement("m:sSub")
    e = OxmlElement("m:e")
    e.append(m_run(base))
    b = OxmlElement("m:sub")
    b.append(m_run(sub, plain=sub_plain))
    s.append(e)
    s.append(b)
    return s


def omath(*parts):
    m = OxmlElement("m:oMath")
    for x in parts:
        m.append(x)
    return m


MATH = {
    "fm": lambda: omath(m_sub("f", "m")),
    "yF": lambda: omath(m_sub("y", "F")),
    "LCE": lambda: omath(m_sub("ℒ", "CE", sub_plain=True)),
    "L0": lambda: omath(m_sub("L", "0")),
    "tau035": lambda: omath(m_run("τ"), m_run("=", plain=True), m_run("0.35")),
}
MARK = re.compile(r"⟦(\w+)⟧")


def expand_math(p):
    """Replace every ⟦name⟧ marker inside a run with an OMML object, splitting the run."""
    changed = True
    while changed:
        changed = False
        for el in list(p._p.iterchildren(qn("w:r"))):
            r = Run(el, p)
            m = MARK.search(r.text)
            if not m:
                continue
            before, after = r.text[: m.start()], r.text[m.end():]
            r.text = before
            obj = MATH[m.group(1)]()
            el.addnext(obj)
            if after:
                tail = copy.deepcopy(el)
                Run(tail, p).text = after
                obj.addnext(tail)
            if not before:
                el.getparent().remove(el)
            changed = True
            break


# ------------------------------------------------------------------ 1. Council 5 edit list (chairman's list, manuscript order)
EDITS = [
    ("C1", "seven diverse AI agents alongside a correlated-failure audit and a dedicated Sentinel-1 radar agent",
     "seven diverse AI agents, one a dedicated Sentinel-1 radar agent, alongside a correlated-failure audit"),
    ("C2", "identified vulnerable models", "identified fine-tuned models"),
    ("C3", "doubled the stolen files needed for a 5% fraudulent-mint rate",
     "raised the stolen files needed for a 5% Pasture fraudulent-mint rate"),
    ("C4", "5.7 percent even when", "5.7 percent over nine non-forest classes even when"),
    ("C13", "Agents A1 through A4 originate", "Agents A1 through A4 (Table I) originate"),
    ("C5", "the attacker’s ensemble.",
     "the attacker’s ensemble of models ⟦fm⟧; ⟦yF⟧ is the Forest label and ⟦LCE⟧ the cross-entropy loss."),
    ("C6", "calibration correct-mint rate of at least", "calibration correct-mint rate (liveness) of at least"),
    ("C7", "an earlier protocol designed", "a cluster-weighted voting rule designed"),
    ("C8", "Operating anywhere above this calculated threshold ensures the cluster rule",
     "Operating at or above this calculated threshold ensures CFA-BFT"),
    ("C9", "exactly by name and ensures", "exactly by name, not by date, and ensures"),
    ("C10", "50 steps discovered via", "50 steps, with coalitions discovered via"),
    ("C11", "The audit merged the identical clones",
     "The audit (either-direction links, ⟦tau035⟧) merged the identical clones"),
    ("C12", "with a sign test p-value of 0.016", "with a two-sided sign test p-value of 0.016"),
    ("C14", "This gives six clusters and sets our operational quorum threshold at five out of seven.",
     "This gives six clusters, and ⟦L0⟧ sets our operational quorum threshold at five out of seven, "
     "where the cluster clause never binds (Proposition 1)."),
    ("C15", "A paired sign test yielded", "A paired one-sided sign test yielded"),
    ("C16", "8 tied (sign", "8 tied (one-sided sign"),
    ("C17", "points with a sign test p-value of", "points with a one-sided sign test p-value of"),
    ("C18", "a 2.6% to 2.7% success rate", "a 2.6% to 2.7% Forest-vote rate"),
    ("C19", "The epsilon sweep proved non-monotone, which means rates at larger epsilons serve only as loose bounds.",
     "Apple-GPU seeds 20–24 put H6’s full7 rate at 5.6% (CUDA: 2.0%) and supply 18 of the 30 files of H8 gain, "
     "though H8 holds on the CUDA seeds alone (post hoc, one-sided p = 0.035)."),
    ("C20", "We built and deployed ZT-MAOF", "We built ZT-MAOF"),
    ("C21", "a 32.4 percent fraudulent-mint rate", "a 32.4 percent six-file fraudulent-mint rate"),
    ("ACK", "the few sentences it drafted", "the sentences and phrases it drafted"),
]
for tag, old, new in EDITS:
    p = replace(old, new, tag)
    if p is not None and "⟦" in new:
        expand_math(p)

# ------------------------------------------------------------------ 2. renumber citations [8]..[40] -> [9]..[41]
CIT = re.compile(r"\[(\d{1,2})\]")
refs = [p for p in d.paragraphs if p.style is not None and p.style.name == "Reference"]
ref_ids = {id(p._p) for p in refs}
n_body = 0
for p in d.paragraphs:
    if id(p._p) in ref_ids:
        continue
    for m in reversed(list(CIT.finditer(p.text))):
        n = int(m.group(1))
        if 8 <= n <= 40:
            cut(p, m.start(), m.end(), insert=f"[{n + 1}]")
            n_body += 1
for p in reversed(refs):
    m = re.match(r"\[(\d{1,2})\]", p.text)
    n = int(m.group(1))
    if n >= 8:
        cut(p, m.start(), m.end(), insert=f"[{n + 1}]")
NUM = re.compile(r"\[(\d+)\]")
n_refs = sum(1 for p in refs if int(NUM.match(p.text).group(1)) >= 9)
LOG.append(f"[REN] renumbered {n_body} in-text citations and {n_refs} reference entries: [8]-[40] -> [9]-[41]")

# ------------------------------------------------------------------ 3. cite the 2023 credit price as the new [8]
replace("US$85,000 at US$6.53 a credit.", "US$85,000 at the 2023 average of US$6.53 a credit [8].", "PRICE")
r7 = [p for p in refs if p.text.startswith("[7]")][0]
new = copy.deepcopy(r7._p)
for el in list(new.iterchildren()):
    if el.tag in (qn("w:r"), qn("w:hyperlink")):
        new.remove(el)
r = copy.deepcopy(r7._p.find(qn("w:r")))
for t in r.findall(qn("w:t")):
    r.remove(t)
for x in list(r):
    if x.tag == qn("w:rPr"):
        for flag in (qn("w:i"), qn("w:iCs")):
            for f in x.findall(flag):
                x.remove(f)
    elif x.tag != qn("w:rPr"):
        r.remove(x)
new.append(r)
r7._p.addnext(new)
from docx.text.paragraph import Paragraph  # noqa: E402

np_ = Paragraph(new, r7._parent)
np_.runs[0].text = ("[8]\tEcosystem Marketplace, “State of the voluntary carbon market 2024: On the path to maturity,” "
                    "Forest Trends, Washington, DC, USA, May 2024.")
LOG.append("[REF] new reference [8]: " + np_.text)

# ------------------------------------------------------------------ 4. move Fig. 1 and its caption below Section II
cap = para("Fig. 1.")
fig = cap._p.getprevious() if cap is not None else None
gap = para("The gap.")
if cap is not None and gap is not None and fig is not None and fig.findall(".//" + qn("w:drawing")):
    gap._p.addnext(fig)
    fig.addnext(cap._p)
    LOG.append("[LAYOUT] Fig. 1 and its caption moved from after the contribution list to the end of Section II")
else:
    FAIL.append("Fig. 1 move: anchor not found")

d.save(OUT)
words = sum(len(p.text.split()) for p in d.paragraphs if p.text.strip())
print("\n".join(LOG))
print("FAILURES:" if FAIL else "no failures", *FAIL, sep="\n")
print("words now", words)
open("_council5_log.txt", "w").write("\n".join(LOG + ["FAILURES:"] + FAIL + [f"words now {words}"]))
