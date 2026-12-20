"""The "גילום נטו לברוטו" sheet of the Excel files (user decisions 13.12.2026).

Right after "תחשיב שכר", only when a net wage was entered. A reproducible accounting
calculation: the worker's data and the assumptions, a summary table, and for every period in
which the wage and the tax data did not change a block of Excel formulas from the gross to the
net (reg. 3(a) + First Schedule: the month × 12, the tax of each bracket, credit points, ÷ 12; national insurance;
health; the employee's pension share), ending with the reverse check against the net paid.
The gross itself is the app's exact solution (modules/net_to_gross.py); the formulas show that
it leaves the net.
"""

from __future__ import annotations

from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from .layout import (
    FONT_NAME, A_CENTER, A_NUM, A_RIGHT, B_CELL, B_HEAD, B_TOTAL, F_BODY, F_BOLD, F_HEAD, F_NOTE, F_TITLE,
    FILL_FINAL, FILL_HEAD, FILL_MISSING, FILL_TOTAL, FMT_MONEY, FMT_PCT, Ctx, parties_cell, setup_print,
)
from .net_gross import MARITAL, RATES_HEADS, RATES_INTRO, RESIDENCY, UNIT, gross_up_rows, pct, rate_tables, span_txt
from .excel_net_gross_sources import SHEET as SOURCES_SHEET, build_sources_sheet
from .salary_sheet import _claim_start

SHEET = "גילום נטו לברוטו"
FMT_PCT3 = "0.000%"

WIDTHS = [30, 16, 16, 16, 50]
# the wage's kind, for the summary columns and the gross-up line (user, 20.12.2026)
KIND = {"hourly": "שעתי", "daily": "יומי", "monthly": "חודשי", "per_shift": "למשמרת"}
NOTE_COL = 5  # the explanations, outside the table (user, 20.12.2026)


# The calculation rules, in the user's own wording (15.12.2026); the case's data fill items i, vi-viii
RULES_HEAD = "הנחות וכללי העבודה באמצעותם בוצע התחשיב:"
RULE_A = ("ביצוע גילום המס ממשכורת התובע חושב לפי תקנה 3(א) לתקנות מס הכנסה (ניכוי ממשכורת ומשכר עבודה), "
          "התשנ\"ג-1993, ותוספת א' לתקנות: משכורת החודש מוכפלת ב-12, המס מחושב לפי סעיפים 121 ו-121ב לפקודת מס "
          "הכנסה (מדרגות המס של שנת המס)")
RULE_B = ("כאשר גילום השכר העביר את השכר למדרגת מס נוספת, חושב המס לכל מדרגה בנפרד (ראו: נ' רטנר וי' רטנר "
          "מיסוי שכר – מס הכנסה וביטוח לאומי (2026), פרק 15: גילום מס).")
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


def assumption_items(rows, personal: dict) -> list[str]:
    """Items i-x of rule ג, in the user's wording; i and vii-ix from the case. Item ii: the base is
    the net actually paid, claimed rights stay out (user, 20.12.2026; the rulings are in the
    sources tab, never in this sheet)."""
    from .claim_periods import num
    marital = MARITAL.get(personal.get("marital_status") or "") or "[מצב משפחתי]"
    pension = any(r.employee_pension_rate > 0 for r in rows)
    pts = {r.credit_points for r in rows}
    if len(pts) > 1:
        points = "לפי שנת המס, כמפורט בתחשיב התקופתי"
    else:
        p = pts.pop()
        points = num(p) if p > 0 else "ללא"
    return [
        basis_sentence(rows),
        ("בסיס הגילום הוא שכר הנטו ששולם לתובע בפועל, לרבות השכר הרגיל ששולם בעד שעות העבודה הנוספות. "
         "הזכויות הנתבעות, לרבות גמול השעות הנוספות שלא שולם, אינן נכללות בבסיס הגילום, שכן הן נתבעות "
         "בערכי ברוטו והמס בגינן ינוכה במועד תשלומן (ראו בלשונית \"מקורות לגילום\");"),
        # the employee pension share only with fictitious payslips (user, 20.12.2026)
        ("השכר ברוטו כולל את חלק העובד בהפרשות לפנסיה (כחלק משכרו), ואינו כולל הטבות, שווי או רכיבים שאינם שכר;"
         if pension else
         "השכר ברוטו אינו כולל את חלק העובד בהפרשות לפנסיה, ואינו כולל הטבות, שווי או רכיבים שאינם שכר;"),
        "הפרשות המעסיק לפנסיה ולפיצויים אינן חלק מהשכר ברוטו;",
        ("מהמס נוכה זיכוי בשיעור 35% מחלק העובד בהפרשות לפנסיה (סעיף 45א לפקודת מס הכנסה)." if pension else
         "לא נוכה זיכוי בגין הפרשות לפנסיה, שכן חלק העובד בהפרשות לפנסיה אינו נכלל בגילום;"),
        "לתובע לא היו הכנסות נוספות מלבד שכרו מהנתבעת;",
        f"מעמד התובע לעניין ביטוח לאומי – {RESIDENCY.get(rows[0].residency, '')};",
        f"מצב משפחתי – {marital};",
        f"נקודות זיכוי – {points};",
        "לצרכי החישוב חולק שיעור המס שהתקבל ב-12.",
    ]


