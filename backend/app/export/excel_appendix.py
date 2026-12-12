"""Excel calculation appendix (נספח חישובים) built from a computed SSOT.

Input is the serialized SSOT as returned by POST /calculate. Output: xlsx bytes.
  * Summary sheet ("סיכום"), the salary calculation ("תחשיב שכר"), one sheet per right with an amount.
  * Every amount is an Excel formula over its row, so a reader can audit it.
  * Full-precision values; rounding is display-only (2 decimals).
  * Limitation per row ("חלק בתקופת התביעה") uses the limitation module's own
    filter_period_by_window; each sheet is checked against claim_summary.
  * RTL, David 12, A4 fit-to-width, repeated header rows, page numbers.
No legal rule is computed here: everything comes from the SSOT.
"""

from __future__ import annotations
import io
import math
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Border
from openpyxl.utils import get_column_letter

from ..modules.limitation import filter_period_by_window
from .layout import (
    parties_cell,
    A_CENTER, A_NUM, A_RIGHT, B_CELL, B_HEAD, B_TOTAL, F_BOLD, F_BODY, F_HEAD, F_LINK, F_NOTE,
    F_SUB, F_TITLE, FILL_FINAL, FILL_HEAD, FILL_MISSING, FMT_MONEY, HAIR, INDUSTRY, TERMINATION, Ctx, RightSheet,
    SheetResult, d, fmt_d, setup_print,
)
from .claim_defendants import defendants
from .daily_overtime import sheet_overtime_daily
from .rights import BUILDERS
from .salary_sheet import build_salary_sheet


def _party(name: str | None, placeholder: str, id_label: str, id_number: str | None) -> str:
    """"name, ת"ז 123" - a missing name is the claim's yellow placeholder "[שם התובע]"."""
    name = (name or "").strip() or f"[{placeholder}]"
    id_number = (id_number or "").strip()
    return name + (f", {id_label} {id_number}" if id_number else "")


def _worked_before_window(ctx: Ctx) -> bool:
    starts = [s for s, _ in ctx.employed if s]
    wins = [d(w.get("effective_window_start")) for w in ctx.windows.values()]
    wins = [w for w in wins if w]
    return bool(starts and wins and min(starts) < min(wins))


def build_summary(ws, ctx: Ctx, sheets: list[tuple[dict, RightSheet]], today: date):
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    inp = ctx.inp
    te = ctx.s.get("total_employment") or {}
    pd = inp.get("personal_details") or {}
    dd = inp.get("defendant_details") or {}
    widths = [6, 34, 19, 17, 19]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.merge_cells("A1:E1")
    ws["A1"] = f"{ctx.prefix} – סיכום"
    ws["A1"].font = F_TITLE
    ws["A1"].alignment = A_RIGHT
    ws.row_dimensions[1].height = 27
    ws.merge_cells("A2:E2")
    parties_cell(ws["A2"], ctx.case_line)
    ws["A2"].alignment = A_RIGHT

    worked = (te.get("worked_duration") or {}).get("display") or ""
    period = f"{fmt_d(d(te.get('first_day')))} – {fmt_d(d(te.get('last_day')))}"
    if worked:
        period += f" ({worked})"
    # Names come from the form (the export merges the current form into the results).
    # A detail not filled stays a yellow placeholder, as in the statement of claim.
    worker = " ".join(x.strip() for x in [pd.get("first_name"), pd.get("last_name")] if x and x.strip())
    details = [("התובע", _party(worker, "שם התובע", "ת\"ז", pd.get("id_number")))]
    parties = defendants(inp)
    for p in parties:
        label = "הנתבע" if len(parties) == 1 else f"נתבע {p.n}"
        details.append((label, _party(p.name, "שם הנתבע", "ת\"ז" if p.role == "owner" else "ח\"פ", p.id_number)))
    details += [
        ("תקופת העסקה", period),
        ("ענף", INDUSTRY.get(inp.get("industry"), inp.get("industry") or "")),
        ("סיום ההעסקה", TERMINATION.get(inp.get("termination_reason") or "", "")),
        ("מועד הגשת התביעה", fmt_d(ctx.filing)),
    ]
    for tid in ("general", "vacation"):
        w = ctx.windows.get(tid)
        if w:
            details.append((w["type_name"], f"זכויות מיום {fmt_d(d(w['effective_window_start']))}"))
    r = 4
    for label, val in details:
        ws.merge_cells(f"A{r}:B{r}")
        ws.merge_cells(f"C{r}:E{r}")
        a = ws.cell(r, 1, label)
        a.font = F_BOLD
        a.alignment = A_RIGHT
        b = ws.cell(r, 3, val)
        b.font = F_BODY
        b.alignment = A_RIGHT
        if "[" in val:
            b.fill = FILL_MISSING
        for c in range(1, 6):
            ws.cell(r, c).border = Border(bottom=HAIR)
        r += 1
    r += 1
    head_row = r
    # Only the claim period, nothing time-barred (user, 11.12.2026)
    # No deduction in any right = the amount and deduction columns would only repeat the claim
    # and show zeros: only "סכום לתביעה" (no unused column, user 12.12.2026)
    has_ded = any(abs(ctx.deduction(pr["right_id"])) > 0.005 for pr, _ in sheets)
    heads = ["#", "רכיב", "סכום (₪)", "ניכוי (₪)", "סכום לתביעה (₪)"] if has_ded else \
        ["#", "רכיב", "סכום לתביעה (₪)"]
    for i, h in enumerate(heads, start=1):
        c = ws.cell(r, i, h)
        c.font = F_HEAD
        c.fill = FILL_HEAD
        c.border = B_HEAD
        c.alignment = A_CENTER
    ws.row_dimensions[r].height = 33
    r += 1
    first = r
    for n, (pr, rs) in enumerate(sheets, start=1):
        res: SheetResult = rs.result
        vals = [n, pr["name"], f"={res.claimable_cell}", f"={res.deduction_cell}", f"={res.final_cell}"] \
            if has_ded else [n, pr["name"], f"={res.final_cell}"]
        for i, v in enumerate(vals, start=1):
            c = ws.cell(r, i, v)
            c.font = F_BODY
            c.border = B_CELL
            c.alignment = A_NUM if i != 2 else A_RIGHT
            if i >= 3:
                c.number_format = FMT_MONEY
        link = ws.cell(r, 2)
        link.hyperlink = f"#'{rs.name}'!A1"
        link.font = F_LINK
        r += 1
    last = r - 1
    ws.cell(r, 2, "סה\"כ")
    for i in range(1, len(heads) + 1):
        c = ws.cell(r, i)
        c.font = F_BOLD
        c.fill = FILL_FINAL
        c.border = B_TOTAL
        c.alignment = A_NUM if i != 2 else A_RIGHT
        if i >= 3:
            col = get_column_letter(i)
            c.value = f"=SUM({col}{first}:{col}{last})" if last >= first else 0
            c.number_format = FMT_MONEY
    total_row = r
    r += 2
    notes = [
        "כל סכום בטבלה זו מקושר לגיליון החישוב של הרכיב (לחיצה על שם הרכיב פותחת אותו).",
        "החישוב נעשה ללא עיגול ביניים; הסכומים מוצגים בעיגול לאגורה.",
        "מוצגת תקופת התביעה בלבד. בחודש או בשנה שרק חלקם בתקופת התביעה, מוצג רק החלק שבתוכה.",
        *(["\"ניכוי\" – סכומים ששולמו או הופקדו ע\"י המעסיק ונוכו מהרכיב."] if has_ded else []),
        *([("ותק: זכויות שנקבעות לפי ותק (חופשה, הבראה ועוד) נספרות לפי הוותק מתחילת העבודה אצל המעסיק, "
            "ובענף שבו הוותק ענפי לפי כל העבודה בענף, גם לפני תקופת התביעה. לכן בגיליונות הזכויות "
            "מופיעות רק שנות הוותק שחלות בתקופת התביעה, ובטבלה שמשמאל לטבלת החישוב רק הערכים שלהן.")]
          if _worked_before_window(ctx) else []),
        f"הופק באמצעות אשף התביעות ביום {fmt_d(today)}.",
    ]
    for t in notes:
        ws.merge_cells(f"A{r}:E{r}")
        c = ws.cell(r, 1, t)
        c.font = F_NOTE
        c.alignment = A_RIGHT
        ws.row_dimensions[r].height = 15 * math.ceil(len(t) / 90) + 4
        r += 1
    ws.print_area = f"A1:E{r}"
    setup_print(ws, False, ctx, "סיכום", ctx.prefix)
    return total_row, head_row


