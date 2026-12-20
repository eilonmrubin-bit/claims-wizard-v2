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

from openpyxl.utils import get_column_letter

from .layout import (
    A_CENTER, A_NUM, A_RIGHT, B_CELL, B_HEAD, B_TOTAL, F_BODY, F_BOLD, F_HEAD, F_NOTE, F_TITLE,
    FILL_FINAL, FILL_HEAD, FILL_MISSING, FILL_TOTAL, FMT_MONEY, FMT_PCT, Ctx, parties_cell, setup_print,
)
from .net_gross import MARITAL, RESIDENCY, UNIT, gross_up_rows, pct, span_txt
from .salary_sheet import _claim_start

SHEET = "גילום נטו לברוטו"
FMT_PCT3 = "0.000%"

WIDTHS = [44, 18, 17, 18]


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
    """Items i-ix of rule ג, in the user's wording; i and vi-viii from the case."""
    from .claim_periods import num
    marital = MARITAL.get(personal.get("marital_status") or "") or "[מצב משפחתי]"
    pts = {r.credit_points for r in rows}
    if len(pts) > 1:
        points = "לפי שנת המס, כמפורט בתחשיב התקופתי"
    else:
        p = pts.pop()
        points = num(p) if p > 0 else "ללא"
    return [
        basis_sentence(rows),
        "השכר ברוטו כולל את חלק העובד בהפרשות לפנסיה (כחלק משכרו), ואינו כולל הטבות, שווי או רכיבים שאינם שכר;",
        "הפרשות המעסיק לפנסיה ולפיצויים אינן חלק מהשכר ברוטו;",
        "מהמס נוכה זיכוי בשיעור 35% מחלק העובד בהפרשות לפנסיה (סעיף 45א לפקודת מס הכנסה).",
        "לתובע לא היו הכנסות נוספות מלבד שכרו מהנתבעת;",
        f"מעמד התובע לעניין ביטוח לאומי – {RESIDENCY.get(rows[0].residency, '')};",
        f"מצב משפחתי – {marital};",
        f"נקודות זיכוי – {points};",
        "לצרכי החישוב חולק שיעור המס שהתקבל ב-12.",
    ]


METHOD = (
    "בין שתי נקודות עוקבות שבהן משתנה שיעור הניכוי (סוף מדרגת מס, או תקרת ההכנסה המופחתת בביטוח לאומי), "
    "שכר הנטו משתנה ביחס ישר לשכר הברוטו. לפיכך, לכל תקופה חושב שכר הנטו בתחילתה ובסופה של מדרגת המס שחלה "
    "(או בתחילתו ובסופו של תחום המס שחל, כאשר אחד מגבולותיו הוא תקרת ההכנסה המופחתת), והשכר ברוטו חושב "
    "ביחס ישר ביניהם. בעמודה \"השכר ברוטו\" מוצג אותו חישוב על השכר ברוטו שנמצא, ותוצאתו שווה לשכר הנטו ששולם."
)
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


def _paren_break(label: str) -> str:
    """The row label with a line break before its parentheses (user, 13.12.2026)."""
    return label.replace(" (", "\n(", 1)


def _cols(ws, r: int, label: str, values, *, bold=False, fill=None) -> None:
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


def _text_row(ws, r: int, text: str, font=F_BODY, height: int | None = None) -> None:
    ws.merge_cells(f"A{r}:D{r}")
    c = ws.cell(r, 1, text)
    c.font = font
    c.alignment = A_RIGHT
    if height:
        ws.row_dimensions[r].height = height


