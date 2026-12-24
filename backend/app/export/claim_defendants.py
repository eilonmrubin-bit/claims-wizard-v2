"""Several defendants in the statement of claim (כתב תביעה), sued jointly and severally.

The template is written for one defendant ("הנתבעת"). With further defendants
(input.additional_defendants) the export:
  - lists every defendant in the header, numbered, each with its id and address, and the
    side label becomes "הנתבעים" (all feminine: "הנתבעות");
  - speaks of the defendants in the plural throughout (claim_grammar, plural=True);
  - adds paragraphs that introduce each defendant by its role, right after the plaintiff's
    birth paragraph ("הנתבעת 1 הינה חברה בע"מ ...", "הנתבע 2 הינו בעל המניות ...");
  - adds a section of personal causes against a shareholder/manager (veil piercing),
    before "סעדים כספיים";
  - asks for the debts "ביחד ולחוד" (remedies, exemplary damages, closing request).

The wording follows the office's own claims (survey of 79 claims on the user's drive,
11.12.2026). A defendant is referred to by number: "הנתבעת 1", "הנתבע 2".
"""

from __future__ import annotations

import copy
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .claim_voice import ADVICE, say
from .defendant_type import resolve


if TYPE_CHECKING:  # pragma: no cover
    from .claim_docx import Builder

ROLES = ("employer", "owner", "manpower", "user_company")


@dataclass
class Party:
    n: int
    name: str | None
    id_number: str | None
    address: str | None
    role: str
    female: bool
    company: bool = True
    pos: int = 0  # place in the form: 0 = defendant_details, k = additional_defendants[k-1]

    @property
    def ref(self) -> str:
        """"הנתבעת 1" / "הנתבע 2"."""
        return f"{'הנתבעת' if self.female else 'הנתבע'} {self.n}"

    @property
    def id_label(self) -> str:
        """"ח.פ" for a company, "ת.ז" for a person."""
        return "ח.פ" if self.company else "ת.ז"


def defendants(inp: dict) -> list[Party]:
    """All defendants in order, each a company, a man or a woman (defendant_type.resolve).
    Empty further entries (no name, id or address) are skipped."""
    cd = inp.get("claim_document") or {}
    first = inp.get("defendant_details") or {}
    role = first.get("role") if first.get("role") in ROLES else "employer"
    t = resolve(first, cd.get("defendant_gender"), role)
    out = [Party(1, first.get("name"), first.get("id_number"), first.get("address"), role, t.female, t.company, 0)]
    for k, x in enumerate(inp.get("additional_defendants") or [], start=1):
        if not isinstance(x, dict) or not ((x.get("name") or "").strip() or (x.get("id_number") or "").strip()
                                           or (x.get("address") or "").strip()):
            continue
        role = x.get("role") if x.get("role") in ROLES else "employer"
        t = resolve(x, x.get("gender"), role)
        out.append(Party(len(out) + 1, x.get("name"), x.get("id_number"), x.get("address"), role, t.female, t.company, k))
    return out


def plural_word(parties: list[Party]) -> str:
    """"הנתבעים", or "הנתבעות" when every defendant is feminine."""
    return "הנתבעות" if all(p.female for p in parties) else "הנתבעים"


def join_refs(parties: list[Party]) -> str:
    """"הנתבעת 1", "הנתבעים 2 ו-3", "הנתבעות 1, 2 ו-3"."""
    if len(parties) == 1:
        return parties[0].ref
    word = plural_word(parties)
    nums = [str(p.n) for p in parties]
    return f"{word} {', '.join(nums[:-1])} ו-{nums[-1]}"


# =============================================================================
# Role paragraphs
# =============================================================================
def _company_of(parties: list[Party], owner: Party) -> Party | None:
    """The company a shareholder/manager belongs to: the nearest company listed before him
    (else after him)."""
    companies = [p for p in parties if p.role != "owner"]
    before = [p for p in companies if p.n < owner.n]
    if before:
        return before[-1]
    return companies[0] if companies else None