# ---------------------------------------------------------------------------
# Entry
# ---------------------------------------------------------------------------

# The two Excel files (user, 11.12.2026): the appendix of the statement of claim, and the detailed
# file for the affidavits stage, with overtime shift by shift. Same summary, same totals.
KINDS = {
    "appendix": {"prefix": "נספח חישובים", "builders": {}},
    "detailed": {"prefix": "פירוט חישובים", "builders": {"overtime": sheet_overtime_daily}},
}


def build_appendix(ssot: dict, today: date | None = None, kind: str = "appendix") -> tuple[bytes, list[str]]:
    """Return (xlsx bytes, problems). problems lists sheets that do not match claim_summary."""
    today = today or date.today()
    spec = KINDS[kind]
    ctx = Ctx(ssot, filter_period_by_window, prefix=spec["prefix"])
    builders = {**BUILDERS, **spec["builders"]}
    wb = Workbook()
    summary_ws = wb.active
    summary_ws.title = "סיכום"
    build_salary_sheet(wb, ctx)
    built: list[tuple[dict, RightSheet]] = []
    problems: list[str] = []
    # Sheets (and summary rows) in the order of the components in the statement of claim (user, 12.12.2026)
    from .claim_docx import SUMMARY_ORDER
    order = {rid: i for i, rid in enumerate(SUMMARY_ORDER)}
    rights = sorted(ssot["claim_summary"]["per_right"], key=lambda p: order.get(p["right_id"], len(order)))
    for pr in rights:
        fn = builders.get(pr["right_id"])
        if not fn:
            problems.append(f"אין תבנית גיליון לרכיב {pr['right_id']}")
            continue
        if not pr.get("full_amount"):
            continue
        # A right wholly time-barred is not part of the appendix (user decision 10.12)
        if abs(pr.get("after_limitation") or 0) < 0.005:
            continue
        ctx.current_right = pr["right_id"]
        rs = fn(wb, ctx)
        ctx.current_right = None
        if rs is None:
            problems.append(f"{pr['name']}: לא נמצא פירוט")
            continue
        rid, full, claim = rs.check
        exp_full = pr["full_amount"]
        exp_claim = pr["after_limitation"]
        if abs(full - exp_full) > 0.005 or abs(claim - exp_claim) > 0.005:
            problems.append(f"{pr['name']}: פירוט {full:.4f}/{claim:.4f} מול סיכום {exp_full:.4f}/{exp_claim:.4f}")
        built.append((pr, rs))
    build_summary(summary_ws, ctx, built, today)
    wb.properties.title = f"{ctx.prefix} – {ctx.case_line}"
    wb.properties.creator = "אשף התביעות"
    wb.calculation.fullCalcOnLoad = True
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue(), problems
