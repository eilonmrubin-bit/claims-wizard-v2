"""The plaintiff's affidavit in Word (affidavit SKILL): main testimony or disclosure of documents.

The affidavit is not converted from a finished claim. AffidavitBuilder runs the claim's own steps
(Builder.compose: the same facts, periods, sums and calculation lines, read from the same SSOT), so
no figure is written twice; then every sentence takes its affidavit version, which stands beside the
claim's version in the code (claim_voice.py). The opening, the topics to complete, the closing and
the attorney's certification are the affidavit's own (affidavit_wording.py).

Nothing here calculates. build_affidavit_docx_checked compares the result with the claim of the same
SSOT; a difference is a bug in the program, and the export endpoint refuses the document.
"""

from __future__ import annotations

import copy
import difflib
import io
import logging
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from datetime import date

from . import affidavit_wording as A
from . import affidavit_rewording, claim_defendants, claim_voice
from .claim_docx import (MONTHS_HE, RIGHT_LABELS, Builder, _add_highlight, _load, _mark_like_text,
                         _numbering_id, _order_rpr, bold_rpr, clone_para, doc_paragraphs,
                         emphasize_appendix_refs, fix_style, highlight_placeholders, para_text, ptext, ptext_all, q,
                         replace_span, runs, tidy_punctuation, underline_rpr)
from .claim_grammar import _compile, _rewrite_para, apply_gender
from .claim_rewording import WordingError, gender_of, reword_tree
from .claim_wording_template import DROPPED
from .excel_appendix import MTSH_REPORT, NET_GROSS, PAYSLIPS, hebrew_letter

logger = logging.getLogger(__name__)
_HE = "א-ת"
# the claim's third person left in an affidavit's sentence: it has no affidavit version yet
THIRD_PERSON = re.compile(rf"(?<![{_HE}])(?:[ושלמבכה]{{0,3}}תובעת?|(?:[ושמבלכ]|כש|לפי)?(?:שכרו|עבודתו|ותקו|תביעתו|זכויותיו|"
                          rf"עבורו|ביתו|משרתו|פיטוריו|התפטרותו|העסקתו|חשבונו|תחשיבו))(?![{_HE}])")
ANNEX = re.compile(rf"(נספח |מסומן (?:באות )?)([{_HE}](?:['׳]|\"[{_HE}]))")
STYLE = (  # after the first person: the claim's style rules, for the affidavit's words
    (r"(?<![\d.,])1 שנות עבודתי", "שנת עבודתי"),
    (r"(?<=ביצעתי )([\d,]+) יום(?= |\.|$)", r"\1 ימי עבודה"),
    (r"כאמור(?: לעיל)?(?=,? )", "כמפורט לעיל"),
    (r"המצורף לכתב התביעה", "המצורף לתצהיר"),
    (r"\(בניגוד לנרשם בתלוש השכר\) ", ""),
)

CLAIM_CHANGED = 'בכתב התביעה תוקן הנוסח: "{old}" ← "{new}"'

KEEP_WITH_NEXT = (A.LAST_ITEM, A.IN_WITNESS, A.CERTIFICATION)


@dataclass
class Options:
    """What is chosen at each export and not kept in the case (affidavit SKILL §1)."""
    document: str = "main"            # main | discovery
    verification: str = "physical"    # physical | remote
    signed_on: date | None = None     # None = a blank line
    language: str = "arabic"          # arabic | hebrew
    in_israel: bool = True            # remote only
    lawyer: dict = field(default_factory=dict)  # {"name", "license"} from the office settings


