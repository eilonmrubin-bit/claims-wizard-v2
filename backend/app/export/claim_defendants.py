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
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import TYPE_CHECKING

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
    out = [Party(1, first.get("name"), first.get("id_number"), first.get("address"), role, t.female, t.company)]
    for x in inp.get("additional_defendants") or []:
        if not isinstance(x, dict) or not ((x.get("name") or "").strip() or (x.get("id_number") or "").strip()
                                           or (x.get("address") or "").strip()):
            continue
        role = x.get("role") if x.get("role") in ROLES else "employer"
        t = resolve(x, x.get("gender"), role)
        out.append(Party(len(out) + 1, x.get("name"), x.get("id_number"), x.get("address"), role, t.female, t.company))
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
        out.append(f"התובע הופנה והושם אצל {u.ref} באמצעות {via}, "
                   f"אשר אף {verbs} את שכר עבודתו מדי חודש. "
                   f"{u.ref} {'ניהלה' if u.female else 'ניהל'} את עבודת התובע בפועל.")
        out.append(f"התובע יטען להעסקתו המשותפת, ביחד ולחוד, אצל {plural_word(parties)}.")
    else:
        employers = [p for p in parties if p.role != "owner"]
        if len(employers) > 1:
            word = "הנתבעות" if all(p.female for p in employers) else "הנתבעים"
            out.append(f"התובע יטען לקיומם של יחסי עובד ומעביד בינו לבין כל {'אחת' if word == 'הנתבעות' else 'אחד'} מ{word} "
                       f"{', '.join(str(p.n) for p in employers[:-1])} ו-{employers[-1].n}, "
                       f"ולאחריות{'ן' if word == 'הנתבעות' else 'ם'}, ביחד ולחוד, לזכויות העבודה המוקנות לו על פי דין.")
    return out


def veil_section(parties: list[Party]) -> tuple[str, list[str]] | None:
    """Personal causes against the shareholders/managers (veil piercing), or None."""
    owners = [p for p in parties if p.role == "owner"]
    if not owners:
        return None
    many = len(owners) > 1
    who = join_refs(owners)
    companies = sorted({c.n: c for o in owners if (c := _company_of(parties, o)) is not None}.values(),
                       key=lambda p: p.n)
    co = join_refs(companies) if companies else "[החברה]"
    all_f = all(o.female for o in owners)
    heading = f"עילות תביעה אישיות כנגד {who}:"
    obl = ("לחייבן" if all_f else "לחייבם") if many else ("לחייבה" if owners[0].female else "לחייבו")
    manage = ("וניהול" + f" {who} " + f"את {co}")
    org = ("כאורגנים" if not all_f else "כאורגניות") if many else ("כאורגנית" if owners[0].female else "כאורגן")
    their = ("התנערותם" if not all_f else "התנערותן") if many else ("התנערותה" if owners[0].female else "התנערותו")
    by = ("על ידם" if not all_f else "על ידן") if many else ("על ידה" if owners[0].female else "על ידו")
    managers = ("כמנהלות" if all_f else "כמנהלי") if many else ("כמנהלת" if owners[0].female else "כמנהל")
    items = [
        f"התובע יעתור לבית הדין הנכבד כי יטיל על {who} אחריות אישית לתשלום כלל זכויותיו בשל תקופת "
        f"עבודתו נשוא התביעה (ביחד ולחוד עם שאר {plural_word(parties)}) וזאת על יסוד כל אחת מהעילות הבאות:",
        f"התובע יטען כי העובדות הנטענות, ובכלל זה אי קיום הוראות חוק קוגנטיות שבמשפט העבודה כלפי התובע "
        f"{manage} ביחס לתובע תוך {their} מכל אחריות אישית לנעשה {by} {org} בחברה, חושפות התנהלות "
        f"העולה לכדי שימוש לרעה במסך ההתאגדות, ולחילופין לכדי רשלנות, ולחילופי חילופין לכדי עצימת עיניים.",
        f"מכוח הפרת חובת תום הלב המוגברת שרבצה על {who} {managers} התובע במסגרת יחסי העבודה שבין הצדדים.",
        f"בנוסף ולמען הזהירות יבקש התובע מביה\"ד הנכבד להרים את מסך ההתאגדות של {co} כנגד {who} "
        f"ו{obl} בכל חיובי {co} (ביחד ולחוד) ככל שייקבע כי התובע הועסק על {'ידן' if len(companies) > 1 else ('ידה' if (companies[0].female if companies else True) else 'ידו')}.",
    ]
    return heading, items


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
    applies to the rest of the sentence)."""
    return text.replace("נתבע", WJ + "נתבע")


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
    veil = veil_section(parties)
    causes = dd.starts("העילות")
    if veil is not None and causes is not None:
        heading, items = veil
        new = [b.heading(protect(heading))] + [b.item(protect(t)) for t in items]
        dd.insert_before(causes, new)
