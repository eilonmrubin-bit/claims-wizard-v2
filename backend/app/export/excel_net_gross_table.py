"""The gross-up derivation table of one period, in the user's layout (20.12.2026).

One column of amounts: the net paid, the tax of every full bracket below the top one, the other
deductions up to where the top stretch starts, the net left there, the net still to reach ("יתרת הנטו
לחישוב"), the net each gross shekel adds in the top stretch, the gross found in it, its tax, and the
gross. A column after the label names the bracket each row belongs to ("המדרגה המחושבת"), and the
calc column spells every row out with the plaintiff's own numbers, never row letters (user: "במקום
האותיות לרשום את הערכים").
"""
from __future__ import annotations

from dataclasses import dataclass

from openpyxl.cell.rich_text import CellRichText, TextBlock
from openpyxl.cell.text import InlineFont
from openpyxl.styles import Alignment

from .layout import (A_CENTER, A_NUM, A_RIGHT, B_CELL, B_HEAD, B_TOTAL, F_BODY, F_BOLD, F_HEAD, FILL_FINAL,
                     FILL_HEAD)
from .net_gross import pct

LRM = "\u200e"
A_CALC = Alignment(horizontal="left", vertical="center", wrap_text=True, readingOrder=1)  # LTR (user, 20.12.2026)
ORDINALS = ("ראשונה", "שנייה", "שלישית", "רביעית", "חמישית", "שישית", "שביעית", "שמינית")
PENSION_CREDIT = 0.35  # as written in the Excel formula; the figure itself is layer 8's
FMT_SHEKEL = '#,##0.00 "₪"'  # ₪ in every column (user, 20.12.2026)


def money(x: float) -> str:
    """Every amount with ₪ (user, 20.12.2026: "להוסיף ש"ח ליד כל מספר")."""
    return f"{x:,.2f} ₪"


def ordinal(i: int) -> str:
    return ORDINALS[i] if i < len(ORDINALS) else str(i + 1)


def rate_txt(r: float) -> str:
    return pct(r)


@dataclass
class Line:
    key: str
    label: str
    stage: str
    calc: str
    value: object          # a number or an Excel formula (filled once the rows are known)
    source: str | None = None
    bold: bool = False
    fill: object = None
    fmt: str = FMT_SHEKEL
    emph: tuple = ()        # parts of the calc in bold + underline (user, 20.12.2026)


