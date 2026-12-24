"""Cross-references inside the claim ("כמפורט בסעיף N לעיל") chosen by substance (user, 21.12.2026:
"מדאיג אותי שמפנים לסעיפים שלא רלוונטים").

Every back-reference in the causes points to the paragraph that states the fact or the rule it
relies on, found by that paragraph's content in this claim, never by a fixed number. The number is
a Word REF field to a bookmark on the target's main item, so it follows later edits in Word (F9);
a sub-item adds its letter ("סעיף 16 ו'"). When the target paragraph is not in this claim, the
generic wording ("כאמור לעיל") stays as it is.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET

from .excel_appendix import hebrew_letter


def _cd():
    from . import claim_docx  # the builder's XML helpers (imported late: claim_docx imports us)
    return claim_docx


def _numpr(p: ET.Element) -> tuple[str, str] | None:
    q = _cd().q
    num = p.find(f"{q('pPr')}/{q('numPr')}")
    if num is None or num.find(q("numId")) is None:
        return None
    nid = num.find(q("numId")).get(q("val"))
    if nid in (None, "0"):
        return None
    lvl = num.find(q("ilvl"))
    return nid, (lvl.get(q("val")) if lvl is not None else "0")


class Refs:
    """Bookmarks and REF fields for one claim document (dd = the builder's Doc)."""

    def __init__(self, dd) -> None:
        self.dd = dd
        self.marks: dict[int, str] = {}

    def locate(self, target: ET.Element) -> tuple[ET.Element, int, str | None] | None:
        """(main item, its number, the sub-item's letter or None) as Word numbers them."""
        np_ = _numpr(target) if target is not None else None
        if np_ is None or target not in self.dd.blocks:
            return None
        nid = np_[0]
        n, sub, head = 0, 0, None
        for b in self.dd.blocks:
            if b.tag == _cd().q("p"):
                x = _numpr(b)
                if x and x[0] == nid:
                    if x[1] == "0":
                        n, sub, head = n + 1, 0, b
                    elif x[1] == "1":
                        sub += 1
            if b is target:
                break
        if head is None:
            return None
        return head, n, (hebrew_letter(sub) if np_[1] == "1" and sub else None)

    def mark(self, head: ET.Element) -> str:
        cd = _cd()
        q = cd.q
        if id(head) not in self.marks:
            k = len(self.marks)
            name, bid = f"_RefItem{k + 1}", str(9200 + k)
            ppr = head.find(q("pPr"))
            at = list(head).index(ppr) + 1 if ppr is not None else 0
            head.insert(at, ET.Element(q("bookmarkStart"), {q("id"): bid, q("name"): name}))
            head.append(ET.Element(q("bookmarkEnd"), {q("id"): bid}))
            self.marks[id(head)] = name
        return self.marks[id(head)]

    def number_runs(self, target: ET.Element, rpr: ET.Element | None) -> list[ET.Element] | None:
        """"16 ו'" / "8" as runs: the main number is a REF field, the letter plain text."""
        cd = _cd()
        loc = self.locate(target)
        if loc is None:
            return None
        head, n, letter = loc
        fld = ET.Element(cd.q("fldSimple"), {cd.q("instr"): f" REF {self.mark(head)} \\r \\h "})
        fld.append(cd.make_run(rpr, str(n)))
        out = [fld]
        if letter:
            out.append(cd.make_run(rpr, f" {letter}"))
        return out

    def put(self, p: ET.Element, old: str, before: str, target: ET.Element | None, after: str,
            also: ET.Element | None = None) -> bool:
        """Replace `old` (inside one run of p) by before + <number> + after; with a second target of
        another number (also), "בסעיף " in before becomes "בסעיפים " and the numbers "13 ו-15"."""
        cd = _cd()
        if p is None or target is None:
            return False
        for r in cd.runs(p):
            t = r.find(cd.q("t"))
            if t is None or not t.text or old not in t.text:
                continue
            rpr = r.find(cd.q("rPr"))
            nums = self.number_runs(target, rpr)
            if nums is None:
                return False
            one, two = self.locate(target), self.locate(also)
            if one and two and one[1:] != two[1:]:
                nums += [cd.make_run(rpr, " ו-")] + self.number_runs(also, rpr)
                before = before.replace("בסעיף ", "בסעיפים ")
            head, tail = t.text.split(old, 1)
            t.text = head + before
            t.set(f"{{{cd.XML_NS}}}space", "preserve")
            parent = cd._parent_of(p, r)
            i = list(parent).index(r)
            for k, el in enumerate(nums + [cd.make_run(rpr, after + tail)]):
                parent.insert(i + 1 + k, el)
            return True
        return False


def apply(b) -> None:
    """All back-references in the causes (called once the claim's paragraphs are final)."""
    cd = _cd()
    dd = b.doc
    refs: Refs = b.refs
    blocks = dd.blocks
    fw = dd.starts("המסגרת הנורמטיבית")
    causes = dd.starts("העילות:")
    if causes is None:
        return
    i_causes = blocks.index(causes)
    i_fw = blocks.index(fw) if fw is not None else i_causes
    paras = [x for x in blocks if x.tag == cd.q("p")]
    facts = [x for x in paras if blocks.index(x) < min(i_fw, i_causes) and dd.own(x)]
    rules = [x for x in paras if i_fw < blocks.index(x) < i_causes] if fw is not None else []
    tail = [x for x in paras if blocks.index(x) > i_causes]

    def fact(*pred) -> ET.Element | None:
        for want in pred:
            for x in facts:
                if _numpr(x) and want(cd.ptext(x).strip()):
                    return x
        return None

    # the texts are already in the plaintiff's / defendant's gender here
    salary = fact(lambda t: t.startswith('כמפורט בתחשיב הנ"ל') and "ברוטו" in t,  # the gross hourly wage
                  lambda t: t.startswith(("לפיכך (ובכפוף", "לפיכך, עמד שכר")),
                  # the gross lead merged into the net agreement (user, 23.12.2026)
                  lambda t: t.startswith("בין הצדדים הוסכם על שכר נטו") and "בכל שנת מס כמפורט בתחשיב" in t,
                  lambda t: t.startswith(("בפועל, השתכר", "תנאי עבודתו של", "תנאי עבודתה של", "שכרו של", "שכרה של",
                                          "שכרו היומי", "שכרה היומי", "שכרו השעתי", "שכרה השעתי",
                                          "שכרו החודשי", "שכרה החודשי")))
    # the wage as agreed, before its gross value
    wage = fact(lambda t: t.startswith(("בפועל, השתכר", "שכרו של", "שכרה של", "תנאי עבודתו של", "תנאי עבודתה של"))) or salary
    unpaid = fact(lambda t: t.startswith('מעבר לשכר הנ"ל'))
    stop = fact(lambda t: t.rstrip(":") == "הפסקת העבודה")
    deduction = fact(lambda t: "את עלות אישורי העבודה" in t and " ניכ" in t)
    hours = fact(lambda t: t.startswith(("ככלל, עבד", "תנאי עבודתו של", "תנאי עבודתה של")))
    done = fact(lambda t: t.startswith("כך למעשה ביצע")) or hours
    payslips = fact(lambda t: t.startswith("במהלך כל תקופת העבודה") and "תלושי שכר" in t)
    # the rule on the employer's pension share ("לתגמולים"), else any pension rule
    pension_rule = next((x for x in rules if _numpr(x) and "תגמולים" in cd.ptext(x)), None) \
        or next((x for x in rules if _numpr(x) and "פנסי" in cd.ptext(x)), None)

    severance_rule = next((x for x in rules if _numpr(x) and "לרכיב הפיצויים" in cd.ptext(x)), None) or pension_rule
    order_rule = pension_rule

    for p in tail:
        t = cd.ptext(p).strip()
        if t.startswith(("הפרשות לפיצויים", "פיצויי פיטור", "חלף הפרשות לפנסיה", "הפרשות לפנסיה", "הפרשה לקרן פנסיה", "פנסיה")) and len(t) < 40:
            order_rule = pension_rule if "פנסיה" in t else severance_rule
        if t.startswith("כאמור לעיל, לא שיל"):  # שילמה, שילמו, שילם
            refs.put(p, "כאמור לעיל", "כמפורט בסעיף ", unpaid, " לעיל")
        elif t.startswith("כמפורט לעיל, ") and ("פוטר" in t[:40] or "התפטר" in t[:40] or "הפסיק" in t[:40]):
            refs.put(p, "כמפורט לעיל", "כמפורט בסעיף ", stop, " לעיל")
        elif t.startswith("כאמור לעיל פוטר"):
            refs.put(p, "כאמור לעיל ", "כמפורט בסעיף ", stop, " לעיל, ")
        elif t.startswith("כמפורט לעיל, ניכ"):
            refs.put(p, "כמפורט לעיל", "כמפורט בסעיף ", deduction, " לעיל")
        elif t.startswith(("כאמור לעיל, הנתבע", "כאמור לעיל, [הנתבע")) and "תלושי שכר" in t:
            refs.put(p, "כאמור לעיל", "כמפורט בסעיף ", payslips, " לעיל")
        elif t.startswith("כאמור לעיל, ביצע") and "שעות נוספות בחודש" in t:
            # the hours list and the overtime of a month (user, 24.12.2026)
            refs.put(p, "כאמור לעיל,", "כמפורט בסעיף ", hours, " לעיל,", also=done)
        elif "שכר גלובלי, כמפורט לעיל, לא שיל" in t:
            refs.put(p, "כמפורט לעיל,", "כמפורט בסעיף ", wage, " לעיל,")
        elif t.startswith("בהתאם לצו ההרחבה וכאמור לעיל,"):
            if not refs.put(p, "בהתאם לצו ההרחבה וכאמור לעיל,", "בהתאם לאמור בסעיף ", order_rule, " דלעיל,"):
                cd.replace_text_in_para(p, "בהתאם לצו ההרחבה וכאמור לעיל,", "בהתאם לצווי ההרחבה,")
        for old in ("שעות עבודתו של התובע כאמור לעיל", "שעות עבודתה של התובעת כאמור לעיל"):
            if old in t:
                refs.put(p, old, old.replace("כאמור לעיל", "כמפורט בסעיף "), hours, " לעיל")
        for old in ("כמפורט בפירוט שכרו לעיל, ", "כמפורט בפירוט שכרה לעיל, "):
            if old in t:
                refs.put(p, old, "כמפורט בסעיף ", salary, " לעיל, ")
