"""The notes of the form in the affidavit (affidavit SKILL §4א): each one word for word in square
brackets, wholly yellow, beside the facts of its section. A note is an instruction to whoever edits
the affidavit in Word, so it takes no item number and removing it moves nothing.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import TYPE_CHECKING

from .claim_docx import ptext, q

if TYPE_CHECKING:
    from .affidavit_docx import AffidavitBuilder

CASE = "case"  # the first section: its note is case_metadata.notes
# every section of the form, in the form's order (frontend app/constants.ts FORM_SECTIONS)
SECTIONS = (CASE, "personal", "defendant", "employment", "patterns", "salary", "settings", "seniority", "toggles",
            "deductions", "claim_document")
QUESTIONNAIRE_MARK = "נקלט משאלון הקליטה."  # written by questionnaire_import.py: says nothing about the facts
WAGE = ("בפועל, השתכר", "שכרו", "תנאי עבודתו", "לפיכך, עמד שכרו", "משכך, עמד שכרו", "לפיכך, ובהתאם לתחשיב")
NOTHING_PAID = 'מעבר לשכר הנ"ל'


def read_notes(inp: dict) -> list[tuple[str, str]]:
    """(section, text) of every note that was written, in the form's order."""
    meta = inp.get("case_metadata") or {}
    by_section = {**(meta.get("section_notes") or {}), CASE: meta.get("notes")}
    out = []
    for key in SECTIONS:
        text = by_section.get(key)
        lines = [x.strip() for x in text.splitlines()] if isinstance(text, str) else []
        if key == CASE:
            lines = [x for x in lines if x != QUESTIONNAIRE_MARK]
        text = "\n".join(x for x in lines if x)
        if text:
            out.append((key, text))
    return out


def anchors(facts: list[ET.Element], topics: list[ET.Element], conditions: list[ET.Element],
            causes: list[ET.Element]) -> dict[str, list[ET.Element]]:
    """Section → the blocks its note may follow, the last one that stays in the affidavit wins.
    An empty list: before everything. Read on the claim's wording, before the first person."""
    def upto(blocks: list[ET.Element], prefixes: tuple[str, ...] | str, before: list[ET.Element]) -> list[ET.Element]:
        """The blocks through the last one opening with a prefix, with its sub-items and table."""
        at = [i for i, b in enumerate(blocks) if b.tag == q("p") and ptext(b).strip().startswith(prefixes)]
        if not at:
            return before
        end = at[-1] + 1
        while end < len(blocks) and (blocks[end].tag == q("tbl") or _level(blocks[end]) not in (None, "0")):
            end += 1
        return [*before, *blocks[:end]]

    born = upto(facts, "התובע, יליד", facts[:1])
    work = upto(facts, "התובע עבד בש", born)
    head = [*facts, *topics]
    wage = upto(conditions, WAGE, [*head, *conditions[:1]])
    law = next((i for i, b in enumerate(conditions) if ptext(b).strip().startswith("שכר מינימום")), len(conditions))
    hours = [*head, *conditions[:law]]  # not after the minimum wage, which stands last
    everything = [*head, *conditions, *causes]
    return {CASE: [], "personal": born, "defendant": [*facts, *topics[:1]], "employment": work, "seniority": work,
            "claim_document": facts, "salary": wage, "deductions": upto(conditions, NOTHING_PAID, wage),
            "patterns": hours, "settings": hours, "toggles": everything}


def insert(b: "AffidavitBuilder", where: dict[str, list[ET.Element]]) -> None:
    """Put the notes in. Called when the text of the affidavit is final: a note is the user's own
    words and passes through no rewording, and its figures are not the calculation's."""
    body = b.doc.body
    first = 0
    after: dict[int, ET.Element] = {}  # a block → the last note put after it
    for key, text in read_notes(b.c.inp):
        stay = list(body)
        target = next((x for x in reversed(where[key]) if any(x is s for s in stay)), None)
        note = _paragraph(b, text)
        if target is None:
            body.insert(first, note)
            first += 1
        else:
            body.insert(stay.index(after.get(id(target), target)) + 1, note)
            after[id(target)] = note
        b.yellow.append(note)


def _paragraph(b: "AffidavitBuilder", text: str) -> ET.Element:
    """[text], its lines kept, set in under the text of the items."""
    p = b.para("")
    lines = f"[{text}]".split("\n")
    for i, line in enumerate(lines):
        r = b.para(line).find(q("r"))
        if i:
            r.insert(list(r).index(r.find(q("t"))), ET.Element(q("br")))
        p.append(r)
    ppr = p.find(q("pPr"))
    jc = ppr.find(q("jc"))
    jc.set(q("val"), "left" if len(lines) > 1 else "both")  # left = the leading edge; justified, a broken line is stretched
    ppr.insert(list(ppr).index(jc), ET.Element(q("ind"), {q("left"): "1080"}))
    return p


def _level(p: ET.Element) -> str | None:
    lv = p.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
    return lv.get(q("val")) if lv is not None else None
