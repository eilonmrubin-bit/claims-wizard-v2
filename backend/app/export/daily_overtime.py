"""Overtime by work day/shift, for the detailed file of the affidavits stage (פירוט חישובים).

One row per shift (SSOT.shifts, OT stages 1-8): date, entry/exit, breaks, net hours, the daily
threshold and why, regular hours, hours at each rate, the hourly wage and the shift's amount as an
Excel formula. After each month a subtotal row; the month's claim = its amount × its share of the
claim period (the limitation module's own rule for overtime, as in the app and the appendix).
No legal rule is computed here: every number comes from the SSOT.
"""

from __future__ import annotations

import math
from datetime import datetime

from .layout import (
    OT_CLAIM_PARAM, OT_GLOBAL_LINE, OT_YOUTH_LINE, is_youth_shift, ot_column_label, ot_full_hour,
    A_NUM, A_RIGHT, B_CELL, B_TOTAL, F_BODY, F_BOLD, FILL_OUT, FILL_TOTAL, FMT_DATE, FMT_MONEY,
    FMT_NUM2, FMT_PCT0, Col, Ctx, RightSheet, month_bounds, shift_month,
)
from .ot_method_notes import overtime_method_notes

_DOW = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]  # date.weekday()
_MONTHS = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר",
           "אוקטובר", "נובמבר", "דצמבר"]


def _dt(s: str) -> datetime:
    return datetime.fromisoformat(str(s))


def _hm(t: datetime, day) -> str:
    """'17:30', or '01.12 19:00' when the time falls on another calendar day than the row's
    (a night shift is listed on the day it is assigned to: most of its hours)."""
    txt = t.strftime("%H:%M")
    return txt if t.date() == day else f"{t.strftime('%d.%m')} {txt}"


def _threshold_note(sh: dict) -> str:
    """Why the daily threshold is what it is, and on which eve/rest the hours fell."""
    reason = sh.get("threshold_reason") or ""
    eve = (sh.get("eve_name") or "").strip()
    parts = []
    if "eve of rest" in reason:
        parts.append(eve or "ערב מנוחה")
    if "night" in reason:
        parts.append("משמרת לילה")
    if is_youth_shift(sh):
        parts.append("עובד מתחת לגיל 18")
    if sh.get("order_friday"):
        parts.append("יום שישי בשבוע של חמישה ימים: 150% לפי הצו")
    rest = (sh.get("rest_name") or "").strip()
    if rest and (sh.get("rest_window_regular_hours") or sh.get("rest_window_ot_tier1_hours")
                 or sh.get("rest_window_ot_tier2_hours")):
        parts.append(f"מנוחה – {rest}")
    return ", ".join(parts)


def _rows(shifts: list[dict]) -> list[dict]:
    """One row per shift and hourly wage (a shift priced at two wages, rare, gets two rows)."""
    rows = []
    for sh in sorted(shifts, key=lambda s: (s.get("assigned_day") or s["date"], s["start"])):
        by_wage: dict[float, list[dict]] = {}
        for pb in sh.get("pricing_breakdown") or []:
            by_wage.setdefault(pb["hourly_wage"], []).append(pb)
        if not by_wage:
            by_wage = {None: []}
        for i, (wage, pbs) in enumerate(by_wage.items()):
            rows.append({"shift": sh, "wage": wage, "pbs": pbs, "first": i == 0})
    return rows


DAILY_SHEET = "פירוט שעות נוספות יומי"  # its name as the last sheet of the appendix (user, 21.12.2026)


