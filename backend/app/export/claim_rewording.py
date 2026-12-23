"""The manager's wording of the statement of claim, put on the finished document.

The manager edits and approves the claim's sentences in "עורך הנוסחים" and loads the file in the
settings (claim-export/SKILL.md, "עורך הנוסחים"). This module is the last step of the claim's export:
it reads the finished Word file and the wording file, and replaces words and emphasis only.

What it never does: it does not see the calculation, and it does not change a figure. A sentence of the
wording file holds [placeholders] where the case's own data stands; the data already printed in the
document is kept where it is. After the replacement every paragraph must hold exactly the figures it held
before, or the export fails (WordingError) and the caller delivers the document in the program's wording.
Not touched: calculation lines, quotations of the law, sentences that state the law (is_law) and the
normative framework: legal text is changed only after it was verified. The affidavit takes the same
changes from the claim's paragraphs (affidavit_rewording.py).

Two steps per paragraph:
1. a sentence of the file: the paragraph matches the sentence's original wording → the new wording;
2. otherwise the phrases the manager changed ("f" → "t"), so one change reaches every variation.
Both are first agreed with the parties' gender by the claim's own rules (claim_grammar.py).
"""

from __future__ import annotations

import copy
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from functools import lru_cache

from .claim_docx import TEMPLATE_PATH, _dump, _load, _order_rpr, para_text, q, replace_span
from .claim_grammar import apply_gender
from .claim_wording_template import DROPPED

FIELD = re.compile(r"\[[^\[\]]*\]")
TOKEN = re.compile(r"(?:\[[^\[\]]*\]|\S)+")
NUMBER = re.compile(r"\d+(?:[.,:/]\d+)*")

LAW = "המסגרת הנורמטיבית"
BOLD, UNDERLINE = 1, 2


class WordingError(Exception):
    """The wording cannot be put on this document."""


@dataclass
class Report:
    sentences: int = 0   # paragraphs that took a sentence of the file
    phrases: int = 0     # paragraphs that took a phrase


# ---------------------------------------------------------------------- words
def words(text: str) -> list[str]:
    return TOKEN.findall(text)


def fields(text: str) -> list[str]:
    return FIELD.findall(text)


def numbers(text: str) -> list[str]:
    return NUMBER.findall(text)


def fixed_numbers(text: str) -> list[str]:
    """The figures written in the sentence itself (a law's section, a statutory rate)."""
    return sorted(numbers(FIELD.sub(" ", text)))


def is_calculation(text: str) -> bool:
    """A line of figures: "X * Y = Z ₪", a total, a line of the summary."""
    t = text.strip()
    if re.match(r'^(ו?ב?סה"כ:|ובסה"כ)', t) or re.match(r"^[^:]{2,60}: [\d,.]+ ₪[;.]$", t):
        return True
    return "₪" in t and " = " in t and len(re.sub(r"[\d,.]+", "", t)) < 110 and not t.startswith(("משכך", "לפיכך"))


def is_quotation(text: str) -> bool:
    return bool(re.match(r'^"?\(\d\)', text.strip()))


def is_law(text: str) -> bool:
    """A sentence of a cause that states the law itself. DROPPED: the law that does not enter an affidavit."""
    return text.strip().startswith((*DROPPED, "בצו ההרחבה לשנת", "בצו ההרחבה משנת"))


# the program's sentences as the editor shows them; tests/test_claim_sentences.py keeps the list true
SENTENCES = TEMPLATE_PATH.parent / "claim_sentences.json"


@lru_cache(maxsize=1)
def program_sentences() -> frozenset[str]:
    return frozenset(json.loads(SENTENCES.read_text(encoding="utf-8")))


def outdated(wording: dict) -> list[str]:
    """The manager's sentences that can no longer apply: the program's own sentence has changed since."""
    return [s["new"] for s in wording.get("sentences") or [] if not s.get("law") and s["old"] not in program_sentences()]


# ---------------------------------------------------------------------- one replacement
def _token_pattern(token: str) -> str:
    out, pos = "", 0
    for m in FIELD.finditer(token):
        out += re.escape(token[pos:m.start()]) + r"(.+?)"
        pos = m.end()
    return out + re.escape(token[pos:])


