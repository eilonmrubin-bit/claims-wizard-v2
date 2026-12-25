"""Page breaks of the statement of claim (claim-export/SKILL.md, "עימוד"): a heading stays with the text
under it, the signature stays with the last request, and no empty page follows it."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from .claim_grammar import _q as q

# The parts of a paragraph that are not text but may not be dropped with it.
_HOLDS = ("drawing", "pict", "object", "sectPr", "footnoteReference", "bookmarkStart")


def _text(p: ET.Element) -> str:
    return "".join(t.text or "" for t in p.iter(q("t"))).strip()


def _is_empty(p: ET.Element) -> bool:
    return p.tag == q("p") and not _text(p) and not any(p.find(f".//{q(tag)}") is not None for tag in _HOLDS)


def _opens_a_part(p: ET.Element) -> bool:
    """A heading (bold and underlined) or a line that introduces what follows it: both end with a colon."""
    return _text(p).endswith(":")


def keep(p: ET.Element, tag: str) -> None:
    ppr = p.find(q("pPr"))
    if ppr is None:
        ppr = ET.Element(q("pPr"))
        p.insert(0, ppr)
    if ppr.find(q(tag)) is not None:
        return
    before = {q(t) for t in ("pStyle", *(("keepNext",) if tag == "keepLines" else ()))}
    ppr.insert(sum(1 for el in ppr if el.tag in before), ET.Element(q(tag)))


def paginate(body: ET.Element) -> None:
    blocks = [el for el in body if el.tag in (q("p"), q("tbl"))]
    while blocks and _is_empty(blocks[-1]):
        body.remove(blocks.pop())
    for i, el in enumerate(blocks[:-1]):
        if el.tag == q("p") and _opens_a_part(el):
            keep(el, "keepNext")
            # the template's empty line under a heading may not part them either
            for nxt in blocks[i + 1:-1]:
                if not _is_empty(nxt):
                    break
                keep(nxt, "keepNext")
    # the signature block: from the last numbered request to the end
    last = next((i for i in range(len(blocks) - 1, -1, -1)
                 if blocks[i].find(f"{q('pPr')}/{q('numPr')}") is not None), None)
    if last is None:
        return
    for el in blocks[last:-1]:
        if el.tag == q("p"):
            keep(el, "keepNext")
    keep(blocks[last], "keepLines")
