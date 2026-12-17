"""Joint statement of claim (כתב תביעה משותף) for several plaintiffs of one matter (תיק).

Each plaintiff keeps their own calculation and their own approved singular wording. The
document is put together from each plaintiff's own claim (Builder.compose), cut into parts:

  shared, in the plural, once:
    header (every plaintiff, numbered; the total of all), representation item,
    the defendants' roles (several defendants), the normative framework
  a chapter per plaintiff ("התובע 1 – <name>"), in the singular:
    the plaintiff's facts, causes of action and own list of remedies
  shared, once:
    personal causes against a shareholder/manager (several defendants), the remedies of
    all plaintiffs with the grand total, the closing requests and signature

In a chapter "התובע" is a defined term: 'התובע 2 (להלן בפרק זה: "התובע")'. In the shared
parts every sentence that speaks of the plaintiff is written for "התובעים" here, by hand,
not by a word-by-word plural pass (the 9.12 attempt, rejected by the user).
"""

from __future__ import annotations

import copy
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from . import claim_defendants
from .claim_docx import (
    Builder,
    RIGHT_LABELS,
    W14_NS,
    _strip_ids,
    clone_para,
    first_rpr,
    highlight_placeholders,
    make_run,
    money,
    ptext,
    q,
    replace_text_in_para,
    runs,
)


@dataclass
class Plaintiff:
    n: int
    name: str
    id_number: str | None
    female: bool

    @property
    def word(self) -> str:
        return "התובעת" if self.female else "התובע"

    @property
    def ref(self) -> str:
        """"התובע 1" / "התובעת 2"."""
        return f"{self.word} {self.n}"


def plaintiffs_word(ps: list[Plaintiff]) -> str:
    """"התובעים", or "התובעות" when every plaintiff is a woman."""
    return "התובעות" if all(p.female for p in ps) else "התובעים"


def each_of(ps: list[Plaintiff]) -> str:
    """"כל אחד מהתובעים" / "כל אחת מהתובעות"."""
    return "כל אחת מהתובעות" if all(p.female for p in ps) else "כל אחד מהתובעים"


# =============================================================================
# Cutting a plaintiff's document into parts
# =============================================================================
def _starts(blocks: list[ET.Element], prefix: str, start: int = 0) -> int | None:
    for i in range(start, len(blocks)):
        b = blocks[i]
        if b.tag == q("p") and ptext(b).strip().startswith(prefix):
            return i
    return None


@dataclass
class Parts:
    head: list[ET.Element]        # header up to and including the title "כתב תביעה"
    representation: ET.Element | None
    facts: list[ET.Element]       # from the birth item up to the framework
    framework: list[ET.Element]   # "המסגרת הנורמטיבית:" and its items
    causes: list[ET.Element]      # "העילות:" up to "סעדים כספיים:"
    remedies: list[ET.Element]    # "סך חובותיה..." up to and including 'ובסה"כ'
    remedies_heading: ET.Element | None
    closing: list[ET.Element]     # after 'ובסה"כ' to the end (incl. sectPr)


def cut(b: Builder) -> Parts:
    blocks = b.doc.blocks
    title = next(i for i, x in enumerate(blocks) if x.tag == q("p") and ptext(x).strip() == "כתב תביעה")
    rep = _starts(blocks, "התובע יהא מיוצג", title) or _starts(blocks, "התובעת תהא מיוצגת", title)
    birth = rep + 1 if rep is not None else title + 1
    fw = _starts(blocks, "המסגרת הנורמטיבית", birth)
    causes = _starts(blocks, "העילות:", birth)
    rem_h = _starts(blocks, "סעדים כספיים", causes)
    rem = _starts(blocks, "סך חובות", rem_h)
    total = _starts(blocks, 'ובסה"כ', rem)
    fw_end = causes
    facts_end = fw if fw is not None else causes
    return Parts(
        head=blocks[: title + 1],
        representation=blocks[rep] if rep is not None else None,
        facts=blocks[birth:facts_end],
        framework=blocks[fw:fw_end] if fw is not None else [],
        causes=blocks[causes:rem_h],
        remedies=blocks[rem: total + 1],
        remedies_heading=blocks[rem_h],
        closing=blocks[total + 1:],
    )