@dataclass
class Change:
    """old → new, both agreed with the parties' gender. Finds old in a text with real data and
    gives the smallest replacements, so everything between them (figures, fields) stays as it is."""
    old: str
    new: str
    whole: bool = True
    _rx: re.Pattern | None = None
    _pieces: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        a = words(self.old)
        # after a full stop or a colon the document may hold a line break, which is no character
        body = "".join(f"(?P<t{i}>{_token_pattern(w)})" + ("" if i == len(a) - 1 else r"\s*" if w[-1] in ".:" else r"\s+")
                       for i, w in enumerate(a))
        self._rx = re.compile(rf"\s*{body}\s*" if self.whole else rf"(?<!\S){body}(?!\S)", re.S)
        self._pieces = [p for p in ("".join(x.split()) for x in FIELD.split(self.old)) if p]

    def _may_match(self, text: str) -> bool:
        """The sentence's own words, in order: a cheap look before the full comparison."""
        flat, pos = "".join(text.split()), 0
        for piece in self._pieces:
            pos = flat.find(piece, pos)
            if pos < 0:
                return False
            pos += len(piece)
        return True

    def spans(self, text: str) -> list[tuple[int, int, str]] | None:
        """[(start, end, new text)], from the last to the first; None when old is not in the text."""
        if not self._may_match(text):
            return None
        m0 = self._rx.fullmatch(text) if self.whole else None
        found = ([m0] if m0 else []) if self.whole else list(self._rx.finditer(text))
        if not found:
            return None
        out: list[tuple[int, int, str]] = []
        a, b = words(self.old), words(self.new)
        for m in reversed(found):
            values = self._values(m, a)
            edits = []
            for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
                if op == "equal":
                    continue
                used: dict[str, int] = {}
                for w in b[:j1]:
                    for f in fields(w):
                        used[f] = used.get(f, 0) + 1
                new = " ".join(self._fill(w, values, used) for w in b[j1:j2])
                if op == "insert":
                    at = m.end(f"t{i1 - 1}") if i1 else m.start("t0")
                    edits.append((at, at, f" {new}" if i1 else f"{new} "))
                elif op == "delete":
                    lo, hi = m.start(f"t{i1}"), m.end(f"t{i2 - 1}")
                    if i2 < len(a):
                        hi = m.start(f"t{i2}")
                    elif i1:
                        lo = m.end(f"t{i1 - 1}")
                    edits.append((lo, hi, ""))
                else:
                    edits.append((m.start(f"t{i1}"), m.end(f"t{i2 - 1}"), new))
            out += reversed(edits)
        return out

    @staticmethod
    def _values(m: re.Match, a: list[str]) -> dict[str, list[str]]:
        """The case's data under each placeholder, in order."""
        out: dict[str, list[str]] = {}
        for i, w in enumerate(a):
            names = fields(w)
            if names:
                got = re.fullmatch(_token_pattern(w), m.group(f"t{i}"), re.S)
                for name, value in zip(names, got.groups() if got else ()):
                    out.setdefault(name, []).append(value)
        return out

    @staticmethod
    def _fill(token: str, values: dict[str, list[str]], used: dict[str, int]) -> str:
        def one(m: re.Match) -> str:
            k = used.get(m.group(0), 0)
            used[m.group(0)] = k + 1
            try:
                return values[m.group(0)][k]
            except (KeyError, IndexError):
                raise WordingError(f"אין ערך עבור {m.group(0)}") from None
        return FIELD.sub(one, token)


# ---------------------------------------------------------------------- the Word paragraph
def _insert(p: ET.Element, at: int, new: str) -> None:
    pos = 0
    for t in p.iter(q("t")):
        txt = t.text or ""
        if pos <= at <= pos + len(txt) and txt:
            t.text = txt[:at - pos] + new + txt[at - pos:]
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            return
        pos += len(txt)
    raise WordingError("אין מקום לנוסח בפסקה")


def replace_words(p: ET.Element, spans: list[tuple[int, int, str]]) -> None:
    """The replacements of a paragraph, from the last to the first."""
    before = para_text(p)
    for a, b, new in spans:
        if a == b:
            _insert(p, a, new)
        else:
            replace_span(p, a, b, new)
    if sorted(numbers(before)) != sorted(numbers(para_text(p))):
        raise WordingError("הנוסח משנה מספר בפסקה: " + before[:80])


def _restyle(r: ET.Element, style: int) -> None:
    rpr = r.find(q("rPr"))
    if rpr is None:
        rpr = ET.Element(q("rPr"))
        r.insert(0, rpr)
    for tag in ("b", "bCs", "u"):
        for el in rpr.findall(q(tag)):
            rpr.remove(el)
    if style & BOLD:
        rpr.extend([ET.Element(q("b")), ET.Element(q("bCs"))])
    if style & UNDERLINE:
        rpr.append(ET.Element(q("u"), {q("val"): "single"}))
    _order_rpr(rpr)


def emphasize(p: ET.Element, a: int, b: int, style: int) -> None:
    """Characters a..b in bold (1), underlined (2), both (3) or plain (0)."""
    parents = {c: x for x in p.iter() for c in x}
    pos = 0
    for r in list(p.iter(q("r"))):
        ts = r.findall(q("t"))
        text = "".join(t.text or "" for t in ts)
        st, en = pos, pos + len(text)
        pos = en
        if not text or en <= a or st >= b:
            continue
        lo, hi = max(a, st) - st, min(b, en) - st
        if lo == 0 and hi == len(text):
            _restyle(r, style)
            continue
        if len([k for k in r if k.tag != q("rPr")]) != 1:
            continue  # a run with a line break or a tab stays whole
        parent, i = parents[r], list(parents[r]).index(r)
        parent.remove(r)
        k = 0
        for x, y, on in ((0, lo, False), (lo, hi, True), (hi, len(text), False)):
            if x == y:
                continue
            part = copy.deepcopy(r)
            t = part.find(q("t"))
            t.text = text[x:y]
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            if on:
                _restyle(part, style)
            parent.insert(i + k, part)
            k += 1


