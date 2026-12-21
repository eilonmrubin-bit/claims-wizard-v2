"""כתב תביעה בוורד: ממלא את תבנית המשרד בתוצאות החישוב.

התבנית (templates/claim_template.docx) היא כתב התביעה של המשתמש, כשפרטי התיק
הוחלפו בממלאי מקום בסוגריים מרובעים, למשל "[שם התובע]". כל ממלא מקום הוא run
נפרד, ולכן אפשר להחליף את הטקסט שלו בלי לגעת בעיצוב.

מה הקוד עושה:
  * ממלא ממלאי מקום שיש להם נתון בתוכנה (פרטי הצדדים, תקופה, שכר, דפוס עבודה).
  * לכל זכות שהתוכנה חישבה: ממלא את הסעיף שלה ומחליף את שורת החישוב בשורה לכל
    שנה או תקופה, ואחריהן סה"כ, ניכוי התיישנות וניכוי הפרשות.
  * זכות שלא נתבעת: הסעיף שלה נמחק. זכות שאין לה סעיף בתבנית (נסיעות, השלמה
    לשכר מינימום, אש"ל): נוסף סעיף באותו עיצוב.
  * רכיבים ידניים (שכר שלא שולם, הודעה מוקדמת וכו'): הסעיף נשאר רק אם הוזן סכום.
  * טבלת הסיכום וסכום התביעה כוללים את כל הרכיבים.

ממלא מקום שאין לו נתון (עובדות, מספר תיק) נשאר בסוגריים, לעריכה בוורד.
הסכומים הם הסכומים של claim_summary, בלי חישוב חדש. עיגול לאגורה בתצוגה בלבד.
"""

from __future__ import annotations
from ..rights_order import RIGHTS_ORDER
from . import claim_deductions

from decimal import Decimal

import copy
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from calendar import monthrange
from collections import OrderedDict
from datetime import date, timedelta
from app.utils.employment_breaks import add_months
from pathlib import Path
from typing import Any, Callable, Iterable

from app.export import claim_split
from app.export.claim_docx_periods import PeriodSections
from app.export.claim_framework import FrameworkSections
from app.modules.salary_conversion import get_minimum_wage
from app.modules.pension import CLEANING_PENSION_ADDITIONS
from app.utils.pension_eligibility import FIRST_MONTHS_RATE
from app.export import claim_defendants
from app.export import claim_delay
from app.export import claim_xrefs
from app.export.claim_grammar import apply_gender

TEMPLATE_PATH = Path(__file__).parent / "templates" / "claim_template.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W14_NS = "http://schemas.microsoft.com/office/word/2010/wordml"
XML_NS = "http://www.w3.org/XML/1998/namespace"


def is_heading(text: str, prefix: str) -> bool:
    """A cause heading ("תוספת ותק:", "הפרשה לקרן פנסיה:") and not a line that starts with the
    same words: the pension cause's line "תוספת ותק: 7.5% * 682.91 ₪ = 51.22 ₪" was taken for the
    seniority-bonus heading, and that cause lost its text (21.12.2026). A heading has no amount,
    no calculation and no more than a few words after the prefix."""
    t = text.strip()
    return (t.startswith(prefix) and "₪" not in t and "=" not in t and "*" not in t
            and len(t) <= len(prefix) + 40)


def q(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


# =============================================================================
# Display formats
# =============================================================================

MONTHS_HE = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט",
             "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]
DAY_WORDS = {1: "יום אחד", 2: "יומיים", 3: "שלושה ימים", 4: "ארבעה ימים", 5: "חמישה ימים",
             6: "שישה ימים", 7: "שבעה ימים"}
TRAINING_FUND_SOURCE_CLEANING = ('על פי סעיף 10 לצו ההרחבה, זכאי היה התובע לקרן השתלמות בשיעור 7.5% ע"ח המעסיק, '
                                 'משכרו בתוספת דמי ההבראה.')
# The claim speaks only of the part that is not time-barred (user, 10.12.2026)
PERIOD = "במהלך התקופה שלא התיישנה"

VACATION_SOURCE = {"general": 'בהתאם לחוק חופשה שנתית, התשי"א-1951'}
COURT_BY_DISTRICT = {"jerusalem": "ירושלים", "tel_aviv": "תל אביב", "haifa": "חיפה",
                     "south": "באר שבע", "galil": "נצרת"}

# שם הרכיב בשורת "מהות התביעה" ובטבלת הסיכום
RIGHT_LABELS = {
    "unpaid_wages": ("שכר עבודה", "שכר שלא שולם"),
    "overtime": ("גמול מלא בגין עבודה בשעות נוספות", "שעות נוספות"),
    "prior_notice": ("דמי הודעה מוקדמת", "הודעה מוקדמת"),
    "severance": ("פיצויי פיטורים", "פיצויי פיטורין"),
    "unlawful_dismissal": ("פיצויים בגין פיטורים שלא כדין", "פיטורין שלא כדין"),
    "pension": ("פיצוי בגין אי הפרשה לקופת גמל", "פנסיה"),
    "training_fund": ("פיצוי בגין אי הפרשה לקרן השתלמות", "קרן השתלמות"),
    "recreation": ("פדיון מלא לימי הבראה", "הבראה"),
    "vacation": ("פדיון מלא לימי חופשה", "חופשה"),
    "holidays": ("גמול מלא בגין ימי חג", "דמי חגים"),
    "travel": ("החזר הוצאות נסיעה", "דמי נסיעות"),
    "salary_completion": ("השלמה לשכר מינימום", "השלמה לשכר מינימום"),
    "unlawful_deductions": ("השלמת שכר בגין ניכויים שלא כדין", "ניכויים שלא כדין"),
    "meal_allowance": ('אש"ל', 'אש"ל'),
    "seniority_bonus": ("תוספת ותק", "תוספת ותק"),
    "annual_grant": ("מענק שנתי", "מענק שנתי"),
    "meal_money": ("דמי כלכלה", "דמי כלכלה"),
    "family_allowance": ("תוספת משפחה", "תוספת משפחה"),
    "section_26": ("פיצויים לדוגמה לפי חוק הגנת השכר", "פיצויים לפי סעיף 26"),
    "notice_law": ("פיצויים לפי חוק הודעה לעובד", "פיצויים לפי חוק הודעה לעובד"),
}
# סדר הרכיבים בסיכום ובמהות התביעה (כמו בתבנית)
SUMMARY_ORDER = RIGHTS_ORDER
# Wage completions: one line in the summary (user, 21.12.2026)
WAGE_COMPLETION = ("unpaid_wages", "salary_completion", "unlawful_deductions")
MANUAL_IDS = ["unpaid_wages", "prior_notice", "unlawful_dismissal", "section_26", "notice_law"]
# Default amounts when the component is included and no amount was typed (user, 10.12.2026)
MANUAL_DEFAULTS = {"section_26": 5000.0, "notice_law": 15000.0, "unlawful_dismissal": 5000.0}
# The ceiling of exemplary damages under the employee-notice law, section 5(b)(2): "full power"
NOTICE_LAW_CEILING = 15000.0
# Wage Protection Law §26א(ב)(3): up to 5,000 ₪ for each payslip (one per month of work)
SECTION_26_PER_PAYSLIP = 5000.0


def payslip_months(periods: list[dict]) -> int:
    """Calendar months touched by the employment periods: one payslip per month."""
    months: set[tuple[int, int]] = set()
    for p in periods or []:
        try:
            a, b = date.fromisoformat(p["start"]), date.fromisoformat(p["end"])
        except (KeyError, TypeError, ValueError):
            continue
        y, m = a.year, a.month
        while (y, m) <= (b.year, b.month):
            months.add((y, m))
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return len(months)


def notice_law_default() -> float:
    """The notice-law amount when none was typed: the program setting (user, 11.12.2026)."""
    from app.preferences import load_preferences
    return float(load_preferences().get("notice_law_default") or MANUAL_DEFAULTS["notice_law"])


def approx_duration(months: int) -> str:
    """Before the word "עבודה": "כשנה וחצי", "כשנתיים", "כ-3 שנות", "כ-3 שנים וחצי", "כ-8 חודשי"
    (father's wording "לאחר כשנה וחצי עבודה", 10.12.2026)."""
    if months < 12:
        return "כחודש" if months <= 1 else f"כ-{months} חודשי"
    halves = round(months / 6)  # to the nearest half year
    y, half = divmod(halves, 2)
    if y > 2 and not half:
        return f"כ-{y} שנות"
    return {1: "כשנה", 2: "כשנתיים"}.get(y, f"כ-{y} שנים") + (" וחצי" if half else "")

def month_share(x: dict, rate: float) -> float:
    """A severance month row's share of its month: 1, or less when the month is split into
    several periods (app/utils/pmr_weights.py). Read back from the row, whose amount is
    salary × rate × job scope × share; job scope already reflects a partial month."""
    b = float(x.get("salary_used") or 0) * float(x.get("job_scope") or 0) * rate
    return float(x.get("amount") or 0) / b if b > 0 else 0.0


def temp_pay_line(rate: float, amount: float) -> str:
    """Agriculture / gardening temporary worker: a percentage of the wage instead of the right.
    The wage it is taken of is shown, so the line multiplies out (21.12.2026 audit: the line
    read "3% משכרו הרגיל = 1,238.24 ₪", with nothing to multiply)."""
    head = "תקופת עובד זמני (ששת החודשים הראשונים): "
    if rate <= 0:
        return head + f"{money(amount)} ₪"
    return head + f"{pct(rate)} * {money(amount / rate)} ₪ (שכרו הרגיל בתקופה זו) = {money(amount)} ₪"


def months_label_txt(months: float) -> str:
    """"14" for whole months, "כ-14.6" otherwise."""
    return str(round(months)) if abs(months - round(months)) < 0.05 else f"כ-{num(months, 1)}"


def money(x: float) -> str:
    return f"{x:,.2f}"


def num(x: float, places: int = 2) -> str:
    s = f"{x:,.{places}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def exact_days(days: float, rate: float, total: float) -> str:
    """Days of a "days * rate = total" line with enough decimals (2 to 6) that the line checks
    out on a calculator (a partial year: 1.17 * 378.00 is not 441.00)."""
    rate = round(rate, 2)  # the rate as the line shows it
    for places in range(2, 7):
        t = num(days, places)
        if round(float(t.replace(",", "")) * rate, 2) == round(total, 2):
            return t
    return num(days, 4)


OT_WAGE_LINES = 6  # most hourly wages listed line by line in the overtime cause


def exact_factor(x: float, mult: float, total: float, lo: int = 2) -> str:
    """x with enough decimals (lo to 6) that "x * mult = total" checks out on a calculator."""
    for places in range(lo, 7):
        t = num(x, places)
        if round(float(t.replace(",", "")) * mult, 2) == round(total, 2):
            return t
    return num(x, 5)


def days_txt(x: float) -> str:
    return "יום אחד" if abs(x - 1) < 1e-9 else f"{num(x)} ימים"


def pct(rate: float) -> str:
    return num(rate * 100, 3) + "%"


def d(s: Any) -> date | None:
    if not s:
        return None
    if isinstance(s, date):
        return s
    return date.fromisoformat(str(s)[:10])


def fmt_date(x: date | None) -> str:
    return f"{x.day:02d}.{x.month:02d}.{x.year}" if x else ""


def month_name(x: date) -> str:
    return f"{MONTHS_HE[x.month - 1]} {x.year}"


def ym(m: Any) -> str:
    y, mo = (m[0], m[1]) if isinstance(m, (list, tuple)) else (int(str(m)[:4]), int(str(m)[5:7]))
    return f"{int(mo):02d}/{y}"


def tm(t: str | None) -> str:
    return (t or "")[:5]


def minutes(t: str) -> int:
    h, m = t[:5].split(":")
    return int(h) * 60 + int(m)


# =============================================================================
# XML helpers
# =============================================================================

def _load(xml: str) -> tuple[ET.Element, str]:
    root_tag = re.search(r"<w:document\b[^>]*>", xml).group(0)
    for prefix, uri in re.findall(r'xmlns:(\w+)="([^"]+)"', root_tag):
        if re.fullmatch(r"ns\d+", prefix):  # ElementTree's own names (a document saved here before)
            continue
        ET.register_namespace(prefix, uri)
    return ET.fromstring(xml), root_tag


def _dump(root: ET.Element, root_tag: str) -> bytes:
    s = ET.tostring(root, encoding="unicode")
    # Keep the original root tag (its mc:Ignorable list needs every prefix), but add the
    # declarations ElementTree made for namespaces the template declares deeper inside, such as
    # DrawingML's "a" in the text box of the notice-law section. Without them Word cannot open the file.
    ours = re.match(r"<w:document\b[^>]*>", s).group(0)
    extra = [m for m in re.findall(r'\sxmlns:\w+="[^"]+"', ours) if m.split("=")[0].strip() + "=" not in root_tag]
    tag = root_tag[:-1] + "".join(extra) + ">" if extra else root_tag
    s = s.replace(ours, tag, 1)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n' + s).encode("utf-8")


def ptext(p: ET.Element) -> str:
    out = []
    for el in p.iter():
        if el.tag == q("t"):
            out.append(el.text or "")
        elif el.tag in (q("tab"),):
            out.append("\t")
        elif el.tag in (q("br"), q("cr")):
            out.append("\n")
    return "".join(out)


def ptext_all(el: ET.Element) -> str:
    return "".join(t.text or "" for t in el.iter(q("t")))


def runs(p: ET.Element) -> list[ET.Element]:
    return [r for r in p.iter(q("r"))]


def _strip_ids(el: ET.Element) -> None:
    for x in el.iter():
        for a in (f"{{{W14_NS}}}paraId", f"{{{W14_NS}}}textId"):
            x.attrib.pop(a, None)


def make_run(rpr: ET.Element | None, text: str) -> ET.Element:
    r = ET.Element(q("r"))
    if rpr is not None:
        r.append(copy.deepcopy(rpr))
    t = ET.SubElement(r, q("t"))
    t.text = text
    t.set(f"{{{XML_NS}}}space", "preserve")
    return r


def clone_para(proto: ET.Element, segments: list[tuple[str, ET.Element | None]]) -> ET.Element:
    """New paragraph with proto's paragraph properties and the given (text, rPr) runs."""
    p = ET.Element(q("p"), dict(proto.attrib))
    ppr = proto.find(q("pPr"))
    if ppr is not None:
        p.append(copy.deepcopy(ppr))
    for text, rpr in segments:
        if text:
            p.append(make_run(rpr, text))
    _strip_ids(p)
    return p


def replace_text_in_para(p: ET.Element, old: str, new: str) -> bool:
    """Replace the first occurrence of `old` in the paragraph text, even across runs.

    The new text takes the formatting of the run where the match starts."""
    full = "".join(t.text or "" for t in p.iter(q("t")))
    a = full.find(old)
    if a < 0:
        return False
    return replace_span(p, a, a + len(old), new)


def replace_span(p: ET.Element, a: int, b: int, new: str) -> bool:
    """Replace characters a..b of the paragraph's w:t text (offsets as in "".join of the w:t texts)."""
    ts = list(p.iter(q("t")))
    pos, done = 0, False
    for t in ts:
        txt = t.text or ""
        st, en = pos, pos + len(txt)
        pos = en
        if en <= a or st >= b:
            continue
        lo, hi = max(a, st) - st, min(b, en) - st
        t.text = txt[:lo] + ("" if done else new) + txt[hi:]
        t.set(f"{{{XML_NS}}}space", "preserve")
        done = True
    return True


def truncate_from(p: ET.Element, marker: str) -> None:
    """Remove the paragraph's content from `marker` (a text or "\\n" for the first line break) on."""
    cut = False
    for r in list(runs(p)):
        parent = _parent_of(p, r)
        for child in list(r):
            if child.tag == q("rPr"):
                continue
            if cut:
                r.remove(child)
                continue
            if marker == "\n" and child.tag in (q("br"), q("cr")):
                r.remove(child)
                cut = True
            elif marker != "\n" and child.tag == q("t") and child.text and marker in child.text:
                child.text = child.text[: child.text.index(marker)].rstrip()
                cut = True
        if cut and not [c for c in r if c.tag != q("rPr")]:
            parent.remove(r)


def strip_trailing_tabs(p: ET.Element) -> None:
    for r in reversed(runs(p)):
        kids = [c for c in r if c.tag != q("rPr")]
        while kids and kids[-1].tag in (q("tab"), q("br")):
            r.remove(kids.pop())
        if kids:
            break


def _parent_of(root: ET.Element, child: ET.Element) -> ET.Element:
    for el in root.iter():
        if child in list(el):
            return el
    raise ValueError("no parent")


def placeholder_runs(el: ET.Element, label: str) -> list[ET.Element]:
    return [t for t in el.iter(q("t")) if (t.text or "") == f"[{label}]"]


def fill(el: ET.Element, label: str, value: str | None) -> None:
    """Fill every [label] inside el. None/empty keeps the placeholder for the lawyer."""
    if value is None or value == "":
        return
    for t in el.iter(q("t")):
        if t.text and f"[{label}]" in t.text:
            t.text = t.text.replace(f"[{label}]", value)


def rpr_of_placeholder(el: ET.Element, label: str) -> ET.Element | None:
    for r in el.iter(q("r")):
        t = r.find(q("t"))
        if t is not None and t.text == f"[{label}]":
            return r.find(q("rPr"))
    return None


def level0_number(p: ET.Element) -> str | None:
    """The list id of a main-level numbered paragraph ("1.", "2." ...), or None."""
    num = p.find(f"{q('pPr')}/{q('numPr')}")
    if num is None:
        return None
    lvl, nid = num.find(q("ilvl")), num.find(q("numId"))
    if nid is None or nid.get(q("val")) in (None, "0") or (lvl is not None and lvl.get(q("val")) != "0"):
        return None
    return nid.get(q("val"))


_RPR_ORDER = ("rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike", "outline",
              "shadow", "emboss", "imprint", "noProof", "snapToGrid", "vanish", "webHidden", "color", "spacing",
              "w", "kern", "position", "sz", "szCs", "highlight", "u", "effect", "bdr", "shd", "fitText",
              "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout", "specVanish", "oMath")


def _order_rpr(rpr: ET.Element) -> None:
    """Children of a run's properties in the schema's order (Word rejects other orders)."""
    rank = {q(t): i for i, t in enumerate(_RPR_ORDER)}
    kids = sorted(list(rpr), key=lambda k: rank.get(k.tag, len(rank)))
    for k in list(rpr):
        rpr.remove(k)
    rpr.extend(kids)


# "בנספח ג'", "נספח ג'", "ומסומן א'" (user, 15.12.2026)
APPENDIX_REF = re.compile(r"(?:ב?נספח|ו?ה?מסומן(?: באות)?) [א-ת]['׳]")
# a period's defined name: (להלן: "התקופה הראשונה") -> the name in bold (user, 15.12.2026)
PERIOD_NAME = re.compile(r'(?<=")התקופה [^"]{1,20}(?=")')


def bold_rpr(rpr: ET.Element | None) -> ET.Element:
    """rpr plus bold (both scripts), children kept in schema order."""
    r = copy.deepcopy(rpr) if rpr is not None else ET.Element(q("rPr"))
    for tag in ("b", "bCs"):
        for el in r.findall(q(tag)):
            r.remove(el)
    pos = sum(1 for k in list(r)[:2] if k.tag in (q("rStyle"), q("rFonts")))
    r.insert(pos, ET.Element(q("bCs")))
    r.insert(pos, ET.Element(q("b")))
    return r


def underline_rpr(rpr: ET.Element | None) -> ET.Element:
    """rpr plus a single underline, no bold."""
    from app.export.claim_docx_periods import emph_rpr
    r = emph_rpr(rpr)
    for tag in ("b", "bCs"):
        for el in r.findall(q(tag)):
            r.remove(el)
    return r


def calc_line_style(p: ET.Element) -> None:
    """A calculation line (i., ii.) in the user's style (16.12.2026): plain text, only the line's
    amount (its last "X ₪") underlined, not bold, and the line ends with ";"."""
    mark = p.find(f"{q('pPr')}/{q('rPr')}")  # the paragraph mark (and so the numeral) plain too
    if mark is not None:
        for tag in ("b", "bCs", "u"):
            for el in mark.findall(q(tag)):
                mark.remove(el)
    for r in p.iter(q("r")):
        rpr = r.find(q("rPr"))
        if rpr is not None:
            for tag in ("b", "bCs", "u"):
                for el in rpr.findall(q(tag)):
                    rpr.remove(el)
    ts = [t for t in p.iter(q("t")) if t.text and t.text.strip()]
    if not ts:
        return
    last = ts[-1]
    end = last.text.rstrip()
    if end.endswith((":", ";")):
        pass
    elif end.endswith("."):
        last.text = end[:-1] + ";"
    else:
        last.text = end + ";"
    _emphasize_in(p, AMOUNT, last_only=True, underline_only=True)


def _emphasize_in(p: ET.Element, pattern: re.Pattern, last_only: bool = False,
                  bold_only: bool = False, underline_only: bool = False) -> bool:
    """Bold + underline (bold_only: bold; underline_only: underline) the matches of pattern in p's
    runs (a run is split around each match). last_only: only the paragraph's last match. True
    when something matched."""
    from app.export.claim_docx_periods import emph_rpr
    style = bold_rpr if bold_only else underline_rpr if underline_only else emph_rpr
    spots = []
    for parent in [p] + list(p.iter(q("hyperlink"))) + list(p.iter(q("fldSimple"))):
        for r in [c for c in list(parent) if c.tag == q("r")]:
            t = r.find(q("t"))
            kids = [c for c in r if c.tag != q("rPr")]
            if t is None or len(kids) != 1 or not t.text:
                continue
            for m in pattern.finditer(t.text):
                spots.append((parent, r, m))
    if last_only:
        spots = spots[-1:]
    done = False
    by_run: dict = {}
    for parent, r, m in spots:
        by_run.setdefault(id(r), (parent, r, []))[2].append(m)
    for parent, r, ms in by_run.values():
        rpr = r.find(q("rPr"))
        if underline_only and rpr is not None and rpr.find(q("u")) is not None:
            done = True
            continue
        if not underline_only and rpr is not None and rpr.find(q("b")) is not None \
                and (bold_only or rpr.find(q("u")) is not None):
            done = True
            continue
        text, pieces, pos = r.find(q("t")).text, [], 0
        for m in ms:
            if m.start() > pos:
                pieces.append((text[pos:m.start()], rpr))
            pieces.append((m.group(0), style(rpr)))
            pos = m.end()
        if pos < len(text):
            pieces.append((text[pos:], rpr))
        i = list(parent).index(r)
        parent.remove(r)
        for k, (txt, rp) in enumerate(pieces):
            nr = ET.Element(q("r"), dict(r.attrib))
            if rp is not None:
                nr.append(copy.deepcopy(rp))
            nt = ET.SubElement(nr, q("t"))
            nt.text = txt
            nt.set(f"{{{XML_NS}}}space", "preserve")
            parent.insert(i + k, nr)
        done = True
    return done


def emphasize_appendix_refs(root: ET.Element) -> None:
    """"בנספח ג'" bold + underlined wherever the claim cites an appendix (user, 15.12.2026)."""
    for p in list(root.iter(q("p"))):
        _emphasize_in(p, APPENDIX_REF)
        _emphasize_in(p, PERIOD_NAME, bold_only=True)


_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


_FONT = "David"
_RFONTS = re.compile(r"<w:rFonts\b[^>]*?/>")


def _david_rfonts(m: re.Match) -> str:
    hint = re.search(r'w:hint="[^"]*"', m.group(0))
    return (f'<w:rFonts w:ascii="{_FONT}" w:eastAsia="{_FONT}" w:hAnsi="{_FONT}" w:cs="{_FONT}"'
            + (f" {hint.group(0)}" if hint else "") + "/>")


def david_fonts(data: bytes, numbering: bool = False) -> bytes:
    """The whole claim in David (user, 15-16.12.2026). Every w:rFonts in the part (runs,
    paragraph marks, styles, the document defaults, list levels) names David in all four slots,
    and the theme fonts are dropped: the template's defaults pointed at the theme (minorBidi =
    Arial for Hebrew), and Word let that theme font win over the list level's David, so headings
    added without fonts and their numbers ("18. השלמת שכר") came out in Arial. In numbering.xml
    a level without run properties gets them, so every number, letter and roman numeral is David.
    Text replacement keeps the part's namespaces untouched."""
    x = _RFONTS.sub(_david_rfonts, data.decode("utf8"))
    if numbering:
        fonts = f'<w:rFonts w:ascii="{_FONT}" w:eastAsia="{_FONT}" w:hAnsi="{_FONT}" w:cs="{_FONT}" w:hint="cs"/>'

        def fix_lvl(m: re.Match) -> str:
            lvl = m.group(0)
            if "<w:rFonts" in lvl:
                return lvl
            if "<w:rPr>" in lvl or "<w:rPr " in lvl:
                return re.sub(r"(<w:rPr[^>]*>)", r"\1" + fonts, lvl, count=1)
            return lvl.replace("</w:lvl>", f"<w:rPr>{fonts}</w:rPr></w:lvl>")
        x = re.sub(r"<w:lvl [^>]*>.*?</w:lvl>", fix_lvl, x, flags=re.S)
    return x.encode("utf8")


def _mark_like_text(p: ET.Element) -> None:
    """The paragraph mark takes the size and weight of the paragraph's first text run, so the
    list number ("19.") matches the heading it numbers."""
    first = next((r for r in runs(p) if (r.find(q("t")) is not None and (r.find(q("t")).text or "").strip())), None)
    if first is None or first.find(q("rPr")) is None:
        return
    ppr = p.find(q("pPr"))
    if ppr is None:
        ppr = ET.Element(q("pPr"))
        p.insert(0, ppr)
    mark = ppr.find(q("rPr"))
    if mark is None:
        mark = ET.SubElement(ppr, q("rPr"))
    src = first.find(q("rPr"))
    for tag in ("rFonts", "b", "bCs", "sz", "szCs"):
        for el in mark.findall(q(tag)):
            mark.remove(el)
        el = src.find(q(tag))
        if el is not None:
            mark.append(copy.deepcopy(el))
    _order_rpr(mark)


def _numbering_id(blocks: list[ET.Element]) -> str | None:
    for b in blocks:
        nid = b.find(f"{q('pPr')}/{q('numPr')}/{q('numId')}") if b.tag == q("p") else None
        if nid is not None:
            return nid.get(q("val"))
    return None


def _number_heading(h: ET.Element, body: list[ET.Element], num_id: str) -> None:
    """Graded numbering (user, 15.12.2026): the heading gets the running number ("16.
    הפסקת העבודה") and the paragraphs under it, numbered like the heading, go one level down
    (א., ב.); deeper levels move with them."""
    def lvl_of(b: ET.Element):
        return b.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}") if b.tag == q("p") else None
    if lvl_of(h) is None:
        ppr = h.find(q("pPr"))
        if ppr is None:
            ppr = ET.Element(q("pPr"))
            h.insert(0, ppr)
        for tag in ("pStyle", "ind"):
            el = ppr.find(q(tag))
            if el is not None:
                ppr.remove(el)
        np_ = ET.Element(q("numPr"))
        ET.SubElement(np_, q("ilvl")).set(q("val"), "0")
        ET.SubElement(np_, q("numId")).set(q("val"), num_id)
        ppr.insert(0, np_)
    if any(lvl_of(b) is not None and lvl_of(b).get(q("val")) == "0" for b in body):
        for b in body:
            lv = lvl_of(b)
            if lv is not None:
                lv.set(q("val"), str(int(lv.get(q("val"))) + 1))


AMOUNT = re.compile(r"\d[\d,]*\.\d{2}\s?₪")


def first_rpr(p: ET.Element) -> ET.Element | None:
    for r in runs(p):
        t = r.find(q("t"))
        if t is not None and (t.text or "").strip() and not (t.text or "").startswith("["):
            return r.find(q("rPr"))
    return None


# =============================================================================
# Document model: body blocks and sections
# =============================================================================



class Doc:
    def __init__(self, root: ET.Element):
        self.root = root
        self.body = root.find(q("body"))

    @property
    def blocks(self) -> list[ET.Element]:
        return list(self.body)

    def find(self, pred: Callable[[str], bool], start: ET.Element | None = None) -> ET.Element | None:
        blocks = self.blocks
        i0 = blocks.index(start) + 1 if start is not None else 0
        for b in blocks[i0:]:
            if b.tag == q("p") and pred(ptext(b).strip()):
                return b
        return None

    def starts(self, prefix: str) -> ET.Element | None:
        return self.find(lambda s: s.startswith(prefix))

    def heading(self, prefix: str) -> ET.Element | None:
        """The cause heading that starts with prefix (is_heading): never a calculation line that
        happens to start with the same words."""
        return self.find(lambda s: is_heading(s, prefix))

    def remove(self, *els: ET.Element) -> None:
        for e in els:
            if e is not None and e in list(self.body):
                self.body.remove(e)

    def insert_after(self, anchor: ET.Element, new: list[ET.Element]) -> ET.Element:
        i = self.blocks.index(anchor)
        for k, e in enumerate(new):
            self.body.insert(i + 1 + k, e)
        return new[-1] if new else anchor

    def insert_before(self, anchor: ET.Element, new: list[ET.Element]) -> None:
        i = self.blocks.index(anchor)
        for k, e in enumerate(new):
            self.body.insert(i + k, e)

    def section(self, heading: ET.Element, next_heading: ET.Element | None) -> list[ET.Element]:
        """Body blocks after heading, up to (not including) next_heading."""
        blocks = self.blocks
        i = blocks.index(heading)
        j = blocks.index(next_heading) if next_heading is not None else len(blocks)
        return blocks[i + 1: j]


# Section headings in the template, in order (prefix match)
HEADINGS = OrderedDict([
    ("unpaid_wages", "השלמת שכר - שכר "),  # "שכר החודשים [חודשים]" in the template, "שכר עבודה" after export
    ("overtime", "השלמת שכר - שעות נוספות"),
    ("prior_notice", "הודעה מוקדמת:"),
    ("severance", "פיצויי פיטורים:"),
    ("unlawful_dismissal", "פיצויי פיטורים שלא כדין"),
    ("pension", "הפרשה לקרן פנסיה"),
    ("training_fund", "קרן השתלמות:"),
    ("recreation", "הבראה:"),
    ("vacation", "פדיון חופשה שנתית"),
    ("holidays", "דמי חגים"),
    ("section_26", "פיצויים לדוגמא לפי סעיף 26"),
    ("notice_law", "פיצויים בגין אי מסירת הודעה לעובד"),
])


# =============================================================================
# Context: values derived from the SSOT
# =============================================================================

