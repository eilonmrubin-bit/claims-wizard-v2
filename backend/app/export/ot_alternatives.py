"""Excel file for the overtime alternative calculations (תחשיבים חלופיים).

Negotiation only (overtime-calculation/SKILL.md §Alternative Calculations): a separate
file, never part of the court appendix. Input is the serialized SSOT from /calculate.
  * "השוואה": the legal overtime figure beside each alternative.
  * One sheet per alternative: per month, overtime hours before/after the cap, the legal
    amount, the alternative's amount and the difference; then limitation and the
    offset of overtime already paid.
Monthly amounts come from SSOT.overtime_alternatives (computed per pricing row in the
pipeline); totals, differences and limitation are Excel formulas.
"""

from __future__ import annotations

import io
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from ..modules.limitation import filter_period_by_window
from .layout import (
    as_text,
    parties_cell,
    A_CENTER, A_NUM, A_RIGHT, B_CELL, B_HEAD, B_TOTAL, F_BODY, F_BOLD, F_HEAD, F_LINK, F_NOTE, F_SUB,
    F_TITLE, FILL_FINAL, FILL_HEAD, FMT_MONEY, FMT_MONTH, FMT_NUM2, Col, Ctx, RightSheet,
    lim_col, month_bounds, setup_print,
)

PREFIX = "תחשיב חלופי"
WARNING = "לצורכי משא ומתן בלבד – לא לכתב התביעה ולא לנספח החישובים."
F_WARN = Font(name="David", size=12, bold=True, color="9C0006")
FILL_WARN = PatternFill("solid", fgColor="FBE5E5")
FMT_PCT1 = '0.0%'


def describe(alt: dict) -> str:
    cap = alt.get("monthly_ot_cap")
    parts = [
        "ערך שעתי לפי השעות בפועל" if alt.get("hourly_basis") == "actual_hours" else "ערך שעתי לפי החוק",
        "תוספות בלבד" if alt.get("claim_scope") == "premium_only" else "בסיס ותוספת לפי החוק",
        "כל השעות" if cap is None else f"עד {cap:g} שעות נוספות בחודש (תיקון 24)",
    ]
    return " · ".join(parts)


def _warning_row(ws, row: int, last_col: int):
    ws.merge_cells(f"A{row}:{get_column_letter(last_col)}{row}")
    c = ws.cell(row, 1, WARNING)
    c.font = F_WARN
    c.fill = FILL_WARN
    c.alignment = A_RIGHT
    ws.row_dimensions[row].height = 21


def _alternative_sheet(wb, ctx: Ctx, alt: dict, legal_by_month: dict, paid: float, idx: int):
    rs = RightSheet(wb, f"חלופה {idx}", alt.get("name") or f"חלופה {idx}", ctx, prefix=PREFIX)
    rs.header([WARNING, describe(alt),
               "לכל חודש: הסכום לפי החלופה, מול הסכום לפי החוק (כפי שנתבע בנספח החישובים)."],
              ctx.lim_line("general"))
    rs.drop_expired = False   # compared month by month with the legal claim: keep every month
    rs.table([Col("month", "חודש", 14, FMT_MONTH),
              Col("hours", "שעות נוספות", 10, FMT_NUM2, total=True),
              Col("counted", "שעות שנספרו", 10, FMT_NUM2, total=True),
              Col("legal", "לפי החוק (₪)", 13, FMT_MONEY, total=True),
              Col("amount", "לפי החלופה (₪)", 13, FMT_MONEY, total=True),
              Col("diff", "הפרש (₪)", 12, FMT_MONEY, total=True)] + lim_col("general"))
    rs.ws.cell(3, 1).font = F_WARN
    full = claim = 0.0
    for mb in sorted(alt.get("monthly_breakdown") or [], key=lambda m: tuple(m["month"])):
        s, e = month_bounds(mb["month"])
        fr = ctx.frac(s, e)
        rs.add({"month": s, "hours": mb["ot_hours"], "counted": mb["ot_hours_counted"],
                "legal": legal_by_month.get(tuple(mb["month"]), 0.0), "amount": mb["claim_amount"],
                "diff": lambda r, L: f"={L['amount']}{r}-{L['legal']}{r}",
                "frac": fr, "claim": lambda r, L: f"={L['amount']}{r}*{L['frac']}{r}"}, shade=fr == 0)
        full += mb["claim_amount"]
        claim += mb["claim_amount"] * fr
    rs.totals("month")
    # overtime already paid is offset down to zero, as in the legal claim
    offset = min(paid, alt["after_limitation"]) if paid else 0.0
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), offset,
                                 deduction_label="בניכוי שעות נוספות ששולמו")
    rs.check = (alt["id"], full, claim, alt["total_claim"], alt["after_limitation"])
    rs.finish()
    return rs


