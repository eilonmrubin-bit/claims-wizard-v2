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
from .net_gross import MARITAL, RESIDENCY, UNIT, gross_up_rows, span_txt
from .salary_sheet import _claim_start

SHEET = "גילום נטו לברוטו"
FMT_PCT3 = "0.000%"

SOURCES = (
    "מקורות: תקנה 3(א) ותוספת א' לתקנות מס הכנסה (ניכוי ממשכורת ומשכר עבודה), התשנ\"ג-1993; סעיפים 121 ו-121ב לפקודת מס הכנסה; סעיף 45א לפקודת מס "
    "הכנסה (זיכוי בשל הפרשות לפנסיה); ע\"ע (ארצי) 3393-02-17 יונתן גב – ג.מ. מעיין אלפיים (07) בע\"מ "
    "(24.6.2018); ע\"ע (ארצי) 47662-06-25 חואגרה (31.5.2026); ע\"ע (ארצי) 272/06 אוחנון נ' קליניק שיווק מזון (1986) בע\"מ (23.7.2007); בג\"ץ 1631/08 ניצנים ניהול והשמה (2003) "
    "בע\"מ נ' רשות המסים בישראל (23.11.2011); נ' רטנר וי' רטנר מיסוי שכר – מס הכנסה וביטוח לאומי (2026), "
    "פרק 15. מדרגות המס ושווי נקודת זיכוי: רשות המסים (כל-זכות); שיעורי ביטוח לאומי ובריאות ומדרגת "
    "ההכנסה המופחתת: אגרות המוסד לביטוח לאומי למעסיקים לכל שנה."
)
ASSUMPTIONS = (
    "הנחות: לעובד לא היו הכנסות נוספות; השכר ברוטו כולל את חלק העובד בהפרשות לפנסיה כחלק מהשכר, "
    "ואינו כולל הטבות, שווי או רכיבים שאינם שכר; הפרשות המעסיק לפנסיה ולפיצויים אינן חלק מהשכר ברוטו; "
    "מהמס נוכה זיכוי של 35% מחלק העובד בהפרשות לפנסיה. שכר הנטו החודשי = השכר נטו כפול שעות, ימים או "
    "משמרות בשבוע לפי דפוס העבודה × 52 ÷ 12 (שכר חודשי: כפי ששולם)."
)
WIDTHS = [46, 18, 14, 18]


def _text_row(ws, r: int, text: str, font=F_BODY, height: int | None = None) -> None:
    ws.merge_cells(f"A{r}:D{r}")
    c = ws.cell(r, 1, text)
    c.font = font
    c.alignment = A_RIGHT
    if height:
        ws.row_dimensions[r].height = height