def lines_of(row, seg, src: dict) -> tuple[list[Line], dict]:
    """The rows of the table and the numbers the paragraphs above it cite. Every figure comes from
    layer 8 (row.derivation, modules/presentation_gross_table.py); here they are only written out."""
    d = row.derivation
    L, H = d["L"], d["H"]
    paid = d["paid"]
    th = d["th"]
    p = d["p"]
    resident = d["resident"]
    ni = not row.ni_minor  # a resident under 18 has no national insurance rows
    top_i = d["top_i"]
    top_rate = d["top_rate"]
    top_stage = f"מדרגה {ordinal(top_i)}"  # the stretch being solved (user, 20.12.2026)
    out: list[Line] = [Line("paid", "שכר נטו ששולם", "", "לפי נתוני התובע", paid, src["paid"])]
    tax_parts = d["tax_parts"]
    cp, pc = d["cp"], d["pc"]
    ni_L, h_L, pen_L, net_L = d["ni_L"], d["h_L"], d["pen_L"], d["net_L"]
    credits = d["credits"]
    if L > 0:  # from a gross of 0 nothing is known in advance: the whole net is still to reach
        # income tax at L: every full bracket below the top one, then the top one's part up to L
        for i, b in enumerate(d["lower"]):
            lo_m, hi_m, size = b["lo"], b["hi"], b["size"]
            # the rate, then the amount it multiplies, then where that amount comes from (user, 20.12.2026)
            calc = (f"{b['rate'] * 100:g}% × {money(size)}" if lo_m == 0 else
                    f"{b['rate'] * 100:g}% × {money(size)} ({money(hi_m)} - {money(lo_m)})")
            out.append(Line(f"b{i}", f"מ\"ה במדרגה {ordinal(i)}", f"{b['rate'] * 100:g}%", calc, f"={size!r}*{b['rate']!r}",
                            src["tax"]))
        if d["top_part"] is not None:
            part = d["top_part"]
            out.append(Line("btop", f"מ\"ה במדרגה {ordinal(top_i)}, עד {money(L)}", f"{top_rate * 100:g}%",
                            f"{top_rate * 100:g}% × {money(part)} ({money(L)} - {money(d['top_lo'])})", f"={part!r}*{top_rate!r}", src["tax"]))
        if credits:
            if cp:
                out.append(Line("cp", "זיכוי נקודות זיכוי", "",
                                f"{row.credit_points:g} נקודות × {money(row.credit_point_value)}",
                                f"={row.credit_points!r}*{row.credit_point_value!r}", src["points"]))
            if pc:
                out.append(Line("pc", "זיכוי על הפרשות העובד לפנסיה", "",
                                f"{money(L)} × {rate_txt(p)} × 35%", f"={L!r}*{p!r}*{PENSION_CREDIT!r}", src["pcredit"]))
            out.append(Line("taxL", f"מ\"ה ב-{money(L)} ברוטו", "",
                            f"{' + '.join(money(t) for t in tax_parts) or money(0)} - "
                            + " - ".join(money(x) for x in (cp, pc) if x) + ", ולא פחות מאפס",
                            None, src["tax"]))
        below = L <= th
        ni_calc = (f"{money(L)} × {rate_txt(row.ni_reduced_rate)}" if below else
                   f"({money(th)} × {rate_txt(row.ni_reduced_rate)}) + ({money(d['L_above_th'])} × {rate_txt(row.ni_full_rate)})")
        ni_stage = (rate_txt(row.ni_reduced_rate) if below else
                    f"{rate_txt(row.ni_reduced_rate)} ו-{rate_txt(row.ni_full_rate)}")
        if ni:
            out.append(Line("ni", f"ביטוח לאומי עד {money(L)}", ni_stage, ni_calc,
                            f"=MIN({L!r},{th!r})*{row.ni_reduced_rate!r}+MAX(0,{L!r}-{th!r})*{row.ni_full_rate!r}", src["ni"]))
        if resident:
            h_calc = (f"{money(L)} × {rate_txt(row.health_reduced_rate)}" if below else
                      f"({money(th)} × {rate_txt(row.health_reduced_rate)}) + ({money(d['L_above_th'])} × "
                      f"{rate_txt(row.health_full_rate)})")
            h_stage = (rate_txt(row.health_reduced_rate) if below else
                       f"{rate_txt(row.health_reduced_rate)} ו-{rate_txt(row.health_full_rate)}")
            out.append(Line("h", f"ביטוח בריאות עד {money(L)}", h_stage, h_calc,
                            f"=MIN({L!r},{th!r})*{row.health_reduced_rate!r}+MAX(0,{L!r}-{th!r})*{row.health_full_rate!r}",
                            src["health"]))
        if p:
            out.append(Line("pen", f"חלק העובד בפנסיה עד {money(L)}", rate_txt(p), f"{money(L)} × {rate_txt(p)}",
                            f"={L!r}*{p!r}", src["pension"]))
        minus = [d["tax_shown"], *([ni_L] if ni else [])] + ([h_L] if resident else []) + ([pen_L] if p else [])
        if not credits:
            minus = tax_parts + minus[1:]
        # "המרת ערכי ברוטו המדרגה השנייה לנטו" (user, 20.12.2026)
        net_label = (f"המרת ערכי ברוטו המדרגה ה{ordinal(top_i - 1)} לנטו"
                     if d["at_bracket_end"] else f"המרת {money(L)} ברוטו לנטו")
        out.append(Line("netL", net_label, "",
                        f"{money(L)} - " + " - ".join(money(x) for x in minus), None))
    rest = d["rest"]
    out.append(Line("rest", f"יתרת הנטו להמרה ({top_stage})", "", f"{money(paid)} - {money(net_L)}", None))

    taxed, ni_m, h_m, per = d["taxed"], d["ni_m"], d["h_m"], d["per"]
    # one row (user, 20.12.2026): "2,667.61 ÷ 79.13% (100% - 20% מס הכנסה - 0.87% ביטוח לאומי)"
    terms, expr = ["100%"], ["1"]
    if taxed:
        terms.append(f"{top_rate * 100:g}% מס הכנסה")
        expr.append(f"-{top_rate!r}")
    if ni:
        terms.append(f"{rate_txt(ni_m)} ביטוח לאומי")
        expr.append(f"-{ni_m!r}")
    if resident:
        terms.append(f"{rate_txt(h_m)} ביטוח בריאות")
        expr.append(f"-{h_m!r}")
    plus = ""
    if p:
        terms.append(f"{rate_txt(p)} חלק העובד בפנסיה")
        expr.append(f"-{p!r}")
        if taxed:
            plus = f" + 35% × {rate_txt(p)} זיכוי על הפנסיה"
            expr.append(f"+{PENSION_CREDIT!r}*{p!r}")
    if not taxed:  # below where the tax starts: the credits cover the bracket's tax
        for ln in out:
            if ln.stage == top_stage:
                ln.stage = f"{top_stage} (מתקזז בזיכויים)"
        top_stage = f"{top_stage} (מתקזז בזיכויים)"
    if not d["per_from_rates"]:  # never expected; then the stretch's own two points
        why = f"({money(seg.net_high)} - {money(seg.net_low)}) ÷ ({money(H)} - {money(L)})"
        per_expr = repr(per)
    else:
        why = " - ".join(terms) + plus
        per_expr = "".join(expr)
    add = d["add"]
    ded = ([f"מ\"ה - {top_rate * 100:g}%"] if taxed else []) + ([f"ב\"ל - {rate_txt(ni_m)}"] if ni else []) + (
        [f"בריאות - {rate_txt(h_m)}"] if resident else []) + ([f"פנסיה - {rate_txt(p)}"] if p else [])
    out.append(Line("add", f"המרת יתרת הנטו ({top_stage.split(' (')[0]}) לברוטו", ", ".join(ded), f"{money(rest)} ÷ {d['per_pct_shown']:.2f}% ({why})", None))
    # the deductions on the gross found in the top stretch, one row each (user, 20.12.2026: "מ\"ה במדרגה
    # שלישית", "ב\"ל במדרגה שלישית"), then the gross with the check
    name = top_stage.split(" (")[0].replace("מדרגה", "במדרגה")
    if taxed:
        calc = f"{top_rate * 100:g}% × {money(add)}" + (
            f" - 35% × {rate_txt(p)} × {money(add)} (זיכוי על הפנסיה)" if p else "")
        out.append(Line("tax_top", f"מ\"ה {name}", f"{top_rate * 100:g}%", calc,
                        f"=__ADD__*{top_rate!r}" + (f"-__ADD__*{p!r}*{PENSION_CREDIT!r}" if p else ""), src["tax"]))
    if ni:
        out.append(Line("ni_top", f"ב\"ל {name}", rate_txt(ni_m), f"{rate_txt(ni_m)} × {money(add)}",
                        f"=__ADD__*{ni_m!r}", src["ni"]))
    if resident:
        out.append(Line("h_top", f"ביטוח בריאות {name}", rate_txt(h_m), f"{rate_txt(h_m)} × {money(add)}",
                        f"=__ADD__*{h_m!r}", src["health"]))
    if p:
        out.append(Line("pen_top", f"חלק העובד בפנסיה {name}", rate_txt(p), f"{rate_txt(p)} × {money(add)}",
                        f"=__ADD__*{p!r}", src["pension"]))

    totals: list[str] = []

    def total(label, whole, parts):
        parts = [x for x in parts if x]
        # "1,709.83 ₪ מ\"ה (645.00 ₪ + ...)": the name right after the amount (user, 20.12.2026)
        totals.append(f"{money(whole)} {label}")
        return f"{money(whole)} {label}" + (" (" + " + ".join(money(x) for x in parts) + ")" if len(parts) > 1 else "")

    tax_lower = d["tax_lower"]
    pieces = [total("מ\"ה", row.income_tax, ([tax_lower] if credits else tax_parts) + [d["tax_rest"]])]
    if ni:
        pieces.append(total("ב\"ל", row.national_insurance, [ni_L, d["ni_rest"]]))
    if row.health:
        pieces.append(total("בריאות", row.health, [h_L, d["h_rest"]]))
    if row.employee_pension:
        pieces.append(total("פנסיה", row.employee_pension, [pen_L, d["pen_rest"]]))
    check = f"בדיקה: {money(row.gross_month)} - " + " - ".join(pieces) + f" = {money(row.check_net)} (נטו ששולם)"
    out.append(Line("gross", "שכר ברוטו", "",
                    (f"{money(L)} + {money(add)}" if L > 0 else money(add)) + "\n" + check, None, bold=True,
                    fill=FILL_FINAL, emph=(money(row.gross_month), *totals, money(row.check_net))))
    nums = {"per_expr": per_expr, "L": L, "net_L": net_L, "rest": rest, "per": per, "per_pct": d["per_pct_shown"], "add": add, "gross": d["gross"],
            "taxed": taxed, "top_stage": top_stage, "top_rate": top_rate,
            # for the paragraph above the table: the rate's terms and the deductions in the top stretch
            "why": why if not why.startswith("(") else "",
            "low_ded": [("מ\"ה", tax_lower), *([("ב\"ל", ni_L)] if ni else [])] + ([("בריאות", h_L)] if row.health else [])
            + ([("פנסיה", pen_L)] if row.employee_pension else []),
            "top_ded": ([("מ\"ה", d["tax_top"])] if taxed else []) + ([("ב\"ל", d["ni_top"])] if ni else [])
            + ([("בריאות", d["h_top"])] if resident else []) + ([("פנסיה", d["pen_top"])] if p else []),
            "top_ded_total": d["top_ded_total"]}
    return out, nums


