"""Layer 8 lines of the rights counted by years: recreation, vacation, holidays and the election day
(docs/skills/presentation/SKILL.md, step 4 of the plan)."""

from __future__ import annotations

import math
from datetime import date
from decimal import Decimal

from ..ssot import HolidaysResult, RecreationResult, SSOTInput, VacationResult
from ..ssot import CalcLine, Factor, LineGroup, RightPresentation
from .presentation import ONE, ZERO, MonthShare, exact_day_places, group, month_end, month_start

TINY = Decimal("1e-9")


def _temp_line(months, share: MonthShare) -> CalcLine | None:
    """Agriculture / gardening temporary worker: a share of the wage instead of the right, the
    claim period's part ("rate × wage = amount")."""
    amount = sum((t.amount * share.period(month_start(t.month), month_end(t.month)) for t in months), ZERO)
    if amount < Decimal("0.005"):
        return None
    rate = next((t.rate for t in months if t.rate), ZERO)
    factors = [Factor("rate", rate, 5), Factor("value", amount / rate, 2)] if rate > 0 else []
    return CalcLine(key="temp_pay", factors=factors, amount=amount)


# ------------------------------------------------------------------------------------- recreation

def recreation_lines(rc: RecreationResult, share: MonthShare, inp: SSOTInput) -> RightPresentation:
    """One group per work year in the claim period ("year:N", start = the year's start inside the
    window). Its lines, in order of preference: "terms" (days by seniority × share of the year ×
    job scope × day value, one line per day value, when they add up to the year), one "days_value"
    line (one day value), "days_value" lines per day value (when the parts add up), or one "days"
    line. Group "temp" (temporary worker). Facts: "days" (the claimed recreation days)."""
    rp = RightPresentation()
    ws = share.window_start("general")
    days_total = ZERO
    for y in rc.years:
        start = y.year_start or y.year_end
        if start is None or y.year_end is None:
            continue
        f = y.claimable_fraction if y.claimable_fraction is not None else ONE
        if f <= 0 or y.entitled_value <= Decimal("0.005"):
            continue
        ys = y.year_start
        if y.payment_due is None and ws and ys:  # paid by the month: from the first month claimed
            ys = max(ys, ws)
        days = y.entitled_days * f
        val = y.entitled_value * f
        days_total += days
        lines = _recreation_terms(y, f, ys)
        segs = y.segments
        parts = [(sg.day_value, sg.segment_value * f) for sg in segs if sg.day_value > 0 and sg.segment_value > 0]
        if lines:
            pass
        elif len(segs) == 1 and days > 0:
            dv = segs[0].day_value
            lines = [CalcLine(key="days_value", start=ys, factors=[
                Factor("days", days, exact_day_places(days, dv, val)), Factor("salary", dv, 2, basis="day_value")],
                amount=val)]
        elif len(parts) > 1 and abs(sum((v for _, v in parts), ZERO) - val) < Decimal("0.01"):
            lines = [CalcLine(key="days_value", start=ys, factors=[
                Factor("days", v / dv, exact_day_places(v / dv, dv, v)), Factor("salary", dv, 2, basis="day_value")],
                amount=v) for dv, v in parts]
        else:
            lines = [CalcLine(key="days", start=ys, factors=[Factor("days", days, 2)], amount=val)]
        g = group(f"year:{y.year_number}", lines)
        g.total = val
        rp.groups.append(g)
    t = _temp_line(rc.temp_pay_months, share)
    rp.groups.append(group("temp", [t] if t else []))
    rp.facts["days"] = days_total
    return rp


def _recreation_terms(y, f: Decimal, start: date | None) -> list[CalcLine]:
    """The Excel rows of a work year, one per day value: days by seniority × share of the year ×
    job scope × day value. A whole year has no share factor; a share in whole months carries
    numerator / 12. Empty when the parts do not add up to the year's amount."""
    base, scope = Decimal(y.base_days or 0), y.avg_scope
    part = y.partial_fraction if (y.is_partial and y.partial_fraction is not None) else ONE
    segs = [sg for sg in y.segments if sg.day_value > 0]
    if base <= 0 or scope <= 0 or not segs:
        return []
    total = sum((base * part * sg.weight * f * scope * sg.day_value for sg in segs), ZERO)
    if abs(total - y.entitled_value * f) > Decimal("0.01"):
        return []
    out = []
    for sg in segs:
        sf = part * sg.weight * f
        factors = [Factor("days", base, 4)]
        if abs(sf - ONE) >= TINY:
            k = sf * 12
            whole = abs(k - round(k)) < Decimal("1e-6") and 0 < round(k) < 12
            factors.append(Factor("fraction", sf, 5, numerator=Decimal(round(k)) if whole else None,
                                  denominator=Decimal(12) if whole else None))
        factors += [Factor("scope", scope, 6), Factor("salary", sg.day_value, 2, basis="day_value")]
        out.append(CalcLine(key="terms", start=start, factors=factors,
                            amount=base * sf * scope * sg.day_value))
    return out