def _line(ws, r: int, label: str, base=None, rate=None, amount=None, *, fmt_base=FMT_MONEY,
          fmt_rate=FMT_PCT, bold=False, fill=None) -> None:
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
    _text_row(ws, 3, "השכר ברוטו בכל תקופה הוא השכר שממנו, לאחר מס הכנסה, ביטוח לאומי, ביטוח בריאות וחלק "
                     "העובד בפנסיה, נותר בדיוק שכר הנטו ששולם. הגילום אינו במקדם קבוע: הוא מחושב לכל תקופה "
                     "בה לא השתנו השכר ונתוני המס, לפי מדרגות המס ושיעורי הניכויים של אותו חודש.", F_BODY, 48)

    personal = (ctx.s.get("input") or {}).get("personal_details") or {}
    r0 = rows[0]
    marital = MARITAL.get(personal.get("marital_status") or "")
    r = 5
    _text_row(ws, r, "נתוני העובד", F_BOLD)
    r += 1
    data = [("מעמד לעניין ביטוח לאומי", RESIDENCY.get(r0.residency, "")),
            ("מצב משפחתי", marital or "[מצב משפחתי]"),
            ("נקודות זיכוי", r0.credit_points),
            ("הכנסות נוספות", "אין")]
    for label, val in data:
        ws.cell(r, 1, label).font = F_BODY
        ws.cell(r, 1).alignment = A_RIGHT
        ws.cell(r, 1).border = B_CELL
        ws.merge_cells(f"B{r}:D{r}")
        c = ws.cell(r, 2, val)
        c.font = F_BODY
        c.alignment = A_RIGHT
        c.border = B_CELL
        if val == "[מצב משפחתי]":
            c.fill = FILL_MISSING
        r += 1
    r += 1
    _text_row(ws, r, ASSUMPTIONS, F_NOTE, 64)
    r += 2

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

    _text_row(ws, r, "התחשיב לכל תקופה: מהברוטו אל הנטו (בדיקה חוזרת)", F_BOLD)
    r += 1
    for k, row in enumerate(rows):
        _text_row(ws, r, f"{k + 1}. {span_txt(row)} (שנת המס {row.tax_year})", F_BOLD)
        r += 1
        for col, h in enumerate(["", "בסיס (₪)", "שיעור", "סכום (₪)"], start=1):
            c = ws.cell(r, col, h)
            c.font = F_HEAD
            c.fill = FILL_HEAD
            c.border = B_HEAD
            c.alignment = A_CENTER
        r += 1
        net_r = r
        _line(ws, r, "שכר נטו חודשי ששולם", amount=row.net_month)
        r += 1
        gross_r = r
        _line(ws, r, "שכר ברוטו חודשי (הכנסה חייבת במס)", amount=row.gross_month, bold=True, fill=FILL_TOTAL)
        r += 1
        annual_r = r
        _line(ws, r, "הכנסה שנתית לחישוב המס (× 12, תקנה 3(א) ותוספת א')", base=f"=D{gross_r}", rate=12, amount=f"=B{r}*C{r}",
              fmt_rate="0")
        r += 1
        first_b = r
        for b in row.brackets:
            low, high = b["low"], b["high"]
            label = (f"מס במדרגה {b['rate'] * 100:g}%: מעל {low:,.0f} עד {high:,.0f} ₪ לשנה" if high is not None
                     else f"מס במדרגה {b['rate'] * 100:g}%: מעל {low:,.0f} ₪ לשנה")
            base = (f"=MAX(0,MIN(D{annual_r},{high})-{low})" if high is not None else f"=MAX(0,D{annual_r}-{low})")
            _line(ws, r, label, base=base, rate=b["rate"], amount=f"=B{r}*C{r}")
            r += 1
        tax_r = r
        _line(ws, r, "מס שנתי לפני זיכויים", amount=f"=SUM(D{first_b}:D{r - 1})")
        r += 1
        cp_r = r
        _line(ws, r, f"נקודות זיכוי: {row.credit_points:g} × {row.credit_point_value:,.0f} ₪ × 12",
              base=row.credit_point_value * 12, rate=row.credit_points, amount=f"=B{r}*C{r}", fmt_rate="0.00")
        r += 1
        pen_r = r + 4  # the pension line below (after tax, NI, health)
        pc_r = r
        _line(ws, r, "זיכוי 35% מחלק העובד בפנסיה (סעיף 45א), לשנה", base=f"=D{pen_r}*12", rate=0.35,
              amount=f"=B{r}*C{r}")
        r += 1
        itax_r = r
        _line(ws, r, "מס הכנסה לחודש: (מס שנתי − זיכויים) ÷ 12",
              amount=f"=MAX(0,D{tax_r}-D{cp_r}-D{pc_r})/12", bold=True)
        r += 1
        ni_r = r
        reduced = f"MIN(D{gross_r},{row.ni_threshold})"
        full = f"MAX(0,D{gross_r}-{row.ni_threshold})"
        _line(ws, r, f"ביטוח לאומי: עד {row.ni_threshold:,.0f} ₪ {row.ni_reduced_rate * 100:.3g}%, מעל – "
                     f"{row.ni_full_rate * 100:.3g}%",
              amount=f"={reduced}*{row.ni_reduced_rate}+{full}*{row.ni_full_rate}", bold=True)
        r += 1
        h_r = r
        h_label = (f"ביטוח בריאות: עד {row.ni_threshold:,.0f} ₪ {row.health_reduced_rate * 100:.3g}%, מעל – "
                   f"{row.health_full_rate * 100:.3g}%" if row.residency == "resident" else "ביטוח בריאות (תושב חוץ: אין)")
        _line(ws, r, h_label, amount=f"={reduced}*{row.health_reduced_rate}+{full}*{row.health_full_rate}", bold=True)
        r += 1
        assert r == pen_r
        _line(ws, r, "חלק העובד בהפרשות לפנסיה", base=f"=D{gross_r}", rate=row.employee_pension_rate,
              amount=f"=B{r}*C{r}", bold=True)
        r += 1
        check_r = r
        # the exercise itself in the label (user, 13.12.2026: "לראות את התרגיל ממש בשורה הזאת")
        money = lambda ref: f'TEXT({ref},"#,##0.00")'
        exercise = " & \" − \" & ".join(money(f"D{x}") for x in (gross_r, itax_r, ni_r, h_r, pen_r))
        _line(ws, r, f'="בדיקה (ברוטו פחות כל הניכויים = נטו): " & {exercise} & " = " & {money(f"D{r}")}',
              amount=f"=D{gross_r}-D{itax_r}-D{ni_r}-D{h_r}-D{pen_r}", bold=True, fill=FILL_FINAL)
        ws.row_dimensions[r].height = 48  # a formula label: Excel does not fit the height on open
        r += 1
        _line(ws, r, "הפרש מהנטו ששולם", amount=f"=ROUND(D{check_r}-D{net_r},2)")
        r += 1
        unit = UNIT.get(row.input_type, "")
        _line(ws, r, f"השכר שהוזן ({row.input_amount:,.2f} ₪ נטו {unit}) × ברוטו ÷ נטו",
              base=row.input_amount, rate=f"=D{gross_r}/D{net_r}", amount=f"=B{r}*C{r}", fmt_rate="0.0000",
              bold=True, fill=FILL_TOTAL)
        out_r = r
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
    _text_row(ws, r, SOURCES, F_NOTE, 96)
    r += 1
    _text_row(ws, r, "החישוב נעשה ללא עיגול ביניים; הסכומים מוצגים בעיגול לאגורה.", F_NOTE)
    ws.print_area = f"A1:D{r}"
    setup_print(ws, False, ctx, "גילום נטו לברוטו", ctx.prefix)
    return True
