"""The gross hourly wage in the claim's facts (user, 24.12.2026): a net wage grossed up by tax
brackets has its gross values listed after the net agreement and its appendix line, laid out as the net values are in the facts ("בתקופה
שמיום ... – 35.00 ₪ נטו לשעה / ... נטו ליום (...) / ... נטו לחודש (...)"). A period that crosses tax
years is listed once a tax year, which the line names: the same net wage has another gross in each.

Every value is the calculation's own (period_month_records, as in the Excel's gross-up sheet)."""

from __future__ import annotations

from datetime import date

from app.export import claim_wording as W
from app.export import claim_wording_causes as WC
from app.export.claim_periods import fmt_date, money, months_or_days, num
from app.export.claim_salary import E, hourly_txt
from app.export.layout import month_bounds

MINIMUM = {"tariff": "השכר התעריפי בענף", "cleaning": "שכר המינימום בענף"}


def _values(r: dict) -> str:
    """"40.703 ₪ ברוטו לשעה (12,611.17 ₪ ברוטו לחודש ÷ (71.5 שעות בשבוע * 52 שבועות ÷ 12 חודשים)) /
    325.62 ₪ ברוטו ליום (8 שעות * 40.703 ₪) / 12,611.17 ₪ ברוטו לחודש (גילום של 10,844.17 ₪ נטו
    לחודש)": the monthly net is what is grossed up, and the hourly wage is derived from it."""
    typ = r.get("salary_input_type")
    h = hourly_txt(float(r["salary_hourly"]))
    day_h, unit_h = float(r.get("salary_day_hours") or 0), float(r.get("salary_unit_hours") or 0)
    daily = f"{money(float(r.get('salary_daily') or 0))} ₪ ברוטו ליום ({num(day_h, 4)} שעות * {h} ₪)"
    if r.get("minimum_applied"):  # the grossed-up wage is below the minimum: the causes use the minimum
        src = MINIMUM.get(r.get("minimum_source"), "שכר המינימום")
        return " / ".join([f"{E(h + ' ₪')} ברוטו לשעה (לפי {src})"] + ([daily] if day_h > 0 else []))
    if r.get("salary_input_net_or_gross") != "net":
        return _gross_paid(r, typ, h, daily if day_h > 0 else "", unit_h)
    gross, gross_m = float(r.get("salary_gross_amount") or 0), float(r["gross_monthly_basis"])
    g = r.get("net_to_gross") or {}
    weekly = float(g.get("weekly_hours") or 0)
    month = f"{money(gross_m)} ₪ ברוטו לחודש"
    up = f"{month} (גילום של {money(float(r['net_monthly_basis']))} ₪ נטו לחודש)"
    if typ == "monthly":
        return f"{E(h + ' ₪')} ברוטו לשעה ({month} ÷ {num(unit_h, 4)} שעות) / {up}"
    if typ == "hourly":
        vals = [f"{E(h + ' ₪')} ברוטו לשעה ({month} ÷ ({num(weekly, 4)} שעות בשבוע * 52 שבועות ÷ 12 חודשים))"]
        vals += [daily] if day_h > 0 else []
    else:
        unit, what, per = (("ליום", "ימי עבודה", "avg_day_hours") if typ == "daily"
                           else ("למשמרת", "משמרות", "avg_shift_hours"))
        hours = float(g.get(per) or 0)
        units = f"{num(weekly / hours, 4) if hours > 0 else 0} {what} בשבוע"
        vals = [f"{E(h + ' ₪')} ברוטו לשעה ({money(gross)} ₪ ÷ {num(unit_h, 4)} שעות)",
                f"{money(gross)} ₪ ברוטו {unit} ({month} ÷ ({units} * 52 שבועות ÷ 12 חודשים))"]
    vals.append(up)
    return " / ".join(vals)


def _gross_paid(r: dict, typ: str, h: str, daily: str, unit_h: float) -> str:
    """A wage set in gross: "45.00 ₪ ברוטו לשעה / 360.00 ₪ ברוטו ליום (8 שעות * 45.00 ₪)"."""
    amt = money(float(r.get("salary_input_amount") or 0))
    if typ == "hourly":
        return " / ".join([f"{E(h + ' ₪')} ברוטו לשעה"] + ([daily] if daily else []))
    unit = {"daily": "ליום", "monthly": "לחודש"}.get(typ, "למשמרת")
    return f"{E(h + ' ₪')} ברוטו לשעה ({amt} ₪ ÷ {num(unit_h, 4)} שעות) / {amt} ₪ ברוטו {unit}"


def _span(b, x: dict) -> tuple[date, date]:
    """A run's first and last day, inside the periods it starts and ends in."""
    s, e = month_bounds(x["first"])[0], month_bounds(x["last"])[1]
    at = lambda r: next((bl for bl in b.tl.blocks if r.get("effective_period_id") in bl.ep_ids), None)
    first, last = at(x["rec"]), at(x["last_rec"])
    return max(s, first.start) if first else s, min(e, last.end) if last else e


def gross_lines(b) -> list[str]:
    """One line a gross wage; none when no wage was net grossed up by tax brackets. A period paid in
    gross is listed too, with the hourly wage its own amount gives."""
    runs = b.wage_runs()
    if not runs or not b.c.letters.get("net_gross") or not b.net_by_brackets(runs):
        return []
    spans = [_span(b, x) for x in runs]
    net = lambda x: (x["rec"].get("salary_input_type"), x["rec"].get("salary_input_amount"))
    out = []
    for k, (x, (s, e)) in enumerate(zip(runs, spans)):
        # the same net wage in another tax year: what changed is the tax, so the line names the year
        by_year = s.year == e.year and any(net(y) == net(x) and t[0].year != s.year for y, t in zip(runs, spans))
        # the dates, not the period's name, as the net wage's own lines (user, 24.12.2026)
        out.append(f"בתקופה שמיום {fmt_date(s)} ועד ליום {fmt_date(e)}{f', בשנת המס {s.year}' if by_year else ''} "
                   f"(סה\"כ: {months_or_days(s, e, b.tl.periods)}) – "
                   f"{_values(x['rec'])}" + (";" if k < len(runs) - 1 else "."))
    return out


def gross_facts(b) -> None:
    """After the paragraph on the net agreement: the lead (an item of the facts) and a lettered line a
    gross wage; a single wage is stated in the lead's own sentence."""
    from app.export.claim_docx import clone_para, first_rpr, ptext, q
    from app.export.claim_docx_periods import emph_segments
    lines = gross_lines(b)
    p = next((x for x in b.doc.blocks if b.doc.own(x) and W.GROSS_BY_TAX_YEAR in ptext(x)), None)
    if not lines or p is None:
        return
    rpr = first_rpr(p)
    if len(lines) == 1:
        b.doc.insert_after(p, [clone_para(p, emph_segments(f"{WC.GROSS_HOURLY_LEAD} {lines[0]}", rpr))])
        return
    new = [clone_para(p, [(WC.GROSS_HOURLY_LEAD, rpr)])]
    for x in lines:
        line = clone_para(p, emph_segments(x, rpr))
        lvl = line.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
        if lvl is not None:
            lvl.set(q("val"), "1")
        new.append(line)
    b.doc.insert_after(p, new)