# =============================================================================
# Item numbers: references inside a chapter ("כמפורט בסעיף 7 לעיל") follow the joint
# document's numbering
# =============================================================================
def _main_num_id(blocks: list[ET.Element]) -> str | None:
    for b in blocks:
        if b.tag == q("p") and ptext(b).strip().startswith("הפרשה לקרן פנסיה") or (
                b.tag == q("p") and ptext(b).strip().startswith("חלף הפרשות לפנסיה")):
            nid = b.find(f"{q('pPr')}/{q('numPr')}/{q('numId')}")
            if nid is not None:
                return nid.get(q("val"))
    for b in blocks:  # any numbered item of the main list
        if b.tag == q("p") and ptext(b).strip().startswith("התובע"):
            nid = b.find(f"{q('pPr')}/{q('numPr')}/{q('numId')}")
            if nid is not None:
                return nid.get(q("val"))
    return None


def item_numbers(blocks: list[ET.Element], main: str | None) -> dict[int, int]:
    """id(paragraph) → its main list item number, counted as Word counts level-0 items."""
    out, n = {}, 0
    for b in blocks:
        if b.tag == q("p") and main is not None:
            num = b.find(f"{q('pPr')}/{q('numPr')}")
            if num is not None and num.find(q("numId")) is not None and num.find(q("numId")).get(q("val")) == main:
                lvl = num.find(q("ilvl"))
                if lvl is None or lvl.get(q("val")) == "0":
                    n += 1
        out[id(b)] = n
    return out


_SECTION_REF = re.compile(r"(בסעיפים? )(\d+)( ו- (\d+))?")


def renumber_refs(chapter: list[ET.Element], old: dict[int, int], new: dict[int, int]) -> None:
    """Rewrite "בסעיף N" / REF fields of a chapter from its own document's numbers to the joint
    document's numbers. Only numbers of items inside the chapter are mapped."""
    mapping: dict[int, int] = {}
    for b in chapter:
        o, n = old.get(id(b)), new.get(id(b))
        if o and n and o not in mapping:
            mapping[o] = n
    if not mapping:
        return
    for b in chapter:
        if b.tag != q("p"):
            continue
        # REF fields: their shown value
        for fld in b.iter(q("fldSimple")):
            for t in fld.iter(q("t")):
                if t.text and t.text.strip().isdigit() and int(t.text) in mapping:
                    t.text = str(mapping[int(t.text)])
        text = ptext(b)
        if "דלעיל" not in text:
            continue
        m = _SECTION_REF.search(text)
        if not m:
            continue
        a = mapping.get(int(m.group(2)), int(m.group(2)))
        new_txt = f"{m.group(1)}{a}"
        if m.group(4):
            new_txt += f" ו- {mapping.get(int(m.group(4)), int(m.group(4)))}"
        replace_text_in_para(b, m.group(0), new_txt)


def unique_bookmarks(chapter: list[ET.Element], k: int) -> None:
    """Bookmark names and ids are per document: a chapter's get the plaintiff's number."""
    names: dict[str, str] = {}
    for b in chapter:
        for bm in b.iter(q("bookmarkStart")):
            name = bm.get(q("name")) or ""
            names[name] = f"{name}_{k}"
            bm.set(q("name"), names[name])
            bm.set(q("id"), str(int(bm.get(q("id")) or 0) + 1000 * k))
        for bm in b.iter(q("bookmarkEnd")):
            bm.set(q("id"), str(int(bm.get(q("id")) or 0) + 1000 * k))
    for b in chapter:
        for fld in b.iter(q("fldSimple")):
            instr = fld.get(q("instr")) or ""
            for old, new in names.items():
                instr = re.sub(rf"\bREF {re.escape(old)}\b", f"REF {new}", instr)
            fld.set(q("instr"), instr)


# =============================================================================
# Shared parts
# =============================================================================
def _set_text(p: ET.Element, text: str) -> None:
    """The whole paragraph text in its first text run (its formatting)."""
    ts = [t for t in p.iter(q("t"))]
    if not ts:
        return
    ts[0].text = text
    for t in ts[1:]:
        t.text = ""


