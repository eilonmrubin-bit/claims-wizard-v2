"""The net gross-up's reference in the claim's facts (user, 22-23.12.2026): the gross wage's
sentence joins the net agreement paragraph, and the appendix letter stands on its own line.
Functions of a claim builder (PeriodSections), split out of claim_docx_periods.py for size."""

from __future__ import annotations

import copy
import xml.etree.ElementTree as ET

from app.export import claim_wording as W


def merge_gross_lead(self) -> None:
    """The gross wage's lead joins the net agreement paragraph right above it, which already
    sends to the appendix (user, 23.12.2026: "ישנה כפילות בפיסקה שמפנה לנספח. מזג את הסיפא
    עם הפסקה שמעליה"): "...בתחשיב התובע המצורף. לפיכך (ובכפוף ...) עמד שכרו של התובע ברוטו,
    שעליו מבוססת התביעה, בכל שנת מס כמפורט בתחשיב התובע.". With no net paragraph above (a net wage below the
    minimum), the lead keeps its own reference."""
    from app.export.claim_docx import clone_para, first_rpr, ptext, q
    dd = self.doc
    lead = dd.starts(W.GROSS_BY_TAX_YEAR)
    if lead is None:
        return
    blocks = dd.blocks
    i = blocks.index(lead)
    prev = blocks[i - 1] if i > 0 else None
    if prev is None or prev.tag != q("p") or not ptext(prev).strip().startswith("בין הצדדים הוסכם על שכר נטו"):
        return
    run = ET.SubElement(prev, q("r"))
    rpr = first_rpr(prev)
    if rpr is not None:
        run.append(copy.deepcopy(rpr))
        for tag in ("b", "bCs", "u"):
            for el in run.find(q("rPr")).findall(q(tag)):
                run.find(q("rPr")).remove(el)
    t = ET.SubElement(run, q("t"), {"{http://www.w3.org/XML/1998/namespace}space": "preserve"})
    t.text = f" {W.GROSS_BY_TAX_YEAR} {W.AS_IN_THAT_CALC}."
    dd.remove(lead)


def ref_lines(self) -> None:
    """A paragraph that cites the gross-up sheet ends with its own line, as the other appendix
    references in the facts: 'מצ"ב תחשיב רלוונטי מסומן א\'.', only "מסומן א'" bold + underlined
    (user, 23.12.2026, "תמיד"). Run once the facts are all in place (Builder.build), so that no
    later section lands between the paragraph and its line."""
    from app.export.claim_docx import clone_para, first_rpr, ptext, q
    from app.export.claim_net_gross import ref_line
    letter = self.c.letters.get("net_gross")
    if not letter:
        return
    for p in list(self.doc.blocks):
        if p.tag != q("p"):
            continue
        t = ptext(p)
        cites = "וכמפורט בתחשיב התובע המצורף" in t or t.strip().startswith(W.GROSS_BY_TAX_YEAR)
        if not cites or ref_line(letter) in t:
            continue
        # a paragraph of its own under the item's text, not a line break, so that the justified
        # line before it is not stretched (as lines_apart, 20.12.2026)
        line = clone_para(p, [(ref_line(letter), first_rpr(p))])
        ppr = line.find(q("pPr"))
        ilvl = ppr.find(f"{q('numPr')}/{q('ilvl')}") if ppr is not None else None
        indent = str(720 * (int(ilvl.get(q("val"))) + 1)) if ilvl is not None else "720"
        if ppr is not None:
            for tag in ("numPr", "ind"):
                for el in ppr.findall(q(tag)):
                    ppr.remove(el)
            sp = ppr.find(q("spacing"))
            ppr.insert(list(ppr).index(sp) + 1 if sp is not None else 0,
                       ET.Element(q("ind"), {q("left"): indent, q("firstLine"): "0"}))
            if sp is not None:
                sp.set(q("before"), "0")
        self.doc.insert_after(p, [line])