def parse_options(raw: dict | None, ssot: dict, office: dict) -> Options:
    """The choices of the export window. A language not chosen there is the form's
    (claim_document); the attorney is one of the office's (office.json), never typed in the code."""
    raw = raw if isinstance(raw, dict) else {}
    cd = (ssot.get("input") or {}).get("claim_document") or {}

    def one_of(key: str, allowed: tuple[str, ...], default: str | None) -> str:
        v = raw.get(key) or default
        if v not in allowed:
            raise ValueError({"language": "לא נבחרה שפת העובד"}.get(key, f"בחירה לא תקינה: {key}"))
        return v
    in_israel = raw.get("in_israel") if isinstance(raw.get("in_israel"), bool) else None
    verification = one_of("verification", ("physical", "remote"), "physical")
    if verification == "remote" and in_israel is None:
        raise ValueError("לא נבחר אם העובד יימצא בישראל בזמן החתימה")
    lawyers = office.get("lawyers") or []
    lawyer = next((x for x in lawyers if x.get("name") == raw.get("lawyer")), lawyers[0] if lawyers else {})
    return Options(
        document=one_of("document", ("main", "discovery"), "main"), verification=verification,
        signed_on=date.fromisoformat(raw["signed_on"]) if raw.get("signed_on") else None,
        language=one_of("language", ("arabic", "hebrew"), cd.get("deponent_language")),
        in_israel=bool(in_israel), lawyer=lawyer)


class _ClaimSide(Builder):
    """The claim of the same calculation, keeping hold of the paragraphs it shares with the affidavit."""

    def compose(self) -> list:
        parties = super().compose()
        self.shared = list(self.doc.root.iter(q("p")))
        return parties


