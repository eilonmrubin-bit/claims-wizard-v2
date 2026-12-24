"""The "גילום נטו לברוטו" sheet of the Excel files (user decisions 13.12.2026).

Right after "סיכום" and before "תחשיב שכר" (user, 22.12.2026), only when a net wage was entered. A reproducible accounting
calculation: the worker's data and the assumptions, a summary table, and for every period in
which the wage and the tax data did not change a block of Excel formulas from the gross to the
net (reg. 3(a) + First Schedule: the month × 12, the tax of each bracket, credit points, ÷ 12; national insurance;
health; the employee's pension share), ending with the reverse check against the net paid.
The gross itself is the app's exact solution (modules/net_to_gross.py); the formulas show that
it leaves the net.
"""

from __future__ import annotations

from copy import copy

from openpyxl.worksheet.pagebreak import Break

from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from .layout import (
    FONT_NAME, A_CENTER, A_NUM, A_RIGHT, B_CELL, B_HEAD, B_TOTAL, F_BODY, F_BOLD, F_HEAD, F_NOTE, F_TITLE,
    FILL_FINAL, FILL_HEAD, FILL_TOTAL, FMT_MONEY, FMT_PCT, Ctx, parties_cell, setup_print,
)
from .net_gross import RATES_HEADS, RATES_INTRO, RESIDENCY, credits_sentence, UNIT, gross_up_rows, pct, rate_tables, span_txt
from .excel_net_gross_sources import SHEET as SOURCES_SHEET, build_sources_sheet
from .excel_net_gross_table import lines_of, write_table
from .excel_abbreviations import LRE, PDF
from .credit_points_text import credit_points_item, credit_points_source
from .normative_sources import gross_up_docs, note_refs, number_docs

SHEET = "גילום נטו לברוטו"
FMT_PCT3 = "0.000%"

WIDTHS = [5, 30, 18, 22, 22, 16, 42]  # A = row letters; every table spans A:F (user, 20.12.2026); G = notes
# the wage's kind, for the summary columns and the gross-up line (user, 20.12.2026)
KIND = {"hourly": "שעתי", "daily": "יומי", "monthly": "חודשי", "per_shift": "למשמרת"}
NOTE_COL = 7  # the explanations, outside the table (user, 20.12.2026)


# The calculation rules, in the user's own wording (15.12.2026); the case's data fill items i, v, vi
RULES_HEAD = "הנחות וכללי העבודה באמצעותם בוצע התחשיב:"
RULE_A = ("ביצוע גילום המס ממשכורת התובע חושב לפי תקנה 3(א) לתקנות מס הכנסה (ניכוי ממשכורת ומשכר עבודה), "
          "התשנ\"ג-1993, ותוספת א' לתקנות. לפי שיטה זו, משכורת החודש מוכפלת ב-12, המס השנתי מחושב לפי "
          "סעיפים 121 ו-121ב לפקודת מס הכנסה (מדרגות המס של שנת המס), והמס המתקבל מחולק ב-12, וזהו המס לחודש.")  # a new sentence, not a colon (user, 21.12.2026)
RULE_B = ("כאשר גילום השכר העביר את השכר למדרגת מס נוספת, חושב המס לכל מדרגה בנפרד (ראו: נ' רטנר וי' רטנר "
          "מיסוי שכר – מס הכנסה וביטוח לאומי (2026), פרק 15: גילום מס).")
UNIT_WORDS = {"hourly": "שעות עבודה", "daily": "ימי עבודה", "per_shift": "משמרות"}


def monthly_units_label(rows) -> tuple[str, dict]:
    """The basis of the monthly net in the summary table (user, 21.12.2026): "(לפי X שעות עבודה
    חודשיות)" in the column head when every period has the same units a month, else on each row."""
    from .claim_periods import num
    if any(r.input_type not in UNIT_WORDS or not r.units_per_month for r in rows):
        return "", {}
    labels = {k: f"לפי {num(r.units_per_month)} {UNIT_WORDS[r.input_type]} חודשיות" for k, r in enumerate(rows)}
    if len(set(labels.values())) == 1:
        return f" ({labels[0]})", {}
    return " (לפי היקף העבודה החודשי בכל תקופה)", labels


COUNT_WORDS = {1: "את מדרגת המס הראשונה", 2: "את שתי מדרגות המס הראשונות", 3: "את שלוש מדרגות המס הראשונות",
               4: "את ארבע מדרגות המס הראשונות", 5: "את חמש מדרגות המס הראשונות", 6: "את שש מדרגות המס הראשונות"}