class Ctx:
    def __init__(self, ssot: dict):
        self.s = ssot
        self.inp = ssot.get("input") or {}
        self.rr = ssot.get("rights_results") or {}
        self.cs = ssot.get("claim_summary") or {}
        self.per_right = {r["right_id"]: r for r in self.cs.get("per_right", [])}
        self.cd = self.inp.get("claim_document") or {}
        manual = self.cd.get("manual_items") or {}
        self.manual = {k: float(v) for k, v in manual.items() if k in MANUAL_IDS and v and float(v) > 0}
        # §26 and the notice law follow the facts on the form, not a typed amount (user, 10.12.2026):
        # §26 when there were no payslips or fictitious ones, the notice law when there was no
        # notice to the employee. The amount is the typed one, else the default.
        # without a work permit there are by definition no payslips (user, 12.12.2026)
        self.payslips = "none" if self.cd.get("work_permit") == "without" else self.cd.get("payslips")
        self.work_permit = self.cd.get("work_permit") == "with"
        self.hebrew_contract = self.cd.get("contract_hebrew_only") is True
        # a contract in Hebrew only is not a notice to the employee (user, 11.12.2026)
        self.no_notice = self.cd.get("no_employment_notice") is True or self.hebrew_contract
        for key, on in (("section_26", self.payslips in ("none", "fictitious")), ("notice_law", self.no_notice)):
            if on:
                self.manual.setdefault(key, notice_law_default() if key == "notice_law" else MANUAL_DEFAULTS[key])
            else:
                self.manual.pop(key, None)
        # the legal ceilings, also on amounts saved before the form enforced them (user, 12.12.2026)
        if "notice_law" in self.manual:
            self.manual["notice_law"] = min(self.manual["notice_law"], NOTICE_LAW_CEILING)
        if "section_26" in self.manual:
            cap = SECTION_26_PER_PAYSLIP * max(1, payslip_months(self.inp.get("employment_periods") or []))
            self.manual["section_26"] = min(self.manual["section_26"], cap)
        self.industry = self.inp.get("industry") or "general"
        self.termination = self.inp.get("termination_reason")
        # Each right's Excel sheet is "נספח א'", "נספח ב'"... by the order of the claim; the claim
        # cites the same letters (user, 12.12.2026). Same list as the Excel file builds.
        from .excel_appendix import appendix_letters
        self.letters = appendix_letters(ssot) if self.cs else {}
        # Dismissal (user's father, 10.12.2026): notice = the monthly salary, unless typed;
        # unlawful dismissal when there was no hearing, 5,000 ₪ unless typed. Only when fired.
        self.no_prior_notice = self.cd.get("no_prior_notice") is not False
        self.no_hearing = self.cd.get("no_hearing") is not False
        self.notice_typed = "prior_notice" in self.manual
        fired = self.termination == "fired"
        te = ssot.get("total_employment") or {}
        self.months_exact = float((te.get("worked_duration") or {}).get("months_decimal") or 0)
        self.notice_days: float | None = None
        if fired and self.no_prior_notice:
            if not self.notice_typed and self.monthly_salary() > 0:
                # Short employment: notice days by the law (user, 11.12.2026); else a month's salary
                self.notice_days = self.prior_notice_days()
                self.manual["prior_notice"] = (self.monthly_salary() if self.notice_days is None
                                               else self.notice_days * self.daily_salary())
        else:
            self.manual.pop("prior_notice", None)
        if fired and self.no_hearing:
            self.manual.setdefault("unlawful_dismissal", MANUAL_DEFAULTS["unlawful_dismissal"])
        else:
            self.manual.pop("unlawful_dismissal", None)
        te = ssot.get("total_employment") or {}
        self.first_day = d(te.get("first_day"))
        self.last_day = d(te.get("last_day"))
        # The length of the employment in the text = the months worked (each calendar month's
        # employed days ÷ its days, Ctx.worked_months) and the years = those months ÷ 12, so that
        # the months and the years read as one fact. Not the Duration's days ÷ 30 and days ÷ 365:
        # "כ-21 חודשים (1.73 שנים)" while 21 ÷ 12 = 1.75 (user's real case צופאן, 21.12.2026).
        self.months_worked = round(self.worked_months(), 1)
        self.years = self.months_worked / 12
        self.months = int(round(self.months_worked))
        ma = ssot.get("month_aggregates") or []
        scopes = [float(m.get("job_scope") or 0) for m in ma if m.get("employed_days")]
        self.avg_scope = sum(scopes) / len(scopes) if scopes else 1.0
        self._lim = None

    def frac(self, start: date | None, end: date | None, type_id: str = "general") -> float:
        """Share of start..end inside the claim period (user, 10.12.2026: the claim lists only
        what is not time-barred). The same rule as the Excel appendix and the limitation module."""
        if start is None or end is None or type_id == "none" or not self.s.get("limitation_results"):
            return 1.0
        if self._lim is None:
            from app.export.layout import Ctx as LimCtx
            from app.modules.limitation import filter_period_by_window
            try:
                self._lim = LimCtx(self.s, filter_period_by_window)
            except (KeyError, TypeError, ValueError):
                self._lim = False
        if self._lim is False:
            return 1.0
        return self._lim.frac(start, end, type_id)

    def win_start(self, type_id: str = "general") -> date | None:
        for w in (self.s.get("limitation_results") or {}).get("windows") or []:
            if w.get("type_id") == type_id:
                return d(w.get("effective_window_start"))
        return None

    def barred(self, type_id: str = "general") -> bool:
        """Part of the employment is time-barred for this limitation type."""
        ws = self.win_start(type_id)
        return bool(ws and self.first_day and ws > self.first_day)

    def month_units(self, rid: str, month, units: float) -> float:
        """Travel days / lodging nights of a month inside the claim period: whole days in a
        month cut by the window (limitation phase, user decision 10.12.2026)."""
        lim = ((self.s.get("limitation_results") or {}).get("per_right") or {}).get(rid) or {}
        for pm in lim.get("partial_months") or []:
            if tuple(pm.get("month") or ()) == tuple(month) and pm.get("claimable_units") is not None:
                return float(pm["claimable_units"])
        return units * self.mfrac(month)

    def employed_part(self, month) -> float:
        """The share of the calendar month's days inside the employment periods."""
        import calendar
        y, m = int(month[0]), int(month[1])
        n = calendar.monthrange(y, m)[1]
        first, last = date(y, m, 1), date(y, m, n)
        days = 0
        for ep in self.inp.get("employment_periods") or []:
            s_, e_ = d(ep.get("start")), d(ep.get("end"))
            if s_ is None or e_ is None:
                continue
            lo, hi = max(first, s_), min(last, e_)
            if hi >= lo:
                days += (hi - lo).days + 1
        return min(1.0, days / n)

    def worked_months(self, start: date | None = None) -> float:
        """The months worked from start on (None: from the first day): each calendar month's days
        inside the employment periods ÷ the month's days. A break between periods counts for
        nothing (user, 10.12.2026). The one measure of "months of work" in the claim's text, the
        same months the base lines count."""
        import calendar
        out: dict[tuple[int, int], int] = {}
        for ep in self.inp.get("employment_periods") or []:
            a, b = d(ep.get("start")), d(ep.get("end"))
            if a is None or b is None:
                continue
            if start and a < start:
                a = start
            x = a
            while x <= b:
                out[(x.year, x.month)] = out.get((x.year, x.month), 0) + 1
                x += timedelta(days=1)
        return sum(n / calendar.monthrange(y, m)[1] for (y, m), n in out.items())

    def mfrac(self, month, type_id: str = "general") -> float:
        from app.export.layout import month_bounds
        return self.frac(*month_bounds(month), type_id)

    def monthly_hours(self) -> dict:
        """claim_summary.monthly_hours: the monthly averages, a partial month in proportion (16.12.2026)."""
        from app.export.hours_sheet import monthly_hours_data
        return monthly_hours_data(self.s, self.mfrac)

    def claimed(self, rid: str) -> bool:
        r = self.per_right.get(rid)
        return bool(r and r.get("show") and float(r.get("after_deductions") or 0) > 0)

    def amount(self, rid: str) -> float:
        if rid == claim_deductions.RID:
            return self.deduction_total()
        if rid in self.manual:
            return self.manual[rid]
        return float(self.per_right.get(rid, {}).get("after_deductions") or 0)

    def is_monthly_worker(self) -> bool:
        """Paid a monthly salary (the last salary tier), as the notice law distinguishes."""
        tiers = sorted((self.inp.get("salary_tiers") or []), key=lambda t: str(t.get("start") or ""))
        return bool(tiers) and tiers[-1].get("type") == "monthly"

    def prior_notice_days(self) -> float | None:
        """Notice days by the Prior Notice Law 2001, section 3 (monthly worker), by completed
        months of work; None after a year: a month's salary."""
        # every worker by the monthly-worker schedule; after a year, a month (user, 11.12.2026)
        m = int(self.months_exact + 1e-9)
        if m >= 12:
            return None
        return float(m) if m <= 6 else 6 + 2.5 * (m - 6)

    def daily_salary(self) -> float:
        """A day's wage: the monthly salary ÷ 182 hours × 8.4 hours (the office's usual day)."""
        return self.monthly_salary() / 182 * 8.4

    def monthly_salary(self) -> float:
        """The last monthly salary (gross): the severance module's, else the last month's."""
        sv = (self.rr.get("severance") or {}).get("last_salary_info") or {}
        v = float(sv.get("last_salary") or 0)
        if v > 0:
            return v
        pm = sorted(self.s.get("period_month_records") or [], key=lambda r: tuple(r["month"]))
        return float(pm[-1].get("salary_monthly") or 0) if pm else 0.0

    def included(self) -> list[str]:
        out = [rid for rid in SUMMARY_ORDER if (rid in self.manual) or (rid not in MANUAL_IDS and self.claimed(rid))]
        if self.deduction_total() > 0.005:  # after the minimum-wage completion (user, 21.12.2026)
            rank = RIGHTS_ORDER.index("salary_completion")
            at = sum(1 for r in out if RIGHTS_ORDER.index(r) <= rank)
            out.insert(at, claim_deductions.RID)
        return out

    def deduction_months(self) -> list[tuple[tuple[int, int], float]]:
        """The months of the unlawful deduction (permit cost) and the share of each that is not
        time-barred; the barred months are left out (the claim speaks only of the rest)."""
        if not hasattr(self, "_ded_months"):
            self._ded_months = [(m, f) for m in claim_deductions.months(self.s) if (f := self.mfrac(m)) > 0]
        return self._ded_months

    def deduction_total(self) -> float:
        return claim_deductions.monthly_amount(self.s) * sum(f for _, f in self.deduction_months())

    def total(self) -> float:
        return sum(self.amount(rid) for rid in self.included())

    def delays(self) -> dict[str, str]:
        """The claimed components that carry delay compensation not yet time-barred:
        right id → "wage" / "severance" (claim_delay.py)."""
        if not hasattr(self, "_delays"):
            self._delays = {rid: k for rid in self.included()
                            if (k := claim_delay.delay_kind(self.s, rid))}
        return self._delays


# =============================================================================
# Builders
# =============================================================================