def _emphasis_of(p: ET.Element, marks: list) -> None:
    """[first word, last word + 1, style] of the new sentence."""
    spots = [m.span() for m in re.finditer(r"\S+", para_text(p))]
    for a, b, style in marks:
        if 0 <= a < b <= len(spots):
            emphasize(p, spots[a][0], spots[b - 1][1], style)


# ---------------------------------------------------------------------- the document
def _headings(p: ET.Element) -> str | None:
    """The text of a heading (bold and underlined, short), else None."""
    text = para_text(p).strip()
    if not text or len(text) > 90 or "₪" in text or text.startswith("["):
        return None
    for r in p.iter(q("r")):
        if "".join(t.text or "" for t in r.findall(q("t"))).strip():
            rpr = r.find(q("rPr"))
            return text if rpr is not None and rpr.find(q("b")) is not None and rpr.find(q("u")) is not None else None
    return None


def _agree(texts: list[str], gender: dict) -> list[str]:
    root = ET.Element(q("body"))
    for text in texts:
        t = ET.SubElement(ET.SubElement(ET.SubElement(root, q("p")), q("r")), q("t"))
        t.text = text
    apply_gender(root, **gender)
    return [para_text(p) for p in root.iter(q("p"))]


def gender_of(inp: dict) -> dict:
    """The arguments the claim's own gender pass was run with (claim_docx.Builder.build)."""
    from .claim_defendants import defendants
    parties = defendants(inp)
    return {"plaintiff_female": (inp.get("claim_document") or {}).get("plaintiff_gender") == "female",
            "defendant_male": not parties[0].female, "defendants_plural": len(parties) > 1,
            "defendants_female": all(x.female for x in parties)}


def _literal(change: Change) -> int:
    return sum(len(x) for x in change._pieces)


def reword_tree(root: ET.Element, wording: dict, gender: dict) -> Report:
    """The claim's document, in place. wording: wording_store.clean()."""
    sentences = [s for s in wording.get("sentences") or [] if not s.get("law")]
    phrases, styles = wording.get("phrases") or [], wording.get("emphasis") or []
    agreed = iter(_agree([x for s in sentences for x in (s["old"], s["new"])]
                         + [x for r in phrases for x in (r["f"], r["t"])] + [s["p"] for s in styles], gender))
    exact = sorted(((Change(next(agreed), next(agreed)), s) for s in sentences), key=lambda x: -_literal(x[0]))
    loose = [Change(next(agreed), next(agreed), whole=False) for _ in phrases]
    marked = [(Change(p := next(agreed), p, whole=False), s["v"]) for s in styles]

    everything = [para_text(p) for p in root.iter(q("p"))]
    report, chapter, started = Report(), "", False
    in_table = {p for t in root.iter(q("tbl")) for p in t.iter(q("p"))}
    for p in list(root.iter(q("p"))):
        text = para_text(p)
        if not text.strip() or p in in_table or any(x is not p for x in p.iter(q("p"))):
            continue
        if text.strip() == "כתב תביעה":
            started = True
            continue
        if not started and not text.strip().startswith("מהות התביעה"):
            continue
        head = _headings(p)
        if head:
            chapter = head.rstrip(":").strip()
        if is_calculation(text) or is_quotation(text) or is_law(text) or (chapter.startswith(LAW) and not head):
            continue
        for change, s in exact:
            if s.get("chapter") and head is None and not chapter.startswith(tuple(s["chapter"])):
                continue
            spans = change.spans(text)
            if spans is not None:
                replace_words(p, spans)
                _emphasis_of(p, s.get("marks") or [])
                report.sentences += 1
                break
        else:
            hit = False
            for change in loose:
                spans = change.spans(para_text(p))
                if spans:
                    replace_words(p, spans)
                    hit = True
            for change, style in marked:
                for m in change._rx.finditer(para_text(p)):
                    emphasize(p, m.start(), m.end(), style)
                    hit = True
            report.phrases += hit
    after = [para_text(p) for p in root.iter(q("p"))]
    if [sorted(numbers(t)) for t in everything] != [sorted(numbers(t)) for t in after]:
        raise WordingError("המספרים במסמך השתנו")
    return report


def reword(content: bytes, wording: dict, gender: dict) -> tuple[bytes, Report]:
    """The claim's Word file in the manager's wording."""
    from .claim_design import apply_design

    zin = zipfile.ZipFile(io.BytesIO(content))
    root, root_tag = _load(zin.read("word/document.xml").decode("utf-8"))
    report = reword_tree(root, wording, gender)
    apply_design(root, wording.get("design") or {}, _headings)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            zout.writestr(item, _dump(root, root_tag) if item.filename == "word/document.xml" else zin.read(item.filename))
    return out.getvalue(), report
