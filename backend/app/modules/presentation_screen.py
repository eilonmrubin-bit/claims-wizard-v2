"""Layer 8: the figures of the results screen's breakdowns (presentation/SKILL.md "מסך התוצאות",
plan step 7). The screen groups a right's months into years, sums them, averages the salary and
the rate and greys the time-barred ones; all of that is worked out here, once, in Decimal.

A month's status goes by the general limitation window, as the screen draws it: wholly before the
window start "excluded", wholly from it "claimable", cut by it "partial" (its claimable amount is
the limitation's partial month).
"""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal

from ..ssot import LimitationResults, RightScreen, RightsResults, ScreenYear

ZERO = Decimal(0)


def month_status(month: tuple[int, int], window_start: date | None) -> str:
    if window_start is None:
        return "claimable"
    y, m = month
    first, last = date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
    if last < window_start:
        return "excluded"
    if first >= window_start:
        return "claimable"
    return "partial"


def combine(statuses: list[str]) -> str:
    if not statuses or all(s == "claimable" for s in statuses):
        return "claimable"
    if all(s == "excluded" for s in statuses):
        return "excluded"
    return "partial"


def _mean(values: list[Decimal]) -> Decimal:
    return sum(values, ZERO) / len(values) if values else ZERO


def years_of(items: list, month_of, value_of, window_start: date | None, partial: dict | None = None,
             averages: dict | None = None, counts: dict | None = None,
             fractions: dict | None = None) -> list[ScreenYear]:
    """Year rows of `items` (each with a month): the sum of value_of, the part claimed, the means of
    `averages` (name → getter) and the counts of `counts` (name → predicate). `partial` = the claimed
    amount of each cut month, all its rows together (a month with two wages has two rows); a month of
    the window's start that is not there is wholly in or wholly out, as `fractions` says."""
    by_year: dict[int, list] = {}
    month_totals: dict[tuple, Decimal] = {}
    for it in items:
        by_year.setdefault(month_of(it)[0], []).append(it)
        m = tuple(month_of(it))
        month_totals[m] = month_totals.get(m, ZERO) + value_of(it)
    out = []
    for year in sorted(by_year):
        rows = by_year[year]
        statuses = [month_status(tuple(month_of(r)), window_start) for r in rows]

        def claimed(r, st):
            if st == "excluded":
                return ZERO
            m = tuple(month_of(r))
            if st == "partial" and partial is not None:
                if m in partial:
                    whole = month_totals[m]
                    return partial[m] if value_of(r) == whole else partial[m] * value_of(r) / whole
                return value_of(r) * (fractions or {}).get(m, Decimal(1))
            return value_of(r)

        out.append(ScreenYear(
            year=year, months=len(rows), status=combine(statuses),
            total=sum((value_of(r) for r in rows), ZERO),
            claimed=sum((claimed(r, st) for r, st in zip(rows, statuses)), ZERO),
            averages={k: _mean([g(r) for r in rows]) for k, g in (averages or {}).items()},
            counts={k: sum(1 for r in rows if f(r)) for k, f in (counts or {}).items()}))
    return out


def _partial(lim: LimitationResults, rid: str) -> dict:
    pr = lim.per_right.get(rid)
    return {tuple(pm.month): pm.claimable_amount for pm in (pr.partial_months or [])} if pr else {}


def month_fractions(lim: LimitationResults) -> dict[tuple[int, int], Decimal]:
    """Each month's part in the general claim period, as the limitation phase computed it."""
    return {tuple(f.month): f.fraction for f in (lim.month_fractions or {}).get("general") or []}


def _general_start(lim: LimitationResults) -> date | None:
    w = next((w for w in lim.windows if w.type_id == "general"), None)
    return (w.claim_start or w.effective_window_start) if w else None


def _dated_start(lim: LimitationResults) -> date | None:
    """The claim period's first day for what has its own date (a holiday)."""
    w = next((w for w in lim.windows if w.type_id == "general"), None)
    return w.effective_window_start if w else None