def header(head: list[ET.Element], ps: list[Plaintiff], total: float, nature: str) -> None:
    """Every plaintiff on a numbered line in the format of the "בעניין:" line; the next
    lines start where the template's own lines below it start ("ע"י ב"כ")."""
    line = next(x for x in head if ptext(x).strip().startswith("בעניין:"))
    rep = next(x for x in head if 'ע"י ב"כ' in ptext(x))
    indent = re.match(r"\s*", ptext(rep)).group(0)
    texts = [t for t in line.iter(q("t"))]
    # runs: "בעניין:   ", name, " ת.ז", "", " ", id
    name_t = next(t for t in texts if t.text and t.text not in ("בעניין:",) and not t.text.startswith("בעניין:")
                  and t.text.strip() and "ת.ז" not in t.text)
    id_t = texts[-1]
    proto = copy.deepcopy(line)
    name_t.text = f"1. {ps[0].name or '[שם ' + ps[0].ref + ']'}"
    id_t.text = ps[0].id_number or f"[ת.ז {ps[0].ref}]"
    new = []
    for p in ps[1:]:
        nl = copy.deepcopy(proto)
        _strip_ids(nl)
        nts = [t for t in nl.iter(q("t"))]
        nts[0].text = indent
        nn = next(t for t in nts[1:] if t.text and t.text.strip() and "ת.ז" not in t.text)
        nn.text = f"{p.n}. {p.name or '[שם ' + p.ref + ']'}"
        nts[-1].text = p.id_number or f"[ת.ז {p.ref}]"
        new.append(nl)
    i = head.index(line)
    head[i + 1: i + 1] = new
    word = plaintiffs_word(ps)
    for x in head:
        for t in x.iter(q("t")):
            if t.text in ("התובע", "התובעת"):
                t.text = word
        if ptext(x).startswith("סכום התביעה"):
            ts = [t for t in x.iter(q("t")) if t.text and re.search(r"\d", t.text)]
            if ts:
                ts[0].text = re.sub(r"[\d,]+\.\d\d", money(total), ts[0].text)
        if ptext(x).startswith("מהות התביעה"):
            ts = [t for t in x.iter(q("t")) if t.text and t.text.strip() and not t.text.startswith("מהות")]
            if ts:
                ts[0].text = nature
                for t in ts[1:]:
                    t.text = ""


def representation(p: ET.Element, ps: list[Plaintiff]) -> None:
    if all(x.female for x in ps):
        _set_text(p, 'התובעות יהיו מיוצגות בהליך זה ע"י בא כוחן הרשום לעיל ומענה למסירת כתבי בי דין יהיה במענו הנ"ל.')
    else:
        _set_text(p, 'התובעים יהיו מיוצגים בהליך זה ע"י בא כוחם הרשום לעיל ומענה למסירת כתבי בי דין יהיה במענו הנ"ל.')


# Framework sentences speak of "התובע" as the subject of an entitlement: in the joint claim
# "כל אחד מהתובעים" keeps each one's own seniority/rates in the singular ("בהתאם לוותקו").
_FW_SUBJECT = re.compile(r"(זכאי(?:ת)? (?:היה |הייתה )?)(התובעת|התובע)(?![א-ת])")


def framework(paras: list[ET.Element], ps: list[Plaintiff]) -> None:
    fem = all(x.female for x in ps)
    who = each_of(ps)
    for p in paras:
        if p.tag != q("p"):
            continue
        text = ptext(p)
        for m in reversed(list(_FW_SUBJECT.finditer(text))):
            verb = m.group(1)
            if fem:
                verb = verb.replace("זכאי היה", "זכאית הייתה")
                verb = re.sub(r"^זכאי ", "זכאית ", verb)
            else:
                verb = verb.replace("זכאית הייתה", "זכאי היה")
                verb = re.sub(r"^זכאית ", "זכאי ", verb)
            replace_text_in_para(p, m.group(0), verb + who)