class AffidavitBuilder(_ClaimSide):
    def __init__(self, ssot: dict, opts: Options):
        super().__init__(ssot)
        self.o = opts
        self.gender = "female" if self.c.cd.get("plaintiff_gender") == "female" else "male"
        self.free: set[int] = set()  # the user's own text: in the third person, wholly yellow
        self.yellow: list[ET.Element] = []

    # ---------- the user's free text ----------
    def _mark_new(self, step, *args) -> None:
        before = {id(b) for b in self.doc.blocks}
        step(*args)
        self.free |= {id(b) for b in self.doc.blocks if id(b) not in before}

    def fact_text(self, label: str, value: str | None) -> None:
        self._mark_new(super().fact_text, label, value)

    def hours_version(self) -> None:
        self._mark_new(super().hours_version)

    # ---------- paragraphs ----------
    def para(self, text: str, level: int | None = None, bold: dict[str, str] | None = None, *, rpr=None,
             center: bool = False) -> ET.Element:
        """text with {slots}: a slot in `bold` is written bold."""
        rpr = rpr if rpr is not None else self.rpr_body
        segs = [(bold[s[1:-1]], bold_rpr(rpr)) if s[1:-1] in (bold or {}) and s.startswith("{") else (s, rpr)
                for s in re.split(r"(\{\w+\})", text) if s]
        p = clone_para(self.proto_item, segs)
        ppr = p.find(q("pPr"))
        for el in list(ppr):
            if el.tag in (q("numPr"), q("ind"), q("jc"), q("spacing"), q("pStyle"), q("tabs")):
                ppr.remove(el)
        if level is not None:
            np_ = ET.Element(q("numPr"))
            ET.SubElement(np_, q("ilvl")).set(q("val"), str(level))
            ET.SubElement(np_, q("numId")).set(q("val"), self.num_id)
            ppr.insert(0, np_)
        _put(ppr, "jc", {"val": "center" if center else "both"})
        return p

    def topic(self, text: str, level: int = 0) -> ET.Element:
        p = self.para(f"[להשלמה: {text}]", level)
        self.yellow.append(p)
        return p

    # ---------- the document ----------
    def build(self) -> bytes:
        claim_voice.start()
        parties = self.compose()
        self.fit_wording()
        self.num_id = _numbering_id(self.doc.blocks) or "1"
        self.number_termination()
        self.number_causes()
        body = self.testimony() if self.o.document == "main" else self.disclosure()
        dd = self.doc
        # the office's address is the one on the claim's first page
        self.office_address = next((m.group(1) for p in doc_paragraphs(dd.root)
                                    if (m := re.match(r"מרח' (.+)", para_text(p).strip()))), None)
        for b in dd.blocks:
            if b.tag != q("sectPr"):
                dd.remove(b)
        for i, b in enumerate(body):
            dd.body.insert(i, b)
        self.first_person(body)
        fix_style(dd.root, self.c.termination == "fired")
        self.restyle(body)
        tidy_punctuation(dd.root)
        apply_gender(dd.root, False, not parties[0].female, defendants_plural=len(parties) > 1,
                     defendants_female=all(x.female for x in parties))
        topic = _compile([(a, forms[0 if len(parties) == 1 else 1 if any(not x.female for x in parties) else 2])
                          for a, *forms in A.TOPIC_WORDS]) if len(parties) > 1 or not parties[0].female else []
        for p in self.yellow:
            _rewrite_para(p, topic, scoped=False)
        if self.gender == "female":
            rules = _compile(A.FEMALE)
            for b in body:
                for p in b.iter(q("p")):
                    _rewrite_para(p, rules, scoped=False)
        claim_defendants.unprotect(dd.root)
        self.renumber_annexes()
        self.leftovers(body)
        self.body_text = [para_text(p) for p in doc_paragraphs(dd.root)]  # before the affidavit's own parts
        front, end = self.opening(), self.closing()
        for i, b in enumerate(front):
            dd.body.insert(i, b)
        sect = dd.body.find(q("sectPr"))
        at = list(dd.body).index(sect) if sect is not None else len(dd.body)
        for i, b in enumerate(end):
            dd.body.insert(at + i, b)
        self.layout()
        emphasize_appendix_refs(dd.root)
        highlight_placeholders(dd.root)
        for p in self.yellow:
            for r in runs(p):
                _add_highlight(r)
        return self.package(numbering=_indents)

    def reword(self, wording: dict) -> tuple[bytes, int]:
        """The built affidavit with the manager's changes to the claim (affidavit_rewording.py), and how
        many paragraphs are left for the lawyer: yellow, with a note."""
        side = _ClaimSide(self.c.s)
        side.build()
        before = [ptext(p) for p in side.shared]
        reword_tree(side.doc.root, wording, gender_of(self.c.inp))
        mine = {id(p) for p in self.doc.root.iter(q("p"))}
        if len(before) != len(self.shared):
            raise WordingError("פסקאות התצהיר אינן תואמות לכתב התביעה")
        left = 0
        for p, was, twin in zip(self.shared, before, side.shared):
            now = ptext(twin)
            if id(p) not in mine or was == now or id(p) in self.free:
                continue
            note = affidavit_rewording.carry(p, was, now)
            if note is None:
                continue
            left += 1
            text = CLAIM_CHANGED.format(old=note[0], new=note[1])
            p.append(clone_para(p, [(f" [להשלמה: {text}]", self.rpr_body)]).find(q("r")))
            for r in runs(p):
                _add_highlight(r)
        return self.package(numbering=_indents), left

    def testimony(self) -> list[ET.Element]:
        """The claim's facts and causes, without the parties, the law and the remedies (SKILL §4.4)."""
        dd = self.doc
        blocks = [b for b in dd.blocks if b.tag != q("sectPr")]

        def at(prefix: str) -> int:
            b = dd.starts(prefix)
            return blocks.index(b) if b is not None else len(blocks)
        born, conditions, end, law, causes, remedies = map(at, (
            "התובע, יליד", "תנאי עבודה:", "הפסקת העבודה", "המסגרת הנורמטיבית", "העילות:", "סעדים כספיים"))
        facts = blocks[born:conditions]
        wage = blocks[law:causes]  # the industry's minimum wage stands in the claim beside the law
        k = next((i for i, b in enumerate(wage) if ptext(b).strip().startswith("שכר מינימום")), len(wage))
        t = next((i for i, b in enumerate(wage) if i > k and b.tag == q("tbl")), k - 1)
        out = facts + [self.topic(x) for x in A.TOPICS_EMPLOYMENT] + blocks[conditions:end] + wage[k:t + 1] \
            + [self.topic(x) for x in A.TOPICS_CONDITIONS] + blocks[end:law] + blocks[causes + 1:remedies] + [self.topic(A.MORE_ANNEXES)]
        keep = []
        for b in out:
            text = ptext(b).strip() if b.tag == q("p") else "-"
            if text and not text.startswith(DROPPED):
                keep.append(b)
        for b in facts:  # the employment sentence continues the item before it in the claim
            if b.tag == q("p") and b.find(f"{q('pPr')}/{q('numPr')}") is None:
                self._numbered(b, 0)
        return [b for b in keep if b.tag != q("p") or not self._empty_heading(b, keep)]

    @staticmethod
    def _empty_heading(b: ET.Element, blocks: list[ET.Element]) -> bool:
        """"תנאי עבודה:" with nothing under it."""
        i = blocks.index(b)
        return ptext(b).strip() == "תנאי עבודה:" and i + 1 < len(blocks) and \
            ptext(blocks[i + 1]).strip().startswith("הפסקת העבודה")

    def _numbered(self, p: ET.Element, level: int) -> None:
        ppr = p.find(q("pPr"))
        if ppr is None:
            ppr = ET.Element(q("pPr"))
            p.insert(0, ppr)
        for tag in ("ind", "tabs"):
            for el in ppr.findall(q(tag)):
                ppr.remove(el)
        np_ = ET.Element(q("numPr"))
        ET.SubElement(np_, q("ilvl")).set(q("val"), str(level))
        ET.SubElement(np_, q("numId")).set(q("val"), self.num_id)
        ppr.insert(1 if ppr.find(q("pStyle")) is not None else 0, np_)

    def disclosure(self) -> list[ET.Element]:
        D = A.DISCOVERY
        names = {**{rid: f"תחשיב {label}" for rid, (_, label) in RIGHT_LABELS.items()},
                 NET_GROSS: "תחשיב גילום השכר נטו לברוטו", PAYSLIPS: "תלושי השכר שלי",
                 MTSH_REPORT: "ריכוז נתוני השתכרות שנתיים"}
        out = [self.para(D["have"], 0)]
        out += [self.para(f'{names.get(rid, rid)} – מצ"ב ומסומן באות {letter}.', 1) for rid, letter in self.c.letters.items()]
        out += [self.para(f"{A.MEDIA_FILES}.", 1), self.topic(A.MORE_DOCUMENTS[len("[להשלמה: "):-1], 1)]
        had = self.para(D["had"], 0)
        out += [had, self.para(D["theirs"], 0)]
        if self.c.payslips == "none":
            out.append(self.para(f"{A.THEIR_PAYSLIPS}.", 1))
        elif self.c.payslips == "fictitious":
            out.append(self.para(A.THEIR_FICTITIOUS, 1))
        if self.c.cd.get("no_employment_notice") is True:
            out.append(self.para(f"{A.THEIR_CONTRACT}.", 1))
        out += [self.para(A.THEIR_MORE, 1), self.para(D["object"][self.gender], 0), self.para(D["none"], 0)]
        return out

    # ---------- the first person ----------
    def first_person(self, body: list[ET.Element]) -> None:
        """Every noted sentence → its affidavit version (claim_voice.pairs, the longest first).
        A match is never read again, so a sentence takes one version only."""
        def whole(a: str) -> re.Pattern:  # never inside a word
            return re.compile((rf"(?<![{_HE}])" if a[0].isalpha() else "") + re.escape(a)
                              + (rf"(?![{_HE}])" if a[-1].isalpha() else ""))
        table = [(whole(a), b) for a, b in claim_voice.pairs() if a and a != b]
        for b in body:
            for p in b.iter(q("p")):
                text = ptext_all(p)
                hits: list[tuple[int, int, str]] = []
                for rx, new in table:
                    for m in rx.finditer(text):
                        if all(m.end() <= s or m.start() >= e for s, e, _ in hits):
                            hits.append((m.start(), m.end(), new))
                for s, e, new in sorted(hits, reverse=True):
                    _reword(p, s, e, text[s:e], new)

    def restyle(self, body: list[ET.Element]) -> None:
        fired = self.c.termination == "fired"
        rules = STYLE if fired else (*STYLE, (r"עד לפיטוריי", "עד לסיום עבודתי"),
                                     (r"פוטרתי מעבודתי", "התפטרתי מעבודתי"))
        for b in body:
            for p in b.iter(q("p")):
                for pat, new in rules:
                    for m in list(re.finditer(pat, ptext_all(p)))[::-1]:
                        replace_span(p, m.start(), m.end(), m.expand(new))

    def renumber_annexes(self) -> None:
        """The annex letters run in the order the affidavit cites them (SKILL §6)."""
        new: dict[str, str] = {}
        for p in doc_paragraphs(self.doc.root):
            for m in ANNEX.finditer(ptext_all(p)):
                new.setdefault(m.group(2), hebrew_letter(len(new) + 1))
        for p in doc_paragraphs(self.doc.root):
            for m in list(ANNEX.finditer(ptext_all(p)))[::-1]:
                replace_span(p, m.start(2), m.end(2), new[m.group(2)])

    def leftovers(self, body: list[ET.Element]) -> None:
        """The user's own text, and a sentence with no affidavit version: wholly yellow, with a note."""
        self.unvoiced = []
        for b in body:
            if b.tag != q("p"):
                continue
            free = id(b) in self.free
            if not free and not THIRD_PERSON.search(ptext(b)):
                continue
            if not free:
                self.unvoiced.append(ptext(b))
            if "[" in ptext(b) and THIRD_PERSON.search(ptext(b)) is None and not free:
                continue
            b.append(clone_para(b, [(f" {A.FREE_TEXT_NOTE}", self.rpr_body)]).find(q("r")))
            self.yellow.append(b)

    # ---------- the affidavit's own parts ----------
    def opening(self) -> list[ET.Element]:
        o, g = self.o, self.gender
        pd = self.c.inp.get("personal_details") or {}
        self.name = " ".join(x for x in (pd.get("first_name"), pd.get("last_name")) if x) or "[שם התובע]"
        self.id_number = pd.get("id_number") or "[ת.ז התובע]"
        who = {"name": self.name, "id": self.id_number}
        case = self.c.cd.get("case_number") or "[להשלמה: מס' תיק]"
        title = self.para(A.TITLES[o.document], rpr=_sized(bold_rpr(underline_rpr(self.rpr_body)), 28), center=True)
        purpose = self.para(A.PURPOSE[g].replace("{title}", A.TITLES[o.document]), 0,
                            {"case": f'סע"ש {case}', "file": "התיק"})
        for r in runs(purpose):
            if case in (r.findtext(q("t")) or ""):
                r.find(q("rPr")).append(ET.Element(q("u"), {q("val"): "single"}))
                _order_rpr(r.find(q("rPr")))
        out = [title, self.para(A.OPENING[g], None, who), purpose, self.para(A.HOW_TAKEN[o.language][g], 0)]
        if o.document == "main":
            out.append(self.para(A.NOT_VERSED[g], 0))
        return out

    def closing(self) -> list[ET.Element]:
        o, g = self.o, self.gender
        name = o.lawyer.get("name") or "[להשלמה: שם עורך הדין]"
        day = o.signed_on
        slots = {
            "date": f"{day:%d.%m.%Y}" if day else A.BLANK_DATE, "lawyer": name,
            "day": str(day.day) if day else "____", "month": MONTHS_HE[day.month - 1] if day else "________",
            "year": str(day.year) if day else "______", "hour": "[להשלמה: שעה]",
            "license": o.lawyer.get("license") or "[להשלמה: מספר רישיון]",
            "address": self.office_address or "[להשלמה: כתובת המשרד]",
        }
        text = A.PHYSICAL if o.verification == "physical" else A.REMOTE_IN_ISRAEL if o.in_israel else A.REMOTE_ABROAD
        cert = text[g]
        for k, v in slots.items():
            cert = cert.replace("{" + k + "}", v)
        head = self.para(A.CERTIFICATION, rpr=bold_rpr(underline_rpr(self.rpr_body)), center=True)
        signer = f'{name}, עו"ד'
        return [
            self.para(A.LAST_ITEM, 0), self.para(A.IN_WITNESS),
            self.sign_table([(slots["date"] if day else A.SIGNATURE_LINE, "תאריך"), None,
                             (A.SIGNATURE_LINE, self.name)]),
            self.para(""), head, self.para(cert, None, {"name": self.name, "id": self.id_number}), self.para(""),
            self.sign_table([None, None, (A.SIGNATURE_LINE, signer)]),
        ]

    def sign_table(self, cells: list[tuple[str, str] | None]) -> ET.Element:
        """The office's signature table: three columns, a line above what it is for (bold)."""
        tbl = ET.Element(q("tbl"))
        pr = ET.SubElement(tbl, q("tblPr"))
        ET.SubElement(pr, q("bidiVisual"))
        ET.SubElement(pr, q("tblW"), {q("w"): "0", q("type"): "auto"})
        ET.SubElement(pr, q("tblLayout"), {q("type"): "fixed"})
        grid = ET.SubElement(tbl, q("tblGrid"))
        for _ in cells:
            ET.SubElement(grid, q("gridCol"), {q("w"): "2768"})
        for row in (0, 1):
            tr = ET.SubElement(tbl, q("tr"))
            ET.SubElement(ET.SubElement(tr, q("trPr")), q("cantSplit"))
            for cell in cells:
                tc = ET.SubElement(tr, q("tc"))
                ET.SubElement(ET.SubElement(tc, q("tcPr")), q("tcW"), {q("w"): "2768", q("type"): "dxa"})
                rpr = bold_rpr(self.rpr_body) if row else self.rpr_body
                p = self.para(cell[row] if cell else "", rpr=rpr, center=True)
                if row == 0:  # the line never parts from the name under it
                    _keep_next(p.find(q("pPr")))
                tc.append(p)
        return tbl

    # ---------- layout: the office's affidavit (user, 22.12.2026) ----------
    def layout(self) -> None:
        """1.5 lines; a numbered item 6 pt after the one before, a heading 6 pt on both sides at 14 pt;
        every item starts at its level's own indent."""
        for b in self.doc.body.iter(q("p")):
            ppr = b.find(q("pPr"))
            if ppr is None:
                ppr = ET.Element(q("pPr"))
                b.insert(0, ppr)
            lv = ppr.find(f"{q('numPr')}/{q('ilvl')}")
            level = lv.get(q("val")) if lv is not None else None
            text = ptext(b).strip()
            head = _is_head(b) and len(text) <= 80 and level in (None, "0") and text not in (A.CERTIFICATION, A.LAST_ITEM)
            _put(ppr, "spacing", {"before": "120" if head or level == "0" else "0", "after": "120" if head else "0",
                                  "line": "360", "lineRule": "auto"})
            if head or text in KEEP_WITH_NEXT:
                _keep_next(ppr)
            if level in ("0", "1"):
                for el in ppr.findall(q("ind")) + ppr.findall(q("tabs")):
                    ppr.remove(el)
            if head:
                for tag in ("ind", "tabs"):
                    for el in ppr.findall(q(tag)):
                        ppr.remove(el)
                for r in runs(b):
                    for br in r.findall(q("br")):  # the claim's blank line before a chapter
                        r.remove(br)
                    rpr = r.find(q("rPr"))
                    if rpr is not None:
                        new = _sized(rpr, 28)
                        i = list(r).index(rpr)
                        r.remove(rpr)
                        r.insert(i, new)
                if level == "0":
                    _mark_like_text(b)
        sect = self.doc.body.find(q("sectPr"))
        mar = sect.find(q("pgMar")) if sect is not None else None
        if mar is not None:
            mar.set(q("left"), "1797")
            mar.set(q("right"), "1797")