def _ym(month) -> str:
    return f"{month[0]:04d}-{month[1]:02d}"


def tf_month_rate(m) -> Decimal:
    """A training fund month's employer rate: by days when a seniority step splits the month."""
    segs = m.segments or []
    if not segs:
        return ZERO
    if len(segs) == 1:
        return segs[0].employer_rate
    days = sum(s.days for s in segs)
    return sum((s.employer_rate * s.days for s in segs), ZERO) / days if days else ZERO


def contribution_screens(rr: RightsResults, lim: LimitationResults) -> dict[str, RightScreen]:
    ws = _general_start(lim)
    out: dict[str, RightScreen] = {}
    if rr.pension is not None and rr.pension.months:
        months = rr.pension.months
        years = years_of(months, lambda m: m.month, lambda m: m.month_value, ws, _partial(lim, "pension"),
                         {"salary": lambda m: m.salary_monthly, "rate": lambda m: m.pension_rate},
                         fractions=month_fractions(lim))
        rates = sorted({m.pension_rate for m in months if month_status(tuple(m.month), ws) != "excluded"})
        out["pension"] = RightScreen(years=years, rates=rates,
                                     expired_total=sum((y.total for y in years if y.status == "excluded"), ZERO))
    tf = rr.training_fund
    if tf is not None and tf.monthly_detail:
        months = tf.monthly_detail
        years = years_of(months, lambda m: m.month, lambda m: m.month_required, ws, _partial(lim, "training_fund"),
                         {"salary": lambda m: m.salary_base, "rate": tf_month_rate},
                         {"eligible": lambda m: m.eligible_this_month, "split": lambda m: m.is_split_month},
                         month_fractions(lim))
        out["training_fund"] = RightScreen(
            years=years, expired_total=sum((y.total for y in years if y.status == "excluded"), ZERO),
            month_values={_ym(m.month): tf_month_rate(m) for m in months})
    sev = rr.severance
    if sev is not None:
        contributions = str(getattr(sev.path, "value", sev.path)) == "contributions"
        section = sev.required_contributions if contributions else sev.full_severance
        details = sorted(getattr(section, "base_monthly_detail", None) or [], key=lambda d: tuple(d.month))
        limited = contributions and str(getattr(sev.limitation_type, "value", sev.limitation_type)) == "general"
        expired = [d for d in details if limited and month_status(tuple(d.month), ws) == "excluded"]
        active = [d for d in details if not (limited and month_status(tuple(d.month), ws) == "excluded")]
        avg = {"scope": lambda d: d.job_scope}
        out["severance"] = RightScreen(
            expired_years=years_of(expired, lambda d: d.month, lambda d: d.amount, None, None, avg),
            active_years=years_of(active, lambda d: d.month, lambda d: d.amount, None, None, avg),
            expired_total=sum((d.amount for d in expired), ZERO))
    return out


def _fraction_status(f) -> str:
    if f is None:
        return "claimable"
    return "excluded" if f <= 0 else "claimable" if f >= 1 else "partial"


def _range_status(start: date | None, end: date | None, window_start: date | None) -> str:
    if window_start is None or start is None or end is None:
        return "claimable"
    if end < window_start:
        return "excluded"
    if start >= window_start:
        return "claimable"
    return "partial"