def chapter_heading(proto: ET.Element, p: Plaintiff) -> ET.Element:
    """"התובע 2 – <name>": the remedies heading's format, a size larger."""
    h = copy.deepcopy(proto)
    _strip_ids(h)
    for sz in h.iter(q("sz")):
        sz.set(q("val"), "28")
    for sz in h.iter(q("szCs")):
        sz.set(q("val"), "28")
    _set_text(h, f"{p.ref} – {p.name or '[שם ' + p.ref + ']'}:")
    return h


def chapter_intro(birth: ET.Element, p: Plaintiff) -> None:
    """'התובע 2 (להלן בפרק זה: "התובע"), יליד 1980, תושב ...'."""
    for t in birth.iter(q("t")):
        if t.text and t.text.startswith(p.word):
            t.text = f'{p.ref} (להלן בפרק זה: "{p.word}")' + t.text[len(p.word):]
            return


def remedies(proto_intro: ET.Element, proto_line: ET.Element, proto_total: ET.Element,
             ps: list[Plaintiff], totals: list[float], defendants_many: bool,
             defendants_word: str) -> list[ET.Element]:
    """'סך חובותיה של הנתבעת לתובעים הנם כדלקמן:' + a line per plaintiff + the grand total."""
    word = plaintiffs_word(ps)
    to = "לתובעות" if word == "התובעות" else "לתובעים"
    intro = copy.deepcopy(proto_intro)
    _strip_ids(intro)
    if defendants_many:
        fem_d = defendants_word == "הנתבעות"
        _set_text(intro, f"סך חובותי{'הן' if fem_d else 'הם'} של {defendants_word}, ביחד ולחוד, כלפי {word} הנם כדלקמן:")
    else:
        _set_text(intro, f"סך חובותיה של הנתבעת {to} הנם כדלקמן:")
    out = [intro]
    for p, amount in zip(ps, totals):
        line = copy.deepcopy(proto_line)
        _strip_ids(line)
        ts = [t for t in line.iter(q("t")) if t.text]
        # runs: label, amount (bold), ";"
        if len(ts) >= 3:
            ts[0].text = f"ל{p.ref[1:]} ({p.name or '[שם]'}): "
            ts[1].text = f"{money(amount)} ₪"
            ts[2].text = ";"
            for t in ts[3:]:
                t.text = ""
        out.append(line)
    tot = copy.deepcopy(proto_total)
    _strip_ids(tot)
    ts = [t for t in tot.iter(q("t")) if t.text]
    if ts:
        full = ptext(tot)
        new = re.sub(r"[\d,]+\.\d\d", money(sum(totals)), full)
        _set_text(tot, new)
    out.append(tot)
    return out


def closing(paras: list[ET.Element], ps: list[Plaintiff]) -> None:
    word = plaintiffs_word(ps)
    fem = word == "התובעות"
    each = "לכל אחת מהתובעות" if fem else "לכל אחד מהתובעים"
    toward = "כלפיה" if fem else "כלפיו"
    for p in paras:
        if p.tag != q("p"):
            continue
        text = ptext(p)
        if text.strip().startswith("אשר על כן"):
            # "לשלם לתובע את מלוא חיוביה כמפורט" → "לשלם לכל אחד מהתובעים את מלוא חיוביה כלפיו כמפורט"
            m = re.search(r"לשלם (לתובעת|לתובע)(, ביחד ולחוד,)? את מלוא (חיובי\w*) כמפורט", text)
            if m:
                replace_text_in_para(p, m.group(0),
                                     f"לשלם {each}{m.group(2) or ''} את מלוא {m.group(3)} {toward} כמפורט")
        for t in p.iter(q("t")):
            if t.text and re.search(r'ב"כ (התובעת|התובע)(?![א-ת])', t.text):
                t.text = re.sub(r'ב"כ (התובעת|התובע)(?![א-ת])', f'ב"כ {word}', t.text)


