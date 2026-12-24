"""Unfilled placeholders of the claim and the affidavit: Word's yellow highlight, so they are
not missed in review."""

from __future__ import annotations

import copy
import re
import xml.etree.ElementTree as ET

from app.export.claim_grammar import XML_NS, _q as q

PLACEHOLDER_RE = re.compile(r"\[(?!\()[^\[\]]{1,200}\]")  # "[(a) + (b)]" is a calculation
# elements that come after <w:highlight> inside <w:rPr> (schema order)
_AFTER_HIGHLIGHT = {q(t) for t in ("u", "effect", "bdr", "shd", "fitText", "vertAlign", "rtl", "cs", "em",
                                   "lang", "eastAsianLayout", "specVanish", "oMath")}


def _add_highlight(r: ET.Element) -> None:
    rpr = r.find(q("rPr"))
    if rpr is None:
        rpr = ET.Element(q("rPr"))
        r.insert(0, rpr)
    old = rpr.find(q("highlight"))
    if old is not None:
        rpr.remove(old)
    hl = ET.Element(q("highlight"), {q("val"): "yellow"})
    for i, child in enumerate(list(rpr)):
        if child.tag in _AFTER_HIGHLIGHT:
            rpr.insert(i, hl)
            return
    rpr.append(hl)


def highlight_placeholders(root: ET.Element) -> int:
    """Every [placeholder] left in the document gets a yellow highlight. A run holding a
    placeholder and other text is split so that only the placeholder is highlighted."""
    count = 0
    parents = {c: p for p in root.iter() for c in p}
    for r in list(root.iter(q("r"))):
        kids = [k for k in r if k.tag != q("rPr")]
        if len(kids) != 1 or kids[0].tag != q("t"):
            continue  # runs with breaks/tabs: placeholders in the template are plain runs
        text = kids[0].text or ""
        parts = PLACEHOLDER_RE.split(text)
        found = PLACEHOLDER_RE.findall(text)
        if not found:
            continue
        count += len(found)
        if len(found) == 1 and text == found[0]:
            _add_highlight(r)
            continue
        parent = parents[r]
        idx = list(parent).index(r)
        pieces: list[tuple[str, bool]] = []
        for i, part in enumerate(parts):
            if part:
                pieces.append((part, False))
            if i < len(found):
                pieces.append((found[i], True))
        parent.remove(r)
        for k, (txt, hl) in enumerate(pieces):
            nr = copy.deepcopy(r)
            t = nr.find(q("t"))
            t.text = txt
            t.set(f"{{{XML_NS}}}space", "preserve")
            if hl:
                _add_highlight(nr)
            parent.insert(idx + k, nr)
    return count