def _line(ws, r: int, label: str, base=None, rate=None, amount=None, *, fmt_base=FMT_MONEY,
          fmt_rate=FMT_PCT, bold=False, fill=None) -> None:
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
    ws.merge_cells("A2:D2")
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
    _text_row(ws, r, "ריכוז (לחודש, בש\"ח)", F_BOLD)
    r += 1
    heads = ["תקופה", "שכר חודשי נטו", "שכר חודשי ברוטו", "השכר שהוזן, בברוטו"]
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

    _text_row(ws, r, "תחשיב תקופתי", F_BOLD)
    r += 1
    _text_row(ws, r, METHOD, F_NOTE, _height(METHOD))
    r += 2
    for k, row in enumerate(rows):
        _text_row(ws, r, f"{k + 1}. {span_txt(row)} (שנת המס {row.tax_year})", F_BOLD)
        r += 1
        seg = _segment(row)
        # a whole tax bracket → "מדרגת המס שחלה"; bounded by the NI threshold etc. → "תחום המס שחל" (user, 13.12.2026)
        bracket = seg.low_kind == "bracket" and seg.high_kind == "bracket"
        start_w, end_w = ("תחילת המדרגה", "סוף המדרגה") if bracket else ("תחילת התחום", "סוף התחום")
        heads = (["", "תחילת מדרגת המס שחלה", "סוף מדרגת המס שחלה", "השכר ברוטו"] if bracket
                 else ["", "תחילת תחום המס שחל", "סוף תחום המס שחל", "השכר ברוטו"])
        for col, h in enumerate(heads, start=1):
            c = ws.cell(r, col, h)
            c.font = F_HEAD
            c.fill = FILL_HEAD
            c.border = B_HEAD
            c.alignment = A_CENTER
        r += 1
        bound_labels = ["", _point_label(seg.low_kind, seg.low_ceiling, seg.low_rate, seg.low),
                        _point_label(seg.high_kind, seg.high_ceiling, seg.high_rate, seg.high),
                        f"{float(seg.low):,.0f} + {row.gross_month - float(seg.low):,.2f} ="]  # start of the bracket + the gross needed above it
        for col, v in enumerate(bound_labels, start=1):
            c = ws.cell(r, col, v or "חישוב הסכום שבשורה הבאה")
            c.font = F_NOTE if col > 1 else F_BODY
            c.border = B_CELL
            c.alignment = A_CENTER if col > 1 else A_RIGHT
            if col > 1 and v[:1].isdigit():
                # left to right, else the RTL sheet shows "= 12 ÷ 110,880" (user, 20.12.2026)
                c.alignment = c.alignment.copy(readingOrder=1)
        r += 1
        gross_r = r
        interp_r = r + 17 + (2 if len(row.brackets) > 1 else 1) + 1  # the gross found (the derivation below the table)
        _cols(ws, r, "שכר ברוטו חודשי (לפני ניכויים)",
              [float(seg.low), float(seg.high), f"=D{interp_r}"], bold=True, fill=FILL_TOTAL)
        r += 1
        annual_r = r
        _cols(ws, r, "הכנסה שנתית לחישוב המס (השכר החודשי × 12)",
              [f"={x}{gross_r}*12" for x in "BCD"])
        r += 1
        # The brackets below the marginal one are taxed in full in all three columns: one row for them; the marginal
        # bracket shows the income in it and the tax on it (user, 13.12.2026: elegant, and show what the tax is on)
        lower, top = row.brackets[:-1], row.brackets[-1]
        tax_rows = []
        if lower:
            rates = ", ".join(f"{b['rate'] * 100:g}%" for b in lower)
            total = "+".join(f"{b['high'] - b['low']:.0f}*{b['rate']}" for b in lower)
            _cols(ws, r, f"מס על המדרגות הנמוכות, במלואן ({rates})", [f"={total}"] * 3)
            tax_rows.append(r)
            r += 1
        low, high, rate = top["low"], top["high"], top["rate"]
        pct_txt = f"{rate * 100:g}%"
        inc_r = r
        part = f"החלק שבין {low:,.0f} לבין {high:,.0f}" if high is not None else f"החלק שמעל {low:,.0f}"
        _cols(ws, r, f"ההכנסה השנתית החייבת במס בשיעור {pct_txt} ({part})",
              [(f"=MAX(0,MIN({x}{annual_r},{high})-{low})" if high is not None else f"=MAX(0,{x}{annual_r}-{low})")
               for x in "BCD"])
        r += 1
        _cols(ws, r, f"המס בשיעור {pct_txt} (ההכנסה החייבת × {pct_txt})", [f"={x}{inc_r}*{rate}" for x in "BCD"])
        tax_rows.append(r)
        r += 1
        tax_r = r
        _cols(ws, r, "מס שנתי לפני זיכויים", ["=" + "+".join(f"{x}{t}" for t in tax_rows) for x in "BCD"])
        r += 1
        cp_r = r
        _cols(ws, r, f"נקודות זיכוי לשנה: {row.credit_points:g} × {row.credit_point_value:,.0f} ₪ × 12",
              [f"={row.credit_points}*{row.credit_point_value}*12"] * 3)
        r += 1
        pen_r = r + 4
        pc_r = r
        _cols(ws, r, "זיכוי בשיעור 35% מחלק העובד בהפרשות לפנסיה, לשנה",
              [f"={x}{pen_r}*12*0.35" for x in "BCD"])
        r += 1
        itax_r = r
        _cols(ws, r, "מס הכנסה לחודש: (מס שנתי בניכוי הזיכויים) ÷ 12",
              [f"=MAX(0,{x}{tax_r}-{x}{cp_r}-{x}{pc_r})/12" for x in "BCD"], bold=True)
        r += 1
        ni_r = r
        th = row.ni_threshold
        _cols(ws, r, f"דמי ביטוח לאומי לחודש: {pct(row.ni_reduced_rate)} עד {th:,.0f} ₪ ו-{pct(row.ni_full_rate)} מעל סכום זה",
              [f"=MIN({x}{gross_r},{th})*{row.ni_reduced_rate}+MAX(0,{x}{gross_r}-{th})*{row.ni_full_rate}"
               for x in "BCD"], bold=True)
        r += 1
        h_r = r
        h_label = (f"דמי ביטוח בריאות לחודש: {pct(row.health_reduced_rate)} עד {th:,.0f} ₪ ו-{pct(row.health_full_rate)} "
                   f"מעל סכום זה" if row.residency == "resident" else "דמי ביטוח בריאות לחודש (תושב חוץ: אין)")
        _cols(ws, r, h_label,
              [f"=MIN({x}{gross_r},{th})*{row.health_reduced_rate}+MAX(0,{x}{gross_r}-{th})*{row.health_full_rate}"
               for x in "BCD"], bold=True)
        r += 1
        assert r == pen_r
        _cols(ws, r, f"חלק העובד בהפרשות לפנסיה לחודש ({pct(row.employee_pension_rate)} מהשכר ברוטו)",
              [f"={x}{gross_r}*{row.employee_pension_rate}" for x in "BCD"], bold=True)
        r += 1
        check_r = r
        _cols(ws, r, "שכר נטו: השכר ברוטו בניכוי מס הכנסה, ביטוח לאומי, ביטוח בריאות וחלק העובד בפנסיה",
              [f"={x}{gross_r}-{x}{itax_r}-{x}{ni_r}-{x}{h_r}-{x}{pen_r}" for x in "BCD"], bold=True, fill=FILL_FINAL)
        r += 1
        net_r = r
        _cols(ws, r, "שכר נטו חודשי ששולם", [None, None, row.net_month])
        r += 1
        _cols(ws, r, "הפרש בין השכר נטו שחושב לבין שכר הנטו ששולם", [None, None, f"=ROUND(D{check_r}-D{net_r},2)"])
        r += 2
        # the derivation of the gross (column D of the table) from the two bounds
        _text_row(ws, r, "חישוב השכר ברוטו", F_BOLD)
        r += 1
        ratio_r = r
        _line(ws, r, f"שכר נטו המתווסף לכל ש\"ח ברוטו: (נטו ב{end_w} - נטו ב{start_w}) ÷ "
                     f"(ברוטו ב{end_w} - ברוטו ב{start_w})",
              amount=f"=(C{check_r}-B{check_r})/(C{gross_r}-B{gross_r})")
        ws.cell(r, 4).number_format = "0.0000"
        r += 1
        miss_r = r
        _line(ws, r, f"שכר נטו הנדרש מעל {start_w}: שכר הנטו ששולם - נטו ב{start_w}",
              amount=f"=D{net_r}-B{check_r}")
        r += 1
        add_r = r
        _line(ws, r, f"שכר ברוטו הנדרש מעל {start_w}: שכר הנטו הנדרש ÷ שכר הנטו המתווסף לכל ש\"ח ברוטו",
              amount=f"=D{miss_r}/D{ratio_r}")
        r += 1
        assert r == interp_r, (r, interp_r)
        _line(ws, r, f"השכר ברוטו: ברוטו ב{start_w} + שכר ברוטו הנדרש מעל {start_w}",
              amount=f"=B{gross_r}+D{add_r}", bold=True, fill=FILL_TOTAL)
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
        _line(ws, r, f"השכר שהוזן, {unit}, בתוספת שיעור הגילום (השכר ברוטו גבוה מהנטו ב-%)",
              base=row.input_amount, rate=f"=D{gross_r}/D{net_r}-1", amount=f"=B{r}*(1+C{r})", fmt_rate=FMT_PCT,
              bold=True, fill=FILL_TOTAL)
        out_r = r
        r += 1
        # the same on one line, with ÷, × and = (user, 20.12.2026)
        ratio = f'TEXT(D{gross_r}/D{net_r},"0.0000")'
        _text_row(ws, r, f'="שיעור הגילום: " & {money(f"D{gross_r}")} & " (ברוטו) ÷ " & {money(f"D{net_r}")} & '
                         f'" (נטו) = " & {ratio} & ", כלומר השכר ברוטו גבוה מהנטו בשיעור של " & TEXT(C{out_r},"0.00%") & '
                         f'". השכר ברוטו {unit}: " & {money(f"B{out_r}")} & " (השכר שהוזן) × " & {ratio} & '
                         f'" = " & {money(f"D{out_r}")} & " ₪."', F_BODY, 34)
        r += 2
        # summary line
        s = summary_rows[k]
        vals = [f"{k + 1}. {span_txt(row)}", f"=D{net_r}", f"=D{gross_r}", f"=D{out_r}"]
        for col, v in enumerate(vals, start=1):
            c = ws.cell(s, col, v)
            c.font = F_BODY
            c.border = B_CELL
            c.alignment = A_RIGHT if col == 1 else A_NUM
            if col > 1:
                c.number_format = FMT_MONEY
        ws.cell(s, 4).number_format = f'#,##0.00 "{unit}"' if unit else FMT_MONEY
    _text_row(ws, r, DATA_SOURCES, F_NOTE, 34)
    r += 1
    _text_row(ws, r, "החישוב נעשה ללא עיגול ביניים; הסכומים מוצגים בעיגול לאגורה.", F_NOTE)
    ws.print_area = f"A1:D{r}"
    setup_print(ws, False, ctx, "גילום נטו לברוטו", ctx.prefix, label if ctx.appendix_letter else None)
    return True
