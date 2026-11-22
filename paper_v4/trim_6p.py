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


# ------------------------------------------------------------ whole paragraphs and tables
for pre in ("E. On-Chain Cost and an End-to-End Mint", "We proved the functional viability", "TABLE II",
            "Gas costs per operation", "What a stolen file is worth.", "An operator who cannot definitively"):
    drop(pre)
for p in list(d.paragraphs):                       # Eq. (4), the fee bound, goes with its paragraph
    if p.text.strip() == "(4)":
        p._p.getparent().remove(p._p)
        LOG.append("deleted paragraph: Eq. (4)")
for t in list(d.tables):
    if t.cell(0, 0).text.startswith("Operation"):
        t._tbl.getparent().remove(t._tbl)
        LOG.append("deleted Table II (gas costs)")

# ------------------------------------------------------------ sentences
D = [
    ("ZT-MAOF built end to end", " The smart contract verifies BLS aggregate signatures on EIP-2537 precompiles and enforces gates G1–G5, escrow, disputes, and equivocation slashing, validated by 62 tests including one minting from a seed’s committee outputs."),
    ("Oracles and carbon.", " Not a single platform actually tests the underlying estimator under active attack."),
    ("Oracles and carbon.", " One paper openly concedes that “coordinated manipulation prior to anchoring remains possible” [20]."),
    ("Oracles and carbon.", " An automated pipeline simply adds a dangerous new route for fraud that we must proactively close."),
    ("Our primary assumption", " They run atmospheric correction and cloud masking while compositing over their own boundary, or they might simply buy commercial imagery."),
    ("The variable  denotes the attacker", " Notice the minus sign in this formula. A targeted step must actively descend the loss of the target class."),
    ("Our verification committee relies", "Our verification committee relies on a strategically chosen array of diverse perception models. "),
    ("Our deployed consensus architecture", " The empirical fate of this specific cluster weighting approach serves as the primary finding of our first study, and Proposition 1 fully explains its mathematical behavior."),
    ("This mathematical reality forces", " We can observe this dynamic clearly in a scenario featuring seven agents grouped into one three-member cluster alongside four singletons. This specific configuration yields , which forces the theoretical bound directly to ."),
    ("This mathematical reality forces", "This mathematical reality forces a definitive limitation on system security. "),
    ("We trace the lifecycle", " This comprehensive payload securely binds the chain identifier, contract address, developer identity, tile coordinates, land class, carbon quantity, image hash, satellite scene, active epoch, and certified radius."),
    ("We trace the lifecycle", "We trace the lifecycle of a single digital minting event from cryptographic signature to final on-chain execution. "),
    ("The adversary attacks the network", " Our final v4 hardware stack consisted of an Apple M5 laptop with 16 GB of memory alongside a second Mac and free cloud GPUs on Kaggle and Colab running the pre-registered CUDA path. We confirmed that CPU and GPU gradients agreed with a cosine similarity of at least 0.9999. We introduced Amendment 3 after inspecting a single seed to improve system performance. This amendment moved the ViT-B/16 gradients to the CPU while keeping every other model on the Apple GPU, which left the attack mechanics and random draws untouched while accelerating each step by a factor of 4.3."),
    ("The adversary attacks the network", " Every attack rate we report represents a strict lower bound for an attacker holding the stated files. Projected gradient descent purposefully keeps its final iterate, and a stronger optimizer can only mint more fraudulent credits."),
    ("A public backbone serves", " An attack utilizing expectation over transformation alongside two stolen files achieved a 6.2% success rate on the shared configuration compared to a negligible 2.4% on the independent one. An exploratory analysis isolated to Pasture tiles revealed that transfer attacks alone achieved a 7.0% success rate given a shared ancestor versus just 2.6% without such lineage."),
    ("We first ask whether", " Our pre-registered threshold required the full7 rate to equal or exceed 5%, the twin7 rate to remain strictly below 5%, and a one-sided paired sign-test p-value below 0.05."),
    ("We first ask whether", " We note that the five-out-of-seven vote absorbs single-member leaks effectively because the radar acts as an independent voter."),
    ("Our descriptive results", " We also conducted an epsilon sweep which serves as a loose lower bound because the last-iterate projected gradient descent proved non-monotone on a small subset of tiles."),
    ("Our descriptive results", " Finally, our exploratory analyses revealed systemic behaviors. The coalition lift analysis compared observed co-failures against both independence predictions and pairwise-audit predictions, yielding factors of 13.7 and 1.3 at two stolen files."),
    ("Our descriptive results", "Our descriptive results provide further clarity on the attack surface. "),
    ("A malicious actor executing", " A naive label check misses this subtle manipulation because the system simply sees a valid Forest classification and passes the tile."),
    ("We now evaluate this defense", " An attacker attempting a spoof-then-inflate assault sees 114 out of 1,800 manipulated tiles mint as Forest. Of these, 88 manage to stay inside the Forest band to steal 813.5 kilotonnes of credited carbon above the true stock across 20 seeds (40.7 kt per seed)."),
    ("System operators must count", " Our v3 evidence showed this when  plummeted from five on the independent committee down to just two on the shared one."),
    ("System operators must count", " It missed the ViT-B/16 fine-tune A4 in 18 of 20 seeds and yielded an H7 mean AUC of 0.98."),
    ("System operators must count", " The carbon band G5 must originate from the estimator’s own output rather than true stock, which slashed honest tile rejections from 63 to 74% down to just 4.8% in v3."),
    ("System operators must count", " Hypothesis H9 confirmed this protective brake by showing a median difference of 15.12 percentage points with a p-value of ."),
    ("System operators must count", " Relying instead on developer-supplied radar resulted in white-box and transfer attack success rates of 83.9% and 37.0% respectively."),
    ("Limits.", " The AnnualCrop and Pasture tiles in our dataset hold very little biomass, demonstrating a mean above-ground biomass of just 1.0 and 4.4 megagrams per hectare compared to 189 on Forest."),
    ("Limits.", " The CCI and Sentinel data sources are global, meaning our entire pipeline can run in the tropics unchanged, even though we have not yet executed it there."),
    ("Limits.", " In the smart contracts, juror selection utilizes block hashes that a sophisticated block producer could theoretically bias."),
    ("Limits.", " Every attack rate we report remains a strict lower bound because projected gradient descent permanently keeps its last iterate."),
    ("Limits.", " The demanding ViT-B/16 architecture set our computational cost at roughly 2.5 to 2.9 hours per seed on the M5 chip, even after implementing Amendment 3 with a mean of 1.9 hours per seed across all machines. This compute cost capped our total seed count at 20."),
    ("We built and deployed ZT-MAOF", " This quorum relies on four vision models fine-tuned from public ImageNet weights which include a ResNet-50 alongside a DenseNet-121 and an EfficientNet-B0 as well as a ViT-B/16 transformer. We reduce shared vulnerabilities by pairing these with a MobileNetV3-Small trained entirely from scratch and a spectral random forest."),
    ("We built and deployed ZT-MAOF", " This prototype executes a seven-agent mint for approximately 424 kilogas and passed 62 tests on a local development network."),
    ("We quantified our defensive", " Even when attackers steal all six optical weight files, the oracle-fetched radar suppresses the fraud rate to 5.7 percent across all nine non-forest classes compared to 74.0 percent without it."),
    ("We quantified our defensive", "We quantified our defensive capabilities through two pre-registered studies evaluating twenty distinct seeds using paired EuroSAT-MS and EuroSAT-SAR imagery alongside 2017 ESA CCI Biomass data under an L-infinity perturbation budget of 8/255. We define the attacker cost as k*, which represents the fewest stolen weight files required to achieve a five percent fraudulent minting rate. "),
    ("Our empirical results supported", " The public ancestor probe achieved a mean area under the curve of 0.98, and probe-guided remediation raised k* from two to four (p = 0.003). Shared ancestry did not significantly elevate transfer success and yielded 2.9 percent against 1.9 percent (p = 0.059)."),
]
for pre, sen in D:
    delete(pre, sen)