class Builder(PeriodSections, FrameworkSections):
    def __init__(self, ssot: dict):
        data = TEMPLATE_PATH.read_bytes()
        self.zin = zipfile.ZipFile(io.BytesIO(data))
        root, self.root_tag = _load(self.zin.read("word/document.xml").decode("utf-8"))
        self.doc = Doc(root)
        self.c = Ctx(ssot)
        dd = self.doc
        # prototypes, taken before anything is removed
        sev_item = dd.starts("התובע עבד בשירות הנתבעת במשך")
        self.proto_item = copy.deepcopy(sev_item)
        self.rpr_body = first_rpr(sev_item)
        self.rpr_item_em = copy.deepcopy(rpr_of_placeholder(dd.root, "השלמת פיצויים"))
        calc = dd.find(lambda s: s.startswith("6% *"))
        self.proto_calc = copy.deepcopy(calc)
        self.unnumbered: set[int] = set()  # lines under an item's text with no numeral (under_item)
        self.rpr_calc = first_rpr(calc)
        self.rpr_calc_em = copy.deepcopy(rpr_of_placeholder(calc, "פנסיה מלאה"))
        self.proto_heading = copy.deepcopy(dd.starts("הבראה:"))
        self.rpr_heading = copy.deepcopy(first_rpr(self.proto_heading))
        self.proto_sum = copy.deepcopy(dd.starts("השלמת שכר: [השלמת שכר]"))
        self.rpr_sum = copy.deepcopy(first_rpr(self.proto_sum))
        self.rpr_sum_em = copy.deepcopy(rpr_of_placeholder(self.proto_sum, "השלמת שכר"))
        self.proto_sub = copy.deepcopy(dd.starts("[שנה]- [חג]"))
        self.proto_table = copy.deepcopy(next(b for b in dd.blocks if b.tag == q("tbl") and placeholder_runs(b, "תקופה")))

    # ---------- paragraph factories ----------
    def item(self, text: str, em: str | None = None, tail: str = "") -> ET.Element:
        segs = [(text, self.rpr_body)]
        if em:
            segs.append((em, self.rpr_item_em))
        if tail:
            segs.append((tail, self.rpr_body))
        return clone_para(self.proto_item, segs)

    def calc_line(self, text: str, em: str | None = None, tail: str = "") -> ET.Element:
        segs = [(text, self.rpr_calc)]
        if em:
            segs.append((em, self.rpr_calc_em))
        if tail:
            segs.append((tail, self.rpr_calc))
        return clone_para(self.proto_calc, segs)

    def heading(self, text: str) -> ET.Element:
        return clone_para(self.proto_heading, [(text, self.rpr_heading)])

    def month_rows(self, entries: list[tuple]) -> list[list]:
        """(month, monthly salary, job scope, the month's base) → [salary, scope, months, base,
        [months]] per run of months with the same salary and job scope; the months a row counts =
        its base ÷ (salary × scope), so a month cut by limitation or split between periods
        counts in part."""
        rows: list[list] = []
        for month, sal, scope, b in entries:
            if sal <= 0 or scope <= 0 or b <= 0:
                continue
            # a month worked in part: the job scope stored for it already holds the part, which
            # reads as a smaller job; show it as part of a month at the real scope instead
            part = self.c.employed_part(month)
            if 0 < part < 1 and scope / part <= 1.0001:
                scope = min(1.0, scope / part)
            w = b / (sal * scope)
            if rows and abs(rows[-1][0] - sal) < 0.005 and abs(rows[-1][1] - scope) < 1e-6:
                rows[-1][2] += w
                rows[-1][3] += b
                rows[-1][4].append(month)
            else:
                rows.append([sal, scope, w, b, [month]])
        return rows

    def years_lines(self, entries: list[tuple], rate: float) -> list[ET.Element]:
        """Severance by the law: "שכר קובע * שנים * היקף משרה = סכום" per job scope; the years = the
        months × the severance rate (8.333% a month), as the Excel sheet multiplies them."""
        out = []
        for sal, scope, w, b, ms in self.month_rows(entries):
            amount = b * rate
            yrs = exact_factor(w * rate, round(sal, 2) * scope, amount)
            unit = "שנה" if yrs == "1" else "שנים"
            out.append(self.calc_line(f"{money(sal)} ₪{self.last_salary_basis(sal)} * {yrs} {unit} * "
                                      f"{self.scope_txt(scope)} = {money(amount)} ₪"))
        return out

    @staticmethod
    def months_txt(w: float) -> str:
        whole = abs(w - round(w)) < 0.00005
        return "חודש אחד" if whole and round(w) == 1 else (
            f"{round(w)} חודשים" if whole else f"{num(w, 4)} חודשים")  # 4 places, like the vacation days

    @staticmethod
    def scope_txt(scope: float) -> str:
        return num(scope * 100, 4) + "%"  # 4 places, so that the line checks out (80.9524%)

    def base_block(self, entries: list[tuple[float, float, float]], ref: str | None,
                   basis_fn: Callable[[float, list], str] | None = None) -> list[ET.Element]:
        """The base of a contributions cause (severance / pension / training fund), spelled out
        (user, 16.12.2026): "שכר חודשי * חודשים * היקף משרה = בסיס", one line per run of months
        with the same salary and job scope, and the total with the appendix reference at its end.
        entries: (month, monthly salary, job scope, the month's base) in month order; the months a line
        counts = its base ÷ (salary × scope), so a month cut by limitation or split between
        periods counts in part."""
        rows = self.month_rows(entries)
        if not rows:
            return []
        total = sum(r[3] for r in rows)
        bases = [(basis_fn or (lambda v, m: self.wage_basis(v, "monthly", m)))(sal, ms) for sal, _, _, _, ms in rows]
        out: list[ET.Element] = []
        # how each monthly wage was reached (user, 20.12.2026): its own sub-item above the months lines
        derived: list[str] = []
        for (sal, *_), basis in zip(rows, bases):
            txt = basis.strip()[1:-1] if basis.strip().startswith("(") else ""
            if not txt:
                continue
            line = (f"{money(sal)} ₪ – {txt}" if not re.search(r"\d", txt)
                    else f"{txt} = {money(sal)} ₪")
            if line not in derived:
                derived.append(line)
        if derived:
            hourly = any("שעות *" in d for d in derived)
            out.append(self.item("השכר החודשי של התובע" + (" (שכר יסוד למשרה מלאה) נגזר משכרו השעתי"
                                                            if hourly else "") +
                                 ", כמפורט בפירוט שכרו לעיל, והיה כדלהלן:"))
            # the derivation on its own line under the item's text, no numeral, only the amount
            # underlined (user, 21.12.2026, hand edit of a real claim)
            for d in derived:
                line = under_item(self.calc_line(d))
                self.unnumbered.add(id(line))  # number_causes leaves it without a numeral
                out.append(line)
        # the user's wording (hand edit of a real claim, 21.12.2026)
        out.append(self.item("שכר היסוד הכולל של התובע "
                             + ("בכל תקופת עבודתו שטרם התיישנה" if self.c.barred() else "בכל תקופת עבודתו")
                             + " היה כדלהלן:"))
        for (sal, scope, w, b, _) in rows:
            line = f"{self.months_txt(w)} * {money(sal)} ₪ * {self.scope_txt(scope)} = {money(b)} ₪"
            if len(rows) == 1 and ref:
                line += f" ({ref})"
            out.append(self.calc_line(line))
        if len(rows) > 1:
            out.append(self.calc_line(f'סה"כ: {money(total)} ₪' + (f" ({ref})." if ref else ".")))
        return out

    # ---------- the wage behind a calculation line (user, 17.12.2026) ----------
    def _pmrs(self, months: Iterable | None = None) -> list[dict]:
        recs = self.c.s.get("period_month_records") or []
        if months is None:
            # the claim period's months first: the wage stated in the salary paragraph
            from app.export.layout import month_bounds
            return sorted(recs, key=lambda r: self.c.frac(*month_bounds(r["month"])) <= 0)
        want = {tuple(int(x) for x in m) for m in months}
        return [r for r in recs if tuple(int(x) for x in r["month"]) in want]

    def wage_basis(self, value: float, unit: str, months: Iterable | None = None) -> str:
        """How a wage in a calculation line was reached (user, 17.12.2026), as the salary
        paragraph ("לפיכך, עמד שכרו של התובע ברוטו...") and the Excel salary sheet derive it:
        " (182 שעות * 41.869 ₪)" after a monthly wage, " (9.5 שעות * 41.869 ₪)" after a daily
        one; " (שכר חודשי ברוטו)" when it is the wage as paid. Empty when the value is not a
        month's wage (an average: see termination_daily_basis / last_salary_basis)."""
        from app.export.salary_sheet import MONTHLY_HOURS
        from app.export.claim_salary import hourly_txt
        for r in self._pmrs(months) or self._pmrs():
            typ = r.get("salary_input_type")
            if unit == "monthly":
                hours, v = float(MONTHLY_HOURS), float(r.get("salary_monthly") or 0)
            else:
                hours, v = float(r.get("salary_day_hours") or 0), float(r.get("salary_daily") or 0)
            hourly = float(r.get("salary_hourly") or 0)
            if hours <= 0 or hourly <= 0 or abs(v - value) > 0.005 or abs(hours * hourly - value) > 0.005:
                continue
            unit_h = float(r.get("salary_unit_hours") or 0)
            if unit == "monthly" and typ == "monthly" and unit_h >= MONTHLY_HOURS - 1e-6:
                return " (שכר חודשי ברוטו)"
            if unit == "daily" and typ == "daily" and abs(unit_h - hours) < 1e-6:
                return " (שכר יומי ברוטו)"
            return f" ({num(hours, 4)} שעות * {hourly_txt(hourly)} ₪)"
        return ""

    def termination_daily_basis(self, value: float) -> str:
        """The vacation redemption's daily wage = the wage on termination (Annual Leave Law §13,
        user 17.12.2026), as the vacation module takes it: a monthly-paid worker's last month,
        otherwise the last three months worked weighted by their work days."""
        worked = [r for r in self.c.s.get("period_month_records") or []
                  if float(r.get("salary_daily") or 0) and int(r.get("work_days_count") or 0) > 0]
        if not worked:
            return ""
        months = sorted({tuple(int(x) for x in r["month"]) for r in worked})
        last = [r for r in worked if tuple(int(x) for x in r["month"]) == months[-1]]
        if all(str(r.get("salary_input_type") or "").lower().endswith("monthly") for r in last):
            use_months = months[-1:]
        else:
            use_months = months[-3:]
        basis = self.wage_basis(value, "daily", use_months)
        if basis:
            return basis
        groups: dict[float, float] = OrderedDict()
        for r in sorted(worked, key=lambda r: tuple(r["month"])):
            if tuple(int(x) for x in r["month"]) in use_months:
                k = float(r.get("salary_daily") or 0)
                groups[k] = groups.get(k, 0.0) + int(r.get("work_days_count") or 0)
        days = sum(groups.values())
        if len(groups) < 2 or abs(sum(v * n for v, n in groups.items()) / days - value) > 0.01:
            return ""
        terms = " + ".join(f"{num(n)} ימים * {money(v)} ₪" for v, n in groups.items())
        return (f" (ממוצע השכר היומי ב-{len(use_months)} החודשים האחרונים לעבודתו: "
                f"({terms}) ÷ {num(days)} ימים)")

    def last_salary_basis(self, value: float) -> str:
        """The severance's determining wage: its hours × hourly wage, or the average of the last
        months spelled out: "(ממוצע 11 החודשים האחרונים: (10 חודשים * 7,995.22 ₪ + ...) ÷ 11)"."""
        ls = (self.c.rr.get("severance") or {}).get("last_salary_info") or {}
        used = ls.get("pmrs_used") or []
        basis = self.wage_basis(value, "monthly", [u["month"] for u in used] or None)
        if basis:
            return basis
        if ls.get("method") == "avg_12_months" and len(used) > 1 and abs(float(ls.get("last_salary") or 0) - value) < 0.005:
            groups: dict[float, int] = OrderedDict()
            for u in sorted(used, key=lambda u: tuple(u["month"])):
                k = round(float(u.get("salary_monthly") or 0), 2)
                groups[k] = groups.get(k, 0) + 1
            n = len(used)
            terms = " + ".join(("חודש אחד" if c == 1 else f"{c} חודשים") + f" * {money(v)} ₪" for v, c in groups.items())
            return f" (ממוצע השכר החודשי ב-{n} החודשים האחרונים: ({terms}) ÷ {n})"
        return ""

    @staticmethod
    def factor(x: float, places: int = 5) -> str:
        """A share of a year / of a month inside a calculation line."""
        return num(x, places)

    def totals(self, rid: str, deductions_here: bool = True, suffix: str = "") -> list[ET.Element]:
        """Lines after the calculation: sum, deductions, final amount. The lines above list the
        claim period only, so nothing time-barred is mentioned (user, 10.12.2026)."""
        r = self.c.per_right.get(rid, {})
        in_window = float(r.get("after_limitation") or 0)
        ded = float(r.get("deduction_amount") or 0) if deductions_here else 0.0
        final = float(r.get("after_deductions") or 0) if deductions_here else in_window
        lines = []
        if ded > 0.005:
            lines.append(self.calc_line(f'סה"כ: {money(in_window)} ₪'))
            if ded > 0.005:
                lines.append(self.calc_line(f"בניכוי סכומים ששילמה הנתבעת: {money(ded)} ₪"))
            lines.append(self.calc_line('סה"כ לתביעה: ', f"{money(final)} ₪", suffix))
        else:
            lines.append(self.calc_line('סה"כ: ', f"{money(final)} ₪", suffix))
        return lines

    # ---------- helpers ----------
    def section_of(self, key: str) -> tuple[ET.Element | None, list[ET.Element]]:
        dd = self.doc
        h = dd.heading(HEADINGS[key])
        if h is None:
            return None, []
        keys = list(HEADINGS)
        # The summary list at the end has lines that start like section headings
        # ("קרן השתלמות: [קרן השתלמות] ₪;"). A heading found there is not a section: when the
        # sections in between were already dropped, it would delete everything up to the summary.
        end = dd.find(lambda s: s.startswith("סך חובותיה של הנתבעת"))
        end_i = dd.blocks.index(end) if end is not None else len(dd.blocks)
        h_i = dd.blocks.index(h)
        if h_i >= end_i:
            return None, []
        # the nearest heading below this one (sections may have been moved out of template order)
        nxt = None
        best = end_i
        for k in keys:
            cand = dd.heading(HEADINGS[k])
            if cand is not None and h_i < dd.blocks.index(cand) < best:
                nxt, best = cand, dd.blocks.index(cand)
        if nxt is None:
            nxt = end
        return h, dd.section(h, nxt)

    def drop_section(self, key: str) -> None:
        h, body = self.section_of(key)
        if h is None:
            return
        if key == "notice_law":
            # the last paragraph carries the "סעדים כספיים:" heading after line breaks
            last = body[-1] if body else None
            if last is not None and "סעדים כספיים" in ptext(last):
                body = body[:-1]
                self.doc.insert_before(last, [clone_para(self.proto_heading_plain(), [("סעדים כספיים:", self.rpr_heading)])])
                self.doc.remove(last)
        self.doc.remove(h, *body)

    def proto_heading_plain(self) -> ET.Element:
        p = self.doc.starts("העילות:")
        return p if p is not None else self.proto_heading

    def para_in(self, body: list[ET.Element], prefix: str) -> ET.Element | None:
        for p in body:
            if p.tag == q("p") and ptext(p).strip().startswith(prefix):
                return p
        return None

    def scope_text(self) -> str | None:
        # split by period, never averaged (user 09.12.2026)
        return self.scope_sentence()

    def fix_scope_paras(self, body: list[ET.Element]) -> None:
        txt = self.scope_text()
        if not txt:
            return
        for p in body:
            if ptext(p).strip().startswith("התובע עבד בשירות הנתבעת בהיקף משרה"):
                for r in runs(p)[1:]:
                    _parent_of(p, r).remove(r)
                t = runs(p)[0].find(q("t"))
                t.text = txt

    # =========================================================================
    # Header and facts
    # =========================================================================
    def header(self) -> None:
        c, root = self.c, self.doc.root
        pd = c.inp.get("personal_details") or {}
        df = c.inp.get("defendant_details") or {}
        name = " ".join(x for x in [pd.get("first_name"), pd.get("last_name")] if x)
        court = c.cd.get("court_city") or COURT_BY_DISTRICT.get(c.inp.get("district") or "")
        fill(root, "עיר", court)
        fill(root, "מספר תיק", c.cd.get("case_number"))
        fill(root, "שם התובע", name)
        fill(root, "ת.ז התובע", pd.get("id_number"))
        if not claim_defendants.defendants(c.inp)[0].company:  # a private person: ת.ז (user, 15.12.2026)
            line = next((p for p in self.doc.blocks if "[ח.פ הנתבעת]" in ptext(p)), None)
            for t in (line.iter(q("t")) if line is not None else ()):
                if t.text and "ח.פ" in t.text:
                    t.text = t.text.replace("ח.פ", "ת.ז")
            label = "ת.ז הנתבעת"
        else:
            label = "ח.פ הנתבעת"
        fill(root, "שם הנתבעת", df.get("name"))
        fill(root, label, df.get("id_number"))
        fill(root, "כתובת הנתבעת", df.get("address"))
        fill(root, "סכום התביעה", money(c.total()))
        names = [self.right_label(r)[0] for r in c.included()]
        # wage delay only where the law allows and it is not time-barred (Nevo, 15.12.2026)
        kinds = set(c.delays().values())
        extra = []
        if "wage" in kinds:
            extra.append("הלנת שכר")
        if "severance" in kinds:
            extra.append("הלנת פיצויי פיטורים")
        extra.append("הצמדה וריבית")
        if not kinds:
            line = next((p for p in self.doc.blocks if ptext(p).startswith("סכום התביעה:")), None)
            if line is not None:
                replace_text_in_para(line, "בצרוף ריבית והצמדה ו/או פיצויי הלנה כדין", "בצרוף ריבית והצמדה כדין")
        fill(root, "רכיבי התביעה", ", ".join(names + extra) + ".")

    def framework(self) -> None:
        """The normative framework paragraphs: the approved library (claim_framework.py,
        user 13.12.2026), for every industry, in the template's paragraph and run formatting."""
        dd = self.doc
        h = dd.starts("המסגרת הנורמטיבית")
        end = dd.starts("שכר מינימום")
        if h is None or end is None:
            return
        blocks = dd.blocks
        paras = [b for b in blocks[blocks.index(h) + 1:blocks.index(end)] if b.tag == q("p") and ptext(b).strip()]
        if not paras:
            return
        proto = paras[0]
        plain = bold = None
        for r in runs(proto):
            rpr = r.find(q("rPr"))
            if rpr is None:
                continue
            if rpr.find(q("b")) is not None:
                bold = bold if bold is not None else rpr
            else:
                plain = plain if plain is not None else rpr
        bold = bold if bold is not None else plain
        new = []
        term = '"צו ההרחבה"'
        for text in self.framework_texts():
            if term in text:  # the defined term is bold, as in the template
                a_, b_ = text.split(term, 1)
                segs = [(a_ + '"', plain), ('צו ההרחבה"', bold), (b_, plain)]
            else:
                segs = [(text, plain)]
            new.append(clone_para(proto, segs))
        dd.insert_before(paras[0], new)
        dd.remove(*paras)
        if new:
            self.framework_extras(new[-1], plain)

    # Seniority tables in the framework: only the rows the plaintiff's seniority reaches
    # (user, 11.12.2026: "a worker of 7 years: seniority tables only up to the relevant seniority")
    SENIORITY_WORD = {"construction": "ותק ענפי"}

    def training_6y_clause(self) -> bool:
        st = self.c.s.get("seniority_totals") or {}
        return float(st.get("total_industry_years") or 0) >= 6

    @staticmethod
    def _years_txt(a: int, b: int) -> str:
        if b >= 999:
            return f"{a} שנים ומעלה"
        if a == b:
            return "שנה אחת" if a == 1 else f"{a} שנים"
        return f"{a}-{b} שנים"

    def _tier_sentence(self, rows: list[tuple[int, int, int]], lo: int, hi: int, unit: str) -> str | None:
        """rows (min, max, days) → 'עובד בעל ותק של 1-2 שנים יהא זכאי ל-6 <unit>, עובד ... ל-8 ...'."""
        rows = [r for r in rows if r[1] >= lo and r[0] <= hi]
        merged: list[tuple[int, int, int]] = []
        for a, b, days in rows:  # neighbouring rows with the same days read as one
            if merged and merged[-1][2] == days and merged[-1][1] + 1 == a:
                merged[-1] = (merged[-1][0], b, days)
            else:
                merged.append((a, b, days))
        rows = merged
        if not rows:
            return None
        word = self.SENIORITY_WORD.get(self.c.industry, "ותק")
        parts = [f"עובד בעל {word} של {self._years_txt(a, b)}" + (" יהא זכאי" if i == 0 else "") + f" ל-{days} {unit}"
                 for i, (a, b, days) in enumerate(rows)]
        if len(parts) == 1:
            return parts[0]
        return ", ".join(parts[:-1]) + " ו" + parts[-1]

    def framework_extras(self, anchor: ET.Element, rpr: ET.Element | None) -> None:
        """The burden-of-proof paragraph closing the framework (user, 11.12.2026)."""
        c = self.c
        texts: list[str] = []
        # burden of proof: no / fictitious payslips, or no notice to the employee (user, 11.12.2026)
        whys = []
        if c.payslips in ("none", "fictitious"):
            whys.append("לא הנפיקה עבורו תלושי שכר" if c.payslips == "none"
                        else "הנפיקה עבורו תלושי שכר פיקטיביים")
        if c.no_notice:
            whys.append("לא מסרה לידיו טופס הודעה לעובד כנדרש בחוק")
        if whys:
            why = " ו".join(whys)
            texts.append("התובע יטען להעברת נטל הראיה באשר לכל מרכיבי תביעתו וזאת מכוח סעיף 5א לחוק הודעה לעובד "
                         f"ומכוח סעיף 24 לחוק הגנת השכר, שכן הנתבעת {why}.")
        if texts:
            self.doc.insert_after(anchor, [clone_para(anchor, [(t, rpr)]) for t in texts])

    def facts(self) -> None:
        c, dd = self.c, self.doc
        self.framework()
        p = dd.starts("התובע, יליד")
        if p is not None:
            fill(p, "שנת לידה", str((c.inp.get("personal_details") or {}).get("birth_year") or "") or None)
            fill(p, "מקום מגורים", c.cd.get("plaintiff_residence"))
        p = dd.starts("התובע עבד בשרות הנתבעת")
        if p is not None:
            fill(p, "תפקיד", c.cd.get("job_title"))
            self.employment_gaps(p)
            single = True
            if (single and c.first_day and c.last_day
                    and (c.first_day.year, c.first_day.month) == (c.last_day.year, c.last_day.month)):
                # Started and ended in the same month: "בחודש X" instead of "from X to X"
                replace_text_in_para(p, "החל מ- [תחילת העבודה] ועד לחודש [סיום העבודה]",
                                     f"בחודש {month_name(c.first_day)}")
            if single and c.first_day:
                fill(p, "תחילת העבודה", month_name(c.first_day))
            if c.last_day:
                fill(p, "סיום העבודה", month_name(c.last_day))
            fill(p, "נסיבות סיום העבודה", {
                "fired": "פיטרה הנתבעת את התובע",
                "resigned_as_fired": "התפטר התובע בנסיבות המזכות אותו בפיצויי פיטורים",
                "resigned": "התפטר התובע",
                "other_stop": "הופסקה עבודתו של התובע",
            }.get(c.termination or ""))
            if c.months == 0:
                replace_text_in_para(p, "כ-[מס' חודשים] חודשים", "פחות מחודש")
            elif c.months == 1:
                replace_text_in_para(p, "כ-[מס' חודשים] חודשים", "כחודש")
            fill(p, "מס' חודשים", num(c.months_worked, 1) if c.months else None)
            if num(c.years) == "1":  # "שנה אחת", never "1 שנים" (user, 21.12.2026)
                replace_text_in_para(p, "([מס' שנים] שנים)", "(שנה אחת)")
            fill(p, "מס' שנים", num(c.years))
            # how much of it is not time-barred (user, 12.12.2026: "מתוכם, X חודשים (X שנים) שלא התיישנו"),
            # by the same measure as the whole employment
            if c.barred():
                m = round(c.worked_months(c.win_start()), 1)
                y12 = num(m / 12)
                yt = "שנה אחת" if y12 == "1" else f"{y12} שנים"
                end = "(שנה אחת)." if num(c.years) == "1" else " שנים)."
                replace_text_in_para(p, end, end[:-1] + f", מתוכם כ-{num(m, 1)} חודשים ({yt}) שלא התיישנו.")
        self.min_wage_table()
        self.conditions()
        self.lodging_fact()
        self.case_facts()
        self.fact_text("פירוט עובדתי - תנאי העבודה", c.cd.get("work_conditions"))
        self.fact_text("פירוט עובדתי נוסף", c.cd.get("additional_facts"))
        self.termination_facts()
        self.fact_text("נסיבות הפסקת העבודה", c.cd.get("termination_details"))

    def hours_version(self) -> None:
        """The plaintiff's full version of his hours when the hours entered are its low side (user,
        21.12.2026, צופאן: "לפחות 1-2 ימים בשבוע עד 20:00-22:00", entered as one long day to 20:00):
        a paragraph after the hours detail, "יצוין, כי לגרסת התובע, ... לצרכי התביעה חושבו זכויות
        התובע על הצד הנמוך, על בסיס שעות העבודה המפורטות לעיל." Empty field = no paragraph."""
        text = " ".join(ln.strip() for ln in (self.c.cd.get("hours_full_version") or "").splitlines() if ln.strip())
        text = re.sub(r'(\d) ?ש["״]ח', r"\1 ₪", text).rstrip(" .;,")
        if not text:
            return
        dd = self.doc
        proto = dd.starts("ככלל, עבד התובע") or dd.starts("שעות עבודתו של התובע השתנו") \
            or dd.starts("תנאי עבודתו של התובע השתנו")
        if proto is None:
            return
        # after the hours detail: its last item ("כך למעשה ביצע התובע ..."), else the lead itself
        stop = ("כך למעשה ביצע התובע", "על בסיס היקף עבודתו", "[פירוט עובדתי", "הפסקת העבודה")
        x = dd.find(lambda t: t.startswith(stop), start=proto)
        anchor = x if x is not None and ptext(x).strip().startswith(stop[0]) else proto
        sentence = (f"יצוין, כי לגרסת התובע, {text}. לצרכי התביעה חושבו זכויות התובע על הצד הנמוך, "
                    "על בסיס שעות העבודה המפורטות לעיל.")
        para = clone_para(proto, [(sentence, first_rpr(proto))])
        lvl = para.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
        if lvl is not None:
            lvl.set(q("val"), "0")
        dd.insert_after(anchor, [para])

    def termination_facts(self) -> None:
        """Termination circumstances (user, 11.12.2026): a work permit cancelled by the war when the
        employment ended in October 2023 and the plaintiff was fired; and always a yellow
        placeholder for more circumstances, also when the form text fills the first one."""
        c, dd = self.c, self.doc
        p = dd.find(lambda t: t.strip() == "[נסיבות הפסקת העבודה]")
        if p is None:
            return
        lines = []
        if c.termination == "other_stop" and c.last_day and (c.last_day.year, c.last_day.month) == (2023, 10):
            # stopped by the war, not dismissed (user, 15.12.2026)
            lines.append("עבודת התובע הופסקה בשל מלחמת חרבות ברזל, בנסיבות שאינן תלויות בתובע או בנתבעת.")
        if c.termination == "fired" and c.last_day and (c.last_day.year, c.last_day.month) == (2023, 10):
            how = [x for x, on in (("ללא הודעה מוקדמת", c.no_prior_notice), ("מבלי שנערך שימוע כדין", c.no_hearing)) if on]
            how = " " + " ו".join(how) if how else ""
            # a bought permit is not the defendant's to stop (user, 15.12.2026)
            lines += ["עבודת התובע הופסקה בשל מלחמת חרבות ברזל.",
                      f"אישור העבודה של התובע בוטל, והנתבעת פיטרה את התובע{how}."
                      if c.cd.get("work_permit") == "bought" else
                      f"הנתבעת הפסיקה את אישור העבודה של התובע ובכך פיטרה את התובע{how}."]
        reason = {
            "wage_withholding": "על רקע הלנת שכרו השיטתית ולאחר פניות חוזרות ונשנות אל הנתבעת, התפטר התובע מעבודתו.",
            "pay_cut": "על רקע הרעה מוחשית בתנאי עבודתו, ובכלל זה הורדה חד צדדית של שכרו, התפטר התובע מעבודתו.",
            "no_payslips": "על רקע סירוב הנתבעת להסדיר את העסקתו ולהנפיק לו תלושי שכר כדין, התפטר התובע מעבודתו.",
            "humiliation": "על רקע יחס מבזה ופוגעני מצד הנתבעת ומנהליה, התפטר התובע מעבודתו.",
        }.get(c.cd.get("resignation_reason") or "") if c.termination == "resigned_as_fired" else None
        if reason:
            lines += [reason,
                      "התובע יטען כי בנסיבות התפטרותו לא ניתן לדרוש ממנו כי ימשיך בעבודתו, וכי משכך, ובהתאם להוראות "
                      "סעיף 11(א) לחוק פיצויי פיטורים, התשכ\"ג-1963, יש לראות בהתפטרותו פיטורים."]
        rpr = rpr_of_placeholder(p, "נסיבות הפסקת העבודה")
        if lines:
            dd.insert_before(p, [clone_para(p, [(t, first_rpr(dd.starts("התובע, יליד") or p))]) for t in lines])
        if (c.cd.get("termination_details") or "").strip():
            dd.insert_after(p, [clone_para(p, [("[נסיבות נוספות]", rpr)])])

    # where the order gives the actual public-transport fare (travel skill §Actual Fare)
    ACTUAL_FARE_SOURCE = {
        "wood": ("סעיף 16", "במחירי התחבורה הציבורית, עד ארבע נסיעות ביום"),
        "agriculture": ("סעיף 39", "מלאות לפי תעריף התחבורה הציבורית"),
        "gardening": ("סעיף 39", "מלאות לפי תעריף התחבורה הציבורית"),
    }

    LODGING_PLACE = {
        "sites": "הולן באתרי הנתבעת",
        "employer_apartment": "לן בדירה שסופקה לו על ידי הנתבעת",
        "own_apartment": "לן בדירה ששכר על חשבונו",
    }

    def home_frequency(self) -> str | None:
        """How often the plaintiff went home, from the lodging periods (the longest one):
        one trip home per lodging visit."""
        periods = [p for p in ((self.c.inp.get("lodging_input") or {}).get("periods") or [])
                   if p.get("pattern_type") in ("weekly", "monthly")
                   and sum(int(g.get("count") or 0) for g in p.get("visit_groups") or []) > 0]
        if not periods:
            return None
        p = max(periods, key=lambda p: ((d(p.get("end")) or date.min) - (d(p.get("start")) or date.min)).days)
        visits = sum(int(g.get("count") or 0) for g in p.get("visit_groups") or [])
        if p["pattern_type"] == "monthly":
            return {1: "מדי חודש", 2: "פעמיים בחודש"}.get(visits, f"כ-{visits} פעמים בחודש")
        weeks = max(1, int(p.get("cycle_weeks") or 1)) / visits
        if weeks < 1:
            n = round(1 / weeks)
            return "פעמיים בשבוע" if n == 2 else f"כ-{n} פעמים בשבוע"
        if weeks < 4:
            if weeks == int(weeks):
                return {1: "מדי שבוע", 2: "מדי שבועיים"}.get(int(weeks), f"מדי {int(weeks)} שבועות")
            return f"מדי כ-{num(weeks, 1)} שבועות"
        months = max(1, round(weeks / 4.33))
        return {1: "מדי כחודש", 2: "מדי כחודשיים"}.get(months, f"מדי כ-{months} חודשים")

    def lodging_fact(self) -> None:
        """Where the plaintiff slept, how often he went home and what the trip home cost (user's
        wording, 10.12.2026), before the work pattern. Only for a case with lodging, or when the
        place is marked on the form; what the form does not say stays a [placeholder]."""
        c, dd = self.c, self.doc
        self.lodging_para = None
        place = self.LODGING_PLACE.get(c.cd.get("lodging_place") or "")
        freq = self.home_frequency()
        # at home: the explicit answer, or the form's default (no answer and no lodging periods)
        home = c.cd.get("lodging_place") == "home" or (place is None and freq is None)
        start, end = dd.starts("תנאי עבודה"), dd.starts("הפסקת העבודה")
        if start is None or end is None:
            return
        blocks = dd.blocks
        body = [b for b in blocks[blocks.index(start) + 1: blocks.index(end)] if b.tag == q("p")]
        anchor = next((b for b in body if ptext(b).startswith(("ככלל, עבד התובע", "תנאי עבודתו של התובע השתנו"))),
                      None) or next((b for b in body if ptext(b).strip() == "[פירוט עובדתי נוסף]"), None)
        if anchor is None:
            return
        proto = dd.starts("התובע, יליד") or anchor
        if home:
            # user, 13.12.2026; travel section refers to it like the lodging paragraph
            to = "לאתרי העבודה של הנתבעת" if c.industry == "construction" else "למקום העבודה"
            from app.pipeline import FARE_INDUSTRIES
            fare = (c.inp.get("travel_daily_fare") if c.industry in FARE_INDUSTRIES
                    and (c.rr.get("travel") or {}).get("actual_fare") else None)  # only a fare in use
            fare = f", בעלות יומית של {money(float(fare))} ₪" if fare not in (None, "") and float(fare) > 0 else ""
            text = f"התובע לן בביתו ונסע מדי יום מביתו {to} וחזרה{fare}, על חשבונו."
            self.lodging_para = clone_para(proto, [(text, first_rpr(proto))])
            dd.insert_before(anchor, [self.lodging_para])
            return
        place = place or ("[הולן באתרי הנתבעת / לן בדירה שסופקה לו על ידי הנתבעת / "
                          "לן בדירה ששכר על חשבונו]")
        cost = c.cd.get("home_travel_cost")
        cost = f"{float(cost):,.0f}" if cost and float(cost) > 0 else "[עלות נסיעה]"
        text = (f"התובע {place} והיה שב לביתו {freq or '[מדי שבוע / מדי כחודשיים]'}. "
                f"עלות נסיעות התובע לביתו עמדה על כ-{cost} ₪ (הלוך ושוב) והוא נדרש לממנם על חשבונו.")
        self.lodging_para = clone_para(proto, [(text, first_rpr(proto))])
        dd.insert_before(anchor, [self.lodging_para])

    def case_facts(self) -> None:
        """Fact sections right after the employment sentence (user's wording, 10.12.2026): work
        permit, payslips, who managed the plaintiff, and no contract / notice. A fact not stated on
        the form stays a [placeholder] for the lawyer; the contract/notice section only when marked."""
        c, dd = self.c, self.doc
        # after the employment sentence and the employment-gap list, if any
        anchor = dd.starts("המסגרת הנורמטיבית")
        proto = dd.starts("התובע, יליד")
        if anchor is None or proto is None:
            return
        permit = c.cd.get("work_permit")
        lines = [("במהלך כל תקופת העבודה הועסק התובע "
                  + {"with": "באישור עבודה מטעם הנתבעת", "without": "ללא אישור עבודה",
                     # a permit bought from a third party (user, 15.12.2026)
                     "bought": "באישור עבודה שרכש בכספו מצד שלישי, ולא באישור עבודה מטעם הנתבעת"}.get(
                      permit or "", "[באישור עבודה מטעם הנתבעת / ללא אישור עבודה]") + ".")]
        ded = claim_deductions.months(c.s)
        if ded:  # the permit cost taken from the wage (user, 21.12.2026); the cause cites it
            span = (f"בחודש {ym(ded[0])}" if len(ded) == 1 else
                    f"במהלך התקופה שמחודש {ym(ded[0])} ועד לחודש {ym(ded[-1])}")
            lines.append(f"{span} ניכתה הנתבעת משכרו של התובע את עלות אישורי העבודה, בסך של "
                         f"{money(claim_deductions.monthly_amount(c.s))} ₪ לחודש.")
        if c.payslips == "none":
            lines.append("במהלך כל תקופת העבודה העסיקה הנתבעת את התובע מבלי שהונפקו לתובע תלושי שכר.")
            # user, 11.12.2026
            lines.append("בהיעדר תלושי שכר, יבסס התובע את תביעתו על דעת כי לא קיבל כל תשלום מעבר לשכר היסוד.")
        elif c.payslips == "fictitious":
            lines.append("במהלך כל תקופת העבודה הנפיקה הנתבעת לתובע תלושי שכר פיקטיביים, שלא נכללו בהם פרטי "
                         "השכר ששולם בפועל.")
        elif c.payslips == "received":  # attached to the claim (user, 21.12.2026)
            lines.append("במהלך כל תקופת העבודה הנפיקה הנתבעת לתובע תלושי שכר.")
        elif c.payslips != "received":
            lines.append("במהלך כל תקופת העבודה העסיקה הנתבעת את התובע [מבלי שהונפקו לתובע תלושי שכר / "
                         "תוך הנפקת תלושי שכר פיקטיביים].")
        managers = [" ".join(x for x in (m.get("role"), m.get("name")) if x) for m in c.cd.get("managers") or []]
        managers = [m for m in managers if m] or ["[מנהל העבודה]"]
        by = ["באמצעות " + m for m in managers]
        lines.append("התובע נוהל בשוטף " + (", ".join(by[:-1]) + " ו" + by[-1] if len(by) > 1 else by[0]) + ".")
        prior = int((c.s.get("seniority_totals") or {}).get("prior_seniority_months") or 0)
        if c.industry == "construction" and prior > 0:
            ytxt = f"{num(prior / 12)} שנים" if prior >= 12 else f"{prior} חודשים"
            lines.insert(0, f"במועד תחילת עבודתו בשירות הנתבעת החזיק התובע בותק ענפי של {ytxt}.")
        if c.hebrew_contract and self.c.cd.get("no_employment_notice") is not True:
            lines.append("התובע הוחתם על הסכם עבודה הכתוב בעברית, שפה אשר אינה שגורה בפיו ואותה אינו קורא, ותוכן "
                         "ההסכם לא הוסבר לו מעולם. התובע יטען כי אין לראות בהסכם זה משום הודעה לעובד כנדרש בחוק.")
        elif c.no_notice:
            lines.append("התובע לא הוחתם (ומכל מקום לא קיבל לידיו) כל הסכם עבודה ואף ו/או הודעה על תנאי העבודה "
                         "כנדרש בחוק הודעה על זכויותיו.")
        rpr = first_rpr(proto)
        new = [clone_para(proto, [(x, rpr)]) for x in lines]
        dd.insert_before(anchor, new)
        letter = c.letters.get("payslips")
        for p in new:
            if letter and ptext(p) == "במהלך כל תקופת העבודה הנפיקה הנתבעת לתובע תלושי שכר.":
                br = ET.Element(q("r"))
                if rpr is not None:
                    br.append(copy.deepcopy(rpr))
                ET.SubElement(br, q("br"))
                p.append(br)
                p.append(make_run(rpr, f'מצ"ב העתק תלושי השכר של התובע מסומן באות {letter}.'))

    def min_wage_table(self) -> None:
        c, dd = self.c, self.doc
        pmrs = sorted(c.s.get("period_month_records") or [], key=lambda r: tuple(r["month"]))
        # Only the months not barred by limitation (user, 10.12.2026)
        win = next((w for w in (c.s.get("limitation_results") or {}).get("windows", [])
                    if w.get("type_id") == "general"), None)
        start = d(win.get("effective_window_start")) if win else None
        if start:
            pmrs = [r for r in pmrs if tuple(r["month"]) >= (start.year, start.month)]
        if not any(r.get("minimum_applied") for r in pmrs):
            # The salary was above the minimum in the claim period: no minimum-wage section (user, 10.12.2026)
            h, end = dd.starts("שכר מינימום ענפי"), dd.starts("תנאי עבודה")
            if h is not None and end is not None:
                blocks = dd.blocks
                dd.remove(*blocks[blocks.index(h):blocks.index(end)])
            return
        # One row per run of consecutive months with the same legal minimum. The value is
        # the law's full-time minimum for the month (the PMR value is scaled by job scope
        # or by the hours of a day), each month once even when it has several PMRs, and a
        # break in employment starts a new row.
        groups: list[dict] = []
        seen: set = set()
        # rows: only the months the salary was below the minimum (user, 10.12.2026)
        for r in (x for x in pmrs if x.get("minimum_applied")):
            m = tuple(r["month"])
            if m in seen:
                continue
            seen.add(m)
            typ = "monthly" if r.get("minimum_wage_type") == "monthly" else "hourly"
            if r.get("minimum_source") == "tariff" and r.get("tariff_monthly"):
                # construction tariff (industry minimum, §18; an hour = 1/182, §19(b))
                tm = float(r["tariff_monthly"])
                key = (typ, tm if typ == "monthly" else tm / 182, int(r.get("tariff_grade") or 1))
            elif r.get("minimum_source") == "cleaning" and r.get("industry_min_monthly"):
                # cleaning industry minimum (cleaning-minimum-wage SKILL), only when above the national one
                key = (typ, float(r["industry_min_monthly"]) if typ == "monthly"
                       else float(r.get("industry_min_hourly") or 0), "cleaning")
            elif r.get("minimum_source") == "youth" and r.get("minimum_youth_factor"):
                # youth minimum (regs §4-§5א): % of the monthly minimum; an hour = 1/173
                yf = float(r["minimum_youth_factor"])
                mm = float(get_minimum_wage(date(m[0], m[1], 1), "monthly")) * yf
                key = (typ, mm if typ == "monthly" else mm / 173, "youth")
            else:
                key = (typ, get_minimum_wage(date(m[0], m[1], 1), typ), None)
            prev = groups[-1] if groups else None
            consecutive = prev is not None and (
                (prev["months"][-1][0] * 12 + prev["months"][-1][1]) + 1 == m[0] * 12 + m[1])
            if prev and prev["key"] == key and consecutive:
                prev["months"].append(m)
            else:
                groups.append({"key": key, "months": [m]})
        table = None
        for b in dd.blocks:
            if b.tag == q("tbl") and placeholder_runs(b, "תקופה"):
                table = b
        if table is None:
            return
        intro = dd.starts("שכר המינימום הענפי השתנה")
        if c.industry != "construction":
            if intro is not None:
                for r in runs(intro)[1:]:
                    _parent_of(intro, r).remove(r)
                runs(intro)[0].find(q("t")).text = "שכר המינימום השתנה במהלך תקופת עבודת התובע, וכדלהלן:"
            h = dd.starts("שכר מינימום ענפי")
            if h is not None:
                replace_text_in_para(h, "שכר מינימום ענפי", "שכר מינימום")
            for t in table.iter(q("t")):
                if t.text and "שכר מינימום ענפי" in t.text:
                    t.text = t.text.replace("שכר מינימום ענפי", "שכר מינימום")
        if not groups:
            return
        rows = [tr for tr in table.findall(q("tr")) if placeholder_runs(tr, "תקופה")]
        if not rows:
            return
        proto = rows[0]
        idx = list(table).index(proto)
        unit = {"hourly": "לשעה", "daily": "ליום", "monthly": "לחודש"}
        for k, g in enumerate(groups):
            tr = copy.deepcopy(proto)
            _strip_ids(tr)
            ms = g["months"]
            fill(tr, "תקופה", f"{ym(ms[0])}-{ym(ms[-1])}" if len(ms) > 1 else ym(ms[0]))
            fill(tr, "מס' חודשים", str(len(ms)))
            typ, val, grade = g["key"]
            fill(tr, "שכר מינימום יומי/שעתי", f"{money(float(val or 0))} ₪ {unit.get(typ or '', '')}".strip())
            fill(tr, "מקור נורמטיבי",
                 "צו ההרחבה בענף הניקיון (שכר מינימום ענפי, סעיף 5)" if grade == "cleaning"
                 else f"צו ההרחבה בענף הבנייה (שכר תעריפי, דרגה {grade})" if grade
                 else "חוק שכר מינימום, התשמ\"ז-1987")
            table.insert(idx + k, tr)
        table.remove(proto)

    def fact_text(self, label: str, value: str | None) -> None:
        """A whole-paragraph placeholder ([label]) filled with free text; each line = paragraph."""
        lines = [finish_sentence(ln) for ln in (value or "").splitlines() if ln.strip()]
        p = self.doc.find(lambda s: s.strip() == f"[{label}]")
        if p is None or not lines:
            return
        new = []
        for ln in lines:
            q_ = copy.deepcopy(p)
            _strip_ids(q_)
            fill(q_, label, ln)
            new.append(q_)
        self.doc.insert_after(p, new)
        self.doc.remove(p)

    # =========================================================================
    # Rights sections
    # =========================================================================
    def overtime(self) -> None:
        c = self.c
        h, body = self.section_of("overtime")
        if h is None:
            return
        if not c.claimed("overtime"):
            self.drop_section("overtime")
            return
        mb = [{**m, "_f": c.mfrac(m["month"])} for m in (c.rr.get("overtime") or {}).get("monthly_breakdown") or []]
        mb = [m for m in mb if m["_f"] > 0]
        ot_hours = sum(float(m.get("ot_hours") or 0) for m in mb)
        shifts = round(sum(int(m.get("shifts_count") or 0) * m["_f"] for m in mb))
        for p in body:
            # the monthly average and its split by rate are stated once, in the work-hours fact
            # paragraph (user approved 21.12.2026), not again in the cause's opening sentence
            replace_text_in_para(p, " ([היקף השעות הנוספות])", "")
            fill(p, "ימי עבודה", f"{shifts:,}" if shifts else None)
        # The מת"ש reports exist only for a worker with a permit who got payslips (user, 10.12.2026)
        p = self.para_in(body, 'מעיון בדו"חות אגף המת"ש')
        if p is not None and not (c.work_permit and c.payslips != "none"):
            self.doc.remove(p)
        elif p is not None and c.barred():
            # the claim speaks of the part that is not time-barred only (user, 10.12.2026)
            replace_text_in_para(p, "במהלך כל תקופת עבודתו", PERIOD)
        p = self.para_in(body, "כאמור, עמד שכרו")
        if p is not None and c.barred():
            replace_text_in_para(p, "במהלך כל תקופת עבודתו", PERIOD)
        if p is not None:
            # a weekly average (user, 12.12.2026): hours a day × the pattern's days a week
            dpw = self.days_per_week()
            per_week = ot_hours / shifts * (dpw[0] if dpw else 0) if shifts and dpw else None
            self.ot_salary_sentence(p, per_week)
        self.ot_wording(body)

    # ------------------------------------------------------------------ overtime wording
    @staticmethod
    def _or_list(rates: list[float]) -> str:
        ps = [pct(r) for r in sorted(set(round(x, 4) for x in rates))]
        return ps[0] if len(ps) == 1 else ", ".join(ps[:-1]) + " או " + ps[-1]

    def ot_wording(self, body: list) -> None:
        """Overtime wording (user approved 12.12.2026 for every salary type): the hours not paid at
        all are claimed in full (125% / 150%), the hours whose regular pay was paid only the premium
        (25% / 50%), and the rest-day hours on lines of their own, so that every line checks out on
        a calculator. Replaces "התוספת החוקית עבור כל שעה נוספת... הינה X ₪"."""
        from app.export.claim_salary import hourly_txt as money3
        c = self.c
        tiers = c.inp.get("salary_tiers") or []
        is_global = any(t.get("type") == "monthly" or t.get("is_global") for t in tiers)
        if not is_global:  # "שכר כולל" only when the pay was global
            for p in body:
                if "שכר כולל ללא תוספת" in ptext(p):
                    replace_text_in_para(p, "שכר כולל ללא תוספת", "שכר ללא תוספת")
        p = self.para_in(body, "כאמור, עמד שכרו")
        if p is not None:
            t = ptext_all(p)
            m = re.search(r",? ?ו(?:כש)?התוספת החוקית עבור כל שעה נוספת שביצע \(וסה\"כ בממוצע (כ-[\d.,]+) שעות בשבוע\) "
                          r"(?:הינה|היא) .*$", t)
            if m:
                replace_span(p, m.start(), len(t), f". בממוצע, ביצע התובע {m.group(1)} שעות נוספות בשבוע.")
            else:
                m = re.search(r",? ?ו(?:כש)?התוספת החוקית עבור כל שעה נוספת שביצע (?:הינה|היא) .*$", t)
                if m:
                    replace_span(p, m.start(), len(t), ".")
        p = self.para_in(body, "משכך, זכאי התובע לתוספת שכר")
        if p is None:
            return
        cats: dict[tuple, list[float]] = {}
        by_wage: dict[tuple, list[float]] = {}
        first_seen: dict[float, date] = {}
        wages: set[float] = set()
        for sh in c.s.get("shifts") or []:
            day = d(sh.get("assigned_day") or sh.get("date"))
            if day is None:
                continue
            f = c.mfrac((day.year, day.month))
            if f <= 0:
                continue
            for pb in sh.get("pricing_breakdown") or []:
                amt = float(pb.get("claim_amount") or 0)
                if amt <= 0:
                    continue
                key = (bool(pb.get("in_rest")), bool(pb.get("unpaid_base")),
                       round(float(pb.get("rate_multiplier") or 0), 4), round(float(pb.get("claim_multiplier") or 0), 4))
                v = cats.setdefault(key, [0.0, 0.0])
                v[0] += float(pb.get("hours") or 0) * f
                v[1] += amt * f
                w_ = round(float(pb.get("hourly_wage") or 0), 3)
                wages.add(w_)
                first_seen.setdefault(w_, day)
                v = by_wage.setdefault(key + (w_,), [0.0, 0.0])
                v[0] += float(pb.get("hours") or 0) * f
                v[1] += amt * f
        cats = {k: v for k, v in cats.items() if v[1] > 0.005}
        if not cats:
            return
        src = "השכר הגלובלי ששילמה הנתבעת לתובע" if is_global else "השכר ששילמה הנתבעת לתובע"
        regular = [k for k in cats if not k[0] and k[2] <= 1 + 1e-9]
        ot = [k for k in cats if not k[0] and k[2] > 1 + 1e-9]
        rest = [k for k in cats if k[0]]
        full = [k[2] for k in ot if k[1]]
        prem = [k[3] for k in ot if not k[1]]
        # The entitlement in the user's wording (21.12.2026): "משכך, זכאי התובע להפרשי שכר בשיעור
        # תוספת התשלום המחויבת בחוק שעות עבודה ומנוחה (בין היתר גם בגין עבודה ביום המנוחה
        # השבועית)", "תוספת התשלום" underlined; where the base was not paid either, "שכר הבסיס"
        # is claimed and underlined too.
        all_ot = ot + rest
        no_base = [k for k in all_ot if k[1]]
        base_paid = [k for k in all_ot if not k[1]]
        U = lambda t: "\u0001" + t + "\u0002"  # underlined (only) in the paragraph
        if no_base and base_paid:
            fact = (f"{src} לא כלל כל תוספת עבור השעות הנוספות, ועבור חלק מהן לא שולם לתובע אף שכר הבסיס.")
            right = (f"משכך, זכאי התובע להפרשי שכר בשיעור {U('תוספת התשלום')} המחויבת בחוק שעות עבודה ומנוחה"
                     + (" (בין היתר גם בגין עבודה ביום המנוחה השבועית)" if rest else "")
                     + f", ועבור השעות שלא שולם בעדן כל שכר – גם ל{U('שכר הבסיס')}")
        elif no_base:
            fact = f"{src} לא כלל כל תשלום עבור השעות הנוספות, אף לא שכר הבסיס."
            right = (f"משכך, זכאי התובע ל{U('שכר הבסיס')} ול{U('תוספת התשלום')} המחויבת בחוק שעות עבודה ומנוחה"
                     + (" (בין היתר גם בגין עבודה ביום המנוחה השבועית)" if rest else ""))
        else:
            fact = f"{src} כלל עבור השעות הנוספות את שכר הבסיס בלבד, ללא כל תוספת."
            right = (f"משכך, זכאי התובע להפרשי שכר בשיעור {U('תוספת התשלום')} המחויבת בחוק שעות עבודה ומנוחה"
                     + (" (בין היתר גם בגין עבודה ביום המנוחה השבועית)" if rest else ""))
        parts = [fact] if all_ot else []
        if regular:
            parts.append("כמו כן, עבור חלק משעות עבודתו הרגילות לא שולם לתובע כל שכר, ולכן זכאי התובע לשכרו "
                         "הרגיל עבורן.")
        if all_ot:  # where the hours come from (user, 21.12.2026)
            parts.append("מספר השעות הנוספות בכל תקופה ובכל שיעור תוספת חושב לכל משמרת בנפרד, על בסיס "
                         "שעות עבודתו של התובע כאמור לעיל, ומפורט לפי חודשים בתחשיב המצורף.")
        intro = " ".join(parts + ([right + ", וכדלהלן:"] if all_ot else []))
        if not all_ot:
            intro = intro[:-1] + ", וכדלהלן:"
        rpr0 = runs(p)[0].find(q("rPr"))
        for rr in runs(p):
            _parent_of(p, rr).remove(rr)
        under = copy.deepcopy(rpr0) if rpr0 is not None else ET.Element(q("rPr"))
        for old in under.findall(q("u")):
            under.remove(old)
        under.append(ET.Element(q("u"), {q("val"): "single"}))
        for k, seg in enumerate(re.split("[\u0001\u0002]", intro)):
            if seg:
                p.append(make_run(under if k % 2 else rpr0, seg))
        # Every line with its hourly wage (user, 17.12.2026): one line per category and wage, as
        # the Excel sheet prices each month by its wage; past OT_WAGE_LINES wages (a long claim
        # grossed up month by month), one line per category at its average hourly wage
        per_wage = len(wages) <= OT_WAGE_LINES
        # by period (user, 21.12.2026): each wage's lines together, named as in the gross wage
        # paragraph ("התקופה הראשונה: ..."), so the three lines of a rate read as three periods
        names: dict[float, str] = {}
        if per_wage and len(wages) > 1:
            for x in self.wage_runs():
                hw = round(float(x["rec"].get("salary_hourly") or 0), 3)
                if hw in wages:
                    names.setdefault(hw, self.run_name(x))
            if len(names) != len(wages):
                names = {}
        lines = []
        keyed: list[tuple] = []
        for k in sorted(cats, key=lambda k: (k[0], not k[1], k[2])):
            if k[0]:
                label = "שעות נוספות ביום המנוחה" if k[2] > 1.5 + 1e-9 else "שעות עבודה ביום המנוחה"
            elif k[2] <= 1 + 1e-9:
                label = "שעות עבודה רגילות"
            else:
                label = "שעות נוספות"
            status = "שלא שולם בעדן כל שכר" if k[1] else "ששולם בעדן שכר הבסיס בלבד"
            if per_wage:
                rows = sorted(((kw[-1], v) for kw, v in by_wage.items() if kw[:-1] == k and v[1] > 0.005),
                              key=lambda r: first_seen.get(r[0], date.max))
                for w, (hrs, amt) in rows:
                    wt = money3(w)
                    exact = self.exact_hourly(hrs, k[3], amt)  # many hours: a wage like 33.3333
                    if exact and abs(float(num(hrs).replace(",", "")) * float(wt.replace(",", "")) * k[3] - amt) > 0.5:
                        wt = exact
                    keyed.append((first_seen.get(w, date.max), len(keyed),
                                  f"{names[w]}: " if w in names else "",
                                  f"{num(hrs)} {label} {status} * {pct(k[3])} * {wt} ₪ = {money(amt)} ₪"))
            else:
                hrs, amt = cats[k]
                avg = amt / (hrs * k[3]) if hrs > 0 and k[3] > 0 else 0.0
                lines.append(self.calc_line(f"{num(hrs)} {label} {status} * {pct(k[3])} * {money3(avg)} ₪ "
                                            f"(שכר שעתי ממוצע) = {money(amt)} ₪"))
        if names:
            keyed.sort(key=lambda x: (x[0], x[1]))
        lines = [self.calc_line(pre + text) for _, _, pre, text in keyed] + lines
        lines += self.totals("overtime")
        self.doc.insert_after(p, lines)

    @staticmethod
    def exact_hourly(hrs: float, rate: float, amt: float) -> str | None:
        """The hourly wage with 4 or 5 decimals when 3 are not enough for "hours * rate * wage"
        to come within half a shekel of the amount (thousands of hours)."""
        h = float(num(hrs).replace(",", ""))
        if h <= 0 or rate <= 0:
            return None
        w = amt / (hrs * rate)
        for places in (4, 5):
            if abs(h * round(w, places) * rate - amt) <= 0.5:
                return f"{w:,.{places}f}"
        return None

    def severance(self) -> None:
        c = self.c
        h, body = self.section_of("severance")
        if h is None:
            return
        if not c.claimed("severance"):
            self.drop_section("severance")
            return
        sv = c.rr.get("severance") or {}
        r = c.per_right["severance"]
        path = sv.get("path")
        if self.severance_general(body, sv, r):
            return
        last_salary = float((sv.get("last_salary_info") or {}).get("last_salary") or 0)
        # the years in the facts sentence = the years the calculation lines multiply (the
        # severance module's months), not the employment's calendar length: 6.97 years in the
        # sentence and 6.96209 in the line read as two different facts (21.12.2026 audit)
        sev_years = c.years
        if path not in ("contributions", None):
            sr = float(sv.get("severance_rate") or 0)
            fs = sv.get("full_severance") or {}
            ents = [(x["month"], float(x.get("salary_used") or 0), float(x.get("job_scope") or 0),
                     float(x.get("amount") or 0) / sr) for x in fs.get("base_monthly_detail") or []] if sr else []
            yrs = sum(w * sr for _, _, w, _, _ in self.month_rows(ents))
            if yrs > 0:
                sev_years = yrs
        for p in body:
            fill(p, "ותק בשנים", num(sev_years))
        p = self.para_in(body, "שכר היסוד של התובע")
        if p is not None:
            for rr in runs(p)[1:]:
                _parent_of(p, rr).remove(rr)
            runs(p)[0].find(q("t")).text = f"שכרו הקובע של התובע עמד על {money(last_salary)} ₪."
        p = self.para_in(body, "משכך, זכאי התובע לפיצויי פיטורין")
        if p is not None:
            for rr in runs(p)[1:]:
                _parent_of(p, rr).remove(rr)
            t = runs(p)[0].find(q("t"))

            lim_type = sv.get("limitation_type") or "general"

            def base(part: dict, rate: float) -> float:
                # salary × job scope × the PMR's share of its month: a month split into
                # several periods counts once (app/utils/pmr_weights.py)
                return sum(float(x.get("salary_used") or 0) * float(x.get("job_scope") or 0) * month_share(x, rate)
                           * c.mfrac(x["month"], lim_type) for x in part.get("base_monthly_detail") or [])

            full, req = sv.get("full_severance") or {}, sv.get("required_contributions") or {}

            def entries(part: dict, rate: float) -> list[tuple[float, float, float]]:
                return [(x["month"], float(x.get("salary_used") or 0), float(x.get("job_scope") or 0),
                         float(x.get("salary_used") or 0) * float(x.get("job_scope") or 0) * month_share(x, rate)
                         * c.mfrac(x["month"], lim_type)) for x in part.get("base_monthly_detail") or []]

            # Cleaning order: the severance module adds 6% of the OT / rest-day pay and 8.333% of
            # the recreation pay (rights_results.severance.ot_addition / recreation_addition). They
            # are part of the amount, so the claim shows them as lines of their own; without them
            # the lines came to less than the amount the cause states (21.12.2026 audit).
            add_rows = []
            for label, key in (("תשלום בעד שעות נוספות ועבודה ביום המנוחה", "ot_addition"),
                               ("דמי הבראה", "recreation_addition")):
                ad = sv.get(key) or {}
                a_rate = float(ad.get("rate") or 0)
                a_amt = sum(float(x.get("amount") or 0) * c.mfrac(x["month"], lim_type)
                            for x in ad.get("monthly_detail") or [])
                if a_rate > 0 and a_amt > 0.005:
                    add_rows.append((label, a_rate, a_amt / a_rate))
            add_total = sum(r_ * b_ for _, r_, b_ in add_rows)

            def add_lines(main: float) -> list[ET.Element]:
                if not add_rows:
                    return []
                out = [self.item("בנוסף, בהתאם לצו ההרחבה זכאי התובע להפרשות לפיצויים גם בגין:")]
                out += [self.calc_line(f"{label}: {pct(r_)} * {money(b_)} ₪ = {money(r_ * b_)} ₪")
                        for label, r_, b_ in add_rows]
                out.append(self.calc_line(f'סה"כ: {money(main + add_total)} ₪'))
                return out

            lines = []
            # the base spelled out, then "לפיכך" as a paragraph of its own (user, 16.12.2026)
            if path == "contributions":
                t.text = "לפיכך, זכאי התובע להפרשות לפיצויים כדלהלן:"
                rate = float(sv.get('contribution_rate') or 0)
                part = req
                lines.append(self.calc_line(f"{money(base(req, rate))} ₪ * {pct(rate)} = {money(rate * base(req, rate))} ₪"))
                lines += add_lines(rate * base(req, rate))
            else:
                # the determining wage × years × job scope, one line per job scope (user, 17.12.2026)
                t.text = "לפיכך, זכאי התובע לפיצויי פיטורין כדלהלן (שכר קובע * שנות עבודה * היקף משרה):"
                rate = float(sv.get('severance_rate') or 0)
                part = full
                lines += self.years_lines(entries(full, rate), rate)
                lines += add_lines(rate * base(full, rate))
                if path == "section_14_holds":
                    # the required contributions as the module counts them: base + the additions
                    req_rate = float(sv.get('contribution_rate') or 0)
                    req_total = (req_rate * base(req, req_rate) + add_total) if req_rate else float(req.get('grand_total') or 0)
                    lines.append(self.calc_line(f"בניכוי ההפרשות הנדרשות לפיצויים (סעיף 14): {money(req_total)} ₪"))
            ref = self.appendix_ref("severance") or "כמפורט בנספח החישובים"
            if path == "contributions":
                self.doc.insert_before(p, self.base_block(entries(part, rate), ref))
            elif lines:
                lines[-1 if path != "section_14_holds" else -2].append(make_run(self.rpr_calc, f" ({ref})"))
            self.doc.insert_after(p, lines)
        ded = float(r.get("deduction_amount") or 0)
        p = self.para_in(body, "עיון בטבלת ריכוז הנתונים")
        if p is not None:
            if self.mtsh_para(p, "severance", ded) is None:
                self.doc.remove(p)
        p = self.para_in(body, "משכך, זכאי התובע להשלמת פיצויי פיטורים")
        if p is not None:
            fill(p, "השלמת פיצויים", money(float(r.get("after_deductions") or 0)))
            if ded <= 0.005:
                replace_text_in_para(p, "להשלמת פיצויי פיטורים בשיעור כולל של", "לפיצויי פיטורים בסך כולל של")
            if (c.rr.get("severance") or {}).get("path") == "contributions":
                # the order's contributions, not severance under the law (resigned / other stop)
                replace_text_in_para(p, "לפיצויי פיטורים בסך כולל של", "להפרשות לפיצויים בסך כולל של")
                replace_text_in_para(p, "להשלמת פיצויי פיטורים בשיעור כולל של", "להשלמת הפרשות לפיצויים בסך כולל של")
        if c.termination in ("resigned", "other_stop"):
            p = self.para_in(body, "נוכח נסיבות הפיטורין")
            self.doc.remove(p)

    def severance_general(self, body: list[ET.Element], sv: dict, r: dict) -> bool:
        """General industry, fired or resigned as fired (user wording, 10.12.2026): full
        severance = last salary × years, and in the alternative the general pension order's
        contributions, months × salary per salary level. Other cases keep the template text."""
        c = self.c
        full, req = sv.get("full_severance") or {}, sv.get("required_contributions") or {}
        if (c.industry != "general" or sv.get("path") != "section_14_falls"
                or float(full.get("ot_total") or 0) or float(full.get("recreation_total") or 0)):
            return False
        last = float((sv.get("last_salary_info") or {}).get("last_salary") or 0)
        full_total = float(full.get("base_total") or 0)
        if last <= 0 or full_total <= 0:
            return False
        p_years = self.para_in(body, "התובע עבד בשירות הנתבעת במשך")
        p_base = self.para_in(body, "שכר היסוד של התובע")
        p_full = self.para_in(body, "משכך, זכאי התובע לפיצויי פיטורין")
        if p_years is None or p_full is None:
            return False
        rpr = first_rpr(p_years)
        ded = float(r.get("deduction_amount") or 0)
        how = ("התפטר התובע בדין מפוטר" if c.termination == "resigned_as_fired" else "פוטר התובע")
        rate_f = float(sv.get("severance_rate") or 0)
        # last salary × years × job scope, one line per job scope (user, 17.12.2026)
        ylines = self.years_lines([(x["month"], float(x.get("salary_used") or 0), float(x.get("job_scope") or 0),
                                    float(x.get("salary_used") or 0) * float(x.get("job_scope") or 0)
                                    * month_share(x, rate_f)) for x in full.get("base_monthly_detail") or []],
                                  rate_f) if rate_f > 0 else []
        if not ylines or abs(sum(float(x.get("amount") or 0) for x in full.get("base_monthly_detail") or [])
                             - full_total) > 0.01:
            years = full_total / last  # = Σ months × job scope ÷ 12 (severance_rate × months)
            ylines = [self.calc_line(f"{money(last)} ₪ * {num(years, 3)} = {money(full_total)} ₪")]
        if len(ylines) > 1:
            ylines.append(self.calc_line(f'סה"כ: {money(full_total)} ₪'))
        ylines[-1].append(make_run(self.rpr_calc, "." if ded > 0.005 else " בתוספת ריבית והצמדה כדין."))
        new = [clone_para(p_years, [(f"כמפורט לעיל, {how} בנסיבות המזכות אותו על פי דין בפיצויי פיטורים מלאים.", rpr)]),
               # the amount, then the calculation below (user, 21.12.2026)
               clone_para(p_years, [(f"שכרו החודשי האחרון של התובע עמד על {money(last)} ₪ ברוטו ומשכך, זכאי הוא בהתאם לחוק פיצויי פיטורים "
                                     "לקבלת פיצויים בשיעור ", rpr), (f"{money(full_total)} ₪", self.rpr_item_em),
                                    (" כדלהלן:", rpr)]),
               *ylines]
        self.doc.insert_after(p_full, new)
        for p in (p_years, p_base, p_full):
            if p is not None:
                self.doc.remove(p)
        p_ded = self.para_in(body, "עיון בטבלת ריכוז הנתונים")
        p_top = self.para_in(body, "משכך, זכאי התובע להשלמת פיצויי פיטורים")
        if p_ded is not None and self.mtsh_para(p_ded, "severance", ded) is None:
            self.doc.remove(p_ded)
            p_ded = None
        if ded > 0.005:
            if p_top is not None:
                fill(p_top, "השלמת פיצויים", money(float(r.get("after_deductions") or 0)))
            anchor = p_top if p_top is not None else new[-1]
        else:
            if p_top is not None:
                self.doc.remove(p_top)
            anchor = new[-1]
        # In the alternative: the order's contributions, by salary level, claim period only
        rate = float(sv.get("contribution_rate") or 0)
        # one row per salary and job scope, by month_rows: a month worked in part counts as part
        # of a month at its real job scope (not a whole month at a smaller one)
        entries, cut = [], False
        for m in req.get("base_monthly_detail") or []:
            f = c.mfrac(m["month"], "general")
            cut = cut or f < 0.9999
            sal, scope = float(m.get("salary_used") or 0), float(m.get("job_scope") or 0)
            entries.append((m["month"], sal, scope, sal * scope * month_share(m, rate) * f))
        rows = [[w, b, sal, scope, ms] for sal, scope, w, b, ms in self.month_rows(entries)] if rate > 0 else []
        if rate <= 0 or not rows:
            return True
        alt = [clone_para(p_years, [(f"לחילופין יתבע התובע את זכויותיו בהתאם לצו הפנסיה הכללי במסגרתו חוייבה הנתבעת "
                                     f"להפריש סך השווה ל- {pct(rate)} משכר היסוד של התובע אל קופת פיצויים מתאימה.", rpr)]),
               clone_para(p_years, [(f"שכרו של התובע ברוטו {PERIOD if cut else 'במהלך תקופת עבודתו'} היה כדלהלן:", rpr)])]

        def roman(text: str) -> ET.Element:
            el = clone_para(p_years, [(text, rpr)])
            lvl = el.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
            if lvl is not None:
                lvl.set(q("val"), "2")  # i., ii., iii.
            return el

        total = 0.0
        for k, (w, b, sal, scope, ms) in enumerate(rows):
            note = " (לאחר ניכוי תקופת ההתיישנות)" if k == 0 and cut else ""
            total += b
            # the month's salary with its hours × hourly wage, and the job scope (user, 17.12.2026)
            wage = f"{money(sal)} ₪{self.wage_basis(sal, 'monthly', ms)} * {self.scope_txt(scope)}"
            alt.append(roman(f"{num(w, 4)} חוד'{note} * {wage} = {money(b)} ₪."))
        # the total as a roman line of its own, then "משכך" as a lettered item (user, 21.12.2026)
        alt.append(roman(f'סה"כ: {money(total)} ₪.'))
        alt.append(clone_para(p_years, [("משכך, זכאי התובע להשלמת הפרשות לפיצויי פיטורים כדלהלן:", rpr)]))
        alt.append(self.calc_line(f"{money(total)} ₪ * {pct(rate)} = {money(total * rate)} ₪ בתוספת ריבית והצמדה כדין."))
        self.doc.insert_after(anchor, alt)
        return True

    def pension(self) -> None:
        c = self.c
        h, body = self.section_of("pension")
        if h is None:
            return
        if not c.claimed("pension"):
            self.drop_section("pension")
            return
        pn = c.rr.get("pension") or {}
        r = c.per_right["pension"]
        months = pn.get("months") or []
        # rates by date (user 09.12.2026): "6% כחלק מעביד, ומיום 01.01.2017 – 6.5%"
        def ins(m):  # insured wage: general order caps it at the average wage (17.12.2026)
            if m.get("wage_ceiling") is not None:
                return float(m["wage_ceiling"]), 1.0
            return float(m.get("salary_monthly") or 0), float(m.get("job_scope") or 0)
        # Every figure from the pension module's own month rows (rights_results.pension.months):
        # the entitled share (waiting period, age), the first months at the industry order's 6%
        # and the insured wage are the module's, never worked out again here. The claim only
        # takes each month's share inside the claim period (limitation). Recomputing the base
        # here showed whole months before the waiting period ended (user's case, 21.12.2026) and
        # the table rate on the first months that the module pays at 6%.
        first_end = d(pn.get("first_months_end"))

        def share(m) -> float:
            ef = m.get("eligible_fraction")
            return c.mfrac(m["month"]) * (1.0 if ef is None else float(ef))

        def parts(m) -> list[tuple[date, float, float]]:
            """(from, rate, insured base) of a month: its first-months part at 6%, the rest at the
            table rate. base × rate of the parts = the module's base_value × the claim share."""
            f = c.mfrac(m["month"])
            if f <= 0:
                return []
            wage, scope = ins(m)
            ef = float(m.get("eligible_fraction") if m.get("eligible_fraction") is not None else 1)
            low = float(m.get("first_months_share") or 0)
            y_, mo_ = int(m["month"][0]), int(m["month"][1])
            out = []
            if low > 0:
                out.append((date(y_, mo_, 1), float(FIRST_MONTHS_RATE), wage * scope * low * f))
            if ef - low > 1e-12:
                start = first_end if (low > 0 and first_end and first_end.year == y_ and first_end.month == mo_) \
                    else date(y_, mo_, 1)
                out.append((start, float(m.get("pension_rate") or 0), wage * scope * (ef - low) * f))
            return out
        rr_ = self.rate_runs([x for m in months for x in parts(m)])
        base_total = sum(x[2] for x in rr_)
        p = self.para_in(body, "בהתאם לצו ההרחבה וכאמור לעיל")
        if p is not None and rr_:
            rate_txt = f"{pct(rr_[0][1])} כחלק מעביד" + "".join(f", ומיום {fmt_date(x[0])} – {pct(x[1])}" for x in rr_[1:])
            replace_text_in_para(p, "6% כחלק מעביד", rate_txt)
        p = self.para_in(body, "כעולה מהטבלה")
        if p is not None:
            # the base spelled out: salary * months * job scope (user, 16.12.2026); the reference
            # to the pension sheet ends the base (letters by the order of the claim, 12.12.2026)
            entries = [(m["month"], ins(m)[0], ins(m)[1], ins(m)[0] * ins(m)[1] * f)
                       for m in months if (f := share(m)) > 0]
            block = self.base_block(entries, self.appendix_ref("pension"))
            if block:
                self.doc.insert_after(p, block)
                self.doc.remove(p)
            else:
                fill(p, "שכר כולל", money(base_total))
                truncate_from(p, "(לפי")
        p = self.para_in(body, "משכך, זכאי התובע להפרשות פנסיה")
        if p is not None:
            for rr in runs(p)[1:]:
                _parent_of(p, rr).remove(rr)
            runs(p)[0].find(q("t")).text = "לפיכך, זכאי התובע להפרשות לפנסיה כדלהלן:"
        p = self.para_in(body, "6% *")
        if p is not None:
            lines = [self.calc_line((f"{self.run_label(rr_, k)}: " if len(rr_) > 1 else "")
                                    + f"{money(b)} ₪ * {pct(rate)} = {money(rate * b)} ₪") for k, (_, rate, b) in enumerate(rr_)]
            # Cleaning order §9(b) (user decision 11.12.2026): recreation, OT / rest-day pay, travel
            # the module's additions (× the entitled share already); the base shown = addition ÷ rate
            extra = [(label, rate, sum(float(m.get(add) or 0) / rate * f for m in months
                                       if (f := c.mfrac(m["month"])) > 0))
                     for label, add, rate in (
                         ("דמי הבראה", "recreation_addition", float(CLEANING_PENSION_ADDITIONS["recreation"])),
                         ("תשלום בעד שעות נוספות ועבודה ביום המנוחה", "ot_addition", float(CLEANING_PENSION_ADDITIONS["ot"])),
                         ("קצובת נסיעה", "travel_addition", float(CLEANING_PENSION_ADDITIONS["travel"])),
                         ("תוספת ותק", "seniority_bonus_addition", float(CLEANING_PENSION_ADDITIONS["seniority_bonus"])))]
            extra = [x for x in extra if x[2] > 0.005]
            if extra:
                lines.append(self.item("בנוסף, בהתאם לסעיף 9 לצו ההרחבה זכאי התובע להפרשות לתגמולים גם בגין:"))
                lines += [self.calc_line(f"{label}: {pct(rate)} * {money(b)} ₪ = {money(rate * b)} ₪")
                          for label, rate, b in extra]
            if len(rr_) > 1 or extra:
                lines += self.totals("pension", deductions_here=False)
            self.doc.insert_after(p, lines)
            self.doc.remove(p)
        ded = float(r.get("deduction_amount") or 0)
        p = self.para_in(body, "עיון בריכוז נתוני השתכרות")
        if p is not None and self.mtsh_para(p, "pension", ded) is None:
            self.doc.remove(p)
        p = self.para_in(body, "משכך, זכאי התובע להשלמת פנסיה")
        if p is not None:
            fill(p, "השלמת פנסיה", money(float(r.get("after_deductions") or 0)))
            if ded <= 0.005:
                replace_text_in_para(p, "להשלמת פנסיה בשיעור של", "להפרשות לפנסיה בסך של")

    def mtsh_para(self, p: ET.Element, rid: str, ded: float) -> ET.Element | None:
        """What the defendant paid to the fund at מדור מת"ש, deducted in the claim (user, 21.12.2026):
        "עיון בטבלת ריכוז הנתונים ... הפרישה הנתבעת עבורו לקופת X סך כולל של Y ₪. במסגרת תחשיבו
        ניכה התובע את כל הסכומים ... אצל מדור מת"ש שברשות האוכלוסין." and, at its first mention, the
        line 'מצ"ב העתק ריכוז נתוני השתכרות שנתיים מסומן באות X\'.'. None: not cited here."""
        from .excel_appendix import mtsh_cited
        c = self.c
        if not mtsh_cited(c.s, rid):
            return None
        letter = c.letters.get("mtsh_report")
        fund = "לקופת הפיצויים" if rid == "severance" else "לקופת הפנסיה"
        amount = money(ded) if ded > 0.005 else ("[הפרשות לפיצויים]" if rid == "severance" else "[הפרשות לפנסיה]")
        first = not getattr(self, "_mtsh_cited", False)
        self._mtsh_cited = True
        seen = "" if first or not letter else f" (המסומנת באות {letter} לעיל)"
        text = (f"עיון בטבלת ריכוז הנתונים של התובע{seen} מעלה כי במהלך תקופת עבודתו הפרישה הנתבעת עבורו {fund} "
                f"סך כולל של {amount} ₪" + (" (עבור הפרשה לפיצויים והשלמת פיצויים)" if rid == "severance" else "")
                + f". במסגרת תחשיבו ניכה התובע את כל הסכומים שהפרישה הנתבעת עבורו {fund} אצל מדור מת\"ש "
                "שברשות האוכלוסין.")
        rpr = first_rpr(p)
        for rr in runs(p):
            _parent_of(p, rr).remove(rr)
        p.append(make_run(rpr, text))
        if first and letter:
            br = ET.Element(q("r"))
            if rpr is not None:
                br.append(copy.deepcopy(rpr))
            ET.SubElement(br, q("br"))
            p.append(br)
            p.append(make_run(rpr, f'מצ"ב העתק ריכוז נתוני השתכרות שנתיים מסומן באות {letter}.'))
        if ded <= 0.005:
            # no amount yet (a placeholder): a fact at the top of the cause, so the cause's bottom
            # line stays its calculation
            h = self.doc.heading(HEADINGS[rid])
            if h is not None and p in self.doc.blocks:
                self.doc.remove(p)
                self.doc.insert_after(h, [p])
        return p

    def training_fund(self) -> None:
        c = self.c
        h, body = self.section_of("training_fund")
        if h is None:
            return
        if not c.claimed("training_fund"):
            self.drop_section("training_fund")
            return
        tf = c.rr.get("training_fund") or {}
        r = c.per_right["training_fund"]
        md = [{**m, "_f": c.mfrac(m["month"])} for m in tf.get("monthly_detail") or [] if float(m.get("month_required") or 0) > 0]
        md = [m for m in md if m["_f"] > 0]
        groups: dict[float, float] = OrderedDict()
        for m in md:
            for sg in m.get("segments") or []:
                rate = float(sg.get("employer_rate") or 0)
                if rate > 0:
                    groups[rate] = groups.get(rate, 0.0) + float(sg.get("segment_required") or 0) / rate * m["_f"]
        base_total = sum(groups.values())
        # The employee's share is not claimed and not mentioned anywhere (user, 11.12.2026)
        for q_ in body:
            if ' ו-1% ע"ח העובד' in ptext(q_):
                replace_text_in_para(q_, ' ו-1% ע"ח העובד', "")
        if c.industry != "construction":
            p = self.para_in(body, "בצו ההרחבה לשנת 2010")
            if p is not None:
                for rr in runs(p)[1:]:
                    _parent_of(p, rr).remove(rr)
                # cleaning: the source of the right as approved for the normative framework (09.12.2026);
                # other industries (a personal agreement) stay for the lawyer
                cleaning = c.industry == "cleaning" and not c.inp.get("training_fund_tiers")
                runs(p)[0].find(q("t")).text = TRAINING_FUND_SOURCE_CLEANING if cleaning else "[מקור הזכאות לקרן השתלמות]"
        elif self.training_6y_clause():
            p = self.para_in(body, "בצו ההרחבה לשנת 2010")
            if p is not None:
                replace_text_in_para(p, '2.5% ע"ח המעביד', '2.5% ע"ח המעביד, ולאחר צבירת ותק ענפי של 6 שנים '
                                                            'להפרשה בשיעור 5% ע"ח המעביד')
        months_sorted = sorted({tuple(m["month"]) for m in md})
        # each month's base as the module computed it (segment_required ÷ rate), its share in
        # the claim period; the months of entitlement in the facts = the months the base lines
        # count, not the calendar months touched (19 in the facts, 18 in the lines; 21.12.2026 audit)
        tf_entries = []
        for m in md:
            b_m = sum(float(sg.get("segment_required") or 0) / float(sg.get("employer_rate"))
                      for sg in m.get("segments") or [] if float(sg.get("employer_rate") or 0) > 0) * m["_f"]
            # salary_base already holds the recreation component (cleaning, training_fund module)
            tf_entries.append((m["month"], float(m.get("salary_base") or 0), float(m.get("job_scope") or 0), b_m))
        tf_months = sum(r_[2] for r_ in self.month_rows(tf_entries))
        for p in body:
            if months_sorted:
                fill(p, "חודש תחילת הזכאות", ym(months_sorted[0]))
                fill(p, "חודשי זכאות", months_label_txt(tf_months))
            fill(p, "שכר לתקופה", money(base_total))
        p = self.para_in(body, "שכרו הכולל של התובע לתקופה")
        if p is not None:
            # the base spelled out: salary * months * job scope (user, 16.12.2026)
            entries = tf_entries
            recs = {tuple(m["month"]): float(m.get("recreation_component") or 0) for m in md}

            def tf_basis(sal: float, ms: list) -> str:
                rec = recs.get(tuple(ms[0]), 0.0) if ms else 0.0
                if rec <= 0.005:
                    return self.wage_basis(sal, "monthly", ms)
                inner = self.wage_basis(sal - rec, "monthly", ms)[2:-1]
                if not re.search(r"\d", inner):  # a description only ("שכר חודשי ברוטו"): the figure first
                    inner = f"{money(sal - rec)} ₪" + (f" {inner}" if inner else "")
                return f" ({inner} + {money(rec)} ₪ רכיב הבראה)"
            block = self.base_block(entries, self.appendix_ref("training_fund"), tf_basis)
            if block:
                self.doc.insert_after(p, block)
                self.doc.remove(p)
            else:
                truncate_from(p, "(")
        p = self.para_in(body, "משכך, זכאי היה התובע להפרשות לקרן השתלמות")
        if p is not None:
            for rr in runs(p)[1:]:
                _parent_of(p, rr).remove(rr)
            runs(p)[0].find(q("t")).text = "לפיכך, זכאי התובע להפרשות לקרן השתלמות כדלהלן:"
        ded = float(r.get("deduction_amount") or 0)
        p = self.para_in(body, "הנתבעת לא הפרישה")
        if p is not None and ded > 0.005:
            for rr in runs(p)[1:]:
                _parent_of(p, rr).remove(rr)
            runs(p)[0].find(q("t")).text = f"הנתבעת הפרישה לתובע לקרן השתלמות סך של {money(ded)} ₪ בלבד."
        p = self.para_in(body, "2.5%X")
        if p is not None:
            lines = [self.calc_line(f"{money(b)} ₪ * {pct(rate)} = {money(rate * b)} ₪") for rate, b in groups.items()]
            lines += self.totals("training_fund", suffix=" בתוספת ריבית והצמדה כדין.")
            self.doc.insert_after(p, lines)
            self.doc.remove(p)

    def recreation(self) -> None:
        c = self.c
        h, body = self.section_of("recreation")
        if h is None:
            return
        if not c.claimed("recreation"):
            self.drop_section("recreation")
            return
        rc = c.rr.get("recreation") or {}
        # the claim period only: each work year by its part inside it (user, 10.12.2026)
        years = [{**y, "_f": c.frac(d(y.get("year_start")) or d(y.get("year_end")), d(y.get("year_end")))}
                 for y in rc.get("years") or []]
        years = [y for y in years if y["_f"] > 0 and float(y.get("entitled_value") or 0) > 0.005]
        ws = c.win_start("general")
        if c.industry != "construction":
            self.doc.remove(self.para_in(body, 'עפ"י אישור התמ"ת'))
        else:
            # industry seniority from the seniority module (user, 11.12.2026), not placeholders
            p = self.para_in(body, 'עפ"י אישור התמ"ת')
            tot = float((c.s.get("seniority_totals") or {}).get("total_industry_years") or 0)
            if p is not None and tot > 0:
                self._set_text(p, 'עפ"י אישור התמ"ת, במועד סיום עבודתו בשירות הנתבעת היה התובע בעל ותק של '
                                  f"{num(tot)} שנים בענף הבניה.")
        p = self.para_in(body, "משכך, ובהתאם להוראות צו ההרחבה")
        if p is not None:
            fill(p, "ימי הבראה", num(sum(float(y.get("entitled_days") or 0) * y["_f"] for y in years)))
            replace_text_in_para(p, " בשנתיים האחרונות לעבודתו",
                                 " " + PERIOD if c.barred() else " במהלך תקופת עבודתו")
            replace_text_in_para(p, "לשנת 2015 ", "")
        self.fix_scope_paras(body)
        p = self.para_in(body, "[ימי הבראה] יום *")
        if p is not None:
            lines = []
            any_terms = False
            for y in years:
                segs = y.get("segments") or []
                ys = d(y.get("year_start"))
                if ws and ys and ys < ws:
                    ys = ws
                head = f"שנת עבודה {y.get('year_number')} ({fmt_date(ys)}-{fmt_date(d(y.get('year_end')))}): "
                days = float(y.get("entitled_days") or 0) * y["_f"]
                val = float(y.get("entitled_value") or 0) * y["_f"]
                def dd_(n: str) -> str:  # "יום אחד", not "1 ימים"
                    return "יום אחד" if n == "1" else f"{n} ימים"

                # every year: days * day value = the year's amount (user, 16.12.2026); a day value
                # that changed within the year: each part on the same line
                parts = [(float(sg.get("day_value") or 0), float(sg.get("segment_value") or 0) * y["_f"])
                         for sg in segs if float(sg.get("day_value") or 0) > 0 and float(sg.get("segment_value") or 0) > 0]
                # spelled out as the Excel sheet computes it (user, 17.12.2026): days by seniority ×
                # share of the year × job scope × day value, per day value
                full_line = self.recreation_terms(y)
                if full_line:
                    lines.append(self.calc_line(head + f"{full_line} = {money(val)} ₪"))
                    any_terms = True
                elif len(segs) == 1 and days > 0:
                    dv = float(segs[0].get('day_value') or 0)
                    lines.append(self.calc_line(head + f"{dd_(exact_days(days, dv, val))} * {money(dv)} ₪ = {money(val)} ₪"))
                elif len(parts) > 1 and abs(sum(v for _, v in parts) - val) < 0.01:
                    lines.append(self.calc_line(head + " + ".join(
                        f"({dd_(exact_days(v / dv, dv, v))} * {money(dv)} ₪)" for dv, v in parts) + f" = {money(val)} ₪"))
                else:
                    lines.append(self.calc_line(head + f"{days_txt(days)} = {money(val)} ₪"))
            # agriculture / gardening temporary worker: a share of the wage instead of recreation
            temp = 0.0
            for t in rc.get("temp_pay_months") or []:
                ty, tm = int(t["month"][0]), int(t["month"][1])
                temp += float(t.get("amount") or 0) * c.frac(date(ty, tm, 1), date(ty, tm, monthrange(ty, tm)[1]))
            if temp >= 0.005:
                rate = float((rc.get("temp_pay_months") or [{}])[0].get("rate") or 0)
                lines.append(self.calc_line(temp_pay_line(rate, temp)))
            lines += self.totals("recreation", suffix=" בתוספת ריבית והצמדה כדין.")
            self.doc.insert_after(p, lines)
            self.doc.remove(p)
            lead = self.para_in(body, "אשר על כן, ובכפוף להוראות ההתיישנות")
            if lead is not None and any_terms:
                replace_text_in_para(lead, "כדלקמן:", "כדלקמן (ימי הבראה לפי ותק * חלק השנה * היקף משרה * ערך יום):")

    def recreation_terms(self, y: dict) -> str | None:
        """"6 ימים * 0.94521 * 100% * 378.00 ₪ + 6 ימים * 0.05479 * 100% * 418.00 ₪": the Excel
        rows of a work year (one per day value); a factor of 1 (a whole year) is left out. None
        when the parts do not add up to the year's amount."""
        base = float(y.get("base_days") or 0)
        scope = float(y.get("avg_scope") or 0)
        part = y["partial_fraction"] if y.get("is_partial") and y.get("partial_fraction") is not None else 1.0
        segs = [sg for sg in y.get("segments") or [] if float(sg.get("day_value") or 0) > 0]
        if base <= 0 or scope <= 0 or not segs:
            return None
        total = sum(base * part * float(sg.get("weight") or 0) * y["_f"] * scope * float(sg["day_value"]) for sg in segs)
        if abs(total - float(y.get("entitled_value") or 0) * y["_f"]) > 0.01:
            return None
        n = "יום אחד" if abs(base - 1) < 1e-9 else f"{num(base, 4)} ימים"
        out = []
        for sg in segs:
            f = part * float(sg.get("weight") or 0) * y["_f"]
            # the share of the year always shown, also a whole one, so the line follows the formula
            # in the lead (user, 20.12.2026)
            # a whole year needs no share: only a part of a year shows it (user, 21.12.2026)
            k = f * 12
            if abs(f - 1) < 1e-9:
                t = n
            elif abs(k - round(k)) < 1e-6 and 0 < round(k) < 12:
                # a part of a year in whole months: "2/12 (2 חודשים מתוך 12)" (user, 21.12.2026)
                mm = "חודש אחד" if round(k) == 1 else f"{round(k)} חודשים"
                t = f"{n} * {round(k)}/12 ({mm} מתוך 12)"
            else:
                t = f"{n} * {self.factor(f)}"
            out.append(f"{t} * {self.scope_txt(scope)} * {money(float(sg['day_value']))} ₪")
        return " + ".join(f"({t})" for t in out) if len(out) > 1 else out[0]

    def vacation(self) -> None:
        c = self.c
        h, body = self.section_of("vacation")
        if h is None:
            return
        if not c.claimed("vacation"):
            self.drop_section("vacation")
            return
        vc = c.rr.get("vacation") or {}
        r = c.per_right["vacation"]
        years = [y for y in vc.get("years") or [] if float(y.get("claimable_value") or 0) > 0.005]
        # months inside the vacation limitation window
        win = next((w for w in (c.s.get("limitation_results") or {}).get("windows", []) if w.get("type_id") == "vacation"), None)
        months = None
        if win and c.first_day and c.last_day:
            start = max(d(win.get("effective_window_start")) or c.first_day, c.first_day)
            # the months actually worked (21.07.2022-07.10.2023 = about 14.5), not the calendar
            # months touched (16; user's real case, 21.12.2026), and a break between employment
            # periods counts for nothing (user, 10.12.2026): each month's employed days ÷ its days,
            # the same months the calculation lines count (Ctx.worked_months)
            months = c.worked_months(start)
        p = self.para_in(body, "התובע פוטר מעבודתו")
        if p is not None:
            if c.termination in ("resigned", "other_stop"):
                replace_text_in_para(p, "התובע פוטר מעבודתו במהלך", "עבודת התובע הסתיימה במהלך")
            if c.last_day:
                fill(p, "חודש הסיום", month_name(c.last_day))
            if months is not None:
                months_label = months_label_txt(months)
            fill(p, "מס' חודשים", months_label if months else None)
            # by the case (user, 21.12.2026): "בהתאם לפסיקה" only when the claim reaches back more
            # than three years (the case law adds the current year), "ולאחר ניכוי תקופת
            # ההתיישנות" and "האחרונים" only when part of the employment is time-barred
            if months is not None:
                barred = start > c.first_day
                words = ("ובהתאם לפסיקה " if months > 36 else "") + ("ולאחר ניכוי תקופת ההתיישנות" if barred else "")
                words = words.strip()
                replace_text_in_para(p, "ומשכך ובהתאם לפסיקה ולאחר ניכוי תקופת ההתיישנות, ",
                                     f"ומשכך {words}, " if words else "ומשכך, ")
                if not barred:
                    replace_text_in_para(p, " עבודתו האחרונים", " עבודתו")
                if months_label == "1":
                    replace_text_in_para(p, "עבור 1 חודשי עבודתו", "עבור חודש עבודתו")
                if not ptext(p).rstrip().endswith((".", ":")):
                    plain_tail(p, ".")
        self.fix_scope_paras(body)
        vals = {round(float(y.get("avg_daily_salary") or 0), 2) for y in years}
        p = self.para_in(body, "בהתאם לצווי ההרחבה ולותקו הענפי")
        if p is not None and c.industry != "construction":
            # industry seniority is a construction notion (user 09.12.2026: general = the Annual Leave Law)
            replace_text_in_para(p, "בהתאם לצווי ההרחבה ולותקו הענפי של התובע", VACATION_SOURCE[c.industry] + "," if c.industry in VACATION_SOURCE else "בהתאם לצו ההרחבה")
        if p is not None:
            if len(vals) == 1:
                # user, 10.12.2026: no "בהתאם לחוק חופשה שנתית..." opening here
                for rr in runs(p)[1:]:
                    _parent_of(p, rr).remove(rr)
                # redemption at the wage on termination (Annual Leave Law §13, user 17.12.2026)
                runs(p)[0].find(q("t")).text = (f"שכרו היומי של התובע במועד סיום עבודתו עמד על "
                                                f"{money(vals.pop())} ₪ ברוטו.")
            else:
                self.doc.remove(p)
        p = self.para_in(body, "בהתאם להוראות צו ההרחבה זכאי התובע ל-")
        if p is not None:
            if c.industry == "general":
                replace_text_in_para(p, "בהתאם להוראות צו ההרחבה זכאי", VACATION_SOURCE["general"] + ", זכאי")
            claim_days = sum(float(y.get("claimable_days") or 0) for y in years)
            fill(p, "ימי חופשה", num(claim_days))
            truncate_from(p, "\n")
            strip_trailing_tabs(p)
            lines = [self.vacation_line(y) for y in years]
            # the user's wording (21.12.2026), a lettered item; the years' lines under it (i., ii.)
            src = "בהתאם לחוק" if c.industry == "general" else "בהתאם להוראות צו ההרחבה"
            self._set_text(p, f"{src} ובהתאם לתקופת ולהיקף עבודת התובע זכאי הוא ל-{num(claim_days)} ימי חופשה וכדלהלן:")
            if vc.get("deduct_used_days"):
                used_days = sum(float(y.get("used_days_applied") or 0) for y in years)
                if used_days > 0.005:
                    lines.append(self.calc_line(f"(לאחר ניכוי {num(used_days)} ימי חופשה שנוצלו)"))
            if len(lines) > 1 and float(r.get("deduction_amount") or 0) > 0.005:
                lines.append(self.calc_line('סה"כ: ', f"{money(float(r.get('after_limitation') or 0))} ₪"))
            self.doc.insert_after(p, lines)
        ded = float(r.get("deduction_amount") or 0)
        p = self.para_in(body, "מסכום זה יש לנכות")
        if p is not None:
            if ded > 0.005:
                fill(p, "הפרשות לחופשה", money(ded))
            else:
                self.doc.remove(p)
        p = self.para_in(body, 'סה"כ, על הנתבעת לשלם')
        if p is not None:
            fill(p, "חופשה לאחר ניכוי", money(float(r.get("after_deductions") or 0)))

    def vacation_line(self, y: dict) -> ET.Element:
        """A year of vacation (user, 17.12.2026), as the Excel sheet computes it: the days for a
        full year (by seniority) × the share of the year in the claim period, less the days used,
        × the year's average daily wage, with the hours × hourly wage behind it."""
        daily = float(y.get("avg_daily_salary") or 0)
        value = float(y.get("claimable_value") or 0)
        cf = float(y.get("claimable_fraction") or 0)
        part = y["partial_fraction"] if y.get("is_partial") and y.get("partial_fraction") is not None else 1.0
        parts = y.get("seniority_parts") or [{"fraction": part, "weighted_base_days": y.get("weighted_base_days")}]
        terms: list[tuple[float, float]] = []
        for pt in parts:  # neighbouring parts with the same days are one term, as in the Excel rows
            base, fr = float(pt.get("weighted_base_days") or 0), float(pt.get("fraction") or 0) * cf
            if terms and abs(terms[-1][0] - base) < 1e-9:
                terms[-1] = (base, terms[-1][1] + fr)
            else:
                terms.append((base, fr))
        entitled = sum(b * f for b, f in terms)
        used = entitled - float(y.get("claimable_days") or 0)
        wage = f"{money(daily)} ₪{self.termination_daily_basis(daily)}"
        floor_line = self.vacation_floor_line(y, wage, value)
        if floor_line is not None:
            return floor_line
        if not terms or abs(entitled - float(y.get("entitled_days") or 0) * cf) > 1e-6 or used < -1e-6:
            days = exact_days(float(y.get("claimable_days") or 0), daily, value)
            return self.calc_line(f"{y['year']}: {days} ימים * {wage} = {money(value)} ₪")

        def term(b: float, f: float) -> str:
            n = "יום אחד" if abs(b - 1) < 1e-9 else f"{num(b, 4)} ימים"
            return n if abs(f - 1) < 1e-9 else f"{n} * {self.factor(f)}"
        txt = " + ".join(term(b, f) for b, f in terms)
        if used > 1e-6:
            txt += f" - {num(used, 4)} ימים שנוצלו"
        if len(terms) > 1 or used > 1e-6:
            txt = f"({txt})"
        return self.calc_line(f"{y['year']}: {txt} * {wage} = {money(value)} ₪")

    def vacation_floor_line(self, y: dict, wage: str, value: float):
        """A partial year (Annual Leave Law §3(ב)-(ג)): the full-year days × work days ÷ 240 (or 200),
        a part of a day dropped (user, 20.12.2026: every cause spells out its calculation). None when
        the year is not that simple case."""
        from math import floor
        part = y.get("partial_fraction")
        base = float(y.get("weighted_base_days") or 0)
        days = float(y.get("claimable_days") or 0)
        if (not y.get("is_partial") or part is None or y.get("seniority_parts") or base <= 0
                or abs(float(y.get("claimable_fraction") or 0) - 1) > 1e-9
                or abs(float(y.get("entitled_days") or 0) - days) > 1e-9):
            return None
        part = float(part)
        for thr in (240, 200):
            wd = part * thr
            if abs(wd - round(wd)) < 1e-6 and floor(base * part + 1e-9) == round(days):
                exact = base * part
                n = "יום אחד" if round(days) == 1 else f"{num(days)} ימים"
                dropped = "" if abs(exact - days) < 1e-9 else f" = {num(exact, 2)} ימים, ובהשמטת חלק היום: {n}"
                if abs(part - 1) < 1e-9:  # the year's work days reached a full year: no fraction
                    return self.calc_line(f"{y['year']}: {num(base)} ימים * {wage} = {money(value)} ₪")
                # where the work days come from (user, 21.12.2026)
                return self.calc_line(f"{y['year']}: ({num(base)} ימים * {round(wd)} ימי עבודה בפועל בשנת {y['year']} "
                                      f"÷ {thr} ימי עבודה בשנה מלאה{dropped}) "
                                      f"* {wage} = {money(value)} ₪")
        return None

    def seven_day_week(self) -> bool:
        runs_ = self.tl.runs(lambda b: b.text.days if b.text else None)
        return bool(runs_) and all(str(r.value) in ("7", "שבעה") for r in runs_)

    def holidays_basis(self, body: list[ET.Element]) -> None:
        """Why holidays are claimed (user, 12.12.2026): every industry, construction included, claims by
        the Hebrew calendar for want of an agreement (the "forced leave" sentence is gone), and a
        seven-day worker for every holiday. The days around a holiday always follow."""
        c = self.c
        p = self.para_in(body, "פעילות הנתבעת נעשתה על פי לוח החגים")
        if p is None:
            return
        self._set_text(p, "לצרכי התביעה ובהיעדר כל הסכם עבודה יחשב התובע את רכיב תביעה זה על בסיס "
                          "לוח השנה העברי על פיו פעלה הנתבעת.")
        extra = []
        if self.seven_day_week():
            extra.append("התובע הועסק על בסיס יומיומי שבעה ימים בשבוע ומשכך היה זכאי לתשלום בגין כל ימי החג "
                         "שבתקופה הרלוונטית.")
        extra.append("התובע יטען כי נוכח מאפייני עבודתו יש לראות אף חגים בהם לא עבד לפני ו/או אחרי החגים כימים "
                     "המזכים לקבלת זכות זו וזאת לאור הפסיקה הרואה בהיעדרות זו כהיעדרות בהסכמת המעסיק.")
        self.doc.insert_after(p, [clone_para(p, [(t, first_rpr(p))]) for t in extra])

    def days_per_week(self) -> tuple[float, bool] | None:
        """(work days a week by the pattern, averaged over the claim period; whether it is the
        same in every period). None when a pattern can't be read."""
        c = self.c
        parts = []
        for b in self.tl.blocks:
            if b.text is None or b.text.days_num is None or b.start is None or b.end is None:
                return None
            w = ((b.end - b.start).days + 1) * c.frac(b.start, b.end)
            if w > 0:
                parts.append((w, b.text.days_num))
        if not parts:
            return None
        avg = sum(w * v for w, v in parts) / sum(w for w, _ in parts)
        return avg, len({round(v, 6) for _, v in parts}) == 1

    def holiday_days_sentence(self) -> str | None:
        """"התובע עבד בממוצע כ-5.5 ימים בשבוע במהלך התקופה שלא התיישנה" (user, 12.12.2026):
        the pattern's days a week, averaged over the claim period. Constant whole days keep the
        template's sentence (None)."""
        c = self.c
        got = self.days_per_week()
        if got is None:
            return None
        avg, constant = got
        if constant and abs(avg - round(avg)) < 1e-9:
            return None
        when = PERIOD if c.barred() else "במהלך כל תקופת עבודתו"
        return f"התובע עבד בממוצע כ-{num(avg, 1)} ימים בשבוע {when}."

    DAY_NAMES = {"Sunday": "ראשון", "Monday": "שני", "Tuesday": "שלישי", "Wednesday": "רביעי",
                 "Thursday": "חמישי", "Friday": "שישי", "Saturday": "שבת"}

    def holidays_table(self, per_year: list[dict]) -> ET.Element | None:
        """The holidays claimed, by date (user, 15.12.2026): the claim period only, those that
        did not fall on a rest day; the election day per year. No legal source in the table."""
        rows: list[list[str]] = []
        for y in per_year:
            hs = [x for x in y.get("holidays") or [] if x.get("entitled")]
            for k, x in enumerate(sorted(hs, key=lambda x: x.get("gregorian_date") or "")):
                g = d(x.get("gregorian_date"))
                rows.append([str(y["year"]) if k == 0 else "", x.get("name") or "",
                             fmt_date(g) if g else "", self.DAY_NAMES.get(x.get("day_of_week") or "", "")])
            if y.get("election_day_entitled"):
                share = float(y.get("_ef") or 1)
                rows.append(["" if hs else str(y["year"]),
                             "יום בחירה" + ("" if share >= 1 - 1e-9 else f" (חלק יחסי: {share:.2f})"), "", ""])
        if not rows:
            return None
        # inside the text's margins, every row on one line (user, 21.12.2026); centred under the
        # text of the lettered item it belongs to, the same gap on both sides (user, 21.12.2026:
        # centred on the page it looked shifted to the right of the item's text)
        widths = [900, 2900, 1450, 1350]
        tbl = self.build_table(["שנה", "החג", "תאריך", "יום בשבוע"], widths, rows)
        tpr = tbl.find(q("tblPr"))
        if tpr is not None:
            jc = tpr.find(q("jc"))
            if jc is not None:
                tpr.remove(jc)
            room = self.text_width() - int(ITEM_TEXT_INDENT)
            ind = int(ITEM_TEXT_INDENT) + max((room - sum(widths)) // 2, 0)
            ti = tpr.find(q("tblInd"))
            if ti is None:
                ti = ET.Element(q("tblInd"))
                after = [k for k, el in enumerate(tpr) if el.tag in (q("tblStyle"), q("tblpPr"), q("tblOverlap"),
                                                                    q("bidiVisual"), q("tblStyleRowBandSize"),
                                                                    q("tblStyleColBandSize"), q("tblW"))]
                tpr.insert(after[-1] + 1 if after else 0, ti)
            ti.set(q("w"), str(ind))  # from the start (right) margin: the table is bidiVisual
            ti.set(q("type"), "dxa")
        return tbl

    def text_width(self) -> int:
        """The page's text width in twips (page width less both margins, the last section)."""
        sz = self.doc.root.find(f".//{q('sectPr')}/{q('pgSz')}")
        mar = self.doc.root.find(f".//{q('sectPr')}/{q('pgMar')}")
        try:
            return int(sz.get(q("w"))) - int(mar.get(q("right"))) - int(mar.get(q("left")))
        except (AttributeError, TypeError, ValueError):
            return 8306  # A4, 1800 margins: the template's

    def holidays_check_sentence(self, per_year: list[dict], due: float) -> str:
        """ "מבדיקה שערך התובע בלוח השנה העברי עולה כי במהלך התקופה הרלוונטית זכאי הוא ל-X ימי חג
        אשר לא חלו בימי המנוחה (ימי שישי ושבת) וכמפורט בנספח X" (user, 12.12.2026). The rest
        days are the form's rest day, and its eve when a holiday there was not due because the
        week had five work days (holidays/SKILL.md)."""
        from app.export.claim_periods import EVE_NAME, REST_NAME
        from app.modules.holidays import get_industry_rules
        c = self.c
        rest_day = c.inp.get("rest_day") or "saturday"
        rest, eve = REST_NAME.get(rest_day, "שבת"), EVE_NAME.get(rest_day, "שישי")
        reasons = [x.get("exclude_reason") or "" for y in per_year for x in y.get("holidays") or []
                   if x.get("employed_on_date") and not x.get("before_seniority")]
        eve_out = any("ערב מנוחה" in r for r in reasons)
        days = [b.text.days_num for b in self.tl.blocks if b.text is not None and b.text.days_num is not None
                and c.frac(b.start, b.end) > 0]
        five_only = bool(days) and max(days) <= 5 + 1e-9
        s = f"מבדיקה שערך התובע בלוח השנה העברי עולה כי במהלך התקופה הרלוונטית זכאי הוא ל-{num(due)} ימי חג"
        # an election day in a partly barred year counts by the year's share, so the days in the
        # sum below differ from this count (user, 12.12.2026: explain it here)
        if any(0 < float(y.get("_ef") or 0) < 1 - 1e-9 for y in per_year):
            s += " (מתוכם יום בחירה, שחושב לפי החלק היחסי של השנה שלא התיישן)"
        if not get_industry_rules(c.industry).pay_on_rest_day:
            if five_only:
                s += f" אשר לא חלו בימי המנוחה (ימי {eve} ו{rest})"
            elif eve_out:
                s += f" אשר לא חלו בימי המנוחה (ימי {rest}, וימי {eve} בשבועות של חמישה ימי עבודה)"
            else:
                s += f" אשר לא חלו ביום המנוחה (ימי {rest})"
        return s + "."  # the appendix: a line of its own at the section's end (appendix_refs)

    def holidays(self) -> None:
        c = self.c
        h, body = self.section_of("holidays")
        if h is None:
            return
        if not c.claimed("holidays"):
            self.drop_section("holidays")
            return
        hd = c.rr.get("holidays") or {}
        # the claim period only (user, 10.12.2026): holidays dated inside it, the election day
        # by its year's share, as the limitation phase counts them
        per_year = []
        for y in hd.get("per_year") or []:
            yy = int(y["year"])
            hs = [x for x in y.get("holidays") or []
                  if c.frac(d(x.get("gregorian_date")), d(x.get("gregorian_date"))) > 0]
            ef = c.frac(date(yy, 1, 1), date(yy, 12, 31)) if y.get("election_day_entitled") else 0.0
            amt = y.get("claimable_claim")
            amt = float(amt) if amt is not None else (
                sum(float(x.get("claim_amount") or 0) for x in hs if x.get("entitled"))
                + float(y.get("election_day_value") or 0) * ef)
            if not hs and ef <= 0:
                continue
            per_year.append({**y, "holidays": hs, "election_day_entitled": ef > 0, "_ef": ef, "total_claim": amt,
                             "total_entitled_days": sum(1 for x in hs if x.get("entitled")) + ef})
        rest_reasons = ("מנוחה",)
        fell: dict[int, list[str]] = OrderedDict()
        considered = 0
        for y in per_year:
            for x in y.get("holidays") or []:
                if not x.get("employed_on_date") or x.get("before_seniority"):
                    continue
                reason = x.get("exclude_reason") or ""
                if x.get("entitled"):
                    considered += 1
                elif any(k in reason for k in rest_reasons):
                    considered += 1
                    fell.setdefault(int(y["year"]), []).append(x.get("name") or "")
        any_election = any(y.get("election_day_entitled") for y in per_year)
        fell_count = sum(len(v) for v in fell.values())
        total_days = sum(float(y["total_entitled_days"]) for y in per_year)
        for p in body:
            fill(p, "ימי חג בשנה", "10" if any_election else "9")
            if c.barred():
                replace_text_in_para(p, "במהלך [שנות עבודה] שנות עבודתו", PERIOD)
            else:  # "במהלך שנת עבודתו בשירות הנתבעת זכאי..." (user, 21.12.2026)
                yrs = num(c.years)
                replace_text_in_para(p, "במהלך [שנות עבודה] שנות עבודתו",
                                     "במהלך " + ("שנת עבודתו" if yrs == "1" else f"{yrs} שנות עבודתו") + " בשירות הנתבעת")
            fill(p, "שנות עבודה", num(c.years))
            fill(p, "ימי חג בתקופה", num(considered + sum(1 for y in per_year if y.get("election_day_entitled"))))
            fill(p, "ימי חג שנפלו", str(fell_count))
        self.fix_scope_paras(body)
        self.holidays_basis(body)
        p = self.para_in(body, "התובע עבד [ימי עבודה בשבוע]")
        avg = self.holiday_days_sentence()
        if p is not None and avg:
            self._set_text(p, avg)
        elif p is not None:
            value, sentence = self.days_text()
            if sentence:
                for rr in runs(p)[1:]:
                    _parent_of(p, rr).remove(rr)
                runs(p)[0].find(q("t")).text = sentence
            else:
                fill(p, "ימי עבודה בשבוע", value)
            if c.barred():
                replace_text_in_para(p, "במהלך כל תקופת עבודתו", PERIOD)
        # "מבדיקה שערך התובע..." (user's wording, 12.12.2026): the days due, the rest days named
        # by the form's rest day, and the Excel sheet that lists them. Replaces the list of
        # holidays that fell on the rest day.
        p104 = self.para_in(body, "מעיון בלוח השנה העברי")
        p105 = self.para_in(body, "[שנה]- [חג]")
        if p104 is not None:
            # the days counted above less those on the rest days: 68 - 15 = 53 (Yasser)
            due = considered + sum(1 for y in per_year if y.get("election_day_entitled")) - fell_count
            self._set_text(p104, self.holidays_check_sentence(per_year, due))
            tbl = self.holidays_table(per_year)
            if tbl is not None:
                self._set_text(p104, ptext(p104)[:-1] + ", ואלה הם:")
                self.doc.insert_after(p104, [tbl])
        if p105 is not None:
            self.doc.remove(p105)
        p = self.para_in(body, "משכך זכאי התובע לדמי חגים")
        if p is not None:
            values = {round(float(x.get("day_value") or 0), 2) for y in per_year for x in (y.get("holidays") or []) if x.get("entitled")}
            values |= {round(float(y.get("election_day_value") or 0), 2) for y in per_year if y.get("election_day_entitled")}
            full = float(c.per_right["holidays"].get("after_limitation") or 0)
            lines: list[ET.Element] = []
            # agriculture / gardening temporary worker: 2% of the wage instead of holidays
            temp = 0.0
            for y in hd.get("per_year") or []:
                for t in y.get("temp_pay_months") or []:
                    ty, tm = int(t["month"][0]), int(t["month"][1])
                    temp += float(t.get("amount") or 0) * c.frac(
                        date(ty, tm, 1), date(ty, tm, monthrange(ty, tm)[1]))
            single = len(values) == 1 and temp < 0.005
            if single:
                v = values.pop()
                fill(p, "ימי חג זכאים", exact_days(total_days, v, full))
                fill(p, "שכר יומי", money(v))
                fill(p, "סכום דמי חגים", money(full))
                # the hours × hourly wage behind the daily wage (user, 17.12.2026)
                basis = self.wage_basis(v, "daily")
                if basis:
                    replace_text_in_para(p, f"{money(v)} ₪", f"{money(v)} ₪{basis}")
            else:
                for rr in runs(p)[1:]:
                    _parent_of(p, rr).remove(rr)
                runs(p)[0].find(q("t")).text = "משכך זכאי התובע לדמי חגים כדלהלן:"
                for y in per_year:
                    yt = sum(float(t.get("amount") or 0) * c.frac(
                        date(int(t["month"][0]), int(t["month"][1]), 1),
                        date(int(t["month"][0]), int(t["month"][1]), monthrange(int(t["month"][0]), int(t["month"][1]))[1]))
                        for t in y.get("temp_pay_months") or [])
                    amt = float(y.get("total_claim") or 0) - yt
                    if amt > 0.005:
                        lines += self.holiday_year_lines(y, amt)
                if temp >= 0.005:
                    t_rate = next((float(t.get("rate") or 0) for y in hd.get("per_year") or []
                                   for t in y.get("temp_pay_months") or [] if t.get("rate")), 0.0)
                    lines.append(self.calc_line(temp_pay_line(t_rate, temp)))
            r = c.per_right["holidays"]
            # The template's own "בתוספת ריבית" line after the amount: the bottom line carries it
            # (interest_lines), so one paragraph ends the section
            tail = self.para_in(body, "בתוספת ריבית והצמדה כדין")
            if tail is not None:
                self.doc.remove(tail)
            if single:
                replace_text_in_para(p, " ₪,", " ₪.")
            if not single or float(r.get("deduction_amount") or 0) > 0.005:
                lines += self.totals("holidays")
            if lines:
                self.doc.insert_after(p, lines)

    def holiday_year_lines(self, y: dict, amt: float) -> list[ET.Element]:
        """A year's holidays, one line per daily wage (user, 17.12.2026): "2022: 3 ימים * 397.76 ₪
        (9.5 שעות * 41.869 ₪) = 1,193.27 ₪", as the Excel sheet values each holiday by the daily
        wage of its month. One line for the year when the wages do not add up to its amount."""
        groups: dict[float, list] = OrderedDict()  # day value → [days, amount, months]
        for x in y.get("holidays") or []:
            if not x.get("entitled") or not float(x.get("claim_amount") or 0):
                continue
            g = groups.setdefault(round(float(x.get("day_value") or 0), 2), [0.0, 0.0, []])
            g[0] += 1
            g[1] += float(x.get("claim_amount") or 0)
            gd = d(x.get("gregorian_date"))
            if gd:
                g[2].append((gd.year, gd.month))
        if y.get("election_day_entitled") and float(y.get("election_day_value") or 0) > 0:
            ef = float(y.get("_ef") or 1)
            g = groups.setdefault(round(float(y["election_day_value"]), 2), [0.0, 0.0, []])
            g[0] += ef
            g[1] += float(y["election_day_value"]) * ef
        if not groups or abs(sum(g[1] for g in groups.values()) - amt) > 0.01:
            return [self.calc_line(f"{y['year']}: {days_txt(float(y.get('total_entitled_days') or 0))} = {money(amt)} ₪")]
        def n_txt(n: float, v: float, a: float) -> str:  # a part of the election day: enough decimals
            return "יום אחד" if abs(n - 1) < 1e-9 else f"{exact_days(n, v, a)} ימים"
        return [self.calc_line(f"{y['year']}: {n_txt(n, v, a)} * {money(v)} ₪{self.wage_basis(v, 'daily', ms or None)} = {money(a)} ₪")
                for v, (n, a, ms) in groups.items()]

    def extra_rights(self) -> None:
        """Sections the template does not have: travel, salary completion, meal allowance."""
        c = self.c
        anchor_key = next((k for k in ["section_26", "notice_law"] if self.doc.heading(HEADINGS[k]) is not None), None)
        anchor = self.doc.heading(HEADINGS[anchor_key]) if anchor_key else self.doc.find(lambda s: s.startswith("סך חובותיה של הנתבעת"))
        new: list[ET.Element] = []
        if c.claimed("travel"):
            tr = c.rr.get("travel") or {}
            # rates by date (user 09.12.2026)
            # by month, as the limitation phase splits it (user, 10.12.2026: the claim period only)
            tr_runs = self.rate_runs([(date(int(m["month"][0]), int(m["month"][1]), 1),
                                       round(float(m.get("claim_amount") or 0) / float(m["travel_days"]), 4),
                                       n)
                                      for m in tr.get("monthly_breakdown") or [] if float(m.get("travel_days") or 0) > 0
                                      and (n := c.month_units("travel", m["month"], float(m["travel_days"]))) > 0])
            new.append(self.heading("דמי נסיעות:"))
            new.append(self.item("הנתבעת לא שילמה לתובע דמי נסיעות כדין."))
            # how the days were counted, by the plaintiff's pattern (user, 16.12.2026)
            from app.export.claim_travel import TravelExplainer

            def rates_with(unit: str) -> str:
                return ((f"{money(tr_runs[0][1])} ₪ {unit}" if tr_runs else f"[דמי נסיעה ליום] ₪ {unit}")
                        + "".join(f", ומיום {fmt_date(x[0])} – {money(x[1])} ₪" for x in tr_runs[1:]))
            rates = rates_with("ליום עבודה")
            # actual fare entered (wood / agriculture / gardening): the order's section (user, 13.12.2026)
            fare = c.inp.get("travel_daily_fare")
            fare = float(fare) if fare not in (None, "") and float(fare) > 0 else None
            source = self.ACTUAL_FARE_SOURCE.get(c.industry) if fare else None
            if source and tr_runs and all(abs(x[1] - fare) < 0.005 for x in tr_runs):
                head = f"בהתאם ל{source[0]} לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה {source[1]}, בסך"
            elif source and any(abs(x[1] - fare) < 0.005 for x in tr_runs):
                # the general order's rate is higher on part of the claim period (user, 13.12.2026)
                head = (f"בהתאם ל{source[0]} לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה {source[1]}. עלות הנסיעה "
                        f"היומית של התובע עמדה על {money(fare)} ₪. ואולם, על הצדדים חל גם צו ההרחבה הכללי במשק בדבר "
                        f"השתתפות המעביד בהוצאות נסיעה לעבודה, ובחלק מתקופת התביעה הסכום הקבוע בו גבוה מעלות זו. "
                        f"משכך, זכאי התובע לגבוה מבין השניים, בסך")
            elif source:
                # the fare is never used: only the general order (user, 13.12.2026: "לא לציין מה שלא בשימוש")
                head = ("בהתאם לצו ההרחבה הכללי במשק בדבר השתתפות המעביד בהוצאות נסיעה לעבודה זכאי התובע להחזר "
                        "הוצאות נסיעה בסך")
            else:
                head = "בהתאם לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה בסך"
            plan = TravelExplainer(c, tr).plan(head, rates_with("ליום עבודה"), rates_with("ליום נסיעה"))
            if plan:
                new += [self.item(t) if k == "item" else self.calc_line(t) for k, t in plan]
            else:
                new.append(self.item(f"{head} {rates}, וסה\"כ:"))
                new += [self.calc_line((f"{self.run_label(tr_runs, k)}: " if len(tr_runs) > 1 else "")
                                       + f"{num(days)} ימים * {money(rate)} ₪ = {money(days * rate)} ₪")
                        for k, (_, rate, days) in enumerate(tr_runs)]
            new += self.totals("travel", suffix=" בתוספת ריבית והצמדה כדין.")
        if c.claimed("salary_completion"):
            sc = c.rr.get("salary_completion") or {}
            new.append(self.heading("השלמה לשכר מינימום:"))
            sources = {r.get("minimum_source") for r in c.s.get("period_month_records") or []
                       if r.get("minimum_applied")}
            below = ("משכר המינימום או מהשכר התעריפי לפי צו ההרחבה בענף הבנייה" if "tariff" in sources
                     else "משכר המינימום או משכר המינימום הענפי לפי צו ההרחבה בענף הניקיון"
                     if "cleaning" in sources
                     else "משכר המינימום לנער עובד" if sources == {"youth"}
                     else "משכר המינימום (ובתקופה שבה טרם מלאו לו 18 שנה, משכר המינימום לנער עובד)"
                     if "youth" in sources else "משכר המינימום")
            new.append(self.item(f"שכרו של התובע נפל {below} בחודשים המפורטים להלן, ולכן זכאי הוא להשלמת שכרו, כדלהלן:"))
            for m in sorted(sc.get("monthly_breakdown") or [], key=lambda m: tuple(m["month"])):
                f = c.mfrac(m["month"])
                if f <= 0 or float(m.get("claim_amount") or 0) * f < 0.005:
                    continue
                new.append(self.calc_line(f"{ym(m['month'])}: {num(float(m.get('hours') or 0) * f)} שעות * "
                                          f"{money(float(m.get('hourly_gap') or 0))} ₪ = {money(float(m.get('claim_amount') or 0) * f)} ₪"))
            new += self.totals("salary_completion", suffix=" בתוספת ריבית והצמדה כדין.")
        new += self.deduction_section()
        if c.claimed("meal_allowance"):
            new.append(self.heading('אש"ל:'))
            ma = c.rr.get("meal_allowance") or {}
            nights: dict[float, float] = OrderedDict()
            months: dict[float, list] = {}
            for m in sorted(ma.get("monthly_breakdown") or [], key=lambda m: tuple(m["month"])):
                rate = float(m.get("nightly_rate") or 0)
                n = c.month_units("meal_allowance", m["month"], float(m.get("nights") or 0))
                if n > 0:
                    nights[rate] = nights.get(rate, 0.0) + n
                    months.setdefault(rate, []).append(m["month"])
            new += self.lodging_lines()
            several = len(nights) > 1
            if several:
                # Several Treasury rates in the claim period (תקשי"ר 26.231): one line per rate period
                new.append(self.item('בהתאם לצו ההרחבה זכאי התובע לתשלום אש"ל לכל לילה שבו לן, לפי שיעורי '
                                     'קצובת הכלכלה בשירות המדינה בכל תקופה, וסה"כ:'))
            else:
                rates = ", ".join(f"{money(x)} ₪" for x in nights)
                new.append(self.item(f'בהתאם לצו ההרחבה זכאי התובע לתשלום אש"ל בסך {rates} לכל לילה שבו לן, וסה"כ:'))
            # whole nights from the calc; the claim still says "כ-" (user 09.12.2026)
            for rate, n in nights.items():
                ms = months[rate]
                span = (ym(ms[0]) if ms[0] == ms[-1] else f"{ym(ms[0])}–{ym(ms[-1])}") + ": " if several else ""
                new.append(self.calc_line(f"{span}כ-{num(n)} לילות * {money(rate)} ₪ = {money(n * rate)} ₪"))
            # Construction order 2025: actual expense, receipts, written demand within 6 months
            # (user decision 11.12.2026: the rate stays, a yellow note for the lawyer)
            if any(tuple(m["month"]) >= (2025, 4) and float(m.get("nights") or 0) > 0
                   for m in ma.get("monthly_breakdown") or []):
                new.append(self.item("[לבדוק: צו ההרחבה בענף הבנייה משנת 2025 (סעיף 16) מתנה את תשלום האש\"ל, "
                                     "מיום 1.4.2025, בהוצאה בפועל, בקבלות ובדרישה בכתב בתוך 6 חודשים]"))
            new += self.totals("meal_allowance", suffix=" בתוספת ריבית והצמדה כדין.")
        if c.claimed("seniority_bonus"):
            new += self.seniority_bonus_lines()
        for rid in ("annual_grant", "meal_money", "family_allowance"):
            if c.claimed(rid):
                new += self.allowance_lines(rid)
        if new and anchor is not None:
            self.doc.insert_before(anchor, new)

    def seniority_bonus_lines(self) -> list[ET.Element]:
        """Seniority bonus by the industry order (seniority-bonus/SKILL.md, cleaning §7:
        user decision 11.12.2026). Per-hour bonus: hours × rate, grouped by rate."""
        from app.utils.static_data import get_static_data
        c = self.c
        sb = c.rr.get("seniority_bonus") or {}
        cfg = get_static_data().settings.seniority_bonus_config.get(c.industry) or {}
        lines = [self.heading("תוספת ותק:")]
        if sb.get("unit") == "hour":
            tiers = cfg.get("tiers") or []
            ordinal = {2: "השנייה", 3: "השלישית", 4: "הרביעית", 5: "החמישית", 6: "השישית"}
            rates = ", ו".join(f"בסך {money(float(t['amount']))} ₪ לכל שעת עבודה החל מהשנה "
                               f"{ordinal.get(int(t['from_year']), str(t['from_year']))} לעבודתו" for t in tiers)
            src = cfg.get("claim_source", "צו ההרחבה")
            lines.append(self.item(f"בהתאם ל{src} זכאי התובע לתוספת ותק {rates}. "
                                   "הנתבעת לא שילמה לתובע תוספת ותק, וסה\"כ:"))
            hours: dict[float, float] = OrderedDict()
            for m in sorted(sb.get("monthly_breakdown") or [], key=lambda m: tuple(m["month"])):
                f = c.mfrac(m["month"])
                if f > 0:
                    rate = float(m.get("rate") or 0)
                    hours[rate] = hours.get(rate, 0.0) + float(m.get("base") or 0) * f
            lines += [self.calc_line(f"כ-{num(h)} שעות * {money(rate)} ₪ = {money(h * rate)} ₪") for rate, h in hours.items()]
        else:
            # Per-year units (new industries, user 11.12.2026): the order's rule, then a line per year
            src = cfg.get("claim_source", "צו ההרחבה")
            unit = sb.get("unit")
            amount = float(cfg.get("amount") or 0)
            cap = int(cfg.get("max_years") or 0)
            if unit == "percent":
                rule = (f"בשיעור של {num(amount * 100)}% משכרו בגין כל שנת ותק אצל הנתבעת"
                        + (f", עד {cap} שנות ותק" if cap else ""))
            elif unit == "month_fixed":
                rule = (f"בסך {money(amount)} ₪ לחודש בגין כל שנת ותק אצל הנתבעת, החל מהשנה השנייה לעבודתו"
                        + (f" ועד לסך של {money(amount * cap)} ₪ לחודש" if cap else "")
                        + ", בהתאם להיקף משרתו")
            elif unit == "tariff_gap":
                rule = (f"בשיעור של {num(amount * 100)}% מהשכר התעריפי בגין כל שנת ותק, החל מהשנה השנייה לעבודתו"
                        + (f" ועד {num(amount * cap * 100)}%" if cap else "")
                        + ", וזאת מעבר לשכר המינימום")
            else:
                rule = ""
            lines.append(self.item(f"בהתאם ל{src} זכאי התובע לתוספת ותק{' ' + rule if rule else ''}. "
                                   "הנתבעת לא שילמה לתובע תוספת ותק, וסה\"כ:"))
            per_year: dict[int, float] = OrderedDict()
            for m in sorted(sb.get("monthly_breakdown") or [], key=lambda m: tuple(m["month"])):
                f = c.mfrac(m["month"])
                if f > 0:
                    yy = int(m["month"][0])
                    per_year[yy] = per_year.get(yy, 0.0) + float(m.get("claim_amount") or 0) * f
            lines += [self.calc_line(f"{yy}: {money(v)} ₪") for yy, v in per_year.items() if v > 0.005]
        lines += self.totals("seniority_bonus", suffix=" בתוספת ריבית והצמדה כדין.")
        return lines

    ALLOWANCE_NAMES = {"annual_grant": "מענק שנתי", "meal_money": "דמי כלכלה", "family_allowance": "תוספת משפחה"}

    def allowance_lines(self, rid: str) -> list[ET.Element]:
        """Annual grant / meal money / family allowance by the industry order
        (industry-bonuses/SKILL.md, user 11.12.2026): the rule, a line per year, the total."""
        from app.utils.static_data import get_static_data
        c = self.c
        ar = c.rr.get(rid) or {}
        cfg = (get_static_data().settings.industry_allowances_config.get(rid) or {}).get(c.industry) or {}
        name = self.ALLOWANCE_NAMES[rid]
        src = cfg.get("claim_source", "צו ההרחבה")
        rows = sorted(ar.get("monthly_breakdown") or [], key=lambda m: tuple(m["month"]))
        bases = {m.get("basis") for m in rows}
        lines = [self.heading(f"{name}:")]
        rule = []
        if rid == "family_allowance":
            status = ar.get("spouse_status")
            amounts = cfg.get(status) or {}
            lines.append(self.item("התובע נשוי ובת זוגו " + ("אינה עובדת." if status == "not_working" else "עובדת.")))
            if "work_days" in bases:
                rule.append(f"בסך {money(float(amounts.get('daily') or 0))} ₪ לכל יום עבודה")
            if "job_scope" in bases:
                rule.append(f"בסך {money(float(amounts.get('monthly') or 0))} ₪ לחודש, בהתאם להיקף משרתו")
        else:
            if "work_days" in bases:
                rule.append(f"בסך {money(float(cfg.get('per_work_day') or 0))} ₪ לכל יום עבודה")
            if "monthly_wage" in bases:
                rule.append("בגובה מחצית משכרו החודשי בכל שנה")
        noun = {"annual_grant": "למענק שנתי", "meal_money": "לדמי כלכלה", "family_allowance": "לתוספת משפחה"}[rid]
        lines.append(self.item(f"בהתאם ל{src} זכאי התובע {noun} {' ובתקופת השכר החודשי '.join(rule)}. "
                               f"הנתבעת לא שילמה לתובע {name}, וסה\"כ:"))
        per_year: dict[tuple[int, str], list[float]] = OrderedDict()
        for m in rows:
            f = c.mfrac(m["month"])
            if f <= 0:
                continue
            key = (int(m["month"][0]), m.get("basis") or "")
            acc = per_year.setdefault(key, [0.0, 0.0, float(m.get("rate") or 0)])
            acc[0] += float(m.get("base") or 0) * f
            acc[1] += float(m.get("claim_amount") or 0) * f
        for (yy, basis), (base, amount, rate) in per_year.items():
            if amount < 0.005:
                continue
            if basis == "work_days":
                about = "" if abs(base - round(base)) < 1e-9 else "כ-"
                lines.append(self.calc_line(f"{yy}: {about}{num(base)} ימי עבודה * {money(rate)} ₪ = {money(amount)} ₪"))
            else:
                lines.append(self.calc_line(f"{yy}: {money(amount)} ₪"))
        lines += self.totals(rid, suffix=" בתוספת ריבית והצמדה כדין.")
        return lines

    def lodging_lines(self) -> list[ET.Element]:
        """Where, at whose request, when and how many nights (user, 09.12.2026).

        Several lodging periods are listed by dates (dates only where the period has no name).
        """
        # where, by "היכן לן העובד" on the form (user, 12.12.2026)
        where = {"sites": "באתרי הנתבעת", "employer_apartment": "בדירה שסופקה לו על ידי הנתבעת",
                 "own_apartment": "בדירה ששכר על חשבונו"}.get(self.c.cd.get("lodging_place") or "",
                                                              "[באתר העבודה / בסמוך לאתר העבודה]")
        where += " לבקשת [הנתבעת ו/או מי מטעמה]"
        spans, lodged = [], []
        for p in sorted(((self.c.s.get("input") or {}).get("lodging_input") or {}).get("periods") or [],
                        key=lambda p: p.get("start") or ""):
            n = sum(int(g.get("nights_per_visit") or 0) * int(g.get("count") or 0) for g in p.get("visit_groups") or [])
            if p.get("pattern_type") not in ("weekly", "monthly") or n <= 0:
                continue
            nights = "לילה אחד" if n == 1 else f"{n} לילות"
            weeks = int(p.get("cycle_weeks") or 1)
            if p["pattern_type"] == "monthly":
                unit = "בחודש"
            elif weeks > 1:
                unit = f"בכל {weeks} שבועות עבודה"
            else:
                unit = "בשבוע"
            ls_, le_ = d(p.get('start')), d(p.get('end'))
            dates = f"מיום {fmt_date(ls_)} ועד יום {fmt_date(le_)}"
            if ls_ and le_:  # the months of each period (user, 21.12.2026)
                from app.export.claim_periods import months_or_days
                eps_ = [(d(e.get("start")), d(e.get("end"))) for e in self.c.inp.get("employment_periods") or []
                        if e.get("start") and e.get("end")]
                dates += f" (סה\"כ: {months_or_days(ls_, le_, eps_ or None)})"
            spans.append((dates, f"{nights} {unit}"))
            lodged.append(p)
        if len(spans) == 1:
            # user 09.12.2026: lodging over the whole employment = "during his employment", no dates;
            # a lodging period of its own gets its dates
            eps = (self.c.s.get("input") or {}).get("employment_periods") or []
            first = min((d(e.get("start")) for e in eps if e.get("start")), default=None)
            last = max((d(e.get("end")) for e in eps if e.get("end")), default=None)
            if first and last and d(lodged[0].get("start")) <= first and d(lodged[0].get("end")) >= last:
                return [self.item(f"במהלך תקופת עבודתו לן התובע {where}, {spans[0][1]}.")]
            return [self.item(f"{spans[0][0]} לן התובע {where}, {spans[0][1]}.")]
        lines = [self.item(f"התובע לן {where}, כדלהלן:")]
        lines += [self.calc_line(f"{d}: {t}.") for d, t in spans]
        return lines

    # what was not paid at all: (right, words after "עבור", section heading) in the user's order
    NOT_PAID = [("recreation", "הבראה", HEADINGS["recreation"]), ("vacation", "ימי חופשה", HEADINGS["vacation"]),
                ("holidays", "ימי חג", HEADINGS["holidays"]), ("pension", "פנסיה", HEADINGS["pension"]),
                ("severance", "פיצויי פיטורים", HEADINGS["severance"]),
                ("training_fund", "קרן השתלמות", HEADINGS["training_fund"]),
                ("travel", "דמי נסיעות", "דמי נסיעות:"), ("meal_allowance", 'אש"ל', 'אש"ל:'),
                ("seniority_bonus", "תוספת ותק", "תוספת ותק:"),
                ("annual_grant", "מענק שנתי", "מענק שנתי:"), ("meal_money", "דמי כלכלה", "דמי כלכלה:"),
                ("family_allowance", "תוספת משפחה", "תוספת משפחה:"),
                ("overtime", "שעות נוספות", None)]

    def period_names(self) -> None:
        """'(להלן: "התקופה הראשונה")' at the end of the sentence that defines the period, not
        right after its dates (user, 12.12.2026). The name moves inside the paragraph's runs."""
        from app.export.claim_periods import _NAME_RE
        for b in self.doc.blocks:
            if b.tag != q("p") or '(להלן: "התקופה' not in ptext(b):
                continue
            ts = [t for r in runs(b) for t in [r.find(q("t"))] if t is not None and t.text]
            full = "".join(t.text for t in ts)
            moves = []  # (start, end, sentence end)
            for m in _NAME_RE.finditer(full):
                e = re.search(r"[.;](?= |$)", full[m.end():])
                moves.append((m.start(), m.end(), m.end() + e.start() if e else len(full)))
            if not moves:
                continue
            by_end: dict[int, list[str]] = {}
            for a, z, e in moves:
                by_end.setdefault(e, []).append(full[a:z].strip()[len('(להלן: '):-1])
            # edit from the end so earlier offsets stay valid
            edits = [(e, " (להלן: " + (v[0] if len(v) == 1 else ", ".join(v[:-1]) + " ו-" + v[-1]) + ")", "ins")
                     for e, v in by_end.items()] + [(a, z, "del") for a, z, _ in moves]
            for pos, val, kind in sorted(edits, key=lambda x: (x[0], x[2] == "ins"), reverse=True):
                off = 0
                for t in ts:
                    n = len(t.text)
                    if kind == "del" and off <= pos < off + n:
                        t.text = t.text[:pos - off] + t.text[pos - off + (val - pos):]
                        break
                    if kind == "ins" and (off <= pos < off + n or (pos == off + n and t is ts[-1])):
                        t.text = t.text[:pos - off] + val + t.text[pos - off:]
                        break
                    off += n
                # offsets of later texts changed only after pos: safe, edits go right to left

    def payslip_remarks(self) -> None:
        """"(בניגוד לנרשם בתלוש השכר)" / "(בהתאם לתלושי השכר)" only when the form says the
        plaintiff got payslips (user, 12.12.2026: "אם לא דווחו תלושי שכר בטופס ההזנה – לא לכתוב")."""
        if self.c.payslips in ("received", "fictitious"):
            return
        for b in self.doc.blocks:
            if b.tag != q("p"):
                continue
            for old in (" (בניגוד לנרשם בתלוש השכר)", " (בהתאם לתלושי השכר)"):
                while old in ptext(b):
                    replace_text_in_para(b, old, "")

    def payslip_component(self) -> bool:
        """"(למרות שרשמה רכיב פיקטיבי זה בתלושי השכר)" only when payslips were issued
        (user, 10.12.2026: by the form's payslips answer), and only when they were fictitious: real
        payslips record no fictitious component (user, 21.12.2026). Unknown: as the template."""
        v = self.c.payslips
        if isinstance(v, str):
            return v not in ("none", "no", "not_issued", "received")
        if isinstance(v, bool):
            return v
        if self.c.cd.get("no_payslips") is True:
            return False
        return True

    def no_payment_lines(self) -> None:
        """User wording, 10.12.2026: after the salary section 'מעבר לשכר הנ"ל לא קיבל התובע כל
        תוספת...', and each right that was not paid at all opens with 'כאמור לעיל, לא שילמה
        הנתבעת לתובע כל תשלום עבור X'. A right the defendant paid part of (a deduction) is left
        out: the sentence would not be true."""
        c, dd = self.c, self.doc
        unpaid = [(rid, what, head) for rid, what, head in self.NOT_PAID
                  if c.claimed(rid) and float(c.per_right.get(rid, {}).get("deduction_amount") or 0) <= 0.005]
        if (c.rr.get("severance") or {}).get("path") == "contributions":  # resigned / other stop
            unpaid = [(rid, "הפרשות לפיצויים" if rid == "severance" else what, head) for rid, what, head in unpaid]
        if not unpaid:
            return
        paren = " (למרות שרשמה רכיב פיקטיבי זה בתלושי השכר)" if self.payslip_component() else ""
        for rid, what, head in unpaid:
            h = dd.heading(head) if head else None
            if h is None:
                continue
            line = f"כאמור לעיל, לא שילמה הנתבעת לתובע כל תשלום עבור {what}{paren}."
            nxt = dd.blocks[dd.blocks.index(h) + 1]
            t = ptext(nxt)
            if t.startswith("כאמור לעיל, לא שילמה הנתבעת") or t.startswith("הנתבעת לא שילמה לתובע"):
                proto = nxt
                dd.insert_after(h, [clone_para(proto, [(line, first_rpr(proto))])])
                dd.remove(nxt)
            else:
                dd.insert_after(h, [clone_para(nxt, [(line, first_rpr(nxt))])])
        # after the salary paragraph (or the conditions table)
        causes = dd.starts("העילות:")
        stop = dd.blocks.index(causes) if causes is not None else len(dd.blocks)
        anchor = None
        for b in dd.blocks[:stop]:
            t = ptext_all(b)
            if b.tag == q("tbl") and anchor is not None and ptext(anchor).startswith("תנאי עבודתו של התובע השתנו"):
                anchor = b
                break
            if b.tag == q("p") and t.startswith(("בפועל, השתכר", "שכרו של התובע נקבע", "שכרו של התובע השתנה",
                                                 "תנאי עבודתו של התובע השתנו")):
                anchor = b
                if not t.startswith("תנאי עבודתו"):
                    break
        if anchor is None:
            return
        # A salary that changed is a lead-in with sub-items (א., ב.) and a closing "משכך, עמד
        # שכרו..." line: the sentence comes after all of them (user, 15.12.2026).
        lead_p = anchor
        if anchor.tag == q("p") and not ptext(anchor).startswith("תנאי עבודתו"):
            i = dd.blocks.index(anchor) + 1
            while i < stop:
                b = dd.blocks[i]
                lvl = b.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}") if b.tag == q("p") else None
                if lvl is not None and lvl.get(q("val")) != "0":
                    anchor = b
                elif b.tag == q("p") and ptext_all(b).startswith(("משכך, עמד שכרו של התובע", "לפיכך, עמד שכרו של התובע")):
                    anchor = b  # the gross wage, with its items (17.12.2026)
                    if ptext_all(b).endswith("כדלהלן:"):
                        i += 1
                        continue
                    break
                else:
                    break
                i += 1
        proto = lead_p if lead_p.tag == q("p") else dd.starts("תנאי עבודתו של התובע השתנו")
        words = [w for _, w, _ in unpaid]
        lst = words[0] if len(words) == 1 else ", ".join(words[:-1]) + " ו" + words[-1]
        text = ('מעבר לשכר הנ"ל לא קיבל התובע כל תוספת ו/או זכות סוציאלית כנדרש בצווי ההרחבה ובחוק. '
                f"כך למעשה לא קיבל התובע כל תשלום עבור {lst}.")
        dd.insert_after(anchor, [clone_para(proto, [(text, first_rpr(proto))])])

    def scope_section(self) -> None:
        """After the work pattern (user wording, 10.12.2026): 'על בסיס היקף עבודתו זה ועל בסיס חוק
        שעות עבודה ומנוחה ביצע התובע ממוצע של כ-X שעות חודשיות, מתוכם כ-Y שעות המזכות בשכר
        רגיל,' and the job scope as the app computes it: weekly pattern hours ÷ 42 (job-scope
        SKILL). Months of the claim period, a partial month in proportion."""
        from app.export.claim_docx_periods import TAIL_START, emph_segments
        from app.export.claim_salary import E
        c, dd = self.c, self.doc
        start, causes = dd.starts("תנאי עבודה"), dd.starts("העילות:")
        if start is None or causes is None:
            return
        blocks = dd.blocks
        area = blocks[blocks.index(start) + 1: blocks.index(causes)]
        heads = ("ככלל, עבד", "שעות עבודתו של התובע השתנו", "תנאי עבודתו של התובע השתנו")
        anchor = next((b for b in area if b.tag == q("p") and ptext(b).strip().startswith(heads)), None)
        if anchor is None:
            return
        k = area.index(anchor)
        for b in area[k + 1:]:
            lvl = b.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}") if b.tag == q("p") else None
            if b.tag == q("tbl") or (lvl is not None and lvl.get(q("val")) != "0") \
                    or ptext(b).strip().startswith((TAIL_START, "בטבלה שלהלן")):
                anchor = b
                continue
            break
        # Months of the claim period; a month worked in part counts in proportion (16.12.2026)
        mh = c.monthly_hours()
        counted = {tuple(r["month"]) for r in mh.get("months") or []}
        full = [m for m in sorted(c.s.get("month_aggregates") or [], key=lambda m: tuple(m["month"]))
                if tuple(m["month"]) in counted and float(m.get("job_scope") or 0) > 0]
        if not full or float(mh.get("weight_total") or 0) <= 0:
            return
        total = float(mh["avg_total_hours"])
        regular = float(mh["avg_regular_hours"])
        week = float(full[0].get("full_time_weekly_hours") or 42)
        runs_: list[list] = []  # [first month, last month, weekly hours]
        for m in full:
            h = round(float(m.get("pattern_weekly_hours") or 0), 2)
            if runs_ and runs_[-1][2] == h:
                runs_[-1][1] = m["month"]
            else:
                runs_.append([m["month"], m["month"], h])

        def calc(h: float) -> str:
            # the division as it comes out (4 places, like the job scope in the calculation lines),
            # and the cap at a full job said in words: "52.6 ÷ 42 = 100%" did not check out
            # (21.12.2026 audit)
            ratio = h / week if week else 0.0
            head = f"{num(h)} שעות שבועיות לפי דפוס העבודה ÷ {num(week)} שעות שבועיות למשרה מלאה = "
            if ratio > 1.00005:
                return head + f"{num(ratio * 100, 4)}%, ובהגבלה למשרה מלאה: " + E("100%")
            return head + E(num(min(1.0, ratio) * 100, 4) + "%")

        lead = (f"על בסיס היקף עבודתו זה ועל בסיס חוק שעות עבודה ומנוחה ביצע התובע ממוצע של "
                f"{E('כ-' + num(total) + ' שעות חודשיות')}, מתוכם {E('כ-' + num(regular) + ' שעות')} המזכות בשכר רגיל, ")
        proto = next((b for b in area if b.tag == q("p") and ptext(b).strip().startswith(heads)))
        rpr = first_rpr(proto)
        if len(runs_) == 1:
            new = [clone_para(proto, emph_segments(lead + "ומשכך עמד היקף המשרה של התובע על: " + calc(runs_[0][2]) + ".", rpr))]
        else:
            new = [clone_para(proto, emph_segments(lead + "ומשכך עמד היקף המשרה של התובע על:", rpr))]
            for i, (a, b, h) in enumerate(runs_):
                from app.export.layout import month_bounds
                s0, _ = month_bounds(a)
                _, e1 = month_bounds(b)
                # a period already named in the claim is referred to by its name
                from app.export.claim_periods import in_period
                named = next((k for k, bl in enumerate(self.tl.blocks) if k in self.tl.defined
                              and bl.start and (bl.start.year, bl.start.month) == (s0.year, s0.month)), None)
                label = in_period(named) if named is not None else f"מיום {fmt_date(s0)} ועד יום {fmt_date(e1)}"
                item = clone_para(proto, emph_segments(
                    f"{label}: {calc(h)}" + (";" if i < len(runs_) - 1 else "."), rpr))
                lvl = item.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
                if lvl is not None:
                    lvl.set(q("val"), "1")
                new.append(item)
        dd.insert_after(anchor, new)

    def move_dismissal_last(self) -> None:
        """Notice and unlawful dismissal at the very end of the causes of action, after the
        notice-to-employee component (user, 10.12.2026)."""
        dd = self.doc
        parts = []
        for key in ("prior_notice", "unlawful_dismissal"):
            h, body = self.section_of(key)
            if h is not None:
                parts.append([h] + [b for b in body if "סעדים כספיים" not in ptext_all(b)])
        carrier = dd.find(lambda t: "סעדים כספיים" in t)
        if carrier is None:
            return
        for part in parts:
            dd.remove(*part)
        if not ptext(carrier).strip().startswith("סעדים כספיים"):
            # the heading shares the last paragraph of the section before it, after line breaks:
            # split it off (also when nothing moves: the heading then numbered and aligned
            # like a list item of the section above, user 15.12.2026)
            rs = [r for r in list(carrier) if r.tag == q("r")]
            k = next(i for i, r in enumerate(rs) if "סעדים" in "".join(t.text or "" for t in r.iter(q("t"))))
            j = k
            while j > 0 and rs[j - 1].find(q("br")) is not None and not "".join(t.text or "" for t in rs[j - 1].iter(q("t"))).strip():
                j -= 1
            head = ET.Element(q("p"), dict(carrier.attrib))
            ppr = carrier.find(q("pPr"))
            if ppr is not None:
                ppr = copy.deepcopy(ppr)
                for el in ppr.findall(q("numPr")) + ppr.findall(q("ind")):
                    ppr.remove(el)
                head.append(ppr)
            for r in rs[k:]:
                carrier.remove(r)
                for br in r.findall(q("br")):
                    r.remove(br)
                head.append(r)
            for r in rs[j:k]:
                carrier.remove(r)
            dd.insert_after(carrier, [head])
            carrier = head
        if parts:
            dd.insert_before(carrier, [b for part in parts for b in part])

    def move_framework(self) -> None:
        """"המסגרת הנורמטיבית" after the end-of-employment chapter, right before the causes
        of action, in every claim (user, 10.12.2026)."""
        dd = self.doc
        h, end, causes = dd.starts("המסגרת הנורמטיבית"), dd.starts("תנאי עבודה:"), dd.starts("העילות:")
        if h is None or end is None or causes is None:
            return
        blocks = dd.blocks
        i, j, k = blocks.index(h), blocks.index(end), blocks.index(causes)
        if not i < j < k:
            return
        part = blocks[i:j]
        dd.remove(*part)
        dd.insert_before(causes, part)

    def _item_numbers(self) -> dict[int, int]:
        """id(paragraph) → the number of the main list item it belongs to ("5." for item 5
        and its sub-items), as Word numbers them: counting level-0 items of the main list."""
        dd = self.doc
        ref = dd.heading(HEADINGS["pension"])
        npr = ref.find(f"{q('pPr')}/{q('numPr')}/{q('numId')}") if ref is not None else None
        if npr is None:
            return {}
        main = npr.get(q("val"))
        out, n = {}, 0
        for b in dd.blocks:
            if b.tag != q("p"):
                out[id(b)] = n  # a table belongs to the item above it
                continue
            num = b.find(f"{q('pPr')}/{q('numPr')}")
            if num is not None and num.find(q("numId")) is not None and num.find(q("numId")).get(q("val")) == main:
                lvl = num.find(q("ilvl"))
                if lvl is None or lvl.get(q("val")) == "0":
                    n += 1
            out[id(b)] = n
        return out

    def merge_single_totals(self) -> None:
        """One calculation line: its amount is the cause's amount, so no 'סה"כ' line repeats it
        (user, 21.12.2026): the amount on the line is emphasised and the total line's tail
        ("בתוספת ריבית והצמדה כדין") moves to it."""
        dd = self.doc
        end = dd.find(lambda s: s.startswith("סך חובותיה של הנתבעת"))
        blocks = dd.blocks
        end_i = blocks.index(end) if end is not None else len(blocks)
        heads = sorted(i for i, b in enumerate(blocks[:end_i]) if b.tag == q("p") and (
            any(is_heading(ptext(b), h) for h in HEADINGS.values()) or ptext(b).strip() in self.EXTRA_HEADS))
        for a, b in zip(heads, heads[1:] + [end_i]):
            sec = [x for x in blocks[a + 1:b] if x.tag == q("p")]
            last = next((x for x in reversed(sec) if "₪" in ptext(x)), None)
            if last is None or not ptext(last).strip().startswith('סה"כ: '):
                continue
            m = re.match(r'סה"כ: ([\d,]+\.\d{2} ₪)', ptext(last).strip())
            calcs = [x for x in sec[:sec.index(last)] if re.search(r" = [\d,]+\.\d{2} ₪[;.]?$", ptext(x).rstrip())]
            if not m or len(calcs) != 1:
                continue
            calc = calcs[0]
            amount = m.group(1)
            ct = ptext(calc).rstrip().rstrip(";.").rstrip()
            if not ct.endswith("= " + amount):
                continue
            em_run = next((r for r in runs(last) if (r.findtext(q("t")) or "").strip() == amount), None)
            if em_run is None:
                continue
            tail_runs = runs(last)[runs(last).index(em_run) + 1:]
            for r in runs(calc):
                _parent_of(calc, r).remove(r)
            calc.append(make_run(self.rpr_calc, ct[: -len(amount)]))
            calc.append(copy.deepcopy(em_run))
            for r in tail_runs:
                calc.append(copy.deepcopy(r))
            if not ptext(calc).rstrip().endswith("."):
                calc.append(make_run(self.rpr_calc, "."))
            dd.remove(last)

    EXTRA_HEADS = ("דמי נסיעות:", "השלמה לשכר מינימום:", 'אש"ל:', "תוספת ותק:", "השלמת שכר - ניכויים שלא כדין:")

    def interest_lines(self) -> None:
        """The bottom line of every cause of action ends with "בתוספת ריבית והצמדה כדין"
        (user, 10.12.2026). The line is the section's last paragraph with an amount in ₪."""
        dd = self.doc
        end = dd.find(lambda s: s.startswith("סך חובותיה של הנתבעת"))
        blocks = dd.blocks
        end_i = blocks.index(end) if end is not None else len(blocks)
        extra = ("דמי נסיעות:", "השלמה לשכר מינימום:", 'אש"ל:', "תוספת ותק:")
        heads = sorted(i for i, b in enumerate(blocks[:end_i]) if b.tag == q("p") and (
            any(is_heading(ptext(b), h) for h in HEADINGS.values()) or ptext(b).strip() in extra))
        for a, b in zip(heads, heads[1:] + [end_i]):
            last = next((x for x in reversed(blocks[a + 1:b]) if x.tag == q("p") and "₪" in ptext(x)), None)
            if last is None:
                continue
            rl = runs(last)
            for k_, r in enumerate(rl):  # the template's line break before "בתוספת ריבית" (vacation)
                kids = [k for k in r if k.tag != q("rPr")]
                after = "".join(x.findtext(q("t")) or "" for x in rl[k_ + 1:]).strip()
                if kids and all(k.tag == q("br") for k in kids) and after.startswith("בתוספת ריבית"):
                    _parent_of(last, r).remove(r)
            text = ptext(last)
            if "ריבית" in text:
                if "₪. בתוספת ריבית" in text:  # template typo (severance)
                    replace_text_in_para(last, "₪. בתוספת ריבית", "₪ בתוספת ריבית")
                continue
            ts = [t for t in last.iter(q("t")) if t.text]
            if not ts:
                continue
            t = ts[-1]
            body = t.text.rstrip()
            t.text = body[:-1] if body.endswith(".") else body
            plain_tail(last, " בתוספת ריבית והצמדה כדין.")

    # The section headings of the computed rights, to find each one's bottom line
    RIGHT_HEADS = {"overtime": HEADINGS["overtime"], "severance": HEADINGS["severance"],
                   "pension": HEADINGS["pension"], "training_fund": HEADINGS["training_fund"],
                   "recreation": HEADINGS["recreation"], "vacation": HEADINGS["vacation"],
                   "travel": "דמי נסיעות:", "salary_completion": "השלמה לשכר מינימום:",
                   "unlawful_deductions": "השלמת שכר - ניכויים שלא כדין:",
                   "meal_allowance": 'אש"ל:', "seniority_bonus": "תוספת ותק:",
                   "annual_grant": "מענק שנתי:", "meal_money": "דמי כלכלה:", "family_allowance": "תוספת משפחה:"}

    def appendix_ref(self, rid: str) -> str | None:
        letter = self.c.letters.get(rid)
        return f"כמפורט בנספח {letter}" if letter else None

    def appendix_refs(self) -> None:
        """Every computed right cites its Excel sheet (user, 12.12.2026), in one style everywhere
        (user, 21.12.2026): a line right under the section's last calculation line, "מצ"ב העתק
        תחשיב מתאים מסומן באות X'.", "מסומן באות X'" bold + underlined; no "(כמפורט בנספח X)"
        inside the lines."""
        dd = self.doc
        end = dd.find(lambda s: s.startswith("סך חובותיה של הנתבעת"))
        blocks = dd.blocks
        end_i = blocks.index(end) if end is not None else len(blocks)
        heads_map = {**self.RIGHT_HEADS, "holidays": HEADINGS["holidays"]}
        all_heads = list(HEADINGS.values()) + list(self.RIGHT_HEADS.values())
        heads = [i for i, b in enumerate(blocks[:end_i]) if b.tag == q("p")
                 and any(is_heading(ptext(b), h) for h in all_heads)]
        todo = []
        for rid, head in heads_map.items():
            letter = self.c.letters.get(rid)
            if not letter:
                continue
            a = next((i for i in heads if is_heading(ptext(blocks[i]), head)), None)
            if a is None:
                continue
            b = next((i for i in heads if i > a), end_i)
            paras = [x for x in blocks[a + 1:b] if x.tag == q("p")]
            ref = f"כמפורט בנספח {letter}"
            for x in paras:
                for old in (f" ({ref})", f" ו{ref}", f", {ref}", ref):
                    while old in ptext(x) and replace_text_in_para(x, old, ""):
                        pass
            last = next((x for x in reversed(paras) if "₪" in ptext(x)), None)
            if last is not None:
                todo.append((last, letter))
        for last, letter in todo:
            rpr = first_rpr(last)
            em = copy.deepcopy(self.rpr_item_em) if self.rpr_item_em is not None else rpr
            line = clone_para(last, [('מצ"ב העתק תחשיב מתאים ', rpr), (f"מסומן באות {letter}", em), (".", rpr)])
            num_pr = line.find(f"{q('pPr')}/{q('numPr')}")
            if num_pr is not None:
                line.find(q("pPr")).remove(num_pr)
            _under_roman(line)
            for r in runs(line):  # plain text, only the mark emphasised
                rp = r.find(q("rPr"))
                if rp is not None and r.findtext(q("t")) != f"מסומן באות {letter}":
                    for tag in ("b", "bCs", "u"):
                        for el in rp.findall(q(tag)):
                            rp.remove(el)
            dd.insert_after(last, [line])

    def delay_lines(self) -> None:
        """Delay compensation per component (Nevo, 15.12.2026; claim_delay.py): the bottom line
        of a component that carries it, and is not time-barred, reads "בתוספת ריבית והצמדה כדין
        ו/או הלנת שכר" ("ו/או הלנת פיצויי פיטורים" for severance); every other line keeps
        interest and linkage only (§18א). The template's fixed delay sentences go: §17א(ב)
        (three years) never applies to wages not paid at all (ע"ע 402/07)."""
        dd, c = self.doc, self.c
        for start in ("על סכום זה יש להוסיף הלנת שכר מלאה", "נוכח התנהלות הנתבעת אשר הלנה את שכרו",
                      "נוכח נסיבות הפיטורין התובע יעמוד על זכותו לפסיקת פיצויי הלנת"):
            p = dd.find(lambda t, s_=start: t.startswith(s_))
            if p is not None:
                dd.remove(p)
        delays = c.delays()
        end = dd.find(lambda s: s.startswith("סך חובותיה של הנתבעת"))
        blocks = dd.blocks
        end_i = blocks.index(end) if end is not None else len(blocks)
        heads_by_rid = {**{k: v for k, v in HEADINGS.items()}, **self.RIGHT_HEADS}
        all_heads = list(HEADINGS.values()) + list(self.RIGHT_HEADS.values())
        heads = [i for i, b in enumerate(blocks[:end_i]) if b.tag == q("p")
                 and any(is_heading(ptext(b), h) for h in all_heads)]
        for rid, kind in delays.items():
            head = heads_by_rid.get(rid)
            a = next((i for i in heads if head and is_heading(ptext(blocks[i]), head)), None)
            if a is None:
                continue
            b = next((i for i in heads if i > a), end_i)
            suffix = claim_delay.SEVERANCE_SUFFIX if kind == "severance" else claim_delay.WAGE_SUFFIX
            for x in blocks[a + 1:b]:  # severance may have two amounts (full / contributions)
                if x.tag == q("p") and "בתוספת ריבית והצמדה כדין" in ptext(x):
                    replace_text_in_para(x, "בתוספת ריבית והצמדה כדין", "בתוספת ריבית והצמדה כדין" + suffix)
        self.delay_remedies(set(delays.values()))

    def delay_remedies(self, kinds: set[str]) -> None:
        """The remedies paragraph and the closing request ask for delay compensation only when
        a component carries it."""
        dd = self.doc
        p = dd.find(lambda t: t.startswith('על הסכומים הנ"ל ביה"ד מתבקש להוסיף פיצויי הלנת שכר'))
        if p is not None:
            if kinds == {"wage", "severance"}:
                what = "פיצויי הלנת שכר ופיצויי הלנת פיצויי פיטורים, בהתאמה,"
            elif kinds == {"wage"}:
                what = "פיצויי הלנת שכר"
            elif kinds == {"severance"}:
                what = "פיצויי הלנת פיצויי פיטורים"
            else:
                what = None
            text = ('על הסכומים הנ"ל ביה"ד מתבקש להוסיף ' + what + " ברכיבים שצוין לגביהם, מיום היווצרות"
                    " החובות ועד ליום התשלום בפועל, ולחילופין, וביתר הרכיבים, לצרף לסכומים הנ\"ל הפרשי"
                    " הצמדה וריבית מיום היווצרות החובות ועד ליום התשלום בפועל.") if what else (
                'על הסכומים הנ"ל ביה"ד מתבקש לצרף הפרשי הצמדה וריבית מיום היווצרות החובות ועד ליום'
                " התשלום בפועל.")
            full = ptext(p)
            replace_span(p, 0, len(full), text)
        if not kinds:
            closing = dd.find(lambda t: "בצירוף הפרשי הצמדה וריבית ופיצויי הלנה כחוק" in t)
            if closing is not None:
                replace_text_in_para(closing, "בצירוף הפרשי הצמדה וריבית ופיצויי הלנה כחוק",
                                     "בצירוף הפרשי הצמדה וריבית כחוק")

    def notice_law_quote(self) -> None:
        """The quoted §5(ב) of the notice law (user, 15.12.2026: neat layout): both clauses one
        block, the same indent, bold and not italic, the quote marks around the whole quote.
        In the template clause (1) shares a paragraph with a text box and (2) has its own indent."""
        dd = self.doc
        p2 = dd.find(lambda t: "(2)" in t and "פיצויים לדוגמה כאמור בפסקה (1)" in t)
        if p2 is None:
            return
        k = dd.blocks.index(p2)
        host = next((b for b in reversed(dd.blocks[max(0, k - 3):k])
                     if b.tag == q("p") and "מצא בית הדין לעבודה כי המעביד" in ptext_all(b)), None)
        if host is None:
            return
        c1 = c2 = None
        for r in list(host):
            if r.tag != q("r"):
                continue
            t = "".join(x.text or "" for x in r.findall(q("t")))
            if "מצא בית הדין לעבודה" in t:
                c1 = " ".join(x.text.strip() for x in r.findall(q("t")) if x.text)
                host.remove(r)
            elif not t.strip() and r.find(q("tab")) is not None and r.find(f".//{q('txbxContent')}") is None:
                host.remove(r)
        c2 = " ".join(x.text.strip() for x in p2.iter(q("t")) if x.text)
        if not c1:
            return
        c1 = c1.replace('"(1) ', "(1) ").strip()
        c2 = c2.replace('"', "").strip()
        lead = next((b for b in reversed(dd.blocks[max(0, k - 4):k]) if b.tag == q("p")
                     and ptext(b).strip().startswith('עפ"י הוראת סעיף 5 (ב) לחוק הודעה לעובד')), None)
        if lead is not None and not ptext(lead).rstrip().endswith(":"):
            ts = [x for x in lead.iter(q("t")) if x.text]
            ts[-1].text = ts[-1].text.rstrip() + ":"
        ppr = p2.find(q("pPr"))
        for tag in ("ind", "jc"):
            el = ppr.find(q(tag))
            if el is not None:
                ppr.remove(el)
        prp = ppr.find(q("rPr"))
        at = list(ppr).index(prp) if prp is not None else len(ppr)
        ppr.insert(at, ET.Element(q("jc"), {q("val"): "both"}))
        # in line with the text of the lettered paragraphs above it (user, 15.12.2026)
        ppr.insert(at, ET.Element(q("ind"), {q("left"): "1440", q("right"): "720"}))
        rpr = copy.deepcopy(runs(p2)[0].find(q("rPr")))
        for el in list(rpr):
            if el.tag in (q("i"), q("iCs")):
                rpr.remove(el)
        if prp is not None:
            for el in list(prp):
                if el.tag in (q("i"), q("iCs")):
                    prp.remove(el)
        new = [clone_para(p2, [('"' + c1, rpr)]), clone_para(p2, [(c2.rstrip(" .") + '."', rpr)])]
        dd.insert_after(p2, new)
        dd.remove(p2)
        if not ptext(host).strip() and host.find(f".//{q('txbxContent')}") is None:
            dd.remove(host)

    def align_phone_line(self) -> None:
        """The counsel's phone / fax line starts at the same right edge as the lines above it
        (user, 15.12.2026): the template opened it with a tab."""
        p = self.doc.find(lambda t: t.strip().startswith("טל:") and "פקס" in t)
        if p is None:
            return
        for r in runs(p):
            kids = [k for k in r if k.tag != q("rPr")]
            for k in kids:
                if k.tag == q("t") and not (k.text or "").strip():
                    continue
                if k.tag == q("tab"):
                    r.remove(k)
                    continue
                return

    def number_remedies(self) -> None:
        """"סעדים כספיים" graded like the causes (user, 15.12.2026): the heading numbered, the
        "סך חובותיה..." lead a letter, the amounts roman numerals, without the template's tabs."""
        dd = self.doc
        h = dd.starts("סעדים כספיים")
        if h is None:
            return
        blocks = dd.blocks
        num_id = _numbering_id(blocks)
        if num_id is None:
            return
        body = []
        for b in blocks[blocks.index(h) + 1:]:
            lv = b.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}") if b.tag == q("p") else None
            if b.tag == q("p") and not ptext(b).strip():
                break
            if lv is None or lv.get(q("val")) == "0":
                break
            body.append(b)
        if not body:
            return
        _number_heading(h, body, num_id)
        _mark_like_text(h)
        for b in body:
            ppr = b.find(q("pPr"))
            for el in (ppr.findall(q("tabs")) if ppr is not None else []):
                ppr.remove(el)
            for r in runs(b):
                kids = [k for k in r if k.tag != q("rPr")]
                if kids and kids[0].tag == q("t") and (kids[0].text or "").startswith("\t"):
                    kids[0].text = kids[0].text.lstrip("\t")
                for k in kids:
                    if k.tag == q("tab"):
                        r.remove(k)
                    elif k.tag == q("t") and not (k.text or "").strip():
                        continue
                    else:
                        break
                if ptext(b).strip():
                    break

    def number_termination(self) -> None:
        """"הפסקת העבודה" numbered like the causes (user, 15.12.2026): the heading gets a number,
        its paragraphs letters."""
        dd = self.doc
        h = dd.starts("הפסקת העבודה")
        if h is None:
            return
        blocks = dd.blocks
        num_id = _numbering_id(blocks)
        if num_id is None:
            return
        body = []
        for b in blocks[blocks.index(h) + 1:]:
            if b.tag != q("p"):
                body.append(b)
                continue
            t = ptext(b).strip()
            rs = [r for r in runs(b) if (r.find(q("t")) is not None and (r.find(q("t")).text or "").strip())]
            lv = b.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
            top = lv is None or lv.get(q("val")) == "0"
            if t.startswith(("המסגרת הנורמטיבית", "העילות")):
                break
            if t and top and len(t) <= 80 and rs and rs[0].find(f"{q('rPr')}/{q('b')}") is not None \
                    and rs[0].find(f"{q('rPr')}/{q('u')}") is not None:
                break  # the next chapter's heading
            body.append(b)
        if any(b.tag == q("p") and b.find(f"{q('pPr')}/{q('numPr')}") is not None for b in body):
            _number_heading(h, body, num_id)
            _mark_like_text(h)

    def number_causes(self) -> None:
        """The causes chapter (user, 15.12.2026): every cause's heading carries a number ("20.
        השלמת שכר") and the paragraphs under it letters (א., ב.). In the template the first
        causes have an unnumbered heading and numbered paragraphs: those move one level down."""
        dd = self.doc
        start = dd.starts("העילות:")
        if start is None:
            return
        blocks = dd.blocks
        i = blocks.index(start) + 1
        stop = next((k for k in range(i, len(blocks)) if blocks[k].tag == q("p")
                     and ptext(blocks[k]).strip().startswith(("סעדים כספיים", "סך חובותיה של הנתבעת"))), len(blocks))
        num_id = None
        for b in blocks:
            nid = b.find(f"{q('pPr')}/{q('numPr')}/{q('numId')}") if b.tag == q("p") else None
            if nid is not None:
                num_id = nid.get(q("val"))
                break
        if num_id is None:
            return

        def is_heading(b: ET.Element) -> bool:
            t = ptext(b).strip()
            if b.tag != q("p") or not t or len(t) > 80:
                return False
            rs = [r for r in runs(b) if (r.find(q("t")) is not None and (r.find(q("t")).text or "").strip())]
            lv = lvl_of(b)
            return bool(rs) and (lv is None or lv.get(q("val")) == "0") and \
                rs[0].find(f"{q('rPr')}/{q('b')}") is not None and rs[0].find(f"{q('rPr')}/{q('u')}") is not None

        def lvl_of(b: ET.Element):
            return b.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}") if b.tag == q("p") else None

        sections: list[list[ET.Element]] = []
        for b in blocks[i:stop]:
            if is_heading(b):
                sections.append([b])
            elif sections:
                sections[-1].append(b)
        for sec in sections:
            h, body = sec[0], sec[1:]
            if lvl_of(h) is not None and lvl_of(h).get(q("val")) != "0":
                continue
            _number_heading(h, body, num_id)
            for r in h.iter(q("r")):  # every cause heading the same 13 pt
                rpr = r.find(q("rPr"))
                if rpr is None:
                    rpr = ET.Element(q("rPr"))
                    r.insert(0, rpr)
                for tag in ("sz", "szCs"):
                    el = rpr.find(q(tag))
                    if el is None:
                        el = ET.SubElement(rpr, q(tag))
                    el.set(q("val"), "26")
                _order_rpr(rpr)
            _mark_like_text(h)
            # body text 12 pt; only a bold amount may stay 13 (user, 15.12.2026)
            for b in body:
                for r in b.iter(q("r")):
                    rpr = r.find(q("rPr"))
                    t = "".join(x.text or "" for x in r.iter(q("t")))
                    if rpr is None or not t.strip():
                        continue
                    amount = rpr.find(q("b")) is not None and re.search(r"\d", t) is not None
                    for tag in ("sz", "szCs"):
                        el = rpr.find(q(tag))
                        if el is not None and int(el.get(q("val")) or 24) > (26 if amount else 24):
                            el.set(q("val"), "26" if amount else "24")
            # the amount of the cause, bold + underlined in every section (user, 15.12.2026): the
            # last amount of the section's bottom line
            bottom = next((b for b in reversed(body) if b.tag == q("p") and AMOUNT.search(ptext(b))), None)
            if bottom is not None:
                _emphasize_in(bottom, AMOUNT, last_only=True)
            # a lead sentence ("...כדלהלן:") is a lettered item, never a roman one: roman numerals
            # are for the calculation lines under it (user, 21.12.2026)
            for b in body:
                lv = lvl_of(b)
                t = ptext(b).strip()
                if lv is not None and lv.get(q("val")) == "2" and t.endswith(":") and " = " not in t:
                    lv.set(q("val"), "1")
            # a calculation line under a lettered paragraph gets the next level (i., ii.)
            last = None
            roman = False  # the line above is a calculation line (i., ii.)
            for b in body:
                lv = lvl_of(b)
                if lv is not None:
                    last = int(lv.get(q("val")))
                    roman = last >= 2
                    continue
                t = ptext(b).strip()
                if id(b) in self.unnumbered:
                    continue
                if b.tag == q("p") and roman and "₪" in t and (" = " not in t or t.startswith(('סה"כ', "סה״כ"))):
                    _under_roman(b)  # the total under the text of the calculation lines (user, 16.12.2026)
                    continue
                if b.tag != q("p") or last is None or last < 1 or " = " not in t or "₪" not in t \
                        or t.startswith(('סה"כ', "סה״כ")):
                    roman = False if b.tag != q("p") or t else roman
                    continue
                roman = min(last + 1, 2) >= 2
                ppr = b.find(q("pPr"))
                if ppr is None:
                    ppr = ET.Element(q("pPr"))
                    b.insert(0, ppr)
                for tag in ("pStyle", "ind", "tabs", "jc"):
                    el = ppr.find(q(tag))
                    if el is not None:
                        ppr.remove(el)
                np_ = ET.Element(q("numPr"))
                ET.SubElement(np_, q("ilvl")).set(q("val"), str(min(last + 1, 2)))
                ET.SubElement(np_, q("numId")).set(q("val"), num_id)
                ppr.insert(0, np_)
                for r in runs(b):  # the template's leading tabs pushed the line in by hand
                    for tab in r.findall(q("tab")):
                        r.remove(tab)
            # every calculation line: plain, its amount underlined, ";" at the end (user, 16.12.2026)
            for b in body:
                lv = lvl_of(b)
                t = ptext(b)
                if lv is not None and lv.get(q("val")) == "2" and b is not bottom and " = " in t and "₪" in t \
                        and "בתוספת ריבית" not in t:  # a line that claims the amount keeps its emphasis
                    calc_line_style(b)
            # a step with ONE calculation line: the line has no numeral and starts under the text
            # of its lettered item (user, 21.12.2026, hand edit of a real claim); several lines
            # stay i., ii.
            paras = [b for b in body if b.tag == q("p") and ptext(b).strip()]
            for k, b in enumerate(paras):
                lv = lvl_of(b)
                if lv is None or lv.get(q("val")) != "2":
                    continue
                prev = lvl_of(paras[k - 1]) if k else None
                nxt = paras[k + 1] if k + 1 < len(paras) else None
                nlv = lvl_of(nxt) if nxt is not None else None
                if prev is None or prev.get(q("val")) == "2" or (nlv is not None and nlv.get(q("val")) == "2"):
                    continue
                if nxt is not None and nlv is None and ptext(nxt).strip().startswith(('סה"כ', "סה״כ")):
                    continue
                under_item(b, style=b is not bottom and "בתוספת ריבית" not in ptext(b))
                self.unnumbered.add(id(b))

    def manual_sections(self) -> None:
        c = self.c
        fields = {"unpaid_wages": 'סה"כ השלמת שכר', "prior_notice": "סכום הודעה מוקדמת",
                  "unlawful_dismissal": "סכום הפיצוי", "section_26": "סכום הפיצוי", "notice_law": "סכום הפיצוי"}
        for key in MANUAL_IDS:
            h, body = self.section_of(key)
            if h is None:
                continue
            if key not in c.manual:
                self.drop_section(key)
                continue
            for p in body:
                fill(p, fields[key], money(c.manual[key]))
            if key == "unpaid_wages":
                self.unpaid_wages_text(h, body)
            if key == "prior_notice":
                self.prior_notice_text(body)
            if key == "unlawful_dismissal":
                self.unlawful_dismissal_text(body)
            if key == "section_26":
                self.section_26_reason(body)
            if key == "notice_law" and c.manual[key] < NOTICE_LAW_CEILING:
                # below the ceiling it is not "the court's full power" (user, 10.12.2026)
                p = self.para_in(body, "נוכח נסיבות התיק")
                if p is not None:
                    replace_text_in_para(p, "בשיעור מלוא סמכות ביה\"ד הנכבד ברכיב זה, קרי,", "ברכיב זה בסך")

    @staticmethod
    def _set_text(p: ET.Element, text: str) -> None:
        for rr in runs(p)[1:]:
            _parent_of(p, rr).remove(rr)
        t = runs(p)[0].find(q("t"))
        t.text = text
        t.set(f"{{{XML_NS}}}space", "preserve")

    def unpaid_wages_text(self, h: ET.Element, body: list[ET.Element]) -> None:
        """Unpaid wages (user, 15.12.2026): the form asks only for the amount, so the section is
        written in general terms, without the months, days, daily wage and travel placeholders."""
        from app.export.claim_docx_periods import emph_segments
        from app.export.claim_salary import E
        replace_text_in_para(h, "שכר החודשים [חודשים]", "שכר עבודה")
        p = self.para_in(body, "כאמור לעיל, הלינה הנתבעת")
        if p is not None:
            self._set_text(p, "כאמור לעיל, הלינה הנתבעת את שכר עבודתו של התובע.")
        p = self.para_in(body, "בנוסף לא השיבה הנתבעת לתובע את דמי הנסיעה")
        if p is not None:
            self.doc.remove(p)
        p = self.para_in(body, "משכך, זכאי התובע להשלמת שכר")
        if p is not None:
            rpr = first_rpr(p)
            self.doc.insert_before(p, [clone_para(p, emph_segments(
                'משכך, זכאי התובע להשלמת שכר וסה"כ: ' + E(f"{money(self.c.manual['unpaid_wages'])} ₪") + ".", rpr))])
            self.doc.remove(p)

    def prior_notice_text(self, body: list[ET.Element]) -> None:
        """User's father, 10.12.2026: 'כאמור לעיל פוטר התובע ללא הודעה מוקדמת.' / 'משכך זכאי
        התובע לתשלום בערך שכרו החודשי וסה"כ: X ₪ ברוטו, בתוספת ריבית והצמדה כדין.'"""
        c = self.c
        p = self.para_in(body, "כאמור לעיל פוטר התובע")
        if p is not None:
            self._set_text(p, "כאמור לעיל פוטר התובע ללא הודעה מוקדמת.")
        p = self.para_in(body, "משכך זכאי התובע לדמי הודעה מוקדמת")
        if p is not None:
            if c.notice_days is not None:
                days = "יום אחד" if c.notice_days == 1 else f"{num(c.notice_days)} ימים"
                self._set_text(p, "משכך, ובהתאם לוותקו ולחוק הודעה מוקדמת לפיטורים ולהתפטרות, התשס\"א-2001, "
                                  f"זכאי התובע לדמי הודעה מוקדמת השווים לשכר עבודה של {days} וסה\"כ: "
                                  f"{num(c.notice_days)} * {money(c.daily_salary())} ₪ = {money(c.manual['prior_notice'])} ₪ "
                                  "ברוטו, בתוספת ריבית והצמדה כדין.")
                return
            what = "לדמי הודעה מוקדמת" if c.notice_typed else "לתשלום בערך שכרו החודשי"
            self._set_text(p, f'משכך זכאי התובע {what} וסה"כ: {money(c.manual["prior_notice"])} ₪ ברוטו, '
                              "בתוספת ריבית והצמדה כדין.")

    def unlawful_dismissal_text(self, body: list[ET.Element]) -> None:
        """User's father, 10.12.2026: 'כאמור לעיל פוטר התובע ללא הודעה מוקדמת ובהיעדר שימוע כנדרש
        בחוק וזאת לאחר כשנה וחצי עבודה בשירות הנתבעת.' / 'משכך, יעתור התובע לקבלת פיצויים
        עונשיים בשיעור של X ₪.'"""
        c = self.c
        p = self.para_in(body, "[נסיבות הפיטורים]")
        if p is not None:
            how = "ללא הודעה מוקדמת ובהיעדר שימוע" if c.no_prior_notice else "בהיעדר שימוע"
            self._set_text(p, f"כאמור לעיל פוטר התובע {how} כנדרש בחוק וזאת לאחר {approx_duration(c.months)} "
                              "עבודה בשירות הנתבעת.")
        p = self.para_in(body, "בנסיבות אלה, יטען התובע")
        if p is not None:
            self._set_text(p, f"משכך, יעתור התובע לקבלת פיצויים עונשיים בשיעור של {money(c.manual['unlawful_dismissal'])} ₪.")

    def section_26_reason(self, body: list[ET.Element]) -> None:
        """The reason the §26 damages are claimed, repeated in the section (user, 10.12.2026):
        no payslips or fictitious ones. The partial report to the ministry only with a permit."""
        c = self.c
        p = self.para_in(body, "כפי שמוכח בנספחי התביעה")
        if p is None:
            return
        rpr = first_rpr(p)
        lines = []
        if c.payslips == "none":
            lines.append("כאמור לעיל, הנתבעת לא מסרה לתובע תלושי שכר, בניגוד להוראות סעיף 24(א) לחוק.")
        elif c.payslips == "fictitious":
            lines.append("כאמור לעיל, הנתבעת מסרה לתובע תלושי שכר פיקטיביים, שלא נכללו בהם פרטי השכר ששולם "
                         "בפועל, בניגוד להוראות סעיף 24(א) לחוק.")
        if c.work_permit:
            lines.append('הנתבעת דיווחה למשרד התמ"ת דיווח חלקי וזאת הן באשר לשכר היסוד האמיתי שקיבל התובע '
                         "והן בקשר למספר הימים שביצע בפועל בשירותה.")
        self.doc.insert_before(p, [clone_para(p, [(x, rpr)]) for x in lines])
        self.doc.remove(p)

    def ref_runs(self, target: ET.Element, name: str, bid: str, rpr: ET.Element | None) -> list[ET.Element] | None:
        """"כמפורט בסעיף N לעיל" as runs: a Word REF field to a bookmark on target's main item, so the
        number follows later edits in Word (F9); its shown value is the number now."""
        nums = self.refs.number_runs(target, rpr) if target is not None else None
        if not nums:
            return None
        return [make_run(rpr, "כמפורט בסעיף "), *nums, make_run(rpr, " לעיל")]

    def cross_refs(self) -> None:
        """References back to the facts (user, 10.12.2026): the salary completion section opens
        "כמפורט בסעיף 8 לעיל, שילמה הנתבעת..." (the salary paragraph), and the travel section
        refers to the lodging paragraph."""
        dd = self.doc
        p = dd.starts("כאמור שילמה הנתבעת")
        start = dd.starts("תנאי עבודה")
        end = dd.starts("הפסקת העבודה")
        if p is not None and start is not None and end is not None:
            blocks = dd.blocks
            heads = ("בפועל, השתכר", "תנאי עבודתו של התובע השתנו", "שכרו של התובע", "שכרו היומי של התובע",
                     "שכרו השעתי של התובע", "שכרו החודשי של התובע")
            facts = [b for b in blocks[blocks.index(start) + 1: blocks.index(end)] if b.tag == q("p")]
            # the paragraph that says no premium was paid, when there is one (user, 21.12.2026:
            # the reference follows the substance, not a fixed paragraph), else the salary paragraph
            target = next((b for b in facts if ptext(b).strip().startswith('מעבר לשכר הנ"ל')
                           and level0_number(b) is not None), None) or \
                next((b for b in facts if ptext(b).strip().startswith(heads)), None)
            r0 = next(r for r in runs(p) if (r.findtext(q("t")) or "").startswith("כאמור שילמה הנתבעת"))
            new = self.ref_runs(target, "_RefSalaryParagraph", "9101", r0.find(q("rPr")))
            if new:
                t0 = r0.find(q("t"))
                t0.text = "," + t0.text[len("כאמור"):]
                parent = _parent_of(p, r0)
                i = list(parent).index(r0)
                for k, el in enumerate(new):
                    parent.insert(i + k, el)
        h = dd.find(lambda t: t.strip() == "דמי נסיעות:")
        if h is not None and getattr(self, "lodging_para", None) is not None:
            p = dd.blocks[dd.blocks.index(h) + 1]
            rs = [r for r in runs(p) if (r.findtext(q("t")) or "").strip()]
            if p.tag != q("p") or not rs:
                return
            r0 = rs[0]
            new = self.ref_runs(self.lodging_para, "_RefLodgingParagraph", "9102", r0.find(q("rPr")))
            if not new:
                return
            t0 = r0.find(q("t"))
            t0.text = t0.text[len("כאמור לעיל"):] if t0.text.startswith("כאמור לעיל") else ", " + t0.text
            parent = _parent_of(p, r0)
            i = list(parent).index(r0)
            for k, el in enumerate(new):
                parent.insert(i + k, el)

    def deduction_section(self) -> list[ET.Element]:
        """"השלמת שכר - ניכויים שלא כדין" (user's wording, 21.12.2026): the permit cost the
        defendant deducted from the wage, the non-barred months at the nominal monthly amount."""
        c = self.c
        total = c.deduction_total()
        if total <= 0.005:
            return []
        ms = c.deduction_months()
        amt = claim_deductions.monthly_amount(c.s)
        count = sum(f for _, f in ms)
        n = self.months_txt(count)
        span = (f"בחודש {ym(ms[0][0])}" if len(ms) == 1 else
                f"בתקופה שמחודש {ym(ms[0][0])} ועד לחודש {ym(ms[-1][0])} (סה\"כ {n})")
        return [self.heading("השלמת שכר - ניכויים שלא כדין:"),
                self.item(f"כמפורט לעיל, ניכתה הנתבעת שלא כדין משכר התובע את עלות אישורי העבודה, וזאת {span}, "
                          f"ובעלות חודשית נומינלית של {money(amt)} ₪."),
                self.item("משכך, זכאי התובע להשלמת שכר ולהחזר הכספים שנוכו משכרו שלא כדין, כדלהלן:"),
                self.calc_line(f"{n} * {money(amt)} ₪ = {money(total)} ₪"),
                self.calc_line('סה"כ: ', f"{money(total)} ₪", " בתוספת ריבית והצמדה כדין.")]

    def right_label(self, rid: str) -> tuple[str, str]:
        """The component's name in "מהות התביעה" and in the summary; severance by contributions
        only (resigned / other stop) is "הפרשות לפיצויים" (user, 15.12.2026)."""
        if rid == "severance" and (self.c.rr.get("severance") or {}).get("path") == "contributions":
            return ("הפרשות לפיצויים", "הפרשות לפיצויים")
        return RIGHT_LABELS[rid]

    def summary(self) -> None:
        dd, c = self.doc, self.c
        first = dd.starts("השלמת שכר: [השלמת שכר]")
        last = dd.find(lambda s: s.startswith('ובסה"כ:'))
        if first is None or last is None:
            return
        blocks = dd.blocks
        old = blocks[blocks.index(first): blocks.index(last)]
        # every wage completion in one line; the causes list each one apart (user, 21.12.2026)
        rows: list[tuple[str, float]] = []
        grouped = False
        for rid in c.included():
            if rid in WAGE_COMPLETION:
                if grouped:
                    continue
                grouped = True
                rows.append(("השלמת שכר", sum(c.amount(r) for r in c.included() if r in WAGE_COMPLETION)))
            else:
                rows.append((self.right_label(rid)[1], c.amount(rid)))
        new = [clone_para(self.proto_sum, [(f"\t{label}: ", self.rpr_sum), (f"{money(v)} ₪", self.rpr_sum_em), (";", self.rpr_sum)])
               for label, v in rows]
        # proto_sum starts with a tab run: keep that layout by using a real tab element
        for p in new:
            r = runs(p)[0]
            t = r.find(q("t"))
            t.text = t.text.lstrip("\t")
            r.insert(list(r).index(t), ET.Element(q("tab")))
        dd.insert_before(first, new)
        dd.remove(*old)
        if self.doc.heading(HEADINGS["notice_law"]) is None:
            # the list hung under the (removed) last section: lift it one level
            intro = dd.find(lambda s: s.startswith("סך חובותיה של הנתבעת"))
            for p in [intro] + new + [last]:
                if p is None:
                    continue
                lvl = p.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
                if lvl is not None:
                    lvl.set(q("val"), str(max(0, int(lvl.get(q("val"), "0")) - 1)))
        fill(last, "סכום התביעה", money(c.total()))

    # =========================================================================
    PAID_IN_PART = "כאמור לעיל, לא שילמה הנתבעת לתובע את מלוא התשלום עבור"

    def fit_facts(self) -> None:
        """The template's sentences about payments, payslips and the מת"ש reports follow the
        case's facts (user, 12.12.2026):
        - a right with a deduction (the defendant paid part): not "לא שילמה ... כל תשלום",
          but "לא שילמה ... את מלוא התשלום";
        - no payslips: no "(למרות שרשמה רכיב פיקטיבי זה בתלושי השכר)";
        - no work permit or no payslips (no מת"ש reports): the sentences do not cite them.
        An unanswered question (None) keeps the template's text."""
        c, dd = self.c, self.doc
        paid = {head: what for rid, what, head in self.NOT_PAID
                if head and c.claimed(rid) and float(c.per_right.get(rid, {}).get("deduction_amount") or 0) > 0.005}
        for head, what in paid.items():
            h = dd.heading(head)
            if h is None:
                continue
            nxt = dd.blocks[dd.blocks.index(h) + 1]
            t = ptext(nxt).lstrip()
            if t.startswith("כאמור לעיל, לא שילמה הנתבעת") and "כל תשלום" in t:
                paren = " (למרות שרשמה רכיב פיקטיבי זה בתלושי השכר)" if self.payslip_component() else ""
                dd.insert_after(nxt, [clone_para(nxt, [(f"{self.PAID_IN_PART} {what}{paren}.", first_rpr(nxt))])])
                dd.remove(nxt)
        no_slips = c.payslips == "none"
        # a bought permit is registered to someone else: no reports of the defendant (user, 15.12.2026)
        no_reports = no_slips or c.cd.get("work_permit") in ("without", "bought")
        for p in list(dd.root.iter(q("p"))):
            t = ptext(p).lstrip()
            if (no_slips or c.payslips == "received") and "(למרות שרשמה רכיב פיקטיבי זה בתלושי השכר)" in t:
                replace_text_in_para(p, " (למרות שרשמה רכיב פיקטיבי זה בתלושי השכר)", "")
            if not no_reports:
                continue
            if t.startswith('עפ"י אישור התמ"ת, '):
                replace_text_in_para(p, 'עפ"י אישור התמ"ת, ', "")
            elif t.startswith("עיון בריכוזי נתוני ההשתכרות של התובע מלמד כי היה זכאי"):
                replace_text_in_para(p, "עיון בריכוזי נתוני ההשתכרות של התובע מלמד כי היה זכאי", "התובע היה זכאי")
            elif t.startswith("עיון בטבלת ריכוז הנתונים של התובע מעלה כי במהלך תקופת עבודתו והפרישה"):
                replace_text_in_para(p, "עיון בטבלת ריכוז הנתונים של התובע מעלה כי במהלך תקופת עבודתו והפרישה",
                                     "במהלך תקופת עבודתו הפרישה")
                truncate_from(p, "מצ\"ב העתק ריכוז נתוני השתכרות")
                truncate_from(p, "\n")
            elif t.startswith("עיון בריכוז נתוני השתכרות שנתיים של התובע"):
                m = re.match(r"עיון בריכוז נתוני השתכרות שנתיים של התובע (?:\(נספח [^)]*\) )?מגלה כי ", t)
                if m:
                    replace_text_in_para(p, m.group(0), "")

    def build(self) -> bytes:
        self.header()
        self.facts()
        self.overtime()
        self.severance()
        self.pension()
        self.training_fund()
        self.recreation()
        self.vacation()
        self.holidays()
        self.extra_rights()
        self.manual_sections()
        self.no_payment_lines()
        self.scope_section()
        self.hours_version()  # after the job scope, which is also inserted right after the hours detail
        self.move_dismissal_last()
        self.move_framework()
        parties = claim_defendants.defendants(self.c.inp)
        several = len(parties) > 1
        if several:
            claim_defendants.insert_roles(self, parties)
        self.merge_single_totals()
        self.interest_lines()
        self.appendix_refs()
        self.delay_lines()
        if several:  # different defendants in different periods (user, 15.12.2026)
            claim_split.insert_lines(self, parties)
        self.summary()
        self.refs = claim_xrefs.Refs(self.doc)
        self.cross_refs()
        if self.c.industry != "construction":  # the office's heading outside construction (user, 11.12.2026)
            h = self.doc.starts("הפרשה לקרן פנסיה")
            if h is not None:
                replace_text_in_para(h, "הפרשה לקרן פנסיה", "חלף הפרשות לפנסיה")
        if (self.c.rr.get("severance") or {}).get("path") == "contributions":
            h = self.doc.heading(HEADINGS["severance"])
            if h is not None:  # resigned / other stop: the order's contributions only
                replace_text_in_para(h, "פיצויי פיטורים:", "הפרשות לפיצויים:")
        h = self.doc.heading(HEADINGS["unlawful_dismissal"])
        if h is not None:  # the father's heading (user chose it, 11.12.2026)
            replace_text_in_para(h, "פיצויי פיטורים שלא כדין", "פיצויים בגין פיטורים שלא כדין")
        self.payslip_remarks()
        self.period_names()
        self.fit_facts()
        fix_style(self.doc.root, self.c.termination == "fired")
        tidy_punctuation(self.doc.root)
        if several:
            claim_defendants.joint_requests(self, parties)
        apply_gender(self.doc.root, self.c.cd.get("plaintiff_gender") == "female",
                     not parties[0].female,
                     defendants_plural=several, defendants_female=all(x.female for x in parties))
        if several:
            claim_defendants.header(self, parties)
            claim_defendants.unprotect(self.doc.root)
        self.align_phone_line()
        self.notice_law_quote()
        self.number_termination()
        self.number_causes()
        self.number_remedies()
        claim_xrefs.apply(self)  # every back-reference by substance (user, 21.12.2026)
        emphasize_appendix_refs(self.doc.root)
        highlight_placeholders(self.doc.root)
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in self.zin.infolist():
                if item.filename.endswith("/"):
                    continue
                data = self.zin.read(item.filename)
                if item.filename == "word/document.xml":
                    data = _dump(self.doc.root, self.root_tag)
                if item.filename in ("word/document.xml", "word/styles.xml", "word/numbering.xml") \
                        or re.fullmatch(r"word/(header|footer|footnotes|endnotes)\d*\.xml", item.filename):
                    data = david_fonts(data, numbering=item.filename == "word/numbering.xml")
                if item.filename == "word/numbering.xml":
                    data = align_roman(data)
                zout.writestr(item, data)
        return out.getvalue()