def _calc_span(ws, r: int, border, fill) -> None:
    """The calc cell spans D:E; E gets the same border and fill so the merged cell looks whole."""
    ws.merge_cells(f"D{r}:E{r}")
    c = ws.cell(r, 5)
    c.border = border
    if fill is not None:
        c.fill = fill


def write_table(ws, r: int, lines: list[Line], nums: dict, letters, note_col: int, note_head: str,
                source_note) -> tuple[int, dict]:
    """Write the table from row r; returns the next free row and each key's row."""
    # a column of its own for the row letters (user, 20.12.2026), then the table from column B
    heads = ["", "רכיב/פעולה", "שיעור הניכוי במדרגה המחושבת", "החישוב", "סכום"]
    # every table spans A:F (user, 20.12.2026: "ברוחב זהה"): the calc takes D:E, the amount F
    for col, h in zip((1, 2, 3, 4, 6), heads):
        c = ws.cell(r, col, h)
        c.font, c.fill, c.border, c.alignment = F_HEAD, FILL_HEAD, B_HEAD, A_CENTER
    _calc_span(ws, r, B_HEAD, FILL_HEAD)
    ws.cell(r, note_col, note_head)
    r += 1
    at = {ln.key: r + i for i, ln in enumerate(lines)}
    D = lambda k: f"F{at[k]}"
    formulas = {
        "taxL": lambda: "=MAX(0," + "+".join(D(k) for k in at if k.startswith("b")) + "".join(
            f"-{D(k)}" for k in ("cp", "pc") if k in at) + ")",
        "netL": lambda: f"={nums['L']!r}-" + "-".join(
            D(k) for k in (["taxL"] if "taxL" in at else [k for k in at if k.startswith("b")])
            + [k for k in ("ni", "h", "pen") if k in at]),
        "rest": lambda: f"={D('paid')}-{D('netL')}" if "netL" in at else f"={D('paid')}",
        "add": lambda: f"={D('rest')}/({nums['per_expr']})",
        "gross": lambda: f"={nums['L']!r}+{D('add')}",
    }
    for i, ln in enumerate(lines):
        value = ln.value
        if value is None and ln.key in formulas:
            value = formulas[ln.key]()
        if isinstance(value, str):
            value = value.replace("__ADD__", D("add"))
        label = ln.label
        calc = _rich(ln.calc, ln.emph, ln.bold) if ln.emph else "\n".join(LRM + t for t in ln.calc.split("\n"))
        # one style for every row; only the result (the gross) bold on gold (user, 20.12.2026)
        for col, v in zip((1, 2, 3, 4, 6), (f"{letters[i]}.", label, ln.stage, calc, value)):
            c = ws.cell(r, col, v)
            c.font = F_BOLD if ln.bold else F_BODY
            c.border = B_TOTAL if ln.bold else B_CELL
            c.alignment = A_CENTER if col in (1, 3) else (A_RIGHT if col == 2 else A_NUM)
            if ln.fill is not None:
                c.fill = ln.fill
        _calc_span(ws, r, B_TOTAL if ln.bold else B_CELL, ln.fill)
        ws.cell(r, 6).number_format = ln.fmt
        ws.cell(r, 4).alignment = A_CALC
        if ln.emph:  # the rich text sets its own weights; the cell stays regular so the check line is plain
            ws.cell(r, 4).font = F_BODY
        if ln.source:
            source_note(ws, r, ln.source)
        lines = sum(len(part) // 42 + 1 for part in ln.calc.split("\n"))
        label_lines = len(label) // 22 + 1
        ws.row_dimensions[r].height = max(20, 16 * max(lines, label_lines) + 6)
        r += 1
    return r, at


def _rich(text: str, emph: tuple, bold: bool):
    """The calc with its totals in bold + underline; the first line keeps the row's weight, the check is plain."""
    from .layout import FONT_NAME
    # Each line opens with a left-to-right mark, so the exercise reads left to right in every viewer
    # (Excel honours readingOrder; LibreOffice and previews go by the first strong character)
    text = "\n".join(LRM + ln for ln in text.split("\n"))
    first, _, rest = text.partition("\n")
    base = InlineFont(rFont=FONT_NAME, sz=12, b=bold)
    plain = InlineFont(rFont=FONT_NAME, sz=12, b=False)
    strong = InlineFont(rFont=FONT_NAME, sz=12, b=True, u="single")
    blocks = [TextBlock(base, first + ("\n" if rest else ""))]
    while rest:
        hits = [(rest.find(e), e) for e in emph if rest.find(e) >= 0]
        if not hits:
            blocks.append(TextBlock(plain, rest))
            break
        i, e = min(hits)
        if i:
            blocks.append(TextBlock(plain, rest[:i]))
        blocks.append(TextBlock(strong, e))
        rest = rest[i + len(e):]
    return CellRichText(blocks)


