"""The monthly hours sheet ("ממוצע שעות חודשי") of the Excel files, and the averages the claim states.

The claim says "ממוצע של כ-X שעות חודשיות, מתוכם כ-Y שעות המזכות בשכר רגיל" and "בממוצע כ-Z שעות
נוספות בחודש". This sheet shows how: one row per month of the claim period, each month weighted
by its employed days (and, in a month the limitation window cuts, by its part inside the claim
period), so a partial month counts in proportion (user, 16.12.2026). Every total and average is an
Excel formula. Display only: the numbers come from claim_summary.monthly_hours (SSOT).
"""

from __future__ import annotations

from dataclasses import asdict
from decimal import Decimal
from typing import Callable

from openpyxl.utils import get_column_letter

from .layout import (
    A_CENTER, A_NUM, A_RIGHT, B_CELL, B_HEAD, B_TOTAL, F_BODY, F_BOLD, F_HEAD, F_NOTE, F_TITLE, FILL_HEAD,
    FILL_TOTAL, FMT_MONEY, Ctx, month_bounds, parties_cell, setup_print,
)

SHEET = "ממוצע שעות חודשי"
MONTHS_HE = ["", "ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר",
             "אוקטובר", "נובמבר", "דצמבר"]


def _plain(x):
    return float(x) if isinstance(x, Decimal) else x


def monthly_hours_data(ssot: dict, month_share: Callable[[tuple[int, int]], float]) -> dict:
    """claim_summary.monthly_hours; for a client calculated before it existed, computed here by
    the same module (modules/monthly_hours.py) with the export's own claim-period share."""
    mh = (ssot.get("claim_summary") or {}).get("monthly_hours")
    if mh and mh.get("months"):
        return mh
    from app.modules.monthly_hours import compute_monthly_hours_average
    from app.ssot import MonthAggregate
    aggs = [MonthAggregate(month=tuple(m["month"]),
                           total_regular_hours=Decimal(str(m.get("total_regular_hours") or 0)),
                           total_ot_hours=Decimal(str(m.get("total_ot_hours") or 0)),
                           employed_days=int(m.get("employed_days") or 0),
                           days_in_month=int(m.get("days_in_month") or 0))
            for m in ssot.get("month_aggregates") or []]
    res = compute_monthly_hours_average(aggs, lambda month: Decimal(str(month_share(month))))
    out = {k: _plain(v) for k, v in asdict(res).items() if k != "months"}
    out["months"] = [{k: _plain(v) for k, v in asdict(r).items()} for r in res.months]
    return out


COLS = [  # label, width
    ("חודש", 16),
    ("ימי העסקה בחודש", 11),
    ("ימים בחודש", 9),
    ("משקל החודש", 11),
    ("שעות רגילות", 12),
    ("שעות נוספות", 12),
    ('סה"כ שעות', 12),
]