def _amounts(parts) -> str:
    """"1,035.60 ₪ מ"ה ו-27.84 ₪ ב"ל" (zero amounts left out)."""
    names = [f"{x:,.2f} ₪ {n}" for n, x in parts if round(x, 2)]
    if not names:
        return ""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " ו-" + names[-1]


def _short(text: str) -> str:
    return text.replace("מס הכנסה", 'מ"ה').replace("ביטוח לאומי", 'ב"ל').replace("ביטוח בריאות", "בריאות") \
        .replace("חלק העובד בפנסיה", "פנסיה")


def period_paragraph(row, nums) -> list[tuple[str, bool]]:
    """The paragraph above a period's table, in the user's final wording (21.12.2026): four lines, the net
    paid first and the gross found last (both bold + underlined); the net takes in whole the brackets below
    the top one, whose deductions are known; the rest of the net is converted in the top bracket."""
    low, top, rest, add = nums["L"], nums["top_rate"], nums["rest"], nums["add"]
    why = f" ({_short(nums['why'])})" if nums.get("why") else ""
    top_ded = nums["top_ded_total"]
    out = [("שכר הנטו", True), (" החודשי ששולם לתובע בתקופה זו הוא ", False), (f"{row.net_month:,.2f} ₪", True), (".\n", False)]
    if row.ni_minor and round(row.total_deductions, 2) == 0:  # under 18 and the credits cover the tax
        out.append(("משכר זה לא נוכו דמי ביטוח לאומי ודמי ביטוח בריאות, כי טרם מלאו לתובע 18 שנים, ומס ההכנסה "
                    "עליו מתקזז במלואו בזיכויים.\n", False))
        sum_txt = ", בגובה הנטו ששולם"
    elif low <= 0:
        out.append((f"שכר זה נמצא כולו במדרגת המס הראשונה ({top * 100:g}%), שבה נותרים מכל שקל ברוטו "
                    f"{nums['per_pct']:.2f}% נטו{why} ועל כן שכר הברוטו הוא {add:,.2f} ₪ ({rest:,.2f} ₪ ÷ {nums['per_pct']:.2f}%), "
                    f"והניכויים המחויבים בו הם בשיעור של {top_ded:,.2f} ₪ ({_amounts(nums['top_ded'])}).\n", False))
        sum_txt = ""
    else:
        full = [b for b in row.brackets if b.get("high") is not None and b["high"] / 12 <= low + 0.005]
        end = full[-1] if full else None
        if end is not None and abs(end["high"] / 12 - low) < 0.005 and len(full) in COUNT_WORDS:
            what, them = COUNT_WORDS[len(full)], ("בה" if len(full) == 1 else "בהן")
            src = f", סוף מדרגת ה-{end['rate'] * 100:g}% בשנת המס {row.tax_year}"
        else:  # the segment starts at an NI threshold inside a tax bracket
            what, them = "את מדרגות הניכויים הראשונות", "בהן"
            th = getattr(row, "ni_threshold", None)
            src = (f", סף השיעור המופחת בביטוח הלאומי בשנת המס {row.tax_year}"  # user, 21.12.2026
                   if th and abs(th - low) < 0.005 else "")
        low_ded = _amounts(nums["low_ded"])
        out.append((f"שכר זה בולע, בבירור, {what} (עד {low:,.2f} ₪ ברוטו{src}), אשר הניכויים {them} ידועים ומותירים "
                    f"(מתוך {low:,.2f} ₪) ולאחר הניכויים, סך של {nums['net_L']:,.2f} ₪ נטו"
                    + (f" ({low_ded})" if low_ded else "") + ".\n", False))
        out.append((f"יתרת הנטו משכר התובע: {rest:,.2f} ₪ ({row.net_month:,.2f} ₪ - {nums['net_L']:,.2f} ₪), שייכת "
                    f"למדרגת המס העליונה ({top * 100:g}%), שבה נותרים מכל שקל ברוטו {nums['per_pct']:.2f}% נטו{why} ועל כן "
                    f"שכר הברוטו במדרגה זו הוא {add:,.2f} ₪ ({rest:,.2f} ₪ ÷ {nums['per_pct']:.2f}%), והניכויים המחויבים בה "
                    f"הם בשיעור של {top_ded:,.2f} ₪ ({_amounts(nums['top_ded'])}).\n", False))
        sum_txt = f" ({low:,.2f} ₪ + {add:,.2f} ₪)"
    out += [("בהתאם לכך, ", False), ("שכרו החודשי ברוטו", True), (" של התובע בתקופה זו הוא ", False), (f"{nums['gross']:,.2f} ₪", True),
            (f"{sum_txt}, הכל כמפורט בטבלה שלהלן.", False)]
    return out