# --------------------------------------------------------------------------------------- vacation

def vacation_lines(vc: VacationResult, share: MonthShare, inp: SSOTInput) -> RightPresentation:
    """One group per calendar year with a claimed value ("year:YYYY"). Lines: "floor" (a partial
    year by the law's §3(ב)-(ג): full-year days × work days ÷ the year's threshold, a part of a day dropped;
    "floor_whole" when the work days reached a full year), or "term" lines (days by seniority ×
    the share of the year in the claim period; neighbouring parts with the same days are one term),
    "used" (the days used deducted) and "value" (net days × daily wage), or one "days" line when
    the terms do not add up. Facts: "days" (the claimed days), "used_days"."""
    rp = RightPresentation()
    years = [y for y in vc.years if y.claimable_value > Decimal("0.005")]
    for y in years:
        rp.groups.append(LineGroup(key=f"year:{y.year}", lines=_vacation_year(y), total=y.claimable_value))
    rp.facts["days"] = sum((y.claimable_days for y in years), ZERO)
    rp.facts["used_days"] = sum((y.used_days_applied for y in years), ZERO) if vc.deduct_used_days else ZERO
    return rp


def _vacation_year(y) -> list[CalcLine]:
    daily, value = y.avg_daily_salary, y.claimable_value
    wage = Factor("salary", daily, 2, basis="termination_daily")
    floor_ = _vacation_floor(y, wage)
    if floor_ is not None:
        return floor_
    cf = y.claimable_fraction or ZERO
    part = y.partial_fraction if (y.is_partial and y.partial_fraction is not None) else ONE
    parts = [(p.weighted_base_days, p.fraction) for p in y.seniority_parts] or [(y.weighted_base_days, part)]
    terms: list[list[Decimal]] = []
    for base, fr in parts:
        fr = fr * cf
        if terms and abs(terms[-1][0] - base) < TINY:
            terms[-1][1] += fr
        else:
            terms.append([base, fr])
    entitled = sum((b * f for b, f in terms), ZERO)
    used = entitled - y.claimable_days
    if not terms or abs(entitled - y.entitled_days * cf) > Decimal("1e-6") or used < Decimal("-1e-6"):
        return [CalcLine(key="days", factors=[
            Factor("days", y.claimable_days, exact_day_places(y.claimable_days, daily, value)), wage], amount=value)]
    out = [CalcLine(key="term", factors=[Factor("days", b, 4)] + ([] if abs(f - ONE) < TINY else [Factor("fraction", f, 5)]),
                    amount=b * f) for b, f in terms]
    if used > Decimal("1e-6"):
        out.append(CalcLine(key="used", factors=[Factor("days", used, 4)], amount=used))
    out.append(CalcLine(key="value", factors=[Factor("days", y.claimable_days, 4), wage], amount=value))
    return out


def _vacation_floor(y, wage: Factor) -> list[CalcLine] | None:
    part = y.partial_fraction
    base, days = y.weighted_base_days, y.claimable_days
    if (not y.is_partial or part is None or y.seniority_parts or base <= 0
            or abs((y.claimable_fraction or ZERO) - ONE) > TINY or abs(y.entitled_days - days) > TINY):
        return None
    if y.full_year_threshold <= 0 or math.floor(base * part + TINY) != round(days):
        return None
    if abs(part - ONE) < TINY:
        return [CalcLine(key="floor_whole", factors=[Factor("days", base, 2), wage], amount=y.claimable_value)]
    return [CalcLine(key="floor", factors=[
        Factor("days", base, 2),
        Factor("fraction", part, 6, numerator=Decimal(y.work_days), denominator=y.full_year_threshold),
        Factor("days", base * part, 2, basis="exact"),
        Factor("days", Decimal(round(days)), 0, basis="whole"), wage], amount=y.claimable_value)]


# --------------------------------------------------------------------------------------- holidays

