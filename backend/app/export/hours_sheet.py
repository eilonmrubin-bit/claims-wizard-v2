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

from openpyxl.styles import Font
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


COLS = [  # key, label, width
    ("month", "חודש", 16),
    ("employed", "ימי העסקה בחודש", 11),
    ("days", "ימים בחודש", 9),
    ("weight", "משקל החודש", 11),
    ("regular", "שעות רגילות", 12),
    ("ot", "שעות נוספות", 12),
    ("total", 'סה"כ שעות', 12),
]
_FULL = 0.999999
FULL_TEXT = "חודש מלא"
F_NOTE_PLAIN = Font(name=F_BODY.name, size=F_BODY.size, color="808080")  # grey: a full month


def build_hours_sheet(wb, ctx: Ctx) -> bool:
    mh = monthly_hours_data(ctx.s, lambda m: ctx.frac(*month_bounds(m), "general"))
    rows = mh.get("months") or []
    if not rows or not mh.get("weight_total"):
        return False
    # A full month counts as 1 and shows nothing: only a partial month shows its days and weight
    # (user, 16.12.2026). With no partial month the three columns are left out (no empty column).
    partial = any(float(r.get("weight") or 0) < _FULL for r in rows)
    cols = [c for c in COLS if partial or c[0] not in ("employed", "days", "weight")]
    col = {key: get_column_letter(i) for i, (key, _, _) in enumerate(cols, start=1)}
    n = len(cols)
    ws = wb.create_sheet(SHEET)
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    last = get_column_letter(n)
    for i, (_, _, w) in enumerate(cols, start=1):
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
    ws["A3"] = "השעות בכל חודש בתקופת התביעה. חודש מלא נספר בממוצע כחודש אחד." + (
        " חודש שבו העובד הועסק רק בחלק מהימים נספר לפי החלק שבו הועסק: "
        "משקל החודש = ימי העסקה בחודש ÷ ימים בחודש." if partial else "")
    ws["A3"].font = F_BODY
    ws["A3"].alignment = A_RIGHT
    ws.row_dimensions[3].height = 33

    r = 5
    for i, (_, label, _) in enumerate(cols, start=1):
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
        full = float(row.get("weight") or 0) >= _FULL
        cut = cut or share < _FULL
        # A month cut by the limitation window: its part inside the claim period stays inside the
        # formula (no time-barred column in the Excel files, user 11.12.2026).
        weight = None if full else (f"={col['employed']}{r}/{col['days']}{r}" + ("" if share >= _FULL else f"*{share!r}"))
        vals = {
            "month": f"{MONTHS_HE[int(m)]} {int(y)}",
            "employed": FULL_TEXT if full else row["employed_days"],
            "days": None if full else row["days_in_month"],
            "weight": weight,
            "regular": row["regular_hours"],
            "ot": row["ot_hours"],
            "total": f"={col['regular']}{r}+{col['ot']}{r}",
        }
        for i, (key, _, _) in enumerate(cols, start=1):
            c = ws.cell(r, i, vals[key])
            c.font = F_BODY
            c.border = B_CELL
            c.alignment = A_RIGHT if key == "month" else A_NUM
            if key == "weight":
                c.number_format = "0.000"
            if full and key == "employed":
                c.font = F_NOTE_PLAIN
                c.alignment = A_CENTER
            elif key in ("regular", "ot", "total"):
                c.number_format = FMT_MONEY
        if full and partial:
            # A full month: the three columns merged, "חודש מלא" (user, 16.12.2026). The days
            # cell stays blank, and the weight total counts these months by it (COUNTBLANK).
            ws.merge_cells(f"{col['employed']}{r}:{col['weight']}{r}")
        r += 1
    first, last_row = head + 1, r - 1
    for i, (key, _, _) in enumerate(cols, start=1):
        cell = ws.cell(r, i, 'סה"כ' if key == "month" else None)
        cell.font = F_BOLD
        cell.fill = FILL_TOTAL
        cell.border = B_TOTAL
        cell.alignment = A_RIGHT if key == "month" else A_NUM
        if key in ("weight", "regular", "ot", "total"):
            cell.value = f"=SUM({col[key]}{first}:{col[key]}{last_row})"
            if key == "weight":  # + one for each full month (its days cell is blank)
                cell.value += f"+COUNTBLANK({col['days']}{first}:{col['days']}{last_row})"
            cell.number_format = "0.000" if key == "weight" else FMT_MONEY
    total = r
    r += 2
    G, E, F = (f"{col[k]}{total}" for k in ("total", "regular", "ot"))
    ot_rng = f"{col['ot']}{first}:{col['ot']}{last_row}"
    if partial:
        days_rng = f"{col['days']}{first}:{col['days']}{last_row}"
        months = f"{col['weight']}{total}"
        months_ot = (f'(SUMIF({ot_rng},">0",{col["weight"]}{first}:{col["weight"]}{last_row})'
                     f'+COUNTIFS({ot_rng},">0",{days_rng},""))')
        what, what_ot = "סה\"כ משקל החודשים", "משקל החודשים שבהם היו שעות נוספות"
    else:
        months, months_ot = f"ROWS({ot_rng})", f'COUNTIF({ot_rng},">0")'
        what, what_ot = "מספר החודשים", "מספר החודשים שבהם היו שעות נוספות"
    lines = [
        (f'ממוצע שעות חודשי: סה"כ שעות ÷ {what} =', f"={G}/{months}"),
        (f'מתוכן שעות המזכות בשכר רגיל: סה"כ שעות רגילות ÷ {what} =', f"={E}/{months}"),
    ]
    if float(mh.get("ot_weight_total") or 0) > 0:
        lines.append((f'ממוצע שעות נוספות בחודש (בחודשים שבהם היו שעות נוספות): סה"כ שעות נוספות ÷ {what_ot} =',
                      f"={F}/{months_ot}"))
    for text, formula in lines:
        ws.merge_cells(f"A{r}:{get_column_letter(n - 1)}{r}")
        t = ws.cell(r, 1, text)
        t.font = F_BODY
        t.alignment = A_RIGHT
        ws.row_dimensions[r].height = 33 if len(text) > (70 if partial else 45) else 18
        v = ws.cell(r, n, formula)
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