R = [
    ("We first ask whether", "We first ask whether", "We first ask (H6) whether"),
    ("We next investigate whether", "We next investigate whether", "We next investigate (H7) whether"),
    ("We then evaluate whether", "We then evaluate whether", "We then evaluate (H8) whether"),
    ("Our final hypothesis examines", "Our final hypothesis examines", "Our final hypothesis (H9) examines"),
    ("Stolen random-forest A6", "against 5.7% with oracle-fetched radar.", "against 5.7% with oracle-fetched radar (Fig. 3)."),
    ("Limits.", "regarding coalition lift, the radar-veto rule, and per-class rates as entirely exploratory.",
     "regarding the radar-veto rule and the curves in Fig. 3 as exploratory."),
    ("Fig. 2. The committee names", "defines the critical ", "defines the "),
]
for pre, old, new in R:
    replace(pre, old, new)

# ------------------------------------------------------------ figures
FIGW = Inches(3.45)


def fig_par_before(el):
    p_el = OxmlElement("w:p")
    el.addprevious(p_el)
    p = Paragraph(p_el, d._body)
    p.style = d.styles["Figure"]
    return p


for t in list(d.tables):
    if "Fig. 2 goes here" in t.cell(0, 0).text:
        p = fig_par_before(t._tbl)
        p.add_run().add_picture("fig2_v4.png", width=FIGW)
        t._tbl.getparent().remove(t._tbl)
        LOG.append("Fig. 2 placeholder replaced by fig2_v4.png (from fig2_v4.py)")