# =============================================================================
# Typos and style in the template and the generated text (user approved all 16, 12.12.2026).
# Text only: the runs keep their formatting. Runs before the gender pass (masculine plaintiff,
# feminine defendant, as in the template).
_STYLE_FIXES = (
    (r"משרה מלא(?!ה)", "משרה מלאה"),
    (r"לשנים, 2010", "לשנים 2010"),
    (r"17א ב'\)", "17א(ב)"),
    (r"26 ?א'? ?\(?\(ב\) ?\((\d)\)", r"26א(ב)(\1)"),
    (r"יכול שיעמדו על", "יכולים לעמוד על"),
    (r"לא הפרישה או שילמה הנתבעת", "לא הפרישה ולא שילמה"),
    (r"(נטו של [\d,.]+ ₪) נטו", r"\1"),
    (r"ביצע התובע ([\d,]+) יום(?= |\.|$)", r"ביצע התובע \1 ימי עבודה"),
    (r"החל מ- (?=[א-ת])", "החל מחודש "),
    (r"בשרות", "בשירות"),
    (r"במשך 1 חודשים", "במשך חודש אחד"),
    # one year in words (user, 21.12.2026: "שנה אחת")
    (r"(?<![\d.,])1 שנים", "שנה אחת"),
    (r"(?<![\d.,])1 שנות עבודתו", "שנת עבודתו"),
    (r"(\d) ?ש[\"״]ח", r"\1 ₪"),  # the ₪ sign, not the letters (user, 15.12.2026)
)