def holidays_lines(hd: HolidaysResult, share: MonthShare, inp: SSOTInput) -> RightPresentation:
    """One group per year with holidays in the claim period ("year:YYYY"), and "dates:YYYY" (a
    "holiday" line per holiday dated inside the period, for the table). Lines: "days_value" per
    daily wage (holidays valued by their month's wage, the election day by the year's claimed
    share), or one "days" line when they do not add up to the year. Group "temp". Facts:
    "considered" (holidays in the period, entitled or on a rest day; none whose pay the monthly wage holds), "fell" (on a rest day),
    "election_years", "due" (= considered + election years − fell), "days" (holiday days claimed,
    the election day by its share), "single_value" (the daily wage when there is only one)."""
    rp = RightPresentation()
    considered = fell = elections = 0
    days_total = ZERO
    values: set = set()
    for y in hd.per_year:
        yy = int(y.year)
        hs = [x for x in y.holidays if x.gregorian_date and share.dated(x.gregorian_date)]
        ef = ONE if y.election_day_entitled and y.election_day_claimed is not False and share.period(date(yy, 1, 1), date(yy, 12, 31)) > 0 else ZERO
        if not hs and ef <= 0:
            continue
        amt = y.claimable_claim if y.claimable_claim is not None else (
            sum((x.claim_amount or ZERO for x in hs if x.entitled), ZERO) + (y.election_day_value or ZERO) * ef)
        for x in hs:
            if not x.employed_on_date or x.before_seniority:
                continue
            if x.entitled:
                considered += 1
            elif "מנוחה" in (x.exclude_reason or "") and not x.in_monthly_wage:
                considered += 1
                fell += 1
        if ef > 0:
            elections += 1
        days_total += sum(1 for x in hs if x.entitled) + ef
        values |= {round(x.day_value or ZERO, 2) for x in hs if x.entitled}
        if ef > 0:
            values.add(round(y.election_day_value or ZERO, 2))
        yt = sum((t.amount * share.period(month_start(t.month), month_end(t.month)) for t in y.temp_pay_months), ZERO)
        rp.groups.append(LineGroup(key=f"year:{yy}", lines=_holiday_year(y, hs, ef, amt - yt), total=amt - yt))
        # the holidays dated inside the claim period, for the table of holidays
        rp.groups.append(group(f"dates:{yy}", [CalcLine(key="holiday", start=x.gregorian_date, end=x.gregorian_date,
                                                         amount=x.claim_amount or ZERO) for x in hs]))
        rp.facts[f"election_share:{yy}"] = ef
    t = _temp_line([t for y in hd.per_year for t in y.temp_pay_months], share)
    rp.groups.append(group("temp", [t] if t else []))
    rp.facts.update({"considered": Decimal(considered), "fell": Decimal(fell), "election_years": Decimal(elections),
                     "due": Decimal(considered + elections - fell), "days": days_total})
    if len(values) == 1 and t is None:
        rp.facts["single_value"] = next(iter(values))
    return rp


def _holiday_year(y, hs, ef: Decimal, amt: Decimal) -> list[CalcLine]:
    if amt <= Decimal("0.005"):
        return []
    groups: dict = {}  # day value → [days, amount, first month]
    for x in hs:
        if not x.entitled or not x.claim_amount:
            continue
        g = groups.setdefault(round(x.day_value or ZERO, 2), [ZERO, ZERO, None, None])
        g[0] += 1
        g[1] += x.claim_amount
        ym = (x.gregorian_date.year, x.gregorian_date.month)
        g[2] = min(g[2], ym) if g[2] else ym
        g[3] = max(g[3], ym) if g[3] else ym
    if ef > 0 and (y.election_day_value or ZERO) > 0:
        g = groups.setdefault(round(y.election_day_value, 2), [ZERO, ZERO, None, None])
        g[0] += ef
        g[1] += y.election_day_value * ef
    if not groups or abs(sum((g[1] for g in groups.values()), ZERO) - amt) > Decimal("0.01"):
        days = Decimal(sum(1 for x in hs if x.entitled)) + ef
        return [CalcLine(key="days", factors=[Factor("days", days, 2)], amount=amt)]
    return [CalcLine(key="days_value", start=month_start(a) if a else None, end=month_end(b) if b else None,
                     factors=[Factor("days", n, 0 if abs(n - ONE) < TINY else exact_day_places(n, v, s)),
                              Factor("salary", v, 2, basis="daily")], amount=s)
            for v, (n, s, a, b) in groups.items()]