def role_paragraphs(parties: list[Party]) -> list[str]:
    """Sentences that introduce the defendants, in the order: companies, their owners,
    the placement (manpower → user company), joint employment."""
    out: list[str] = []
    owners_of: dict[int, list[Party]] = {}
    for p in parties:
        if p.role == "owner":
            co = _company_of(parties, p)
            if co is not None:
                owners_of.setdefault(co.n, []).append(p)
    for p in parties:
        if p.role == "owner":
            continue
        if p.role == "manpower" and p.company:
            what = "הינה חברת כוח אדם"
        elif p.role == "manpower":
            what = "הינה קבלנית כוח אדם" if p.female else "הינו קבלן כוח אדם"
        elif p.company:
            what = "הינה חברה בע\"מ העוסקת ב[תחום העיסוק]"
        else:
            what = "עוסקת ב[תחום העיסוק]" if p.female else "עוסק ב[תחום העיסוק]"
        owners = owners_of.get(p.n, [])
        if len(owners) > 1 and p.company:
            out.append(f"{p.ref} {what}, המנוהלת והמוחזקת על ידי {join_refs(owners)}.")
            continue
        out.append(f"{p.ref} {what}.")
        for o in owners:
            title = "בעלת המניות ומנהלתה" if o.female else "בעל המניות ומנהלה"
            if not p.company:
                title = "בעלת העסק ומנהלתו" if o.female else "בעל העסק ומנהלו"
            out.append(f"{o.ref} {'הינה' if o.female else 'הינו'} {title} של {p.ref}.")
    loose = [p for p in parties if p.role == "owner" and _company_of(parties, p) is None]
    for o in loose:
        out.append(f"{o.ref} {'הינה' if o.female else 'הינו'} [תיאור {o.ref}].")

    manpower = [p for p in parties if p.role == "manpower"]
    users = [p for p in parties if p.role == "user_company"]
    if manpower and users:
        m, u = manpower[0], users[0]
        mo = owners_of.get(m.n, [])
        via = join_refs([m] + mo) if mo else m.ref
        many = len([m] + mo) > 1
        verbs = ("קבעו ושילמו" if many else ("קבעה ושילמה" if m.female else "קבע ושילם"))
        ran = "ניהלה" if u.female else "ניהל"
        out.append(_say(f"התובע הופנה והושם אצל {u.ref} באמצעות {via}, "
                        f"אשר אף {verbs} את שכר עבודתו מדי חודש. {u.ref} {ran} את עבודת התובע בפועל.",
                        f"הופניתי והושמתי אצל {u.ref} באמצעות {via}, "
                        f"אשר אף {verbs} את שכר עבודתי מדי חודש. {u.ref} {ran} את עבודתי בפועל."))
        out.append(_say(f"התובע יטען להעסקתו המשותפת, ביחד ולחוד, אצל {plural_word(parties)}.",
                        f"{ADVICE}, אטען להעסקתי המשותפת, ביחד ולחוד, אצל {plural_word(parties)}."))
    else:
        employers = [p for p in parties if p.role != "owner"]
        if len(employers) > 1:
            out.append(_say(f"התובע יטען להעסקתו במשותף על ידי {plural_word(parties)} אשר העסיקוהו ביחד ולחוד.",
                            f"{ADVICE}, אטען להעסקתי במשותף על ידי {plural_word(parties)} אשר העסיקו אותי ביחד ולחוד."))
    return out


def _say(claim: str, affidavit: str) -> str:
    """claim_voice.say, for sentences that name "הנתבעת 1" (protected in the document)."""
    return say(protect(claim), protect(affidavit))


class _Forms:
    """Words agreeing with one or several owners (masculine; feminine when all are women)."""

    def __init__(self, owners: list[Party]):
        self.many = len(owners) > 1
        self.fem = all(o.female for o in owners)

    def __call__(self, m: str, f: str, mp: str, fp: str) -> str:
        if self.many:
            return fp if self.fem else mp
        return f if self.fem else m


def veil_sections(parties: list[Party]) -> list[tuple[str, list[str]]]:
    """Personal causes against the shareholders/managers, then piercing the corporate veil,
    for each company that has owners among the defendants (the office's wording, 15.12.2026):

      "עילות תביעה אישיות כנגד הנתבע 2:"  (direct employer, officer, wages, good faith)
      "הרמת מסך ההתאגדות של הנתבעת 1:"   (only when the employer is a company)
    """
    groups: dict[int, list[Party]] = {}
    loose: list[Party] = []
    for o in (p for p in parties if p.role == "owner"):
        co = _company_of(parties, o)
        if co is None:
            loose.append(o)
        else:
            groups.setdefault(co.n, []).append(o)
    out: list[tuple[str, list[str]]] = []
    by_n = {p.n: p for p in parties}
    for n in sorted(groups):
        out += _owner_sections(parties, by_n[n], groups[n])
    if loose:
        out += _owner_sections(parties, None, loose)
    return out