def _is_head(p: ET.Element) -> bool:
    rs = [r for r in runs(p) if (r.findtext(q("t")) or "").strip()]
    return bool(rs) and all(r.find(f"{q('rPr')}/{q('b')}") is not None and r.find(f"{q('rPr')}/{q('u')}") is not None
                            for r in rs[:1])


_PPR_AFTER = {"spacing": ("ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc"),
              "jc": ()}
_PPR_TAIL = ("textDirection", "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr",
             "pPrChange")


def _put(ppr: ET.Element, tag: str, attrs: dict[str, str]) -> None:
    """Set a paragraph property, in the schema's place."""
    for el in ppr.findall(q(tag)):
        ppr.remove(el)
    later = {q(t) for t in (*_PPR_AFTER[tag], *_PPR_TAIL)}
    i = next((k for k, el in enumerate(ppr) if el.tag in later), len(ppr))
    ppr.insert(i, ET.Element(q(tag), {q(k): v for k, v in attrs.items()}))


def _keep_next(ppr: ET.Element) -> None:
    """On the page of the paragraph after it: a heading, the signature."""
    if ppr.find(q("keepNext")) is None:
        ppr.insert(1 if ppr.find(q("pStyle")) is not None else 0, ET.Element(q("keepNext")))


def _sized(rpr: ET.Element, half_points: int) -> ET.Element:
    rpr = copy.deepcopy(rpr)
    for tag in ("sz", "szCs"):
        for el in rpr.findall(q(tag)):
            rpr.remove(el)
        ET.SubElement(rpr, q(tag)).set(q("val"), str(half_points))
    _order_rpr(rpr)
    return rpr