ROMAN = ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x")


def basis_sentence(rows) -> str:
    """Item i: how the monthly net was found (the wage × the units of a month of the pattern)."""
    from .claim_periods import num
    types = {r.input_type for r in rows}
    if types == {"monthly"}:
        return "שכר הנטו החודשי של התובע הוא שכרו החודשי נטו כפי ששולם."
    if len(types) == 1 and len({round(x.units_per_month or 0, 4) for x in rows}) == 1:
        typ, r = types.pop(), rows[0]
        units = r.units_per_month or 0.0
        if typ == "daily":
            per_week = r.weekly_hours / r.avg_day_hours if r.avg_day_hours else 0
            return (f"שכר הנטו החודשי של התובע חושב לפי שכרו היומי נטו כפול מספר ימי העבודה בחודש לפי דפוס "
                    f"עבודתו ({num(per_week)} ימים בשבוע × 52 שבועות ÷ 12 חודשים = כ-{num(units)} ימים בחודש).")
        if typ == "per_shift":
            per_week = r.weekly_hours / r.avg_shift_hours if r.avg_shift_hours else 0
            return (f"שכר הנטו החודשי של התובע חושב לפי שכרו נטו למשמרת כפול מספר המשמרות בחודש לפי דפוס "
                    f"עבודתו ({num(per_week)} משמרות בשבוע × 52 שבועות ÷ 12 חודשים = כ-{num(units)} משמרות בחודש).")
        return (f"שכר הנטו החודשי של התובע חושב לפי שכרו השעתי נטו כפול מספר שעות העבודה בחודש לפי דפוס "
                f"עבודתו ({num(r.weekly_hours)} שעות בשבוע × 52 שבועות ÷ 12 חודשים = כ-{num(units)} שעות בחודש).")
    return ("שכר הנטו החודשי של התובע חושב לפי שכרו נטו כפול היקף עבודתו החודשי לפי דפוס עבודתו (שעות, ימים "
            "או משמרות בשבוע × 52 שבועות ÷ 12 חודשים).")


def overtime_kinds(ssot: dict) -> tuple[bool, bool]:
    """(premium only, full pay) claimed for overtime / rest-day hours: whether the employer paid the
    regular wage for some of those hours (only the premium is claimed) and whether it paid nothing
    for some (the whole pay is claimed)."""
    premium = full = False
    for sh in ssot.get("shifts") or []:
        for pb in sh.get("pricing_breakdown") or []:
            if float(pb.get("claim_amount") or 0) <= 0:
                continue
            if float(pb.get("rate_multiplier") or 0) <= 1 + 1e-9 and not pb.get("in_rest"):
                continue  # regular hours left unpaid: not overtime
            if pb.get("unpaid_base"):
                full = True
            else:
                premium = True
    return premium, full


def base_item(ot: tuple[bool, bool]) -> str:
    """Item ii, by the case (user, 21.12.2026): what of the overtime is in the gross-up base. The base
    is the net actually paid; what was never paid for the overtime hours is claimed in gross, apart."""
    premium, full = ot
    head = "בסיס הגילום הוא שכר הנטו ששולם לתובע בפועל"
    if premium and full:
        text = (f"{head}, לרבות שכר הבסיס ששולם בעד חלק משעות העבודה הנוספות. תוספת השכר בגין העבודה בשעות העבודה הנוספות, וכן הגמול "
                "המלא בעד השעות הנוספות שלא שולם בעדן כל שכר, אינם נכללים בבסיס הגילום, שכן לא שולמו לתובע.")
    elif premium:
        text = (f"{head}, לרבות שכר הבסיס ששולם בעד שעות העבודה הנוספות. תוספת השכר בגין העבודה בשעות "
                "העבודה הנוספות לא שולמה לתובע, ולכן אינה נכללת בבסיס הגילום.")
    elif full:
        text = (f"{head}. בעד השעות הנוספות לא שולם לתובע כל שכר, ולכן הגמול בעדן אינו נכלל בבסיס הגילום.")
    else:
        text = f"{head}."
    if premium or full:
        what = ("אלה נתבעים", "בגינם", "תשלומם") if premium and full else \
            (("התוספת נתבעת", "בגינה", "תשלומה") if premium else ("הגמול נתבע", "בגינו", "תשלומו"))
        text += (f" {what[0]} בנפרד בערכי ברוטו, לפי השכר השעתי ברוטו שלאחר הגילום, והמס {what[1]} ינוכה "
                 f"במועד {what[2]}.")
    rights = "גם יתר הזכויות" if premium or full else "הזכויות הנתבעות"
    return (text + f" {rights} (כגון פיצויי פיטורים, חופשה והבראה) נתבעות בערכי ברוטו ואינן נכללות "
            "בבסיס הגילום (הפסיקה בעניין זה מפורטת בגיליון \"מקורות לגילום\");")


