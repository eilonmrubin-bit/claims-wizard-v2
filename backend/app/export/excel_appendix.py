"""Excel calculation appendix (נספח חישובים) built from a computed SSOT.

Input is the serialized SSOT as returned by POST /calculate. Output: xlsx bytes.
  * Summary sheet ("סיכום"), the net to gross calculation (a net wage only), the salary calculation
    ("תחשיב שכר"), one sheet per right with an amount.
  * It is served to the court and the other side: no word about the program or its form (user, 22.12.2026).
  * Every amount is an Excel formula over its row, so a reader can audit it.
  * Full-precision values; rounding is display-only (2 decimals).
  * Limitation per row ("חלק בתקופת התביעה") is the limitation phase's own month and year
    fractions (layer 6); each sheet is checked against claim_summary.
  * RTL, David 12, A4 fit-to-width, repeated header rows, page numbers.
No legal rule is computed here: everything comes from the SSOT.
"""

from __future__ import annotations
import io
import math
import re
import zipfile
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Border
from openpyxl.utils import get_column_letter

from .excel_abbreviations import abbreviate, feminine
from .excel_check import FormulaError, Sheets
from .layout import (
    parties_cell,
    A_CENTER, A_NUM, A_RIGHT, B_CELL, B_HEAD, B_TOTAL, F_BOLD, F_BODY, F_HEAD, F_LINK, F_NOTE,
    F_TITLE, FILL_FINAL, FILL_HEAD, FILL_MISSING, FMT_MONEY, HAIR, INDUSTRY, TERMINATION, Ctx, RightSheet, SheetResult,
    d, fmt_d, setup_print,
)
from .claim_defendants import defendants
from .claim_grammar import feminine_text
from .daily_overtime import sheet_overtime_daily
from .rights import BUILDERS
from .rights_seniority import seniority_resets
from .salary_sheet import build_salary_sheet
from .hours_sheet import build_hours_sheet
from .excel_net_gross import build_net_gross_sheet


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
    ended = TERMINATION.get(inp.get("termination_reason") or "", "")
    details += [
        ("תקופת העסקה", period),
        ("ענף", INDUSTRY.get(inp.get("industry"), inp.get("industry") or "")),
        ("סיום ההעסקה", feminine_text(ended, about_plaintiff=True) if ctx.female else ended),
        ("מועד הגשת התביעה", fmt_d(ctx.filing)),
    ]
    for tid in ("general", "vacation"):
        w = ctx.windows.get(tid)
        if w:
            details.append((w["type_name"], f"זכויות מיום {fmt_d(d(w['effective_window_start']))}"))
    from .alternative_text import describe_alternative
    for k, line in enumerate(describe_alternative(inp.get("alternative"))):
        details.append(("הנחות החישוב" if k == 0 else "", line))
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
        "החישוב המלא של כל רכיב מופיע בגיליון הנושא את שמו.",
        "החישוב נעשה ללא עיגול ביניים; הסכומים מוצגים בעיגול לאגורה.",
        "מוצגת תקופת התביעה בלבד. בחודש או בשנה שרק חלקם בתקופת התביעה, מוצג רק החלק שבתוכה.",
        *(["\"ניכוי\" – סכומים ששולמו או הופקדו ע\"י המעסיק ונוכו מהרכיב."] if has_ded else []),
        *([("ותק: זכויות שנקבעות לפי ותק (חופשה, הבראה ועוד) נספרות לפי הוותק מתחילת העבודה אצל המעסיק"
            f"{' (ומחדש לאחר הפסקה של יותר משישה חודשים)' if seniority_resets(ctx) else ''}, "
            "ובענף שבו הוותק ענפי לפי כל העבודה בענף, גם לפני תקופת התביעה. לכן בגיליונות הזכויות "
            "מופיעות רק שנות הוותק שחלות בתקופת התביעה, ובטבלה שמשמאל לטבלת החישוב רק הערכים שלהן.")]
          if _worked_before_window(ctx) else []),
        f"נערך ביום {fmt_d(today)}.",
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
    # The alternative calculation (results side panel, user 13.12.2026): the same sheets
    "alternative": {"prefix": "תחשיב חלופי", "builders": {}},
}