def nature_text(builders: list[Builder]) -> str:
    """"מהות התביעה": every right claimed by any plaintiff, in the template's order."""
    order = list(RIGHT_LABELS)
    rights = sorted({r for b in builders for r in b.c.included()}, key=order.index)
    names = [RIGHT_LABELS[r][0] for r in rights]
    extra = []
    if rights:
        extra.append("הלנת שכר")
    if "severance" in rights:
        extra.append("הלנת פיצויי פיטורים")
    extra.append("הצמדה וריבית")
    return ", ".join(names + extra) + "."


# =============================================================================
# Defendants (several): roles and personal causes, written once for all plaintiffs
# =============================================================================
def role_paragraphs(parties, ps: list[Plaintiff]) -> list[str]:
    fem = all(p.female for p in ps)
    word = plaintiffs_word(ps)
    out = []
    for s in claim_defendants.role_paragraphs(parties):
        if s.startswith("התובע הופנה והושם"):
            s = s.replace("התובע הופנה והושם", f"{each_of(ps)} {'הופנתה והושמה' if fem else 'הופנה והושם'}", 1)
            s = s.replace("את שכר עבודתו", "את שכר עבודתה" if fem else "את שכר עבודתו")
            s = s.replace("את עבודת התובע", f"את עבודת {word}")
        elif s.startswith("התובע יטען להעסקתו"):
            s = s.replace("התובע יטען להעסקתו", f"{word} יטענו להעסקת{'ן' if fem else 'ם'}", 1)
        elif s.startswith("התובע יטען לקיומם"):
            s = s.replace("התובע יטען", f"{word} יטענו", 1).replace("בינו לבין", "בינ" + ("ן" if fem else "ם") + " לבין")
            s = s.replace("המוקנות לו", "המוקנות ל" + ("הן" if fem else "הם"))
        out.append(s)
    return out


def veil_items(parties, ps: list[Plaintiff]) -> tuple[str, list[str]] | None:
    veil = claim_defendants.veil_section(parties)
    if veil is None:
        return None
    heading, items = veil
    fem = all(p.female for p in ps)
    word = plaintiffs_word(ps)
    to = "לתובעות" if fem else "לתובעים"
    fixes = [
        ("התובע יעתור", f"{word} יעתרו"),
        ("כלל זכויותיו בשל תקופת עבודתו", f"כלל זכויותי{'הן' if fem else 'הם'} בשל תקופות עבודת{'ן' if fem else 'ם'}"),
        ("התובע יטען", f"{word} יטענו"),
        ("כלפי התובע", f"כלפי {word}"),
        ("ביחס לתובע", f"ביחס {to}"),
        ("כמנהלי התובע", f"כמנהלי {word}"), ("כמנהל התובע", f"כמנהל {word}"),
        ("כמנהלת התובע", f"כמנהלת {word}"), ("כמנהלות התובע", f"כמנהלות {word}"),
        ("יבקש התובע", f"יבקשו {word}"),
        ("ככל שייקבע כי התובע הועסק", f"ככל שייקבע כי {word} הועסקו"),
    ]
    out = []
    for s in items:
        for a, b in fixes:
            s = s.replace(a, b)
        out.append(s)
    return heading, out


# =============================================================================
# Build
# =============================================================================
def _plaintiff(b: Builder, n: int) -> Plaintiff:
    pd = b.c.inp.get("personal_details") or {}
    name = " ".join(x for x in [pd.get("first_name"), pd.get("last_name")] if x)
    return Plaintiff(n, name, pd.get("id_number"), b.c.cd.get("plaintiff_gender") == "female")