def align_roman(data: bytes) -> bytes:
    """The calculation lines (i., ii., ... = level 2 of the claim's list) start exactly under the
    text of their lettered item (user, 21.12.2026): the numeral at the start side, from the
    item's text position (level 1's indent, 1440), the text half an inch further."""
    xml = data.decode("utf-8")
    m = re.search(r'<w:num w:numId="1"[^>]*>\s*<w:abstractNumId w:val="(\d+)"', xml)
    if not m:
        return data
    a = re.search(r'<w:abstractNum [^>]*w:abstractNumId="' + m.group(1) + r'".*?</w:abstractNum>', xml, re.S)
    if not a:
        return data
    block = a.group(0)

    def fix(lv: re.Match) -> str:
        t = lv.group(0)
        t = re.sub(r'<w:lvlJc w:val="[^"]*"/>', '<w:lvlJc w:val="left"/>', t)
        t = re.sub(r'<w:tab w:val="num" w:pos="\d+"/>', '<w:tab w:val="num" w:pos="1800"/>', t)
        return re.sub(r'<w:ind [^>]*/>', '<w:ind w:left="1800" w:hanging="720"/>', t)
    new = re.sub(r'<w:lvl w:ilvl="2"[ >].*?</w:lvl>', fix, block, count=1, flags=re.S)
    return xml.replace(block, new).encode("utf-8")


