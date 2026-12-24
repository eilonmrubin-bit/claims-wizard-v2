"""The gross hourly wage in the overtime cause (user, 24.12.2026): a net wage grossed up by tax
brackets has its gross values listed here, laid out as the net values are in the facts ("בתקופה
שמיום ... – 35.00 ₪ נטו לשעה / ... נטו ליום (...) / ... נטו לחודש (...)"). A period that crosses tax
years is listed once a tax year, which the line names: the same net wage has another gross in each.

Every value is the calculation's own (period_month_records, as in the Excel's gross-up sheet)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import date

from app.export import claim_wording_causes as WC
from app.export.claim_periods import fmt_date, in_period, money, months_or_days, num
from app.export.claim_salary import E, hourly_txt
from app.export.layout import month_bounds

MINIMUM = {"tariff": "השכר התעריפי בענף", "cleaning": "שכר המינימום בענף"}


def _values(r: dict) -> str:
    """"40.703 ₪ ברוטו לשעה / 325.62 ₪ ברוטו ליום (8 שעות * 40.703 ₪) / 12,611.17 ₪ ברוטו לחודש
    (40.703 ₪ * 71.5 שעות בשבוע * 52 שבועות ÷ 12 חודשים)", as the net values' units."""
    typ = r.get("salary_input_type")
    h = hourly_txt(float(r["salary_hourly"]))
    day_h, unit_h = float(r.get("salary_day_hours") or 0), float(r.get("salary_unit_hours") or 0)
    daily = f"{money(float(r.get('salary_daily') or 0))} ₪ ברוטו ליום ({num(day_h, 4)} שעות * {h} ₪)"
    if r.get("minimum_applied"):  # the grossed-up wage is below the minimum: the causes use the minimum
        src = MINIMUM.get(r.get("minimum_source"), "שכר המינימום")
        return " / ".join([f"{E(h + ' ₪')} ברוטו לשעה (לפי {src})"] + ([daily] if day_h > 0 else []))
    gross, gross_m = float(r.get("salary_gross_amount") or 0), float(r["gross_monthly_basis"])
    g = r.get("net_to_gross") or {}
    weekly = float(g.get("weekly_hours") or 0)
    if typ == "monthly":
        return f"{E(h + ' ₪')} ברוטו לשעה ({money(gross_m)} ₪ ÷ {num(unit_h, 4)} שעות) / {money(gross_m)} ₪ ברוטו לחודש"
    if typ == "hourly":
        vals = [f"{E(h + ' ₪')} ברוטו לשעה"] + ([daily] if day_h > 0 else [])
        wage, units = h, f"{num(weekly, 4)} שעות בשבוע"
    else:
        unit, what, per = (("ליום", "ימי עבודה", "avg_day_hours") if typ == "daily"
                           else ("למשמרת", "משמרות", "avg_shift_hours"))
        vals = [f"{E(h + ' ₪')} ברוטו לשעה ({money(gross)} ₪ ÷ {num(unit_h, 4)} שעות)", f"{money(gross)} ₪ ברוטו {unit}"]
        hours = float(g.get(per) or 0)
        wage, units = money(gross), f"{num(weekly / hours, 4) if hours > 0 else 0} {what} בשבוע"
    vals.append(f"{money(gross_m)} ₪ ברוטו לחודש ({wage} ₪ * {units} * 52 שבועות ÷ 12 חודשים)")
    return " / ".join(vals)


def _span(b, x: dict) -> tuple[date, date, int | None]:
    """A run's first and last day, and its period's place when it lies in one period."""
    s, e = month_bounds(x["first"])[0], month_bounds(x["last"])[1]
    at = lambda r: next((k for k, bl in enumerate(b.tl.blocks) if r.get("effective_period_id") in bl.ep_ids), None)
    i, j = at(x["rec"]), at(x["last_rec"])
    if i is not None:
        s = max(s, b.tl.blocks[i].start)
    if j is not None:
        e = min(e, b.tl.blocks[j].end)
    return s, e, i if i == j else None


def gross_lines(b) -> list[str]:
    """One line a gross wage; none when the wage was not net grossed up by tax brackets."""
    runs = b.wage_runs()
    if not runs or not b.c.letters.get("net_gross") or not all(b.compact_gross(x["rec"], calc=False) for x in runs):
        return []
    spans = [_span(b, x) for x in runs]
    named = getattr(b, "_compact_wages", False)  # the facts name the periods ("התקופה הראשונה")
    net = lambda x: (x["rec"].get("salary_input_type"), x["rec"].get("salary_input_amount"))
    out = []
    for k, (x, (s, e, i)) in enumerate(zip(runs, spans)):
        # the same net wage in another tax year: what changed is the tax, so the line names the year
        by_year = s.year == e.year and any(net(y) == net(x) and t[0].year != s.year for y, t in zip(runs, spans))
        parts = ([in_period(i)] if named and i is not None else []) + ([f"בשנת המס {s.year}"] if by_year else [])
        head = ", ".join(parts) + ", מיום" if parts else "בתקופה שמיום"
        out.append(f"{head} {fmt_date(s)} ועד ליום {fmt_date(e)} (סה\"כ: {months_or_days(s, e, b.tl.periods)}) – "
                   f"{_values(x['rec'])}" + (";" if k < len(runs) - 1 else "."))
    return out


def list_gross(b, p: ET.Element, per_week: str | None) -> None:
    """In place of the cause's wage sentence: the lead (a lettered item), the gross lines (roman;
    a single one has no numeral) and the weekly overtime average as an item of its own."""
    from app.export.claim_docx import clone_para, first_rpr, q, under_item
    from app.export.claim_docx_periods import emph_segments
    lines = gross_lines(b)
    if not lines:
        return
    rpr = first_rpr(p)
    new = [clone_para(p, [(WC.gross_hourly_lead(b.c.letters["net_gross"]), rpr)])]
    for x in lines:
        line = clone_para(p, emph_segments(x, rpr))
        if len(lines) == 1:
            under_item(line, style=False)
        else:  # one level under the lead (i., ii.), at the list's own indent (align_roman)
            ppr = line.find(q("pPr"))
            level = ppr.find(f"{q('numPr')}/{q('ilvl')}")
            level.set(q("val"), str(int(level.get(q("val"))) + 1))
            for el in ppr.findall(q("ind")):
                ppr.remove(el)
        new.append(line)
    if per_week:
        new.append(clone_para(p, [(WC.overtime_a_week(per_week).removeprefix(". "), rpr)]))
    b.doc.insert_after(p, new)
    b.doc.remove(p)