def _indents(data: bytes) -> bytes:
    """The office affidavit's first level: the number at the margin line, the text at 0.75 inch."""
    xml = data.decode("utf-8")
    m = re.search(r'<w:num w:numId="1"[^>]*>\s*<w:abstractNumId w:val="(\d+)"', xml)
    a = m and re.search(r'<w:abstractNum [^>]*w:abstractNumId="' + m.group(1) + r'".*?</w:abstractNum>', xml, re.S)
    if not a:
        return data

    def lvl(x: re.Match) -> str:
        return re.sub(r'<w:tabs>.*?</w:tabs>', "", re.sub(
            r"<w:ind [^>]*/>", '<w:ind w:left="1080" w:hanging="720"/>', x.group(0), count=1), count=1, flags=re.S)
    new = re.sub(r'<w:lvl w:ilvl="0".*?</w:lvl>', lvl, a.group(0), count=1, flags=re.S)
    return (xml[:a.start()] + new + xml[a.end():]).encode("utf-8")


_WORDS = re.compile(r"\s+|[^\s]+")


def _reword(p: ET.Element, start: int, end: int, old: str, new: str) -> None:
    """old → new word by word: the words the two versions share stay in their own runs, so a bold
    amount stays bold."""
    a, b = _WORDS.findall(old), _WORDS.findall(new)
    at = [0]
    for w in a:
        at.append(at[-1] + len(w))
    ops = [o for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if o[0] != "equal"]
    for _, i1, i2, j1, j2 in reversed(ops):
        text = "".join(b[j1:j2])
        if i1 == i2:  # an addition joins the word beside it, to take its formatting
            if i1 > 0:
                i1, text = i1 - 1, a[i1 - 1] + text
            else:
                i2, text = i2 + 1, text + a[i2]
        replace_span(p, start + at[i1], start + at[i2], text)