def minor_note(rows) -> str:
    """Item v, only when a resident was under 18 in some month of the claim (net-to-gross SKILL §Under 18)."""
    if not any(r.ni_minor for r in rows):
        return ""
    when = ("בתקופת התחשיב טרם מלאו לתובע 18 שנים, ולכן" if all(r.ni_minor for r in rows)
            else "בחודשים שבהם טרם מלאו לתובע 18 שנים")
    return (f"; {when} לא נוכו משכרו דמי ביטוח לאומי ודמי ביטוח בריאות (סעיפים 240(א), 335(ט) ו-342(ג) לחוק "
            "הביטוח הלאומי וסעיף 14(ז) לחוק ביטוח בריאות ממלכתי)")


def assumption_items(rows, personal: dict, ot: tuple[bool, bool] = (False, False),
                     female: bool = False) -> list[str]:
    """Items i-vi of rule ג, in the user's wording; i, v and vi from the case. Item ii: the base is
    the net actually paid, claimed rights stay out (user, 20.12.2026; the rulings are in the
    sources tab, never in this sheet)."""
    pension = any(r.employee_pension_rate > 0 for r in rows)
    items = [
        basis_sentence(rows),
        base_item(ot),
        # the employee pension share only with fictitious payslips (user, 20.12.2026)
        # the employee pension share and its tax credit in ONE item (user, 21.12.2026: iii and v repeated
        # each other, and the employer's contributions too: one item); the share only with fictitious payslips (user, 20.12.2026)
        ("השכר ברוטו כולל את חלק העובד בהפרשות לפנסיה (כחלק משכרו), ומהמס נוכה זיכוי בשיעור 35% מחלק זה "
         "(סעיף 45א לפקודת מס הכנסה). השכר ברוטו אינו כולל את הפרשות המעסיק לפנסיה ולפיצויים, הטבות, שווי או "
         "רכיבים שאינם שכר;"
         if pension else
         "השכר ברוטו אינו כולל את חלק העובד בהפרשות לפנסיה (ולכן גם לא נוכה זיכוי בגינו), את הפרשות המעסיק "
         "לפנסיה ולפיצויים, הטבות, שווי או רכיבים שאינם שכר;"),
        "לתובע לא היו הכנסות נוספות מלבד שכרו מהנתבעת;",
        f"מעמד התובע לעניין ביטוח לאומי – {RESIDENCY.get(rows[0].residency, '')}{minor_note(rows)};",
        # per case, with the regulation that gives the points (user, 21.12.2026)
        credit_points_item(rows, personal, female),
    ]
    items[-1] = items[-1].rstrip(";.") + "."  # the list ends with a full stop
    return items


DATA_SOURCES = (
    "מקור הנתונים: מדרגות המס ושווי נקודת זיכוי – חוברות הניכויים של רשות המסים לכל שנת מס; שיעורי דמי ביטוח "
    "לאומי ודמי ביטוח בריאות ותקרת ההכנסה המופחתת – אגרות וחוזרי המוסד לביטוח לאומי למעסיקים לכל שנה. העתקי "
    "העמודים הרלוונטיים ונוסח הוראות החיקוק, וכן הפסיקה בעניין הוכחת הגילום – בגיליון \"מקורות לגילום\"."
)


LINE_CHARS = 108  # characters of David 12 in a line across A:F