def appendix_right_ids(ssot: dict) -> list[str]:
    """The rights that get a sheet in the appendix, in the order of the claim: a sheet builder
    exists, an amount, and not wholly time-barred (user decision 10.12)."""
    from ..rights_order import rights_rank
    rights = sorted(ssot.get("claim_summary", {}).get("per_right") or [], key=lambda p: rights_rank(p["right_id"]))
    return [pr["right_id"] for pr in rights
            if pr["right_id"] in BUILDERS and pr.get("full_amount")
            and abs(pr.get("after_limitation") or 0) >= 0.005]


# Rights the claim states without a calculation sheet (one line: months × the monthly amount;
# the claim's cause cites no appendix, user 21.12.2026)
NO_SHEET = {"unlawful_deductions"}


def unbuilt_rights(ssot: dict) -> list[str]:
    return [pr["right_id"] for pr in ssot.get("claim_summary", {}).get("per_right") or []
            if pr["right_id"] not in BUILDERS and pr["right_id"] not in NO_SHEET]


_UNITS = "אבגדהוזחט"
_TENS = "יכלמנסעפצ"


def hebrew_letter(n: int) -> str:
    """1 → "א'", 11 → "י\"א", 15 → "ט\"ו" (appendix numbering)."""
    tens, units = divmod(n, 10)
    s = (_TENS[tens - 1] if tens else "") + (_UNITS[units - 1] if units else "")
    s = s.replace("יה", "טו").replace("יו", "טז")
    return s + "'" if len(s) == 1 else s[:-1] + '"' + s[-1]


MTSH_REPORT = "mtsh_report"  # not a sheet: the מת"ש report the claim cites in the pension section
NET_GROSS = "net_gross"  # the gross-up sheet: the claim cites it in the salary paragraphs (user, 15.12.2026)


PAYSLIPS = "payslips"  # not a sheet: the payslips attached to the claim (real payslips)


def _claim_doc(ssot: dict) -> dict:
    return (ssot.get("input") or {}).get("claim_document") or {}


def real_payslips(ssot: dict) -> bool:
    cd = _claim_doc(ssot)
    return cd.get("payslips") == "received"  # input normalization: no permit, no payslips


def palestinian(ssot: dict) -> bool:
    pd = (ssot.get("input") or {}).get("personal_details") or {}
    return pd.get("worker_status") == "palestinian" or pd.get("residency") == "area"


def mtsh_reports(ssot: dict) -> bool:
    """מדור מת"ש holds reports of the defendant's contributions: not for a worker without a permit or
    with a bought one (registered to someone else), nor for an Israeli resident."""
    pd = (ssot.get("input") or {}).get("personal_details") or {}
    return _claim_doc(ssot).get("work_permit") not in ("without", "bought") and pd.get("residency") != "resident"


def mtsh_cited(ssot: dict, rid: str) -> bool:
    """The severance / pension cause cites the מת"ש annual earnings report: the defendant paid
    part (a deduction), or real payslips with the defendant's reports (pension: a Palestinian
    worker, whose fund is kept at מדור מת"ש)."""
    pr = next((x for x in ssot.get("claim_summary", {}).get("per_right") or [] if x["right_id"] == rid), None)
    if not pr or not pr.get("show") or float(pr.get("after_deductions") or 0) <= 0 or not mtsh_reports(ssot):
        return False
    if float(pr.get("deduction_amount") or 0) > 0.005:
        return True
    return real_payslips(ssot) and (rid == "severance" or palestinian(ssot))