def finish_sentence(line: str) -> str:
    """A free-text fact line as a claim sentence (user, 15.12.2026): "1,400 ש"ח" -> "1,400 ₪",
    and a full stop at the end unless it already ends in punctuation."""
    t = re.sub(r'(\d) ?ש["״]ח', r"\1 ₪", line.strip())
    return t if not t or t[-1] in '.:;,?!' else t + "."


def fix_style(root: ET.Element, fired: bool) -> None:
    fixes = list(_STYLE_FIXES)
    if not fired:  # "עד לפיטוריו" only when the plaintiff was fired
        fixes.append((r"עד לפיטוריו", "עד לסיום עבודתו"))
    for p in root.iter(q("p")):
        for pat, rep in fixes:
            t = ptext_all(p)  # offsets of the w:t texts (no tabs or breaks)
            for m in list(re.finditer(pat, t))[::-1]:
                replace_span(p, m.start(), m.end(), m.expand(rep))
        t = ptext_all(p)
        # "במשך N חודשים)." with no opening bracket in the paragraph
        m = re.search(r"במשך [^()]*?חודש[^()]*?\)", t)
        if m and "(" not in t[:m.start()]:
            replace_text_in_para(p, m.group(0), m.group(0)[:-1])
            t = ptext(p)
        # the Notice to Employee Law quote closes a quotation mark that was never opened
        if t.lstrip().startswith("(2)") and "פיצויים לדוגמה כאמור בפסקה (1)" in t and t.rstrip().endswith('"') \
                and t.count('"') % 2 == 1:
            replace_text_in_para(p, "פיצויים לדוגמה כאמור בפסקה (1)", '"פיצויים לדוגמה כאמור בפסקה (1)')