def _owner_sections(parties: list[Party], co: Party | None, owners: list[Party]) -> list[tuple[str, list[str]]]:
    w = _Forms(owners)
    who = join_refs(owners)
    others = f"שאר {plural_word(parties)}"
    personal = [
        f"התובע יעתור לבית הדין הנכבד כי יטיל על {who} אחריות אישית לתשלום כלל זכויותיו בשל תקופת "
        f"עבודתו נשוא התביעה (ביחד ולחוד עם {others}) וזאת על יסוד כל אחת מהעילות הבאות:",
        f"היות ש{who} {w('היה מעסיקו הישיר', 'הייתה מעסיקתו הישירה', 'היו מעסיקיו הישירים', 'היו מעסיקותיו הישירות')} "
        f"של התובע ומי {w('שהתחייב', 'שהתחייבה', 'שהתחייבו', 'שהתחייבו')} לשלם את שכרו ואת זכויותיו במישרין ללא מתווך "
        f"ושלא באמצעות כל ישות אחרת {w('מלבדו בעצמו', 'מלבדה בעצמה', 'מלבדם בעצמם', 'מלבדן בעצמן')}.",
    ]
    if co is not None and co.company:
        personal.append(
            f"מכוח {w('אחריותו', 'אחריותה', 'אחריותם', 'אחריותן')} האישית "
            f"{w('כנושא משרה', 'כנושאת משרה', 'כנושאי משרה', 'כנושאות משרה')} בתאגיד ({co.ref}) "
            f"ו/או כמי {w('שאחראי', 'שאחראית', 'שאחראים', 'שאחראיות')} לאי תשלום זכויות התובע עקב עבודתו בשירות {co.ref}.")
    personal += [
        f"מכוח {w('אחריותו', 'אחריותה', 'אחריותם', 'אחריותן')} האישית לתשלום שכרו של התובע ביחד ולחוד עם {others}.",
        f"מכוח הפרת חובת תום הלב המוגברת שרבצה על {who} {w('כמנהל', 'כמנהלת', 'כמנהלי', 'כמנהלות')} התובע "
        f"במסגרת יחסי העבודה שבין הצדדים.",
    ]
    out = [(f"עילות תביעה אישיות כנגד {who}:", personal)]
    if co is None or not co.company:
        return out
    by = f"על {'ידה' if co.female else 'ידו'}"
    veil = [
        f"בנוסף ולמען הזהירות יבקש התובע מביה\"ד הנכבד להרים את מסך ההתאגדות של {co.ref} כנגד {who} "
        f"ו{w('לחייבו', 'לחייבה', 'לחייבם', 'לחייבן')} בכל חיובי {co.ref} (ביחד ולחוד) ככל שייקבע כי התובע הועסק {by}.",
        f"התובע יטען כי העובדות הנטענות, ובכלל זה אי קיום הוראות חוק קוגנטיות שבמשפט העבודה כלפי התובע "
        f"וניהול {who} את {co.ref} ביחס לתובע תוך {w('התנערותו', 'התנערותה', 'התנערותם', 'התנערותן')} מכל אחריות אישית "
        f"לנעשה {w('על ידו', 'על ידה', 'על ידם', 'על ידן')} {w('כאורגן', 'כאורגנית', 'כאורגנים', 'כאורגניות')} בחברה זו, חושפות התנהלות העולה לכדי "
        f"שימוש לרעה במוסד התאגיד בידי {who} אשר מטרתה בין היתר התחמקות מנושים ובראשם התובע, ולחלופין לכדי "
        f"רשלנות, ולחלופי חלופין לכדי עצימת עיניים.",
        f"בכך {w('נהג', 'נהגה', 'נהגו', 'נהגו')} {who} בחוסר תום לב מובהק כלפי התובע, תוך הפרה בוטה של חובת האמון "
        f"המוטלת {w('עליו', 'עליה', 'עליהם', 'עליהן')} {w('ביחסיו', 'ביחסיה', 'ביחסיהם', 'ביחסיהן')} עימו ותוך שלילת זכויות קוגנטיות מהתובע.",
        f"מכל אלו יטען התובע כי זהו מקרה מובהק של מעשה תרמית של חברה כלפי נושיה - עובדיה, המצדיק הרמת מסך "
        f"ההתאגדות כלפי {who} {w('כבעל מניותיה', 'כבעלת מניותיה', 'כבעלי מניותיה', 'כבעלות מניותיה')} וזאת תוך הצבת "
        f"התובע בפני שוקת שבורה.",
    ]
    out.append((f"הרמת מסך ההתאגדות של {co.ref}:", veil))
    return out


