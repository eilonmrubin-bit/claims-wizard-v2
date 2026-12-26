"""Layer 8 lines of the monthly payments (presentation/SKILL.md, step 5): salary completion,
אש"ל, seniority bonus and the industry allowances (annual grant, meal money, family allowance).

Each month of the right's breakdown counts by its claimed part (layer 6). Nights of אש"ל in a
month cut by limitation count in whole nights, as the limitation phase set them.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import ROUND_HALF_EVEN, Decimal

from ..ssot import (CalcLine, Factor, IndustryAllowanceResult, LimitationResults, MealAllowanceData,
                    RightPresentation, SalaryCompletionResult, SeniorityBonusResult, SSOTInput, TravelData,
                    TravelTimeResult, UnlawfulDeductionsResult)
from .presentation import ZERO, MonthShare, exact_places, group, month_end, month_start, shown

CENT_HALF = Decimal("0.005")


def _type(limitation: LimitationResults, rid: str) -> str:
    r = (limitation.per_right or {}).get(rid)
    return (r.limitation_type_id if r and r.limitation_type_id else None) or "general"


def salary_completion_lines(sc: SalaryCompletionResult, share: MonthShare,
                            limitation: LimitationResults) -> RightPresentation:
    """A line per month: hours × the hourly gap from the minimum wage."""
    t = _type(limitation, "salary_completion")
    lines = []
    of_holidays = ZERO
    for m in sorted(sc.monthly_breakdown, key=lambda m: tuple(m.month)):
        f = share.claimed(m.month, t)
        if f <= 0 or m.claim_amount * f < CENT_HALF:
            continue
        hours, amount = m.hours * f, m.claim_amount * f
        of_holidays += m.holiday_hours * f
        # a gap like 3.675: the digits with which "hours × gap" checks out
        places = exact_places(m.hourly_gap, shown(hours, 2), amount, default=2)
        lines.append(CalcLine(key="month", start=month_start(m.month), end=month_end(m.month),
                              factors=[Factor("hours", hours, 2), Factor("value", m.hourly_gap, places)],
                              amount=amount))
    _one_look(lines)
    return RightPresentation(right_id="salary_completion", groups=[group("months", lines)],
                             facts={"holiday_hours": of_holidays} if of_holidays else {})


def _one_look(lines: list[CalcLine]) -> None:
    """The same gap reads the same in every month (not 14.37, 14.3699 and 14.36994 one under the other):
    with the most digits any of its lines needs, wherever the line still checks out."""
    most: dict[Decimal, int] = {}
    for ln in lines:
        gap = ln.factors[1]
        most[gap.value] = max(most.get(gap.value, 0), gap.places)
    for ln in lines:
        hours, gap = ln.factors
        if shown(shown(gap.value, most[gap.value]) * shown(hours.value, 2), 2) == shown(ln.amount, 2):
            gap.places = most[gap.value]


def meal_allowance_lines(ma: MealAllowanceData, share: MonthShare,
                         limitation: LimitationResults) -> RightPresentation:
    """A line per Treasury rate: nights × the nightly rate, from the first month to the last."""
    t = _type(limitation, "meal_allowance")
    r = (limitation.per_right or {}).get("meal_allowance")
    units = {tuple(pm.month): pm.claimable_units for pm in (r.partial_months or []) if pm.claimable_units is not None} \
        if r else {}
    per_rate: dict[Decimal, list] = {}
    for m in sorted(ma.monthly_breakdown, key=lambda m: tuple(m.month)):
        n = units.get(tuple(m.month))
        if n is None:
            n = m.nights * share.claimed(m.month, t)
        if n > 0:
            acc = per_rate.setdefault(m.nightly_rate, [ZERO, []])
            acc[0] += n
            acc[1].append(m.month)
    lines = [CalcLine(key="nights", start=month_start(ms[0]), end=month_end(ms[-1]),
                      factors=[Factor("count", n, 2), Factor("value", rate, 2)], amount=n * rate)
             for rate, (n, ms) in per_rate.items()]
    return RightPresentation(right_id="meal_allowance", groups=[group("rates", lines)])


def seniority_bonus_lines(sb: SeniorityBonusResult, share: MonthShare,
                          limitation: LimitationResults) -> RightPresentation:
    """Per hour: a line per rate (hours × rate). Per year units: a line per calendar year."""
    t = _type(limitation, "seniority_bonus")
    rows = [(m, share.claimed(m.month, t)) for m in sorted(sb.monthly_breakdown, key=lambda m: tuple(m.month))]
    rows = [(m, f) for m, f in rows if f > 0]
    if sb.unit == "hour":
        hours: dict[Decimal, Decimal] = {}
        for m, f in rows:
            hours[m.rate] = hours.get(m.rate, ZERO) + m.base * f
        lines = [CalcLine(key="hours", factors=[Factor("hours", h, 2), Factor("value", rate, 2)], amount=h * rate)
                 for rate, h in hours.items()]
        return RightPresentation(right_id="seniority_bonus", groups=[group("hours", lines)])
    per_year: dict[int, Decimal] = {}
    for m, f in rows:
        per_year[int(m.month[0])] = per_year.get(int(m.month[0]), ZERO) + m.claim_amount * f
    lines = [CalcLine(key="year", start=month_start((y, 1)), end=month_end((y, 12)), factors=[], amount=v)
             for y, v in per_year.items() if v > CENT_HALF]
    return RightPresentation(right_id="seniority_bonus", groups=[group("years", lines)])


def allowance_lines(ar: IndustryAllowanceResult, share: MonthShare, limitation: LimitationResults,
                    rid: str) -> RightPresentation:
    """A line per calendar year and basis: work days × the daily amount, the shifts and
    the year's amount (the hourly wage may change within the year), or the year's amount."""
    t = _type(limitation, rid)
    per_year: dict[tuple[int, str], list] = {}
    for m in sorted(ar.monthly_breakdown, key=lambda m: tuple(m.month)):
        f = share.claimed(m.month, t)
        if f <= 0:
            continue
        acc = per_year.setdefault((int(m.month[0]), m.basis or ""), [ZERO, ZERO, m.rate, ZERO])
        acc[0] += m.base * f
        acc[1] += m.claim_amount * f
        acc[3] += m.shifts * f
    lines = []
    for (y, basis), (base, amount, rate, shifts) in per_year.items():
        if amount < CENT_HALF:
            continue
        factors = [Factor("days", base, 2), Factor("value", rate, 2)] if basis == "work_days" else []
        if shifts:
            factors = [Factor("count", shifts, 0)]
        lines.append(CalcLine(key=basis or "year", start=month_start((y, 1)), end=month_end((y, 12)),
                              factors=factors, amount=amount))
    return RightPresentation(right_id=rid, groups=[group("years", lines)])


# ------------------------------------------------------------------ travel


def _visits_per_unit(p) -> int:
    return sum(int(g.count or 0) for g in p.visit_groups or [])


def _same_travel_rates(seg: dict, rate: Decimal, trip: Decimal | None, commute: Decimal | None, cut: bool) -> bool:
    """A month continues the segment: the same rate for each kind of its days (travel/SKILL.md
    §Daily Cost). A month cut by limitation at two rates is a line of its own."""
    if seg["cut"] or cut:
        return False
    if seg["trip"] is None or trip is None:
        return seg["rate"] == rate
    return seg["trip"] == trip and (None in (seg["commute_rate"], commute) or seg["commute_rate"] == commute)


def _travel_rate_factors(seg: dict) -> list[Factor]:
    """The two rates of a segment whose days from home are worth another rate than the days of
    leaving the site or returning to it; the days of each unless the month is cut by limitation."""
    if seg["trip"] is None or seg["commute_rate"] in (None, seg["trip"]):
        return []
    out = [Factor("value", seg["trip"], 2, basis="trip"), Factor("value", seg["commute_rate"], 2, basis="commute")]
    return out if seg["cut"] else [*out, Factor("days", seg["days"] - seg["commute"], 2, basis="trip")]


def travel_lines(tr: TravelData, share: MonthShare, limitation: LimitationResults,
                 inp: SSOTInput) -> RightPresentation:
    """Two groups (claim cause "דמי נסיעות", user 16.12.2026). `runs`: a line per run of months
    at the same daily rate (days × rate). `segments`: a line per run of months with the same
    pattern (travelled from home daily, or one lodging period) and rate, with what the wording
    states: the daily trips from home, the months employed, the days a month, the visits home.
    A month cut by limitation counts in whole days, as the limitation phase set them."""
    t = _type(limitation, "travel")
    r = (limitation.per_right or {}).get("travel")
    units = {tuple(pm.month): pm.claimable_units for pm in (r.partial_months or []) if pm.claimable_units is not None} \
        if r else {}
    lodging = list((inp.lodging_input.periods if inp.lodging_input else None) or [])
    periods = [(k, p) for k, p in enumerate(lodging) if p.pattern_type in ("weekly", "monthly") and _visits_per_unit(p) > 0]
    emp = [(ep.start, ep.end) for ep in inp.employment_periods]
    win = share.window_start("general")

    def employed(ms: date, me: date) -> tuple[date | None, date | None, Decimal]:
        first = last = None
        n = 0
        for s, e in emp:
            a = max(x for x in (ms, s, win) if x)
            b = min(x for x in (me, e) if x)
            if a <= b:
                n += (b - a).days + 1
                first = a if first is None else min(first, a)
                last = b if last is None else max(last, b)
        return first, last, Decimal(n) / Decimal((me - ms).days + 1)

    def period_of(ms: date, me: date) -> int | None:
        for k, p in periods:
            if (p.start is None or p.start <= me) and (p.end is None or p.end >= ms):
                return k
        return None

    runs: list[list] = []      # [start, rate, days]
    segs: list[dict] = []
    for m in sorted(tr.monthly_breakdown, key=lambda m: tuple(m.month)):
        n = Decimal(m.travel_days or 0)
        if n <= 0:
            continue
        u = units.get(tuple(m.month))
        if u is None:
            u = n * share.claimed(m.month, t)
        if u <= 0:
            continue
        rate = m.claim_amount / n
        commute = Decimal(m.commute_days or 0)
        if u != n:
            commute = min(commute, (commute * u / n).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
        ms, me = month_start(m.month), month_end(m.month)
        k = None if commute >= u else period_of(ms, me)
        kind = "daily" if k is None else "lodging"
        first, last, f = employed(ms, me)
        if runs and runs[-1][1] == rate:
            runs[-1][2] += u
        else:
            runs.append([ms, rate, u])
        seg = segs[-1] if segs else None
        # a saved result from before 0.21.0 has no rates by kind of day: one rate for the month
        cut = u != n and None not in (m.trip_rate, m.commute_rate) and m.trip_rate != m.commute_rate
        if not (seg and seg["kind"] == kind and seg["period"] == k
                and _same_travel_rates(seg, rate, m.trip_rate, m.commute_rate, cut)):
            seg = {"kind": kind, "period": k, "rate": rate, "trip": None, "commute_rate": None, "cut": cut, "amount": ZERO, "months": [], "days": ZERO, "commute": ZERO,
                   "units": [], "start": None, "end": None}
            segs.append(seg)
        seg["months"].append(tuple(m.month))
        seg["days"] += u
        seg["amount"] += u * rate
        seg["trip"] = m.trip_rate if seg["trip"] is None else seg["trip"]
        seg["commute_rate"] = m.commute_rate if seg["commute_rate"] is None else seg["commute_rate"]
        seg["commute"] += commute
        seg["units"].append((u, f))
        seg["start"] = seg["start"] or first or ms
        seg["end"] = last or me

    def span_months(seg: dict) -> Decimal:
        """Employed months from the segment's first to last day, months with no travel days in
        the middle of a long lodging cycle included."""
        total, ms = ZERO, month_start((seg["start"].year, seg["start"].month))
        while ms <= seg["end"]:
            me = month_end((ms.year, ms.month))
            first, last, _ = employed(ms, me)
            if first and last:
                a, b = max(first, seg["start"]), min(last, seg["end"])
                total += Decimal(max(0, (b - a).days + 1)) / Decimal((me - ms).days + 1)
            ms = me + timedelta(days=1)
        return total

    seg_lines = []
    for seg in segs:
        months = sum((f for _, f in seg["units"]), ZERO)
        full = {u for u, f in seg["units"] if f > Decimal("0.999")}
        uniform = len(full) == 1 and not any(f <= Decimal("0.999") for _, f in seg["units"])
        per_month = next(iter(full)) if uniform else (seg["days"] / months if months else ZERO)
        factors = [Factor("days", seg["days"], 2), Factor("value", seg["rate"], 2),
                   Factor("days", seg["commute"], 2, basis="commute"),
                   Factor("months", months, 4, basis="employed"),
                   Factor("months", span_months(seg), 4, basis="span"),
                   Factor("count", Decimal(len(seg["months"])), 0, basis="calendar_months"),
                   Factor("days", per_month, 2 if uniform else 1, basis="per_month" if uniform else "per_month_average")]
        factors += _travel_rate_factors(seg)
        v2 = seg["days"] - seg["commute"]
        if seg["kind"] == "lodging" and v2 > 0 and v2 == int(v2) and int(v2) % 2 == 0:
            factors.append(Factor("count", Decimal(int(v2) // 2), 0, basis="visits"))
        key = "daily" if seg["kind"] == "daily" else f"lodging:{seg['period']}"
        seg_lines.append(CalcLine(key=key, start=seg["start"], end=seg["end"], factors=factors,
                                  amount=seg["amount"]))
    run_lines = [CalcLine(key="run", start=s, factors=[Factor("days", days, 2), Factor("value", rate, 2)],
                          amount=days * rate) for s, rate, days in runs]
    return RightPresentation(right_id="travel", groups=[group("runs", run_lines), group("segments", seg_lines)])


def unlawful_deductions_lines(ud: UnlawfulDeductionsResult, share: MonthShare,
                              limitation: LimitationResults) -> RightPresentation:
    """One line: the months not time-barred (a month cut by limitation in part) × the monthly
    amount. start / end = the first and last month of the line."""
    t = _type(limitation, "unlawful_deductions")
    months = [(m, share.claimed(m.month, t)) for m in ud.monthly_breakdown]
    months = [(m, f) for m, f in months if f > 0]
    lines = []
    if months:
        count = sum((f for _, f in months), ZERO)
        lines.append(CalcLine(key="months", start=month_start(months[0][0].month), end=month_end(months[-1][0].month),
                              factors=[Factor("months", count, 4), Factor("value", ud.monthly_amount, 2)],
                              amount=sum((m.claim_amount * f for m, f in months), ZERO)))
    return RightPresentation(right_id="unlawful_deductions", groups=[group("months", lines)])


def travel_time_lines(tt: TravelTimeResult, share: MonthShare, limitation: LimitationResults,
                      inp: SSOTInput) -> RightPresentation:
    """A line per site and hourly wage: hours × wage (key "site:N", N = place in input.work_sites).
    start / end = the claimed days of the line's months, inside the site's own dates. The days are
    those on which he travelled there."""
    t = _type(limitation, "travel_time")
    window = share.window_start(t)
    first = min((p.start for p in inp.employment_periods if p.start), default=None)
    last = max((p.end for p in inp.employment_periods if p.end), default=None)
    acc: dict[tuple[int, Decimal], dict] = {}
    for m in sorted(tt.monthly_breakdown, key=lambda m: (m.site, tuple(m.month))):
        f = share.claimed(m.month, t)
        if f <= 0:
            continue
        site = inp.work_sites[m.site]
        ln = acc.setdefault((m.site, m.rate), {"hours": ZERO, "days": ZERO, "start": None, "end": None})
        ln["hours"] += m.hours * f
        ln["days"] += m.days * f
        ln["start"] = ln["start"] or max(x for x in (month_start(m.month), site.start, first, window) if x)
        ln["end"] = min(x for x in (month_end(m.month), site.end, last) if x)
    lines = []
    for (i, rate), ln in acc.items():
        amount = ln["hours"] * rate
        if amount < CENT_HALF:
            continue
        places = exact_places(rate, shown(ln["hours"], 2), amount, default=2)
        lines.append(CalcLine(key=f"site:{i}", start=ln["start"], end=ln["end"], amount=amount,
                              factors=[Factor("hours", ln["hours"], 2), Factor("value", rate, places),
                                       Factor("days", ln["days"], 0)]))
    return RightPresentation(right_id="travel_time", groups=[group("sites", lines)])