cap2 = para("Fig. 2. The committee names")
if cap2 is not None:
    cap3_el = copy.deepcopy(cap2._p)
    cap2._p.addnext(cap3_el)
    f3_el = OxmlElement("w:p")
    cap2._p.addnext(f3_el)
    f3 = Paragraph(f3_el, d._body)
    f3.style = d.styles["Figure"]
    f3.add_run().add_picture("fig3_radar_v4.png", width=FIGW)
    for m in list(cap3_el.iter(qn("m:oMath"))):
        m.getparent().remove(m)
    cap3 = Paragraph(cap3_el, d._body)
    runs = cap3.runs
    runs[0].text = ("Fig. 3. Fraudulent Forest mints over all nine non-forest classes against stolen optical agent files "
                    "(full7’s greedy coalitions, 20 seeds, seed-bootstrap 95% intervals; exploratory read-out of saved votes). "
                    "Oracle-fetched radar holds six-file fraud at 5.7%; developer-supplied radar allows 32.4% under transfer "
                    "and 64.1% with A7 stolen.")
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    LOG.append("Fig. 3 inserted (fig3_radar_v4.png from fig3_radar_v4.py) with a Claude-written caption")

# ------------------------------------------------------------ acknowledgment (AI use)
ACK = ("The authors used Claude (Anthropic) to write and debug the experiment, analysis and figure code, to check "
       "reported numbers against the analysis outputs, to prepare the result summaries used while writing, and to "
       "edit the manuscript for length, grammar and consistency; the few sentences it drafted are recorded in the "
       "authors’ revision log. The authors designed the study, wrote and reviewed the text, and take full "
       "responsibility for the content.")
note = next((p for p in d.paragraphs if p.text.strip().startswith("[1–2 sentences")), None)
if note is not None:
    note.style = d.styles["Body Text"]
    for r in list(note.runs):
        r._r.getparent().remove(r._r)
    note.add_run(ACK)
    LOG.append("Acknowledgment: AI-use disclosure filed (Claude-written)")
else:
    FAIL.append("acknowledgment note not found")

d.save(OUT)
words = sum(len(p.text.split()) for p in d.paragraphs if p.text.strip())
print("\n".join(LOG))
print("FAILURES:" if FAIL else "no failures", *FAIL, sep="\n")
print("words now", words)
open("_trim_log.txt", "w").write("\n".join(LOG + ["FAILURES:"] + FAIL))