def yearly_screens(rr: RightsResults, lim: LimitationResults) -> dict[str, RightScreen]:
    """Vacation, recreation and holidays: each year's status, its shown and claimed value, and the
    time-barred total of the grey drawer. Years in the order of the right's own list."""
    ws = _general_start(lim)
    out: dict[str, RightScreen] = {}
    vac = rr.vacation
    if vac is not None and vac.years:
        years = []
        for y in vac.years:
            shown = y.net_value if vac.deduct_used_days else y.year_value
            years.append(ScreenYear(year=y.year, status=_fraction_status(y.claimable_fraction), total=shown,
                                    claimed=y.claimable_value if y.claimable_fraction is not None else shown))
        out["vacation"] = RightScreen(years=years, expired_total=sum((y.total for y in years
                                                                     if y.status == "excluded"), ZERO))
    rec = rr.recreation
    if rec is not None and rec.years:
        years = []
        for y in rec.years:
            st = (_fraction_status(y.claimable_fraction) if y.claimable_fraction is not None
                  else _range_status(y.year_start, y.year_end, ws))
            years.append(ScreenYear(year=y.year_start.year if y.year_start else 0, status=st, total=y.entitled_value,
                                    claimed=y.claimable_value if y.claimable_value is not None else y.entitled_value))
        out["recreation"] = RightScreen(years=years, expired_total=sum((y.total for y in years
                                                                       if y.status == "excluded"), ZERO))
    hol, ws = rr.holidays, _dated_start(lim)
    if hol is not None and hol.per_year:
        years = []
        for y in hol.per_year:
            st = _range_status(date(y.year, 1, 1), date(y.year, 12, 31), ws)
            if st == "partial" and y.claimable_claim is not None:
                # a year cut by the window: the claimed part decides (no holiday after the window = excluded)
                c = y.claimable_claim
                st = ("excluded" if c <= Decimal("0.005") and y.total_claim > 0 else
                      "claimable" if abs(c - y.total_claim) < Decimal("0.005") else "partial")
            expired = sum((h.claim_amount or ZERO for h in y.holidays
                           if ws is not None and h.gregorian_date is not None and h.gregorian_date < ws), ZERO)
            years.append(ScreenYear(year=y.year, status=st, total=y.total_claim,
                                    claimed=y.claimable_claim if y.claimable_claim is not None else y.total_claim,
                                    counts={"entitled_days": y.total_entitled_days}, expired_part=expired))
        ex = [y for y in years if y.status == "excluded"]
        out["holidays"] = RightScreen(years=years, expired_total=sum((y.total for y in ex), ZERO),
                                      expired_days=sum(y.counts["entitled_days"] for y in ex))
    return out


def monthly_screens(rr: RightsResults, lim: LimitationResults) -> dict[str, RightScreen]:
    """Rights with a monthly breakdown: the time-barred total of the grey drawer; travel also its
    year rows (days, sum, claimed part) and whether the rate per day changed."""
    ws = _general_start(lim)
    out: dict[str, RightScreen] = {}
    for rid in ("travel", "meal_allowance", "daily_meals", "travel_time", "shift_supplement", "seniority_bonus", "annual_grant", "meal_money",
                "family_allowance"):
        res = getattr(rr, rid, None)
        months = getattr(res, "monthly_breakdown", None) or [] if res is not None else []
        if not months:
            continue
        screen = RightScreen(expired_total=sum((m.claim_amount for m in months
                                                if month_status(tuple(m.month), ws) == "excluded"), ZERO))
        if rid == "travel":
            screen.years = years_of(months, lambda m: m.month, lambda m: m.claim_amount, ws, _partial(lim, "travel"),
                                    fractions=month_fractions(lim))
            for y in screen.years:
                y.counts["days"] = int(sum((Decimal(str(m.travel_days)) for m in months if m.month[0] == y.year), ZERO))
            screen.expired_total = sum((y.total for y in screen.years if y.status == "excluded"), ZERO)
            rates = {(m.claim_amount / Decimal(str(m.travel_days))).quantize(Decimal("0.01"))
                     for m in months if m.travel_days > 0}
            screen.flags["rate_changed"] = len(rates) > 1
        out[rid] = screen
    return out


def summary_cuts(summary) -> dict[str, Decimal]:
    def cut(a: Decimal, b: Decimal) -> Decimal:
        return a - b if a - b > Decimal("0.005") else ZERO
    return {"limitation": cut(summary.total_before_limitation, summary.total_after_limitation),
            "deductions": cut(summary.total_after_limitation, summary.total_after_deductions)}