# =============================================================================
# No stray full stops (user, 10.12.2026): "₪. בתוספת", "..", ".,"
_PUNCT_FIXES = (("₪. בתוספת", "₪ בתוספת"), (". ,", ","), (".,", ","), ("..", "."))


# Where the text of a calculation line (level 2 of the claim's list, i., ii.) starts, from the
# template's numbering.xml (w:ind w:left of w:ilvl="2")
ROMAN_TEXT_INDENT = "1800"


# Where the text of a lettered item (level 1, א., ב.) starts: w:ind w:left of w:ilvl="1"
ITEM_TEXT_INDENT = "1440"


def under_item(p: ET.Element, style: bool = True) -> ET.Element:
    """A line with no numeral that starts exactly under the text of its lettered item (user,
    21.12.2026: the monthly wage derived from the hourly wage, "182 שעות * 41.765 ₪ = 7,601.17 ₪;")."""
    ppr = p.find(q("pPr"))
    if ppr is None:
        return p
    for tag in ("numPr", "ind", "tabs"):
        el = ppr.find(q(tag))
        if el is not None:
            ppr.remove(el)
    after = [q(t) for t in ("jc", "textDirection", "textAlignment", "textboxTightWrap", "outlineLvl",
                            "divId", "cnfStyle", "rPr", "sectPr", "pPrChange")]
    kids = list(ppr)
    at = next((i for i, k in enumerate(kids) if k.tag in after), len(kids))
    ppr.insert(at, ET.Element(q("ind"), {q("left"): ITEM_TEXT_INDENT, q("right"): "0", q("firstLine"): "0"}))
    if style:
        calc_line_style(p)
    return p