def _comparison_sheet(ws, ctx: Ctx, legal: dict, alts: list[dict], sheets: list[RightSheet], total: float):
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    widths = [24, 44, 13, 15, 15, 13, 12, 16]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    n = len(widths)
    ws.merge_cells(f"A1:{get_column_letter(n)}1")
    ws["A1"] = f"{PREFIX} – שעות נוספות: השוואה"
    ws["A1"].font = F_TITLE
    ws["A1"].alignment = A_RIGHT
    ws.row_dimensions[1].height = 27
    ws.merge_cells(f"A2:{get_column_letter(n)}2")
    parties_cell(ws["A2"], ctx.case_line)
    ws["A2"].alignment = A_RIGHT
    _warning_row(ws, 3, n)
    ws.merge_cells(f"A5:{get_column_letter(n - 1)}5")
    ws["A5"] = "סך התביעה לפי נספח החישובים (כל הרכיבים, אחרי התיישנות וניכויים)"
    ws["A5"].font = F_BOLD
    ws["A5"].alignment = A_RIGHT
    tot = ws.cell(5, n, total)
    tot.font = F_BOLD
    tot.number_format = FMT_MONEY
    tot.alignment = A_NUM
    total_ref = f"${get_column_letter(n)}$5"

    heads = ["תחשיב", "שיטת החישוב", "שעות נוספות שנספרו", "סכום שעות נוספות (₪)",
             "הפרש מהחוק (₪)", "מתוך החוק", "", "סך התביעה (₪)"]
    heads[6] = "התיישנות וקיזוז (₪)"
    r = 7
    for i, h in enumerate(heads, start=1):
        c = ws.cell(r, i, h)
        c.font = F_HEAD
        c.fill = FILL_HEAD
        c.border = B_HEAD
        c.alignment = A_CENTER
    ws.row_dimensions[r].height = 36
    r += 1
    legal_row = r
    rows = [("לפי החוק (בכתב התביעה)", "החישוב הנתבע", legal["hours"], legal["after_deductions"],
             legal["after_deductions"] - legal["full_amount"], None)]
    for alt, rs in zip(alts, sheets):
        res = rs.result
        rows.append((alt.get("name") or "חלופה", describe(alt), alt["ot_hours_counted"], f"={res.final_cell}",
                     f"={res.final_cell}-{res.full_cell}", rs))
    for k, (name, desc, hours, amount, adj, rs) in enumerate(rows):
        vals = [name, desc, hours, amount,
                None if k == 0 else f"=D{r}-D${legal_row}",
                None if k == 0 else f"=IF(D${legal_row}=0,\"\",D{r}/D${legal_row})",
                adj, f"={total_ref}-D${legal_row}+D{r}"]
        fmts = [None, None, FMT_NUM2, FMT_MONEY, FMT_MONEY, FMT_PCT1, FMT_MONEY, FMT_MONEY]
        for i, (v, f) in enumerate(zip(vals, fmts), start=1):
            c = ws.cell(r, i, v)
            if i <= 2:
                as_text(c)  # the alternative's name is typed by the user
            c.font = F_BOLD if k == 0 else F_BODY
            c.border = B_TOTAL if k == 0 else B_CELL
            c.alignment = A_RIGHT if i <= 2 else A_NUM
            if f:
                c.number_format = f
            if k == 0:
                c.fill = FILL_FINAL
        if rs is not None:
            ws.cell(r, 1).hyperlink = f"#'{rs.name}'!A1"
            ws.cell(r, 1).font = F_LINK
        ws.row_dimensions[r].height = 33
        r += 1
    r += 1
    for t in ["הסכומים אחרי התיישנות ואחרי קיזוז שעות נוספות ששולמו, כמו בחישוב לפי החוק.",
              "\"סך התביעה\" – סך כל רכיבי התביעה אילו שעות נוספות חושבו לפי אותה שורה.",
              "שם החלופה פותח את גיליון הפירוט החודשי שלה."]:
        ws.merge_cells(f"A{r}:{get_column_letter(n)}{r}")
        c = ws.cell(r, 1, t)
        c.font = F_NOTE
        c.alignment = A_RIGHT
        r += 1
    ws.print_area = f"A1:{get_column_letter(n)}{r}"
    setup_print(ws, True, ctx, "השוואה", PREFIX)


def build_alternatives(ssot: dict, today: date | None = None) -> tuple[bytes, list[str]]:
    """Return (xlsx bytes, problems). Raises ValueError when the case has no alternatives."""
    alts = ssot.get("overtime_alternatives") or []
    if not alts:
        raise ValueError("לא הוגדרו תחשיבים חלופיים ללקוח")
    ctx = Ctx(ssot, filter_period_by_window)
    ctx.rules_heading = False  # the negotiation file opens with its warning
    ot = ctx.summary.get("overtime") or {}
    legal_by_month = {tuple(m["month"]): m["claim_amount"]
                      for m in ((ssot.get("rights_results") or {}).get("overtime") or {}).get("monthly_breakdown") or []}
    paid = float((ssot["input"].get("deductions_input") or {}).get("overtime") or 0)
    legal = {"hours": alts[0].get("ot_hours_total", 0), "full_amount": ot.get("full_amount", 0),
             "after_deductions": ot.get("after_deductions", 0)}
    wb = Workbook()
    cmp_ws = wb.active
    cmp_ws.title = "השוואה"
    sheets = [_alternative_sheet(wb, ctx, a, legal_by_month, paid, i) for i, a in enumerate(alts, start=1)]
    problems = []
    for rs, a in zip(sheets, alts):
        _, full, claim, exp_full, exp_claim = rs.check
        if abs(full - exp_full) > 0.005 or abs(claim - exp_claim) > 0.005:
            problems.append(f"{a.get('name')}: {full:.4f}/{claim:.4f} מול {exp_full:.4f}/{exp_claim:.4f}")
    _comparison_sheet(cmp_ws, ctx, legal, alts, sheets, ssot["claim_summary"]["total_after_deductions"])
    wb.properties.title = f"{PREFIX} – {ctx.case_line}"
    wb.properties.creator = "אשף התביעות"
    wb.calculation.fullCalcOnLoad = True
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), problems
