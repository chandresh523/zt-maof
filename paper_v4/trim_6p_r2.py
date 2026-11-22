#!/usr/bin/env python3
"""trim_6p.py -- cut ZT-MAOF_manuscript_council.docx toward 6 pages, insert Fig. 2 and Fig. 3, file the AI-use
acknowledgment. Deletions keep the author's words; the few added words are listed in the ledger."""
import copy
import sys

import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches
from docx.text.paragraph import Paragraph
from docx.text.run import Run

SRC, OUT = sys.argv[1], sys.argv[2]
d = docx.Document(SRC)
LOG, FAIL = [], []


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


def delete(prefix, sentence):
    p = para(prefix)
    if p is None:
        return
    t = p.text
    if t.count(sentence) != 1:
        FAIL.append(f"delete in '{prefix[:30]}': {t.count(sentence)} matches for '{sentence[:60]}'")
        return
    s = t.index(sentence)
    cut(p, s, s + len(sentence))
    LOG.append(f"deleted from '{prefix[:30]}': {sentence.strip()[:90]}")


def replace(prefix, old, new):
    p = para(prefix)
    if p is None:
        return
    t = p.text
    if t.count(old) != 1:
        FAIL.append(f"replace in '{prefix[:30]}': {t.count(old)} matches for '{old[:60]}'")
        return
    s = t.index(old)
    cut(p, s, s + len(old), insert=new)
    LOG.append(f"replaced in '{prefix[:30]}': '{old[:70]}' -> '{new[:70]}'")


def drop(prefix):
    p = para(prefix)
    if p is not None:
        LOG.append(f"deleted paragraph: {p.text[:80]}")
        p._p.getparent().remove(p._p)


# ------------------------------------------------------------ round 2 (still 7 pages after round 1)
drop("Transfer alone fails whereas stolen weights do not.")
D2 = [
    ("We built and deployed ZT-MAOF", " Operating at a quorum of five out of seven votes, the framework deploys a correlated-failure audit featuring a public-ancestor probe to root out hidden lineage. We bound the entire pipeline with a per-class carbon band designated as gate G5 and an on-chain minter prototype evaluating BLS aggregate signatures across five checkable gates."),
    ("Our empirical results supported", " Our first study showed that cluster weighting provides no advantage over plain voting under Proposition 1."),
    ("Limits.", " The substantially higher biomass per hectare in the tropics vastly enlarges the quantity channel, while persistent cloud cover often eliminates clear optical scenes and leaves radar as the solitary agent that actually sees the ground."),
    ("Our experimental foundation relies", " The pipeline averages this biomass over each tile’s 640-meter footprint using strict area weights."),
    ("We adapt their initial convolutional", " We then apply a uniform mean filter across all remaining bands and scale the entire input array by ."),
    ("Cluster weighting represents a pre-registered null.", " Collapsing a cluster shifts mathematical weight from the compromised cluster directly to the vulnerable singletons."),
    ("We next investigate (H7) whether", " This results in a verdict of supported."),
    ("Stolen random-forest A6", " Unrestricted resubmissions allowed 3.5% of Pasture tiles to mint."),
    ("We now evaluate this defense", " The underlying regressor maintains a clean mean absolute error of 1,146 tonnes of carbon dioxide equivalent per tile."),
]
for pre, sen in D2:
    delete(pre, sen)
replace("We next investigate (H7) whether", "with 95% of seeds meeting our benchmark.", "with 95% of seeds meeting our benchmark: supported.")
d.save(OUT)
words = sum(len(p.text.split()) for p in d.paragraphs if p.text.strip())
print("\n".join(LOG))
print("FAILURES:" if FAIL else "no failures", *FAIL, sep="\n")
print("words now", words)
open("_trim_log_r2.txt", "w").write("\n".join(LOG + ["FAILURES:"] + FAIL))