def appendix_letters(ssot: dict) -> dict[str, str]:
    """Each right's sheet gets a letter, in a row by the order of the components in the claim
    (user, 12.12.2026). The claim cites the same letters ("כמפורט בנספח א'")."""
    # Only the rights the claim includes (a right the defendant's deductions cover in full keeps
    # its sheet, unlettered): the letters run without gaps in the claim
    per = {x["right_id"]: x for x in ssot.get("claim_summary", {}).get("per_right") or []}
    ids = [rid for rid in appendix_right_ids(ssot)
           if per[rid].get("show") and float(per[rid].get("after_deductions") or 0) > 0]
    # The pension section cites the מת"ש annual earnings report (a document the office attaches)
    # when the employer paid part of the pension; it takes its letter in the claim's order, right
    # after the pension sheet, and the sheets after it move on (user, 12.12.2026)
    # The report takes its letter where the claim first cites it: in the severance or pension
    # cause, before that cause's own calculation line ("מצ"ב העתק תחשיב"), when the employer's
    # contributions are deducted or the payslips are real (the claim deducts what the defendant
    # paid to the fund at מדור מת"ש; pension: a Palestinian worker; user, 21.12.2026)
    for rid in ("severance", "pension"):
        if rid in ids and mtsh_cited(ssot, rid):
            ids.insert(ids.index(rid), MTSH_REPORT)
            break
    # A net wage: the salary paragraphs (the first the claim cites) send to the gross-up sheet, so it is the first appendix
    from .net_gross import claim_rows
    if claim_rows(ssot):
        ids.insert(0, NET_GROSS)
    # Real payslips: attached, and cited in the facts before the salary paragraphs (user, 21.12.2026)
    if real_payslips(ssot):
        ids.insert(0, PAYSLIPS)
    return {rid: hebrew_letter(i + 1) for i, rid in enumerate(ids)}


_IGNORED = (b'<ignoredErrors><ignoredError sqref="A1:XFD1048576" evalError="1" twoDigitTextYear="1" '
            b'numberStoredAsText="1" formula="1" formulaRange="1" unlockedFormula="1" emptyCellReference="1"/>'
            b'</ignoredErrors>')
_AFTER_IGNORED = re.compile(rb"<(?:smartTags|drawing|legacyDrawing|legacyDrawingHF|picture|oleObjects|controls|"
                            rb"webPublishItems|tableParts|extLst)\b|</worksheet>")


def _no_green_triangles(data: bytes) -> bytes:
    """Excel's background error marks (the green triangles in the cells' corners) off in every sheet
    (user, 22.12.2026). openpyxl cannot write ignoredErrors, so it goes into the sheets' XML."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            body = src.read(item.filename)
            if item.filename.startswith("xl/worksheets/sheet"):
                at = _AFTER_IGNORED.search(body)
                body = body[:at.start()] + _IGNORED + body[at.start():]
            dst.writestr(item, body)
    return out.getvalue()


def _formula_problems(cells: Sheets, pr: dict, rs: RightSheet) -> list[str]:
    """What the sheet's own formulas give (as Excel works them out) against claim_summary."""
    out = []
    for what, ref, expected in (("לפני ניכויים", rs.result.claimable_cell, pr["after_limitation"]),
                                ("לתביעה", rs.result.final_cell, pr["after_deductions"])):
        try:
            got = cells.formula(rs.name, ref)
        except FormulaError as e:
            return [f"{pr['name']}: נוסחה שאינה ניתנת לבדיקה ({e})"]
        if abs(got - float(expected)) > 0.005:
            out.append(f"{pr['name']}: הנוסחאות בגיליון נותנות {got:.4f} {what}, בסיכום {float(expected):.4f}")
    return out