def build_hours_sheet(wb, ctx: Ctx) -> bool:
    mh = monthly_hours_data(ctx.s, lambda m: ctx.frac(*month_bounds(m), "general"))
    rows = mh.get("months") or []
    if not rows or not mh.get("weight_total"):
        return False
    ws = wb.create_sheet(SHEET)
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    last = get_column_letter(len(COLS))
    for i, (_, w) in enumerate(COLS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.merge_cells(f"A1:{last}1")
    ws["A1"] = f"{ctx.prefix} – ממוצע שעות חודשי"
    ws["A1"].font = F_TITLE
    ws["A1"].alignment = A_RIGHT
    ws.row_dimensions[1].height = 27
    ws.merge_cells(f"A2:{last}2")
    parties_cell(ws["A2"], ctx.case_line)
    ws["A2"].alignment = A_RIGHT
    ws.merge_cells(f"A3:{last}3")
    ws["A3"] = ("השעות בכל חודש בתקופת התביעה. חודש שבו העובד הועסק רק בחלק מהימים נספר בממוצע לפי "
                "החלק שבו הועסק: משקל החודש = ימי העסקה בחודש ÷ ימים בחודש.")
    ws["A3"].font = F_BODY
    ws["A3"].alignment = A_RIGHT
    ws.row_dimensions[3].height = 33

    r = 5
    for i, (label, _) in enumerate(COLS, start=1):
        c = ws.cell(r, i, label)
        c.font = F_HEAD
        c.fill = FILL_HEAD
        c.border = B_HEAD
        c.alignment = A_CENTER
    ws.row_dimensions[r].height = 33
    head = r
    r += 1
    cut = False
    for row in rows:
        y, m = row["month"]
        share = float(row.get("claim_share") or 1)
        # A month cut by the limitation window: its part inside the claim period stays inside the
        # formula (no time-barred column in the Excel files, user 11.12.2026)
        weight = f"=B{r}/C{r}" if share >= 0.999999 else f"=B{r}/C{r}*{share!r}"
        cut = cut or share < 0.999999
        vals = [f"{MONTHS_HE[int(m)]} {int(y)}", row["employed_days"], row["days_in_month"], weight,
                row["regular_hours"], row["ot_hours"], f"=E{r}+F{r}"]
        for i, v in enumerate(vals, start=1):
            c = ws.cell(r, i, v)
            c.font = F_BODY
            c.border = B_CELL
            c.alignment = A_RIGHT if i == 1 else A_NUM
            if i == 4:
                c.number_format = "0.000"
            elif i >= 5:
                c.number_format = FMT_MONEY
        r += 1
    first, last_row = head + 1, r - 1
    c = ws.cell(r, 1, 'סה"כ')
    for i in range(1, len(COLS) + 1):
        cell = ws.cell(r, i)
        cell.font = F_BOLD
        cell.fill = FILL_TOTAL
        cell.border = B_TOTAL
        cell.alignment = A_RIGHT if i == 1 else A_NUM
        if i >= 4:
            col = get_column_letter(i)
            cell.value = f"=SUM({col}{first}:{col}{last_row})"
            cell.number_format = "0.000" if i == 4 else FMT_MONEY
    total = r
    r += 2
    lines = [
        ('ממוצע שעות חודשי: סה"כ שעות ÷ סה"כ משקל החודשים =', f"=G{total}/D{total}"),
        ('מתוכן שעות המזכות בשכר רגיל: סה"כ שעות רגילות ÷ סה"כ משקל החודשים =', f"=E{total}/D{total}"),
    ]
    if float(mh.get("ot_weight_total") or 0) > 0:
        lines.append(("ממוצע שעות נוספות בחודש (בחודשים שבהם היו שעות נוספות): "
                      'סה"כ שעות נוספות ÷ משקל החודשים שבהם היו שעות נוספות =',
                      f'=F{total}/SUMIF(F{first}:F{last_row},">0",D{first}:D{last_row})'))
    for text, formula in lines:
        ws.merge_cells(f"A{r}:F{r}")
        t = ws.cell(r, 1, text)
        t.font = F_BODY
        t.alignment = A_RIGHT
        ws.row_dimensions[r].height = 33 if len(text) > 70 else 18
        v = ws.cell(r, 7, formula)
        v.font = F_BOLD
        v.fill = FILL_TOTAL
        v.border = B_CELL
        v.alignment = A_NUM
        v.number_format = FMT_MONEY
        r += 1
    r += 1
    notes = ["החישוב נעשה ללא עיגול ביניים; השעות מוצגות בעיגול לשתי ספרות."]
    if cut:
        notes.insert(0, "בחודש שרק חלקו בתקופת התביעה, השעות הן של החלק שבתוכה, והמשקל מוכפל באותו חלק.")
    for t in notes:
        ws.merge_cells(f"A{r}:{last}{r}")
        c = ws.cell(r, 1, t)
        c.font = F_NOTE
        c.alignment = A_RIGHT
        r += 1
    ws.print_title_rows = f"{head}:{head}"
    ws.print_area = f"A1:{last}{r}"
    setup_print(ws, False, ctx, SHEET, ctx.prefix)
    return True