# =============================================================================
# Document changes
# =============================================================================
def header(b: "Builder", parties: list[Party]) -> None:
    """One numbered line per defendant (name + id), each followed by its address line, in the
    template's own runs and format. Runs after the grammar pass."""
    from .claim_docx import ptext, q

    dd = b.doc
    blocks = dd.blocks
    idx_ngd = next(i for i, x in enumerate(blocks) if ptext(x).strip() == "נ ג ד")
    name_line = next(x for x in blocks[idx_ngd + 1:] if ptext(x).strip())
    addr_line = blocks[blocks.index(name_line) + 1]
    new: list[ET.Element] = []
    for i, p in enumerate(parties):
        nl = copy.deepcopy(name_line)
        ts = [t for t in nl.iter(q("t"))]
        # runs: lead spaces, name, " ", "ח.פ ", id (in a hyperlink), ""
        texts = [t for t in ts if (t.text or "").strip()]
        kind = p.id_label
        if len(texts) >= 3:
            texts[0].text = f"{p.n}. {p.name or f'[שם {p.ref}]'}"
            texts[1].text = f"{kind} "
            texts[2].text = p.id_number or f"[{kind} {p.ref}]"
        al = copy.deepcopy(addr_line)
        at = [t for t in al.iter(q("t")) if (t.text or "").strip()]
        if at:
            at[0].text = p.address or f"[כתובת {p.ref}]"
        new += [nl, al]
    dd.insert_after(addr_line, new)
    dd.remove(name_line, addr_line)
    # The side label ("הנתבעת") was already made plural by the grammar pass


def joint_requests(b: "Builder", parties: list[Party]) -> None:
    """Remedies, exemplary damages and the closing request: "ביחד ולחוד". Runs before the
    grammar pass, which turns the rest of "הנתבעת" into the plural."""
    from .claim_docx import ptext, replace_text_in_para

    many_f = all(p.female for p in parties)
    word = plural_word(parties)
    for el in b.doc.blocks:
        t = ptext(el)
        if t.strip().startswith("סך חובותיה של הנתבעת"):
            new = f"סך חובותי{'הן' if many_f else 'הם'} של {word}, ביחד ולחוד, כלפי התובע"
            if not replace_text_in_para(el, "סך חובותיה של הנתבעת לתובעת", new):
                replace_text_in_para(el, "סך חובותיה של הנתבעת לתובע", new)
        elif t.strip().startswith("אשר על כן, מתבקש ביה\"ד הנכבד להזמין את הנתבעת לדין"):
            replace_text_in_para(el, "לשלם לתובע את מלוא", "לשלם לתובע, ביחד ולחוד, את מלוא")
        elif "(בצירוף הצמדה וריבית כחוק)" in t and "ביחד ולחוד" not in t:
            replace_text_in_para(el, "(בצירוף הצמדה וריבית כחוק)",
                                 f"(בצירוף הצמדה וריבית כחוק) וזאת מכל {word} ביחד ולחוד")


WJ = "\u2060"  # word joiner: keeps "הנתבעת 1" out of the plural pass; removed after it


def protect(text: str) -> str:
    """"הנתבעת 1" stays as written through the grammar pass (the plaintiff's gender still
    applies to the rest of the sentence), and so does the verb that speaks of her alone."""
    return re.sub(f"(?<!{WJ})נתבע", WJ + "נתבע", text).replace("ולחייבה", f"ו{WJ}לחייבה")


def unprotect(root: ET.Element) -> None:
    from .claim_docx import q

    for t in root.iter(q("t")):
        if t.text and WJ in t.text:
            t.text = t.text.replace(WJ, "")


def insert_roles(b: "Builder", parties: list[Party]) -> None:
    """Before the grammar pass and before item numbers are referenced: the role paragraphs
    after the employment paragraph (part of the plaintiff's item in the template), and the
    personal causes section after the normative framework, before "העילות"."""
    from .claim_docx import clone_para, first_rpr

    dd = b.doc
    birth = dd.starts("התובע, יליד")
    work = dd.starts("התובע עבד בשרות")
    if birth is not None and work is not None:
        rpr = first_rpr(birth)
        new = [clone_para(birth, [(protect(t), rpr)]) for t in role_paragraphs(parties)]
        if new:
            dd.insert_after(work, new)
    causes = dd.starts("העילות")
    if causes is not None:
        new = []
        for heading, items in veil_sections(parties):
            new += [b.heading(protect(heading))] + [b.item(protect(t)) for t in items]
        if new:
            dd.insert_before(causes, new)