def build_appendix(ssot: dict, today: date | None = None, kind: str = "appendix") -> tuple[bytes, list[str]]:
    """Return (xlsx bytes, problems). problems lists sheets that do not match claim_summary."""
    today = today or date.today()
    spec = KINDS[kind]
    ctx = Ctx(ssot, prefix=spec["prefix"])
    builders = {**BUILDERS, **spec["builders"]}
    wb = Workbook()
    summary_ws = wb.active
    summary_ws.title = "סיכום"
    letters_all = appendix_letters(ssot) if kind == "appendix" else {}
    # אש"ל: the תקשי"ר and the Treasury meal-rate circulars join the case's numbered sources
    # (user, 21.12.2026); numbered with the gross-up's when there is one, else on their own
    from .normative_sources import case_meal_docs, construction_docs, number_docs
    if "meal_allowance" in appendix_right_ids(ssot):
        ctx.extra_docs = case_meal_docs(ssot, ctx.frac)
    # a renovation worker's rights: their sections of the construction order (user, 25.12.2026)
    ctx.extra_docs += construction_docs(appendix_right_ids(ssot))
    ctx.appendix_letter = letters_all.get(NET_GROSS)
    grossed = build_net_gross_sheet(wb, ctx)  # net wage only (user, 13.12.2026)
    ctx.appendix_letter = None
    # The salary calculation starts from the gross, so it comes right after the gross-up sheet and
    # before the gross-up's long sources tab (user, 22.12.2026)
    build_salary_sheet(wb, ctx, 2 if grossed else None)
    sources_last = bool(ctx.extra_docs) and not ctx.sources_sheet
    if sources_last:  # no gross-up: the sources get their own tab after the rights
        from .excel_net_gross_sources import SHEET_GENERAL
        number_docs(ctx.extra_docs)
        ctx.sources_sheet = SHEET_GENERAL
    build_hours_sheet(wb, ctx)  # the monthly hours averages the claim states (user, 16.12.2026)
    built: list[tuple[dict, RightSheet]] = []
    problems: list[str] = []
    # Sheets (and summary rows) in the order of the components in the statement of claim
    # (user, 12.12.2026); the claim cites each sheet by the same letter ("נספח א'")
    for rid in unbuilt_rights(ssot):
        problems.append(f"אין תבנית גיליון לרכיב {rid}")
    letters = letters_all
    by_id = {pr["right_id"]: pr for pr in ssot["claim_summary"]["per_right"]}
    cells = Sheets(wb)
    for rid in appendix_right_ids(ssot):
        pr = by_id[rid]
        fn = builders.get(rid)
        ctx.appendix_letter = letters.get(rid)
        ctx.current_right = pr["right_id"]
        rs = fn(wb, ctx)
        ctx.current_right = None
        ctx.appendix_letter = None
        if rs is None:
            problems.append(f"{pr['name']}: לא נמצא פירוט")
            continue
        rid, full, claim = rs.check
        exp_full = pr["full_amount"]
        exp_claim = pr["after_limitation"]
        if abs(full - exp_full) > 0.005 or abs(claim - exp_claim) > 0.005:
            problems.append(f"{pr['name']}: פירוט {full:.4f}/{claim:.4f} מול סיכום {exp_full:.4f}/{exp_claim:.4f}")
        problems += _formula_problems(cells, pr, rs)
        built.append((pr, rs))
    if sources_last:
        from .excel_net_gross_sources import build_sources_sheet
        build_sources_sheet(wb, ctx, [], number_docs(ctx.extra_docs))
    if kind != "detailed" and any(pr["right_id"] == "overtime" for pr, _ in built):
        # the overtime shift by shift, as the file's last sheet; the overtime sheet points to it
        # (user, 21.12.2026). Not a right: no summary row, no letter.
        from .daily_overtime import DAILY_SHEET
        sheet_overtime_daily(wb, ctx, DAILY_SHEET)
    build_summary(summary_ws, ctx, built, today)
    if ctx.female:
        feminine(wb, ctx.sources_sheet)
    abbreviate(wb)  # ב"ל and ₪ in the whole file (user, 21.12.2026)
    # The file opens with all its sheets selected (grouped), so one Ctrl+P prints the whole
    # appendix, every sheet on its own pages (user, 16.12.2026). Clicking any tab ungroups.
    for ws in wb.worksheets:
        ws.sheet_view.tabSelected = True
    wb.active = 0
    wb.properties.title = f"{ctx.prefix} – {ctx.case_line}"
    wb.properties.creator = ""  # the file goes to the other side: no program name (user, 22.12.2026)
    wb.calculation.fullCalcOnLoad = True
    buf = io.BytesIO()
    wb.save(buf)
    return _no_green_triangles(buf.getvalue()), problems