# =============================================================================
# Self-check
# =============================================================================
_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?%?")


def _numbers(lines: list[str]) -> set[str]:
    return {n.rstrip(",") for x in lines for n in _NUMBER.findall(x)}


def build_affidavit_docx_checked(ssot: dict, opts: Options) -> tuple[bytes, list[str]]:
    data, problems, _ = build_affidavit_in_wording(ssot, opts, None)
    return data, problems


def build_affidavit_in_wording(ssot: dict, opts: Options, wording: dict | None) -> tuple[bytes, list[str], int | None]:
    """The affidavit, and what does not agree with the claim of the same calculation: the claim's own
    check (claim_check.py), every calculation line of the affidavit, and every figure in it, which must
    stand in the claim too. A problem is a bug in the program (SKILL §0.6).
    wording: the manager's, put on last, on the checked document. The third answer: the paragraphs left for
    the lawyer; None = the wording could not be put, and the affidavit is in the program's own."""
    from .claim_check import check_lines
    from .claim_docx import build_claim_docx_checked
    b = AffidavitBuilder(ssot, opts)
    data = b.build()
    try:
        claim, problems = build_claim_docx_checked(ssot)
        if opts.document == "main":
            with zipfile.ZipFile(io.BytesIO(claim)) as z:
                root, _ = _load(z.read("word/document.xml").decode("utf-8"))
            lines = [para_text(p) for p in doc_paragraphs(root)]
            problems += [f.message for f in check_lines(b.body_text)]
            problems += [f"המספר {n} בתצהיר אינו בכתב התביעה" for n in sorted(_numbers(b.body_text) - _numbers(lines))]
    except Exception as e:  # a check that did not finish is not a passed check
        return data, [f"הבדיקה העצמית לא הושלמה: {e}"], 0
    if wording is None or problems or opts.document != "main":
        return data, problems, 0
    try:
        reworded, left = b.reword(wording)
        return reworded, problems, left
    except Exception:
        logger.exception("the office's wording was not applied to the affidavit")
        return data, problems, None