def build_joint_claim_docx(ssots: list[dict]) -> bytes:
    """One statement of claim for several plaintiffs (computed SSOTs, in this order)."""
    if len(ssots) < 2:
        raise ValueError("כתב תביעה משותף דורש לפחות שני לקוחות")
    builders = []
    for s in ssots:
        b = Builder(s)
        b.joint = True
        b.compose()
        builders.append(b)
    ps = [_plaintiff(b, i + 1) for i, b in enumerate(builders)]
    parts = [cut(b) for b in builders]
    old_nums = [item_numbers(b.doc.blocks, _main_num_id(b.doc.blocks)) for b in builders]
    totals = [b.c.total() for b in builders]

    base, bp = builders[0], parts[0]
    parties = claim_defendants.defendants(base.c.inp)
    several = len(parties) > 1

    # ---- shared head
    head = list(bp.head)
    header(head, ps, sum(totals), nature_text(builders))
    if bp.representation is not None:
        representation(bp.representation, ps)
    shared_intro: list[ET.Element] = []
    birth0 = bp.facts[0] if bp.facts else bp.representation
    rpr = first_rpr(birth0) if birth0 is not None else None
    if several:
        for t in role_paragraphs(parties, ps):
            shared_intro.append(clone_para(birth0, [(t, rpr)]))
    shared_intro.append(clone_para(birth0, [(
        "עובדות התביעה ועילותיה מפורטות להלן בנפרד לגבי כל אחד מהתובעים, בפרק נפרד לכל תובע"
        if not all(p.female for p in ps) else
        "עובדות התביעה ועילותיה מפורטות להלן בנפרד לגבי כל אחת מהתובעות, בפרק נפרד לכל תובעת", rpr)]))
    shared_intro[-1].iter(q("t")).__next__().text += "."

    # framework: the longest one (most rights / seniority tiers among the plaintiffs)
    fw_src = max(range(len(parts)), key=lambda i: sum(len(ptext(x)) for x in parts[i].framework))
    fw_parts = parts[fw_src]
    if ps[fw_src].female:
        # its sentences end in the plaintiff's own gender ("בהתאם לוותקה"): written again for
        # "כל אחד מהתובעים", whose words are masculine
        s = copy.deepcopy(ssots[fw_src])
        s["input"]["claim_document"] = {**(s["input"].get("claim_document") or {}), "plaintiff_gender": "male"}
        if all(p.female for p in ps):
            fw_parts = parts[fw_src]
        else:
            mb = Builder(s)
            mb.joint = True
            mb.compose()
            fw_parts = cut(mb)
    fw = [copy.deepcopy(x) for x in fw_parts.framework]
    for x in fw:
        _strip_ids(x)
    framework(fw, ps)

    # ---- chapters
    chapters: list[list[ET.Element]] = []
    for k, (b, pt, p) in enumerate(zip(builders, parts, ps)):
        ch = [chapter_heading(bp.remedies_heading, p)]
        facts = list(pt.facts)
        if facts:
            chapter_intro(facts[0], p)
        rem_h = copy.deepcopy(pt.remedies_heading)
        _strip_ids(rem_h)
        _set_text(rem_h, f"סעדים כספיים – {p.ref}:")
        ch += facts + list(pt.causes) + [rem_h] + list(pt.remedies)
        if k:
            for x in ch:
                _strip_ids(x)
        unique_bookmarks(ch, k + 1)
        chapters.append(ch)

    # ---- shared end
    tail: list[ET.Element] = []
    if several:
        veil = veil_items(parties, ps)
        if veil is not None:
            heading, items = veil
            tail.append(base.heading(heading))
            tail += [base.item(t) for t in items]
    rem_intro = bp.remedies[0]
    line_proto = bp.remedies[1] if len(bp.remedies) > 2 else bp.remedies[0]
    tail.append(copy.deepcopy(bp.remedies_heading))
    tail += remedies(rem_intro, line_proto, bp.remedies[-1], ps, totals, several,
                     claim_defendants.plural_word(parties) if several else "הנתבעת")
    closing_parts = [copy.deepcopy(x) if x in bp.closing else x for x in bp.closing]
    closing(closing_parts, ps)

    # ---- assemble into the base document
    body = base.doc.body
    for x in list(body):
        body.remove(x)
    new_blocks = head + ([bp.representation] if bp.representation is not None else []) + shared_intro + fw
    for ch in chapters:
        new_blocks += ch
    new_blocks += tail + closing_parts
    for x in new_blocks:
        body.append(x)

    # references inside chapters → the joint numbering
    new_nums = item_numbers(base.doc.blocks, _main_num_id(base.doc.blocks))
    for ch, old in zip(chapters, old_nums):
        renumber_refs(ch, old, new_nums)
    highlight_placeholders(base.doc.root)
    return base.serialize()
