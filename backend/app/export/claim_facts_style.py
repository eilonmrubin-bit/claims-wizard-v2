"""The user's layout for every claim and affidavit (24.12.2026): "נטו" / "ברוטו" underlined where the
salary paragraphs say which it is, no indent on the far side of any paragraph ("שוליים אחוריים 0"),
and no defined name for a period that nothing later refers to."""

from __future__ import annotations

import copy
import re
import xml.etree.ElementTree as ET

from app.export import claim_wording_causes as WC
from app.export.claim_periods import _NAME_RE

# (how the paragraph starts, the word to underline)
UNDERLINED = (("שכרו של התובע נקבע על בסיס", "ובנטו"), ("שכרו של התובע נקבע על בסיס", "ובברוטו"),
              (WC.GROSS_HOURLY_LEAD.split(",")[0], "ברוטו"))


def underline(p: ET.Element, word: str) -> None:
    """The word alone underlined; the run it stands in is split."""
    from app.export.claim_docx import _parent_of, make_run, q, runs
    for r in runs(p):
        text = r.findtext(q("t")) or ""
        m = re.search(rf"(?<!\\w){word}(?!\\w)", text)
        if not m:
            continue
        rpr = r.find(q("rPr"))
        under = copy.deepcopy(rpr) if rpr is not None else ET.Element(q("rPr"))
        for old in under.findall(q("u")):
            under.remove(old)
        under.append(ET.Element(q("u"), {q("val"): "single"}))
        parent = _parent_of(p, r)
        at = list(parent).index(r)
        parent.remove(r)
        parts = [(text[:m.start()], rpr), (word, under), (text[m.end():], rpr)]
        for t, style in reversed([x for x in parts if x[0]]):
            parent.insert(at, make_run(style, t))
        return


def drop_unused_names(paras: list[ET.Element]) -> None:
    """(להלן: "התקופה הראשונה") is dropped when no other sentence uses the name; the gross wage's
    lines give the period's dates themselves."""
    from app.export.claim_docx import ptext, replace_span
    texts = [_NAME_RE.sub("", ptext(p)) for p in paras]
    texts = [re.sub(r'^בתקופה ה[^,]+, (?=מיום|בשנת המס)', "", t.strip()) for t in texts]
    for p in paras:
        for m in reversed(list(_NAME_RE.finditer(ptext(p)))):
            name = re.search(r'"ה(תקופה [^"]+)"', m.group(0))
            if name and not any(name.group(1) in t for t in texts):
                replace_span(p, m.start(), m.end(), "")


def apply(b) -> None:
    from app.export.claim_docx import ptext, q
    paras = [x for x in b.doc.blocks if x.tag == q("p")]
    for p in paras:
        t = ptext(p).strip()
        for start, word in UNDERLINED if b.doc.own(p) else ():
            if t.startswith(start):
                underline(p, word)
        ind = p.find(f"{q('pPr')}/{q('ind')}")
        if ind is not None:
            for side in ("right", "end", "rightChars", "endChars"):
                ind.attrib.pop(q(side), None)
    drop_unused_names(paras)