def _height(text: str) -> int:
    """Row height for a paragraph across A:F: the same 16 points a line everywhere, so the spacing
    between lines is even (user, 20.12.2026)."""
    lines = sum(-(-len(part) // LINE_CHARS) or 1 for part in str(text).split("\n"))
    return 16 * lines + 5


# The normative sources of the notes column, by name only (as in docs/legal/LEGAL_TEXT.md)
SRC_MONTHLY_TAX = ("תקנה 3(א) לתקנות מס הכנסה (ניכוי ממשכורת ומשכר עבודה), התשנ\"ג-1993, ותוספת א' לתקנות; "
                   "סעיפים 121 ו-121ב לפקודת מס הכנסה")
SRC_PENSION_CREDIT = "סעיף 45א לפקודת מס הכנסה"
SRC_CREDIT_POINTS = "סעיפים 34, 36 ו-36א לפקודת מס הכנסה"
SRC_NI = "פרק ט\"ו לחוק הביטוח הלאומי [נוסח משולב], התשנ\"ה-1995"
SRC_HEALTH = "סעיפים 14(ב) ו-15 לחוק ביטוח בריאות ממלכתי, התשנ\"ד-1994"
SRC_EMPLOYEE_PENSION = ("צו ההרחבה לביטוח פנסיוני מקיף במשק, התשס\"ח-2008, וצו ההרחבה בדבר הגדלת ההפרשות "
                        "לביטוח פנסיוני במשק, התשע\"ו-2016")

# Numbered once below the periods; the notes cite them as [n] so a row stays short (user, 20.12.2026)
LEGAL_NOTES = (SRC_MONTHLY_TAX, SRC_CREDIT_POINTS, SRC_PENSION_CREDIT, SRC_NI, SRC_HEALTH, SRC_EMPLOYEE_PENSION)
LETTERS = ("א", "ב", "ג", "ד", "ה", "ו", "ז", "ח", "ט", "י", "יא", "יב", "יג", "יד", "טו", "טז", "יז", "יח", "יט",
           "כ")
NOTE_KEYS = dict(zip(("tax", "points", "pcredit", "ni", "health", "pension"), LEGAL_NOTES))

_IF_BODY = InlineFont(rFont=FONT_NAME, sz=F_BODY.sz)
_IF_EMPH = InlineFont(rFont=FONT_NAME, sz=F_BODY.sz, b=True, u="single")
_IF_CALC = InlineFont(rFont=FONT_NAME, sz=10)
_IF_SRC = InlineFont(rFont=FONT_NAME, sz=9, i=True, color="666666")
F_HEADING = Font(name=FONT_NAME, size=12, bold=True, underline="single")
F_NOTE_HEAD = Font(name=FONT_NAME, size=10, bold=True, color="555555")
F_NOTE_CELL = Font(name=FONT_NAME, size=9, italic=True, color="666666")
A_NOTE = Alignment(horizontal="right", vertical="center", wrap_text=True, readingOrder=2, indent=1)
_NOTE_CHARS = 50  # characters a line of the notes column, at 10pt


def _note(calc: str, source: str | None = None):
    """The notes-column text: the row's formula in words, then (smaller, grey) where its numbers come from."""
    blocks = [TextBlock(_IF_CALC, calc + " =")]
    if source:
        blocks.append(TextBlock(_IF_SRC, "\nמקור: " + source))
    return CellRichText(blocks)


def _put_note(ws, r: int, note) -> None:
    if note is None:
        return
    c = ws.cell(r, NOTE_COL, note)
    c.alignment = A_NOTE
    c.font = F_NOTE_CELL  # the cell's own font too, not only the rich text's (user: David everywhere)
    text = str(note)
    lines = sum(len(part) // _NOTE_CHARS + 1 for part in text.split("\n"))
    label_lines = len(str(ws.cell(r, 2).value or "")) // 26 + 1
    ws.row_dimensions[r].height = max(13 * lines + 6, 17 * label_lines + 4)


def _paren_break(label: str) -> str:
    """The row label with a line break before its parentheses (user, 13.12.2026)."""
    return label.replace(" (", "\n(", 1)


def _put_source(ws, r: int, text: str) -> None:
    """The notes column of the derivation table: only where the row's numbers come from."""
    c = ws.cell(r, NOTE_COL, CellRichText([TextBlock(_IF_SRC, "מקור: " + text)]))
    c.alignment = A_NOTE
    c.font = F_NOTE_CELL


def _heading(ws, r: int, text: str) -> None:
    """Every heading bold, underlined and ending with a colon (user, 20.12.2026)."""
    _text_row(ws, r, text if text.endswith(":") else text + ":", F_HEADING)


def _text_row(ws, r: int, text: str, font=F_BODY, height: int | None = None) -> None:
    ws.merge_cells(f"A{r}:F{r}")
    c = ws.cell(r, 1, text)
    c.font = font
    c.alignment = A_RIGHT
    # a formula's text is unknown here: it keeps the given height
    ws.row_dimensions[r].height = height if (height and (font is F_TITLE or str(text).startswith("="))) \
        else _height(text)


TABLE_COLS = {4: (1, 3, 4, 5), 5: (1, 3, 4, 5, 6), 6: (1, 2, 3, 4, 5, 6)}  # the first column spans A:B; with 4, the last spans E:F


def _table_row(ws, r: int, values, style) -> None:
    """A row of the summary or rates tables across A:F, like the derivation table (user, 20.12.2026)."""
    cols = TABLE_COLS[len(values)]
    if len(values) < 6:  # six values: column A holds the row numbers, nothing merged
        ws.merge_cells(f"A{r}:B{r}")
    if len(values) == 4:
        ws.merge_cells(f"E{r}:F{r}")
    for k, (col, v) in enumerate(zip(cols, values)):
        c = ws.cell(r, col, v)
        style(c, k)
        twin = {1: 2, 5: 6}.get(col) if ((col == 1 and len(values) < 6) or len(values) == 4) else None
        if twin:
            t = ws.cell(r, twin)
            t.border, t.fill = copy(c.border), copy(c.fill)


def _head_style(c, k) -> None:
    c.font, c.fill, c.border, c.alignment = F_HEAD, FILL_HEAD, B_HEAD, A_CENTER


def _line(ws, r: int, label: str, base=None, rate=None, amount=None, *, fmt_base=FMT_MONEY,
          fmt_rate=FMT_PCT, bold=False, fill=None, note=None) -> None:
    label = _paren_break(label)
    # column A is the letters column of the derivation table: empty here
    ws.merge_cells(f"D{r}:E{r}")
    for col, val in zip((1, 2, 3, 4, 5, 6), (None, label, base, rate, None, amount)):
        c = ws.cell(r, col, val)
        c.font = F_BOLD if bold else F_BODY
        c.border = B_TOTAL if bold else B_CELL
        c.alignment = A_RIGHT if col == 2 else A_NUM
        if col == 3 and val is not None:
            c.number_format = fmt_base
        if col == 4 and val is not None:
            c.number_format = fmt_rate
        if col == 6 and val is not None:
            c.number_format = FMT_MONEY
        if fill is not None:
            c.fill = fill
    _put_note(ws, r, note)


def build_net_gross_sheet(wb, ctx: Ctx) -> bool:
    """Add the sheet when a net wage was entered. False when there is none."""
    rows = gross_up_rows(ctx.s, keep_expired=ctx.keep_expired)
    if not rows:
        return False
    ws = wb.create_sheet(SHEET)
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    for i, w in enumerate(WIDTHS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    label = f"נספח {ctx.appendix_letter}" if ctx.appendix_letter else ctx.prefix
    _text_row(ws, 1, f"{label} – גילום שכר נטו לשכר ברוטו", F_TITLE, 27)
    ws.merge_cells("A2:F2")
    parties_cell(ws["A2"], ctx.case_line)
    ws["A2"].alignment = A_RIGHT
    r = 3
    # The rules and assumptions in the user's wording (15.12.2026), no table; the heading only in
    # item ג, not above א (user, 16.12.2026)
    for letter, text in (("א", RULE_A), ("ב", RULE_B)):
        _text_row(ws, r, f"{letter}.  {text}", F_BODY, _height(text))
        r += 1
    _heading(ws, r, f"ג.  {RULES_HEAD}")
    r += 1
    inp = ctx.s.get("input") or {}
    personal = inp.get("personal_details") or {}
    female = (inp.get("claim_document") or {}).get("plaintiff_gender") == "female"
    for roman, text in zip(ROMAN, assumption_items(rows, personal, overtime_kinds(ctx.s), female)):
        _text_row(ws, r, f"{roman}.  {text}", F_BODY, _height(text))
        c = ws.cell(r, 1)
        c.alignment = c.alignment.copy(indent=3)
        r += 1
    r += 1
    # Summary table: one line a period, linked to the block below
    # title and columns in the user's words (20.12.2026): the wage per unit, net and gross, beside
    # the monthly net and gross ("השכר שהוזן, בברוטו" was unclear)
    _heading(ws, r, "שיעור ערכי הנטו והברוטו בנתוני התובע")
    r += 1
    kinds = {row.input_type for row in rows}
    kind = KIND.get(next(iter(kinds)), "") if len(kinds) == 1 else ""
    unit_net, unit_gross = (f"שכר {kind} נטו", f"שכר {kind} ברוטו") if kind else \
        ("השכר נטו לפי סוג השכר", "השכר ברוטו לפי סוג השכר")
    # a column of its own for the period numbers, as the derivation table's letters (user, 21.12.2026)
    units_head, units_rows = monthly_units_label(rows)
    heads = ["", "תקופה", unit_net, f"שכר חודשי נטו{units_head}", "שכר חודשי ברוטו", unit_gross]
    _table_row(ws, r, heads, _head_style)
    r += 1
    summary_rows = {}
    for k, row in enumerate(rows):
        summary_rows[k] = r
        r += 1
    r += 1

    _heading(ws, r, "שיטת חישוב שכר הברוטו של התובע")  # user, 20.12.2026
    r += 1
    # the deduction rates by gross range, the plaintiff's ranges only (user, 20.12.2026), in place of METHOD
    tables = rate_tables(rows)
    # the intro and the tables' note in one short paragraph (user, 20.12.2026); credit points that
    # differ between the years → "בכל שנת מס"
    notes = list(dict.fromkeys(t.note for t in tables))
    note = notes[0]
    if len(notes) > 1:
        top = rows[-1]
        note = credits_sentence(None, top.employee_pension_rate > 0, RESIDENCY.get(top.residency, top.residency))
    end = "הכל כמפורט בטבלה שלהלן:" if len(tables) == 1 else "הכל כמפורט בטבלאות שלהלן:"
    # a blank line before the tables' sentence, the credit points / NI status on a line of its own (user, 21.12.2026)
    intro = f"{RATES_INTRO}\n{note}\n{end}"
    _text_row(ws, r, intro, F_BODY)
    r += 1
    r += 1
    for t in tables:
        _heading(ws, r, t.title)
        r += 1
        heads = RATES_HEADS if t.pension else RATES_HEADS[:-1]
        _table_row(ws, r, heads, _head_style)
        r += 1
        for b in t.bands:
            rng = f"מעל {b.low:,.0f}" if b.high is None else f"{b.low:,.0f} עד {b.high:,.0f}"
            vals = (rng, b.tax, b.ni or "אין", b.health or "אין") + ((b.pension,) if t.pension else ())
            # the band where the wage ends has a pale fill only: bold on gold read as a total (user, 22.12.2026)
            def band_style(c, k, top=b.plaintiff):
                c.font = F_BODY
                c.border = B_CELL
                c.alignment = A_CENTER
                if top:
                    c.fill = FILL_TOTAL
                if isinstance(c.value, float):  # a real percentage, not text, with the digits it has
                    digits = pct(c.value).rstrip("%").partition(".")[2]
                    c.number_format = "0" + ("." + "0" * len(digits) if digits else "") + "%"
            _table_row(ws, r, vals, band_style)
            r += 1
        r += 1
    # the legal notes of this case only (no health note for a non-resident, no pension notes when
    # the employee's share is not in the gross-up: user, 21.12.2026), numbered in that order
    pension = any(row.employee_pension_rate > 0 for row in rows)
    note_keys = [key for key in NOTE_KEYS
                 if (key != "health" or rows[0].residency == "resident") and (key not in ("pcredit", "pension") or pension)]
    R = {key: f"[{i}]" for i, key in enumerate(note_keys, start=1)}
    for k, row in enumerate(rows):
        # Each period starts a printed page, so no table is split between two pages
        ws.row_breaks.append(Break(id=r - 1))
        _heading(ws, r, f"{k + 1}. תחשיב הגילום לתקופת {span_txt(row)} (שנת המס {row.tax_year})")  # user, 21.12.2026
        r += 1
        seg = row.segment
        y = row.tax_year
        # Every row gets a letter, and the notes cite rows by letter (user, 20.12.2026)
        src_tax = f"מדרגות המס {y} – רשות המסים, גיליון \"{SOURCES_SHEET}\" {R['tax']}"
        src_ni = (f"שיעורים ותקרה {y} – המוסד לביטוח לאומי; {RESIDENCY.get(row.residency, '')} – הנחה v לעיל")
        src = {"paid": "נתוני התובע; הנחה i לעיל", "tax": src_tax,
               "points": f"{R['points']}; שווי נקודה {y} – רשות המסים; מספר הנקודות – הנחה vi לעיל",
               "pcredit": f"{R.get('pcredit', '')}; הנחה iii לעיל", "ni": f"{R['ni']}; {src_ni}",
               "health": f"{R.get('health', '')}; {src_ni}", "pension": f"{R.get('pension', '')}; הנחה iii לעיל"}
        # The derivation table in the user's layout (20.12.2026), see excel_net_gross_table
        lines, nums = lines_of(row, seg, src)
        # the paragraph above the table, four lines (user, 21.12.2026)
        parts = period_paragraph(row, nums)
        general = "".join(t for t, _ in parts)
        _text_row(ws, r, general, F_BODY, _height(general) + 10)
        # the net and gross amounts bold and underlined (user, 21.12.2026)
        ws.cell(r, 1).value = CellRichText([TextBlock(_IF_EMPH if em else _IF_BODY, t) for t, em in parts])
        r += 1
        # no separate income-tax / NI paragraphs: they repeated the rates tables above (user, 20.12.2026)
        r, at = write_table(ws, r, lines, nums, LETTERS, NOTE_COL, "מקור הנתונים",
                            lambda w, rr, text: _put_source(w, rr, text))
        gross_r, net_r = at["gross"], at["paid"]
        ws.cell(min(at.values()) - 1, NOTE_COL).font = F_NOTE_HEAD
        money = lambda ref: f'TEXT({ref},"#,##0.00")'
        unit = UNIT.get(row.input_type, "")
        # the gross-up as a percentage over the net (user, 13.12.2026)
        _line(ws, r, f"שכר {KIND.get(row.input_type, '')} נטו, בתוספת שיעור הגילום",
              base=row.input_amount, rate=f"=F{gross_r}/F{net_r}-1", amount=f"=C{r}*(1+D{r})", fmt_rate=FMT_PCT,
              bold=True, fill=FILL_FINAL,
              note=_note(f"שכר {KIND.get(row.input_type, '')} נטו × (1 + שיעור הגילום); שיעור הגילום: השכר ברוטו ÷ השכר נטו - 1"))
        out_r = r
        r += 1
        # the same on one line, with ÷, × and = (user, 20.12.2026)
        ratio = f'TEXT(F{gross_r}/F{net_r},"0.0000")'
        _text_row(ws, r, f'="שיעור הגילום: {LRE}" & {money(f"F{gross_r}")} & " (ברוטו) ÷ " & {money(f"F{net_r}")} & '
                         f'" (נטו) = " & {ratio} & "{PDF}, כלומר השכר ברוטו גבוה מהנטו בשיעור של " & TEXT(D{out_r},"0.00%") & '
                         f'". השכר ברוטו {unit}: {LRE}" & {money(f"C{out_r}")} & " (שכר {KIND.get(row.input_type, "")} נטו) × " & {ratio} & '
                         f'" = " & {money(f"F{out_r}")} & " ₪{PDF}."', F_BODY, 34)
        r += 2
        # summary line
        s = summary_rows[k]
        vals = [f"{k + 1}.", span_txt(row), f"=C{out_r}", f"=F{net_r}", f"=F{gross_r}", f"=F{out_r}"]

        def sum_style(c, i):
            c.font = F_BODY
            c.border = B_CELL
            c.alignment = A_CENTER if i == 0 else (A_RIGHT if i == 1 else A_NUM)
            if i > 1:
                c.number_format = FMT_MONEY
        _table_row(ws, s, vals, sum_style)
        for col in (3, 6):
            ws.cell(s, col).number_format = f'#,##0.00 "{unit}"' if unit else FMT_MONEY
        if k in units_rows:
            ws.cell(s, 4).number_format = f'#,##0.00 "({units_rows[k]})"'
    _heading(ws, r, "מקורות נורמטיביים (המספרים בסוגריים המרובעים בעמודת ההסבר):")
    r += 1
    # the sources numbered for the affidavits (user, 21.12.2026); each note cites their numbers
    docs = number_docs(gross_up_docs(personal, rows) + list(ctx.extra_docs))  # one list for the case
    refs = {"tax": "tax", "points": "points", "pcredit": "pension_credit", "ni": "ni", "health": "health"}
    notes = [(credit_points_source(personal, rows[0].residency) if key == "points" else NOTE_KEYS[key])
             + note_refs(docs, refs.get(key, ""), pension) for key in note_keys]
    for i, src in enumerate(notes, start=1):
        _text_row(ws, r, f"[{i}]  {src}", F_NOTE, _height(src))
        r += 1
    _text_row(ws, r, DATA_SOURCES, F_NOTE, _height(DATA_SOURCES))
    r += 1
    _text_row(ws, r, "החישוב נעשה ללא עיגול ביניים; הסכומים מוצגים בעיגול לאגורה.", F_NOTE)
    ws.print_area = f"A1:G{r}"
    setup_print(ws, False, ctx, "גילום נטו לברוטו", ctx.prefix, label if ctx.appendix_letter else None)
    build_sources_sheet(wb, ctx, rows, docs, overtime_kinds(ctx.s))  # copies of the official tables, next tab (user, 20.12.2026)
    return True