DATA_SOURCES = (
    "מקור הנתונים: מדרגות המס ושווי נקודת זיכוי – רשות המסים (כל-זכות); שיעורי דמי ביטוח לאומי ודמי ביטוח "
    "בריאות ותקרת ההכנסה המופחתת – אגרות המוסד לביטוח לאומי למעסיקים לכל שנה."
)



def _height(text: str) -> int:
    """Row height for a merged paragraph across the sheet (~95 characters a line)."""
    return 17 * (len(text) // 95 + 1) + 4


def _segment(row):
    """The stretch of gross wages, between two breakpoints, on which the app solved the row's net."""
    from datetime import date
    from decimal import Decimal
    from ..modules.net_to_gross import segment_of
    return segment_of(Decimal(str(row.net_month)), date(row.first[0], row.first[1], 1), row.residency,
                      Decimal(str(row.credit_points)), row.employee_pension_rate > 0)


def _point_label(kind: str, ceiling, rate, value) -> str:
    """Where a bound's gross comes from, short enough for one line (user, 13.12.2026)."""
    if kind == "bracket":
        return f"{float(ceiling):,.0f} ÷ 12 ="  # shown left to right (readingOrder), user 20.12.2026
    if kind == "ni":
        return "תקרה מופחתת ב\"ל"
    if kind == "credits":
        return "סף החיוב במס"
    if kind == "zero":
        return "0"
    return "נקודת עזר"


# The normative sources of the notes column, by name only (as in the legal-source map, sources.ts)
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
R_TAX, R_POINTS, R_PCREDIT, R_NI, R_HEALTH, R_PENSION = (f"[{i}]" for i in range(1, len(LEGAL_NOTES) + 1))

_IF_CALC = InlineFont(rFont=FONT_NAME, sz=10)
_IF_SRC = InlineFont(rFont=FONT_NAME, sz=9, i=True, color="666666")
F_NOTE_HEAD = Font(name=FONT_NAME, size=10, bold=True, color="555555")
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
    text = str(note)
    lines = sum(len(part) // _NOTE_CHARS + 1 for part in text.split("\n"))
    label_lines = len(str(ws.cell(r, 1).value or "")) // 26 + 1
    ws.row_dimensions[r].height = max(13 * lines + 6, 17 * label_lines + 4)


def _paren_break(label: str) -> str:
    """The row label with a line break before its parentheses (user, 13.12.2026)."""
    return label.replace(" (", "\n(", 1)


def _cols(ws, r: int, label: str, values, *, bold=False, fill=None, note=None) -> None:
    """A row of the three-column table: label, lower bound, upper bound, the gross found."""
    label = _paren_break(label)
    for col, val in enumerate([label, *values], start=1):
        c = ws.cell(r, col, val)
        c.font = F_BOLD if bold else F_BODY
        c.border = B_TOTAL if bold else B_CELL
        c.alignment = A_RIGHT if col == 1 else A_NUM
        if col > 1 and val is not None:
            c.number_format = FMT_MONEY
        if fill is not None:
            c.fill = fill
    _put_note(ws, r, note)


def _text_row(ws, r: int, text: str, font=F_BODY, height: int | None = None) -> None:
    ws.merge_cells(f"A{r}:E{r}")
    c = ws.cell(r, 1, text)
    c.font = font
    c.alignment = A_RIGHT
    if height:
        ws.row_dimensions[r].height = height


def _line(ws, r: int, label: str, base=None, rate=None, amount=None, *, fmt_base=FMT_MONEY,
          fmt_rate=FMT_PCT, bold=False, fill=None, note=None) -> None:
    label = _paren_break(label)
    for col, val in enumerate((label, base, rate, amount), start=1):
        c = ws.cell(r, col, val)
        c.font = F_BOLD if bold else F_BODY
        c.border = B_TOTAL if bold else B_CELL
        c.alignment = A_RIGHT if col == 1 else A_NUM
        if col == 2 and val is not None:
            c.number_format = fmt_base
        if col == 3 and val is not None:
            c.number_format = fmt_rate
        if col == 4 and val is not None:
            c.number_format = FMT_MONEY
        if fill is not None:
            c.fill = fill
    _put_note(ws, r, note)


def build_net_gross_sheet(wb, ctx: Ctx) -> bool:
    """Add the sheet when a net wage was entered. False when there is none."""
    start = None if ctx.keep_expired else _claim_start(ctx)
    rows = gross_up_rows(ctx.s.get("period_month_records") or [], start)
    if not rows:
        return False
    ws = wb.create_sheet(SHEET)
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    for i, w in enumerate(WIDTHS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    label = f"נספח {ctx.appendix_letter}" if ctx.appendix_letter else ctx.prefix
    _text_row(ws, 1, f"{label} – גילום שכר נטו לשכר ברוטו", F_TITLE, 27)
    ws.merge_cells("A2:E2")
    parties_cell(ws["A2"], ctx.case_line)
    ws["A2"].alignment = A_RIGHT
    r = 3
    # The rules and assumptions in the user's wording (15.12.2026), no table; the heading only in
    # item ג, not above א (user, 16.12.2026)
    for letter, text in (("א", RULE_A), ("ב", RULE_B)):
        _text_row(ws, r, f"{letter}.  {text}", F_BODY, _height(text))
        r += 1
    _text_row(ws, r, f"ג.  {RULES_HEAD}", F_BODY)
    r += 1
    personal = (ctx.s.get("input") or {}).get("personal_details") or {}
    for roman, text in zip(ROMAN, assumption_items(rows, personal)):
        _text_row(ws, r, f"{roman}.  {text}", F_BODY, _height(text))
        c = ws.cell(r, 1)
        c.alignment = c.alignment.copy(indent=3)
        if "[מצב משפחתי]" in text:
            c.fill = FILL_MISSING
        r += 1
    r += 1
    # Summary table: one line a period, linked to the block below
    # title and columns in the user's words (20.12.2026): the wage per unit, net and gross, beside
    # the monthly net and gross ("השכר שהוזן, בברוטו" was unclear)
    _text_row(ws, r, "שיעור ערכי הנטו והברוטו בנתוני התובע", F_BOLD)
    r += 1
    kinds = {row.input_type for row in rows}
    kind = KIND.get(next(iter(kinds)), "") if len(kinds) == 1 else ""
    unit_net, unit_gross = (f"שכר {kind} נטו", f"שכר {kind} ברוטו") if kind else \
        ("השכר נטו לפי סוג השכר", "השכר ברוטו לפי סוג השכר")
    heads = ["תקופה", unit_net, "שכר חודשי נטו", "שכר חודשי ברוטו", unit_gross]
    for col, h in enumerate(heads, start=1):
        c = ws.cell(r, col, h)
        c.font = F_HEAD
        c.fill = FILL_HEAD
        c.border = B_HEAD
        c.alignment = A_CENTER
    r += 1
    summary_rows = {}
    for k, row in enumerate(rows):
        summary_rows[k] = r
        r += 1
    r += 1

    _text_row(ws, r, "שיטת חישוב שכר הברוטו", F_BOLD)  # user, 20.12.2026
    r += 1
    # the deduction rates by gross range, the plaintiff's ranges only (user, 20.12.2026), in place of METHOD
    _text_row(ws, r, RATES_INTRO, F_BODY, _height(RATES_INTRO))
    r += 2
    for t in rate_tables(rows):
        _text_row(ws, r, t.title, F_BOLD)
        r += 1
        heads = RATES_HEADS if t.pension else RATES_HEADS[:-1]
        for col, h in enumerate(heads, start=1):
            c = ws.cell(r, col, h)
            c.font, c.fill, c.border, c.alignment = F_HEAD, FILL_HEAD, B_HEAD, A_CENTER
        r += 1
        for b in t.bands:
            rng = f"מעל {b.low:,.0f}" if b.high is None else f"{b.low:,.0f} עד {b.high:,.0f}"
            health = pct(b.health) if b.health else "אין"
            vals = (rng, pct(b.tax), pct(b.ni), health) + ((pct(b.pension),) if t.pension else ())
            for col, v in enumerate(vals, start=1):
                c = ws.cell(r, col, v)
                # every band shown is one the wage passes through (pale); the top one, where the
                # wage ends, darker and bold (user, 20.12.2026)
                c.font = F_BOLD if b.plaintiff else F_BODY
                c.border = B_CELL
                c.alignment = A_CENTER
                c.fill = FILL_FINAL if b.plaintiff else FILL_TOTAL
            r += 1
        _text_row(ws, r, t.note, F_NOTE, _height(t.note))
        r += 2
    for k, row in enumerate(rows):
        _text_row(ws, r, f"{k + 1}. {span_txt(row)} (שנת המס {row.tax_year})", F_BOLD)
        r += 1
        seg = _segment(row)
        # a whole tax bracket → "מדרגת המס שחלה"; bounded by the NI threshold etc. → "תחום המס שחל" (user, 13.12.2026)
        bracket = seg.low_kind == "bracket" and seg.high_kind == "bracket"
        start_w, end_w = ("תחילת המדרגה", "סוף המדרגה") if bracket else ("תחילת התחום", "סוף התחום")
        y = row.tax_year
        th = row.ni_threshold
        pen_pct = pct(row.employee_pension_rate)
        lower, top = row.brackets[:-1], row.brackets[-1]
        low, high, rate = top["low"], top["high"], top["rate"]
        pct_txt = f"{rate * 100:g}%"
        # Every row gets a letter, and the notes cite rows by letter (user, 20.12.2026)
        keys = ["gross", "annual"] + (["lower"] if lower else []) + [
            "inc", "mtax", "taxsum", "cp", "pc", "itax", "ni", "h", "pen", "net", "paid", "diff",
            "ratio", "miss", "add", "final"]
        let = dict(zip(keys, LETTERS))

        # Above the table: a general paragraph, then income tax and national insurance each under its own
        # "- " heading (user, 20.12.2026: "לא ברור מתי אתה מדבר על ביטוח לאומי ומתי על מס הכנסה")
        lo_v, hi_v = float(seg.low), float(seg.high)

        def bound_txt(kind, ceiling, value, is_low):
            edge = "תחילת" if is_low else "סוף"
            if kind == "bracket":
                return f"{value:,.2f} ₪ הוא {edge} מדרגת המס של {pct_txt}: {float(ceiling):,.0f} ₪ לשנה ÷ 12 חודשים."
            if kind == "credits":
                return (f"{value:,.2f} ₪ הוא השכר שממנו מתחיל תשלום מס: עד סכום זה נקודות הזיכוי והזיכוי על "
                        f"הפנסיה גדולים מהמס, והמס הוא 0.")
            if kind == "ni":
                return (f"{value:,.2f} ₪ הוא הסף של השיעור המופחת לשנת {y}: עד סכום זה דמי הביטוח בשיעור מופחת, "
                        f"ומעליו בשיעור מלא.")
            return ""

        tax_b = [bound_txt(k, c, v, lw) for k, c, v, lw in ((seg.low_kind, seg.low_ceiling, lo_v, True),
                                                             (seg.high_kind, seg.high_ceiling, hi_v, False))
                 if k in ("bracket", "credits")]
        ni_b = [bound_txt(k, c, v, lw) for k, c, v, lw in ((seg.low_kind, seg.low_ceiling, lo_v, True),
                                                            (seg.high_kind, seg.high_ceiling, hi_v, False))
                if k == "ni"]
        span = f"{float(low) / 12:,.2f} ₪ עד {float(high) / 12:,.2f} ₪ לחודש" if high is not None else \
            f"מעל {float(low) / 12:,.2f} ₪ לחודש"
        # All the brackets the wage passes through, not only the top one (user, 20.12.2026: "למה לציין
        # רק את המדרגה העליונה")
        def band(b):
            lo_m = float(b["low"]) / 12
            r_txt = f"{b['rate'] * 100:g}%"
            if b["high"] is None:
                return f"מעל {lo_m:,.0f} ₪ – {r_txt}"
            return f"{lo_m:,.0f} ₪ עד {float(b['high']) / 12:,.0f} ₪ – {r_txt}"
        bands = "; ".join(band(b) for b in row.brackets)
        lower_txt = (f"המס על החלק שבמדרגות הנמוכות זהה לכל שכר שמגיע למדרגה העליונה (שורה {let['lower']} בטבלה), "
                     f"ולכן הטבלה בוחנת את המדרגה העליונה, שבה כל שקל נוסף ממוסה ב-{pct_txt}. ") if lower else ""
        tax_txt = (f"שכר התובע עובר במדרגות המס הבאות (לחודש, לפי מדרגות המס של רשות המסים לשנת {y}): {bands}. "
                   + lower_txt + (" ".join(tax_b) + " " if tax_b else "")
                   + f"בכל הטווח ההכנסה נמצאת במדרגת המס של {pct_txt} ({span}).")
        if lo_v >= th:
            ni_state = "מעל הסף של השיעור המופחת, ולכן בשיעור המלא"
        elif hi_v <= th:
            ni_state = "עד הסף של השיעור המופחת, ולכן בשיעור המופחת"
        else:
            ni_state = "בשיעור המופחת עד הסף ובשיעור המלא מעליו"
        ni_txt = (" ".join(ni_b) + " " if ni_b else "") + (
            f"בכל הטווח דמי הביטוח על כל שקל נוסף הם {ni_state} (הסף של השיעור המופחת לשנת {y}, 60% מהשכר הממוצע במשק: {th:,.0f} ₪, "
            f"לפי המוסד לביטוח לאומי).")
        # How the gross itself was reached, in this period's numbers (user, 20.12.2026: "אתה לא מסביר כיצד
        # הגעת לשכר הברוטו")
        n_lo, n_hi, paid = float(seg.net_low), float(seg.net_high), float(row.net_month)
        per = (n_hi - n_lo) / (hi_v - lo_v)
        miss = paid - n_lo
        add = miss / per
        # the user's terms (20.12.2026): the plaintiff's tax brackets, found by the net he was paid
        # (no circularity: the net at each bracket bound is computed first)
        top_w = "המדרגה" if bracket else "התחום"
        this_w = "הזו" if bracket else "הזה"
        general = (f"השכר ברוטו החודשי בתקופה זו הוא {lo_v + add:,.2f} ₪. כדי למצוא אותו מאתרים את מדרגות המס "
                   f"הרלוונטיות לתובע בשנת {y}, בהתאם לשכרו בפועל (כמפורט בטבלה דלעיל). שכרו עובר במדרגות "
                   f"הנמוכות ומגיע עד {top_w} שבין {lo_v:,.2f} ₪ ל-{hi_v:,.2f} ₪ ברוטו. לשם כך אין צורך לדעת מראש "
                   f"את הברוטו: מחשבים כמה נטו נשאר בכל גבול, ובודקים בין אילו גבולות נמצא הנטו ששולם בפועל. "
                   f"ב-{lo_v:,.2f} ₪ ברוטו נשארים {n_lo:,.2f} ₪ נטו, וב-{hi_v:,.2f} ₪ ברוטו נשארים {n_hi:,.2f} ₪ נטו; "
                   f"הנטו ששולם, {paid:,.2f} ₪, נמצא ביניהם. בתוך {top_w} {this_w} כל שקל ברוטו נוסף מוסיף לנטו אותו "
                   f"סכום, ולכן אפשר לחשב את הברוטו במדויק. להלן מאיפה באים הגבולות, ואיך חושב השכר ברוטו:")
        gross_txt = (f"בתחילת הטווח ({lo_v:,.2f} ₪ ברוטו) נשאר נטו של {n_lo:,.2f} ₪, ובסופו ({hi_v:,.2f} ₪ ברוטו) "
                     f"נשאר נטו של {n_hi:,.2f} ₪ (שורה {let['net']} בטבלה). לכן כל שקל ברוטו מוסיף "
                     f"({n_hi:,.2f} - {n_lo:,.2f}) ÷ ({hi_v:,.2f} - {lo_v:,.2f}) = {per:.4f} ₪ נטו. "
                     f"הנטו ששולם, {paid:,.2f} ₪, גבוה ב-{miss:,.2f} ₪ מהנטו בתחילת הטווח, ולכן נדרש ברוטו נוסף של "
                     f"{miss:,.2f} ÷ {per:.4f} = {add:,.2f} ₪. השכר ברוטו: {lo_v:,.2f} + {add:,.2f} = "
                     f"{lo_v + add:,.2f} ₪. בעמודה \"השכר ברוטו\" בטבלה מחושבים עליו כל הניכויים, ונשאר בדיוק הנטו "
                     f"ששולם (שורות {let['ratio']}-{let['final']} מתחת לטבלה מראות את אותו חישוב בנוסחאות).")
        _text_row(ws, r, general, F_BODY, _height(general) + 10)
        r += 1
        for head, txt in (("- מס הכנסה", tax_txt), ("- ביטוח לאומי", ni_txt), ("- חישוב השכר ברוטו", gross_txt)):
            _text_row(ws, r, head, F_BOLD)
            r += 1
            _text_row(ws, r, txt, F_BODY, _height(txt) + 8)
            ws.cell(r, 1).alignment = ws.cell(r, 1).alignment.copy(indent=2)
            r += 1
        heads = (["הרכיב", "תחילת מדרגת המס שחלה", "סוף מדרגת המס שחלה", "השכר ברוטו"] if bracket
                 else ["הרכיב", "תחילת תחום המס שחל", "סוף תחום המס שחל", "השכר ברוטו"])
        for col, h in enumerate(heads, start=1):
            c = ws.cell(r, col, h)
            c.font = F_HEAD
            c.fill = FILL_HEAD
            c.border = B_HEAD
            c.alignment = A_CENTER
        c = ws.cell(r, NOTE_COL, "החישוב ומקור הנתונים")
        c.font = F_NOTE_HEAD
        c.alignment = A_NOTE
        r += 1
        # Column E, outside the table, in small type: each row's formula in words and where its numbers come
        # from; normative sources as [n], listed at the end of the sheet (user, 20.12.2026)
        src_tax = f"מדרגות המס {y} – רשות המסים, לשונית \"{SOURCES_SHEET}\" {R_TAX}"
        src_ni = (f"שיעורים ותקרה {y} – המוסד לביטוח לאומי; {RESIDENCY.get(row.residency, '')} – הנחה vii לעיל")

        def n(label, key):
            return f"{let[key]}. {label}"

        t = len(keys) - 4  # the table rows; the derivation starts after a blank row and its heading
        R = {k: r + i for i, k in enumerate(keys[:t])}
        R.update({k: r + t + 2 + i for i, k in enumerate(keys[t:])})
        gross_r, annual_r, inc_r, tax_r, cp_r, pc_r = R["gross"], R["annual"], R["inc"], R["taxsum"], R["cp"], R["pc"]
        itax_r, ni_r, h_r, pen_r, check_r, net_r = R["itax"], R["ni"], R["h"], R["pen"], R["net"], R["paid"]
        ratio_r, miss_r, add_r, interp_r = R["ratio"], R["miss"], R["add"], R["final"]

        assert r == gross_r
        _cols(ws, r, n("שכר ברוטו חודשי (לפני ניכויים)", "gross"),
              [float(seg.low), float(seg.high), f"=D{interp_r}"], bold=True, fill=FILL_TOTAL,
              note=_note(f"{start_w} ו{end_w}: גבולות הטווח, ראו \"מס הכנסה\" ו\"ביטוח לאומי\" מעל הטבלה; "
                          f"השכר ברוטו: ראו \"חישוב השכר ברוטו\" מעל הטבלה, ושורה {let['final']}"))
        r += 1
        _cols(ws, r, n("הכנסה שנתית לחישוב המס", "annual"), [f"={x}{gross_r}*12" for x in "BCD"],
              note=_note(f"שורה {let['gross']} × 12 חודשים (המס מחושב לפי מדרגות שנתיות)", R_TAX))
        r += 1
        tax_rows = []
        if lower:
            total = "+".join(f"{b['high'] - b['low']:.0f}*{b['rate']}" for b in lower)
            words = " + ".join(f"{b['high'] - b['low']:,.0f} × {b['rate'] * 100:g}%" for b in lower)
            spans = "; ".join(f"{b['low']:,.0f}–{b['high']:,.0f} ₪ בשיעור {b['rate'] * 100:g}%" for b in lower)
            _cols(ws, r, n("מס על המדרגות שמתחת למדרגה העליונה", "lower"), [f"={total}"] * 3,
                  note=_note(f"המדרגות במלואן ({spans}): {words}", src_tax))
            tax_rows.append(r)
            r += 1
        if high is not None:
            inc_note = (f"שורה {let['annual']} - {low:,.0f} ₪ (תחילת מדרגת {pct_txt}), ולא יותר מ-{high - low:,.0f} ₪ "
                        f"(גודל המדרגה, עד {high:,.0f} ₪)")
        else:
            inc_note = f"שורה {let['annual']} - {low:,.0f} ₪ (תחילת המדרגה העליונה)"
        _cols(ws, r, n(f"ההכנסה שבמדרגת {pct_txt}", "inc"),
              [(f"=MAX(0,MIN({x}{annual_r},{high})-{low})" if high is not None else f"=MAX(0,{x}{annual_r}-{low})")
               for x in "BCD"], note=_note(inc_note, src_tax))
        r += 1
        _cols(ws, r, n(f"המס במדרגת {pct_txt}", "mtax"), [f"={x}{inc_r}*{rate}" for x in "BCD"],
              note=_note(f"שורה {let['inc']} × {pct_txt}", src_tax))
        tax_rows.append(r)
        r += 1
        _cols(ws, r, n("מס שנתי לפני זיכויים", "taxsum"), ["=" + "+".join(f"{x}{t}" for t in tax_rows) for x in "BCD"],
              note=_note((f"שורה {let['lower']} + " if lower else "") + f"שורה {let['mtax']}"))
        r += 1
        _cols(ws, r, n("זיכוי נקודות זיכוי, לשנה", "cp"), [f"={row.credit_points}*{row.credit_point_value}*12"] * 3,
              note=_note(f"{row.credit_points:g} נקודות × {row.credit_point_value:,.0f} ₪ (שווי נקודה לחודש) × 12 חודשים",
                         f"{R_POINTS}; שווי נקודה {y} – רשות המסים; מספר הנקודות – הנחה ix לעיל"))
        r += 1
        _cols(ws, r, n("זיכוי על הפרשות העובד לפנסיה, לשנה", "pc"), [f"={x}{pen_r}*12*0.35" for x in "BCD"],
              note=_note(f"שורה {let['pen']} (חלק העובד בפנסיה לחודש) × 12 חודשים × 35%", f"{R_PCREDIT}; הנחה v לעיל"))
        r += 1
        _cols(ws, r, n("מס הכנסה לחודש", "itax"), [f"=MAX(0,{x}{tax_r}-{x}{cp_r}-{x}{pc_r})/12" for x in "BCD"],
              bold=True, note=_note(f"(שורה {let['taxsum']} - שורה {let['cp']} - שורה {let['pc']}) ÷ 12 חודשים, "
                                    f"ולא פחות מאפס", R_TAX))
        r += 1
        _cols(ws, r, n("דמי ביטוח לאומי לחודש", "ni"),
              [f"=MIN({x}{gross_r},{th})*{row.ni_reduced_rate}+MAX(0,{x}{gross_r}-{th})*{row.ni_full_rate}"
               for x in "BCD"], bold=True,
              note=_note(f"החלק של שורה {let['gross']} עד {th:,.0f} ₪ × {pct(row.ni_reduced_rate)} + החלק שמעל "
                         f"{th:,.0f} ₪ × {pct(row.ni_full_rate)}", f"{R_NI}; {src_ni}"))
        r += 1
        if row.residency == "resident":
            h_note = _note(f"החלק של שורה {let['gross']} עד {th:,.0f} ₪ × {pct(row.health_reduced_rate)} + החלק שמעל "
                           f"{th:,.0f} ₪ × {pct(row.health_full_rate)}", f"{R_HEALTH}; {src_ni}")
        else:
            h_note = _note("מי שאינו תושב ישראל אינו חייב בדמי ביטוח בריאות", f"{R_HEALTH}; {src_ni}")
        _cols(ws, r, n("דמי ביטוח בריאות לחודש", "h"),
              [f"=MIN({x}{gross_r},{th})*{row.health_reduced_rate}+MAX(0,{x}{gross_r}-{th})*{row.health_full_rate}"
               for x in "BCD"], bold=True, note=h_note)
        r += 1
        _cols(ws, r, n("חלק העובד בפנסיה לחודש", "pen"), [f"={x}{gross_r}*{row.employee_pension_rate}" for x in "BCD"],
              bold=True, note=_note(f"שורה {let['gross']} × {pen_pct}", f"{R_PENSION}; הנחה iii לעיל"))
        r += 1
        _cols(ws, r, n("שכר נטו לחודש (אחרי הניכויים)", "net"),
              [f"={x}{gross_r}-{x}{itax_r}-{x}{ni_r}-{x}{h_r}-{x}{pen_r}" for x in "BCD"], bold=True, fill=FILL_FINAL,
              note=_note(f"שורה {let['gross']} - שורה {let['itax']} - שורה {let['ni']} - שורה {let['h']} - "
                         f"שורה {let['pen']}"))
        r += 1
        _cols(ws, r, n("שכר נטו חודשי ששולם", "paid"), [None, None, row.net_month],
              note=_note("השכר נטו שהוזן, לחודש", "נתוני התובע; הנחה i לעיל"))
        r += 1
        _cols(ws, r, n("הפרש", "diff"), [None, None, f"=ROUND(D{check_r}-D{net_r},2)"],
              note=_note(f"שורה {let['net']} - שורה {let['paid']}; 0 = הגילום מדויק"))
        r += 2
        # the derivation of the gross (column D of the table) from the two bounds
        _text_row(ws, r, "חישוב השכר ברוטו", F_BOLD)
        r += 1
        assert r == ratio_r, (r, ratio_r)
        _line(ws, r, n("נטו נוסף לכל ש\"ח ברוטו", "ratio"), amount=f"=(C{check_r}-B{check_r})/(C{gross_r}-B{gross_r})",
              note=_note(f"(שורה {let['net']} ב{end_w} - שורה {let['net']} ב{start_w}) ÷ (שורה {let['gross']} ב{end_w} - "
                         f"שורה {let['gross']} ב{start_w})", "בין שני הגבולות הנטו גדל בקו ישר עם הברוטו"))
        ws.cell(r, 4).number_format = "0.0000"
        r += 1
        _line(ws, r, n(f"נטו חסר מעל {start_w}", "miss"), amount=f"=D{net_r}-B{check_r}",
              note=_note(f"שורה {let['paid']} - שורה {let['net']} ב{start_w}"))
        r += 1
        _line(ws, r, n(f"ברוטו הנדרש מעל {start_w}", "add"), amount=f"=D{miss_r}/D{ratio_r}",
              note=_note(f"שורה {let['miss']} ÷ שורה {let['ratio']}"))
        r += 1
        assert r == interp_r, (r, interp_r)
        _line(ws, r, n("השכר ברוטו", "final"), amount=f"=B{gross_r}+D{add_r}", bold=True, fill=FILL_TOTAL,
              note=_note(f"שורה {let['gross']} ב{start_w} + שורה {let['add']}"))
        r += 1
        money = lambda ref: f'TEXT({ref},"#,##0.00")'
        # every component named in parentheses, ASCII minus: the font may lack U+2212 (user, 20.12.2026)
        parts = [(gross_r, "ברוטו"), (itax_r, "מס הכנסה"), (ni_r, "ביטוח לאומי"), (h_r, "ביטוח בריאות"),
                 (pen_r, "חלק העובד בפנסיה")]
        exercise = ' & " - " & '.join(f'{money(f"D{x}")} & " ({name})"' for x, name in parts)
        _text_row(ws, r, f'="בדיקה: " & {exercise} & " = " & {money(f"D{check_r}")} & " ₪ נטו, '
                         f'השווה לשכר הנטו ששולם."', F_BOLD, 34)
        r += 1
        unit = UNIT.get(row.input_type, "")
        # the gross-up as a percentage over the net (user, 13.12.2026)
        _line(ws, r, f"שכר {KIND.get(row.input_type, '')} נטו, בתוספת שיעור הגילום",
              base=row.input_amount, rate=f"=D{gross_r}/D{net_r}-1", amount=f"=B{r}*(1+C{r})", fmt_rate=FMT_PCT,
              bold=True, fill=FILL_TOTAL,
              note=_note(f"שכר {KIND.get(row.input_type, '')} נטו × (1 + שיעור הגילום); שיעור הגילום: השכר ברוטו ÷ השכר נטו - 1"))
        out_r = r
        r += 1
        # the same on one line, with ÷, × and = (user, 20.12.2026)
        ratio = f'TEXT(D{gross_r}/D{net_r},"0.0000")'
        _text_row(ws, r, f'="שיעור הגילום: " & {money(f"D{gross_r}")} & " (ברוטו) ÷ " & {money(f"D{net_r}")} & '
                         f'" (נטו) = " & {ratio} & ", כלומר השכר ברוטו גבוה מהנטו בשיעור של " & TEXT(C{out_r},"0.00%") & '
                         f'". השכר ברוטו {unit}: " & {money(f"B{out_r}")} & " (שכר {KIND.get(row.input_type, "")} נטו) × " & {ratio} & '
                         f'" = " & {money(f"D{out_r}")} & " ₪."', F_BODY, 34)
        r += 2
        # summary line
        s = summary_rows[k]
        vals = [f"{k + 1}. {span_txt(row)}", f"=B{out_r}", f"=D{net_r}", f"=D{gross_r}", f"=D{out_r}"]
        for col, v in enumerate(vals, start=1):
            c = ws.cell(s, col, v)
            c.font = F_BODY
            c.border = B_CELL
            c.alignment = A_RIGHT if col == 1 else A_NUM
            if col > 1:
                c.number_format = FMT_MONEY
        for col in (2, 5):
            ws.cell(s, col).number_format = f'#,##0.00 "{unit}"' if unit else FMT_MONEY
    _text_row(ws, r, "מקורות נורמטיביים (המספרים בסוגריים המרובעים בעמודת ההסבר):", F_NOTE)
    r += 1
    for i, src in enumerate(LEGAL_NOTES, start=1):
        _text_row(ws, r, f"[{i}]  {src}", F_NOTE, _height(src))
        r += 1
    _text_row(ws, r, DATA_SOURCES, F_NOTE, 34)
    r += 1
    _text_row(ws, r, "החישוב נעשה ללא עיגול ביניים; הסכומים מוצגים בעיגול לאגורה.", F_NOTE)
    ws.print_area = f"A1:E{r}"
    setup_print(ws, False, ctx, "גילום נטו לברוטו", ctx.prefix, label if ctx.appendix_letter else None)
    build_sources_sheet(wb, ctx, rows)  # copies of the official tables, next tab (user, 20.12.2026)
    return True