def sheet_overtime_daily(wb, ctx: Ctx, name: str = "שעות נוספות") -> RightSheet | None:
    shifts = ctx.s.get("shifts") or []
    rows = _rows(shifts)
    # A month wholly time-barred is not shown, so its shifts add no column (user, 12.12.2026)
    shown = [sh for sh in shifts if ctx.keep_expired or ctx.frac(*month_bounds(shift_month(sh))) > 0]
    shown_ids = {id(sh) for sh in shown}
    combos = sorted({(bool(pb["in_rest"]), pb["rate_multiplier"], pb["claim_multiplier"])
                     for r in rows if id(r["shift"]) in shown_ids for pb in r["pbs"] if pb["claim_multiplier"]},
                    key=lambda c: (c[0], c[1], c[2]))
    if not combos:
        return None
    any_full = any(ot_full_hour(rate, claim) for _, rate, claim in combos)

    # No breaks in the claim period = no breaks column (no empty column, user 12.12.2026)
    has_breaks = any((_dt(sh["end"]) - _dt(sh["start"])).total_seconds() / 3600 - float(sh["net_hours"]) > 1e-9
                     for sh in shown)
    rs = RightSheet(wb, name, "שעות נוספות" if name == "שעות נוספות" else "פירוט שעות נוספות לפי משמרת", ctx)
    rs.header([
        "שורה לכל משמרת: שעות הכניסה והיציאה, " + ("ההפסקות, " if has_breaks else "") + "השעות נטו, הסף היומי, והשעות בכל קטגוריית שעות נוספות.",
        "סכום המשמרת = השכר השעתי × מספר השעות בכל קטגוריית שעות נוספות × השיעור הנתבע.",
        f"שעות נוספות שבועיות: שעות שמעל {40 if all(map(is_youth_shift, shown)) else 42} בשבוע, שהפכו לשעות נוספות אף שלא עברו את הסף היומי.",
        *([OT_YOUTH_LINE] if any(map(is_youth_shift, shown)) else []),
        "אחרי כל חודש מופיע סיכום החודש והסכום לתביעה.",
        *([OT_GLOBAL_LINE] if any_full else []),
        *overtime_method_notes(ctx.inp, shown, ctx.s.get("weeks") or []),
    ], ctx.lim_line("general"))

    has_weekly = any(float(s.get("weekly_ot_hours") or 0) for s in shown)
    cols = [
        Col("date", "תאריך", 11.5, FMT_DATE, param=OT_CLAIM_PARAM),
        Col("dow", "יום", 7),
        Col("in", "כניסה", 12),
        Col("out", "יציאה", 12),
        *([Col("breaks", "הפסקות (שעות)", 9, FMT_NUM2)] if has_breaks else []),
        Col("net", "שעות נטו", 9, FMT_NUM2, total=True),
        Col("threshold", "סף יומי", 7.5, FMT_NUM2),
        Col("regular", "שעות רגילות", 9, FMT_NUM2, total=True),
    ]
    if has_weekly:
        cols.append(Col("weekly", "מתוכן ש\"נ שבועיות", 10, FMT_NUM2, total=True))
    hkeys = []
    for i, (in_rest, rate, claim) in enumerate(combos):
        k = f"h{i}"
        hkeys.append((k, (in_rest, rate, claim)))
        label = ot_column_label(in_rest, rate, claim, any_full)
        cols.append(Col(k, label, 10, FMT_NUM2, total=True, param=claim, param_fmt=FMT_PCT0))
    cols += [Col("wage", "שכר שעתי (₪)", 10, FMT_MONEY),
             Col("amount", "סכום (₪)", 12, FMT_MONEY, total=True),
             Col("claim", "לתביעה (₪)", 13, FMT_MONEY),
             Col("notes", "הערות", 26)]
    rs.virtual_amount = False
    # table() would fold "amount" into "claim" (the appendix shows no full amounts): here both stay,
    # the month's amount and, in its subtotal row, the part claimed.
    keep = rs.drop_expired
    rs.drop_expired = False
    rs.table(cols)
    rs.drop_expired = keep
    ws, L = rs.ws, rs.L
    sum_keys = ["net", "regular"] + (["weekly"] if has_weekly else []) + [k for k, _ in hkeys] + ["amount"]

    def style(r: int, bold=False, fill=None):
        for i, c in enumerate(rs.cols, start=1):
            cell = ws.cell(r, i)
            cell.font = F_BOLD if bold else F_BODY
            cell.border = B_TOTAL if bold else B_CELL
            v = cell.value
            text = isinstance(v, str) and not v.startswith("=") and c.key not in ("in", "out")
            cell.alignment = A_RIGHT if text else A_NUM
            if c.fmt:
                cell.number_format = c.fmt
            if fill is not None:
                cell.fill = fill

    # months, in order, by each shift's month (as the app's monthly breakdown)
    months: dict[tuple, list[dict]] = {}
    for row in rows:
        months.setdefault(shift_month(row["shift"]), []).append(row)

    full = claim = 0.0
    month_rows: list[int] = []
    first_data = rs.row
    for ym, mrows in sorted(months.items()):
        s, e = month_bounds(ym)
        fr = ctx.frac(s, e)
        amount = sum(pb["claim_amount"] for row in mrows for pb in row["pbs"])
        full += amount
        claim += amount * fr
        if fr == 0 and rs.drop_expired:
            rs.skipped += len(mrows)
            continue
        shade = FILL_OUT if fr == 0 else None
        top = rs.row
        for row in mrows:
            sh = row["shift"]
            r = rs.row
            day = _dt(sh.get("assigned_day") or sh["date"]).date()
            if (day.year, day.month) != ym:  # the last night of a period: listed on the day it started
                day = _dt(sh["date"]).date()
            start, end = _dt(sh["start"]), _dt(sh["end"])
            hours = {k: 0.0 for k, _ in hkeys}
            for pb in row["pbs"]:
                for k, combo in hkeys:
                    if combo == (bool(pb["in_rest"]), pb["rate_multiplier"], pb["claim_multiplier"]):
                        hours[k] += pb["hours"]
            vals = {"wage": row["wage"]}
            if row["first"]:
                net = float(sh["net_hours"])
                vals.update({
                    "date": day, "dow": _DOW[day.weekday()], "in": _hm(start, day), "out": _hm(end, day),
                    "breaks": (end - start).total_seconds() / 3600 - net, "net": net,
                    "threshold": float(sh["threshold"]),
                    "regular": float(sh.get("non_rest_regular_hours") or 0),
                    "notes": _threshold_note(sh),
                })
                if has_weekly:
                    vals["weekly"] = float(sh.get("weekly_ot_hours") or 0) or None
            else:
                vals["notes"] = "המשך המשמרת (שכר שעתי אחר)"
            for k, _ in hkeys:
                vals[k] = hours[k] or None
            col_of = {c.key: i for i, c in enumerate(rs.cols, start=1)}
            for key, v in vals.items():
                if key in col_of:  # a dropped column (no breaks) has no cell
                    ws.cell(r, col_of[key], v)
            if row["wage"] is not None:
                parts = "+".join(f"{L[k]}{r}*{rs.P(k)}" for k, _ in hkeys)
                ws[f"{L['amount']}{r}"] = f"={L['wage']}{r}*({parts})"
            style(r, fill=shade)
            # A long note wraps: the row grows so nothing is hidden
            note_w = next(c.width for c in rs.cols if c.key == "notes")
            lines = max(1, math.ceil(len(vals.get("notes") or "") * 1.15 / note_w))
            ws.row_dimensions[r].height = 18.5 if lines == 1 else 15 * lines + 4
            rs.row += 1
        bottom = rs.row - 1
        # month subtotal: SUBTOTAL so the grand total below skips these rows
        r = rs.row
        name = f"{_MONTHS[ym[1] - 1]} {ym[0]}"
        ws.cell(r, 1, f"סה\"כ {name}")
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
        for key in sum_keys:
            ws[f"{L[key]}{r}"] = f"=SUBTOTAL(9,{L[key]}{top}:{L[key]}{bottom})"
        share = "" if fr == 1 else f"*{fr!r}"
        ws[f"{L['claim']}{r}"] = f"={L['amount']}{r}{share}"
        if 0 < fr < 1:
            ws[f"{L['notes']}{r}"] = "רק חלק מהחודש בתקופת התביעה"
        elif fr == 0:
            ws[f"{L['notes']}{r}"] = "התיישן"
        style(r, bold=True, fill=FILL_TOTAL if fr else FILL_OUT)
        ws.cell(r, 1).alignment = A_RIGHT
        month_rows.append(r)
        rs.row += 1
    last_data = rs.row - 1
    if not month_rows:
        return None
    rs.first_data, rs.last_data = first_data, last_data

    # grand total
    r = rs.row
    ws.cell(r, 1, "סה\"כ")
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=4)
    for key in sum_keys:
        # The full amount of a month cut by the limitation is in its own row only: the total
        # shows the claimed sum alone (user, 11.12.2026: nothing time-barred in totals)
        if key == "amount" and rs.drop_expired:
            continue
        ws[f"{L[key]}{r}"] = f"=SUBTOTAL(9,{L[key]}{first_data}:{L[key]}{last_data})"
    ws[f"{L['claim']}{r}"] = f"=SUM({L['claim']}{first_data}:{L['claim']}{last_data})"
    style(r, bold=True, fill=FILL_TOTAL)
    ws.cell(r, 1).alignment = A_RIGHT
    rs.total_row = r
    rs.row += 2
    rs.result = rs.summary_block(f"{L['amount']}{r}", f"{L['claim']}{r}", ctx.deduction("overtime"))
    rs.check = ("overtime", full, claim)
    rs.finish(landscape=True)
    return rs