def _under_roman(p: ET.Element) -> None:
    """A total line ("סה"כ: X ₪ ...", "בניכוי ...") under calculation lines: it starts where their
    text starts and wraps there too (user, 16.12.2026), not at the template's own indent."""
    ppr = p.find(q("pPr"))
    if ppr is None:
        ppr = ET.Element(q("pPr"))
        p.insert(0, ppr)
    for tag in ("ind", "tabs"):
        el = ppr.find(q(tag))
        if el is not None:
            ppr.remove(el)
    after = [q(t) for t in ("jc", "textDirection", "textAlignment", "textboxTightWrap", "outlineLvl",
                            "divId", "cnfStyle", "rPr", "sectPr", "pPrChange")]
    kids = list(ppr)
    at = next((i for i, k in enumerate(kids) if k.tag in after), len(kids))
    ppr.insert(at, ET.Element(q("ind"), {q("left"): ROMAN_TEXT_INDENT, q("right"): "0"}))
    for r in runs(p):  # leading tabs would push it in again
        for tab in r.findall(q("tab")):
            r.remove(tab)


def align_wrapped(p: ET.Element) -> None:
    """A calculation line that wraps: its lines start at the first line's indent (the calc
    style indents only the first line, so a second line stood out of line)."""
    ind = p.find(f"{q('pPr')}/{q('ind')}")
    if ind is None:
        return
    first = int(ind.get(q("firstLine")) or 0)
    start = int(ind.get(q("left")) or 0)
    if first:
        ind.set(q("left"), str(start + first))
        ind.set(q("firstLine"), "0")


def plain_tail(p: ET.Element, text: str) -> None:
    """Append text to the paragraph in its last run's font, never bold / underlined (the last run
    is often the emphasised amount)."""
    rs = runs(p)
    if not rs:
        return
    r = copy.deepcopy(rs[-1])
    for el in list(r):
        if el.tag != q("rPr"):
            r.remove(el)
    rpr = r.find(q("rPr"))
    if rpr is not None:
        for tag in ("b", "bCs", "u"):
            for el in rpr.findall(q(tag)):
                rpr.remove(el)
    t = ET.SubElement(r, q("t"))
    t.text = text
    t.set(f"{{{XML_NS}}}space", "preserve")
    _parent_of(p, rs[-1]).insert(list(_parent_of(p, rs[-1])).index(rs[-1]) + 1, r)


def tidy_punctuation(root: ET.Element) -> None:
    for p in root.iter(q("p")):
        text = ptext(p)
        for old, new in _PUNCT_FIXES:
            n = 0
            while old in text and n < 20:
                if not replace_text_in_para(p, old, new):
                    break
                text, n = ptext(p), n + 1


# Unfilled placeholders: Word's yellow highlight, so they are not missed in review
# =============================================================================

PLACEHOLDER_RE = re.compile(r"\[[^\[\]]{1,80}\]")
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
        rpr = r.find(q("rPr"))
        pieces: list[tuple[str, bool]] = []
        for i, part in enumerate(parts):
            if part:
                pieces.append((part, False))
            if i < len(found):
                pieces.append((found[i], True))
        parent.remove(r)
        for k, (txt, hl) in enumerate(pieces):
            nr = make_run(rpr, txt)
            if hl:
                _add_highlight(nr)
            parent.insert(idx + k, nr)
    return count


def build_claim_docx(ssot: dict) -> bytes:
    """Fill the statement-of-claim template from a computed SSOT (as returned by /calculate)."""
    return build_claim_docx_checked(ssot)[0]


def doc_paragraphs(root: ET.Element) -> list[ET.Element]:
    """The document's paragraphs in reading order (a text box's paragraphs after its anchor)."""
    return list(root.iter(q("p")))


def para_text(p: ET.Element) -> str:
    """A paragraph's own text: the runs directly in it (not those of a nested text box)."""
    out = []
    for r in p.iter(q("r")):
        for t in r.findall(q("t")):
            out.append(t.text or "")
    return "".join(out)


def build_claim_docx_checked(ssot: dict) -> tuple[bytes, list]:
    """The claim, and its self-check (claim_check.py, user 21.12.2026): every calculation line
    multiplies out, every cause comes to the calculation's amount, the counted facts agree.
    A paragraph with a problem is highlighted yellow; the problems go back to the program,
    which shows them."""
    from .claim_check import check_claim
    data = Builder(ssot).build()
    try:
        zin = zipfile.ZipFile(io.BytesIO(data))
        root, root_tag = _load(zin.read("word/document.xml").decode("utf-8"))
        paras = doc_paragraphs(root)
        findings = check_claim([para_text(p) for p in paras], ssot)
    except Exception as e:  # the check must never stop the claim itself
        return data, [f"הבדיקה העצמית של כתב התביעה לא הושלמה ({e}). יש לבדוק את החישובים ידנית."]
    if not findings:
        return data, []
    for f in findings:
        if 0 <= f.index < len(paras):
            for r in paras[f.index].iter(q("r")):
                _add_highlight(r)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            body = _dump(root, root_tag) if item.filename == "word/document.xml" else zin.read(item.filename)
            zout.writestr(item, body)
    return out.getvalue(), [f.message for f in findings]
