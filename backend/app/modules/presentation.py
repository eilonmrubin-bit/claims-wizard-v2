"""The presentation module (SSOT layer 8, docs/skills/presentation/SKILL.md).

One main function, compute_presentation: the calculation lines, totals and facts that the
statement of claim, the Excel appendix and the results screen show. Every legal value comes from
layers 3 to 7; the module only groups it into lines, splits the lines by wage and job scope, takes
each month's claimed part (limitation_results.month_fractions) and picks the digits shown.
"""

from __future__ import annotations

import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from ..ssot import ClaimSummary, LimitationResults, RightsResults, SSOTInput
from ..ssot import CalcLine, Factor, LimitationByRight, LineGroup, Presentation
from .limitation import filter_period_by_window

ZERO = Decimal(0)
ONE = Decimal(1)


class PresentationError(ValueError):
    """The lines do not add up to the right's amount: a calculation error (stop and report)."""


@dataclass
class MonthShare:
    """The claimed part of each calendar month, by limitation type (layer 6), and the part of the
    month inside the employment periods."""
    limitation: LimitationResults
    inp: SSOTInput
    filing: date | None

    def __post_init__(self) -> None:
        self._fr = {t: {tuple(x.month): x.fraction for x in rows}
                    for t, rows in (self.limitation.month_fractions or {}).items()}
        self._ws = {w.type_id: w.claim_start or w.effective_window_start for w in self.limitation.windows}
        self._dated = next((w.effective_window_start for w in self.limitation.windows if w.type_id == "general"), None)
        self._employed = [(ep.start, ep.end) for ep in self.inp.employment_periods if ep.start and ep.end]

    def claimed(self, month, type_id: str = "general") -> Decimal:
        if type_id == "none":
            return ONE
        ym = (int(month[0]), int(month[1]))
        f = self._fr.get(type_id, {}).get(ym)
        if f is not None:
            return f
        # a month the limitation phase did not list: the same rule, worked out here
        first = date(ym[0], ym[1], 1)
        last = date(ym[0], ym[1], calendar.monthrange(*ym)[1])
        return filter_period_by_window(first, last, ONE, self._ws.get(type_id), self.filing,
                                       self._employed).fraction

    def period(self, start: date, end: date, type_id: str = "general") -> Decimal:
        """The claimed part of any range (a work year, a single day): a calendar month by the
        limitation phase's fraction, any other range by the same rule."""
        if type_id == "none":
            return ONE
        if start.day == 1 and (start.year, start.month) == (end.year, end.month) \
                and end.day == calendar.monthrange(end.year, end.month)[1]:
            return self.claimed((start.year, start.month), type_id)
        return filter_period_by_window(start, end, ONE, self._ws.get(type_id), self.filing,
                                       self._employed).fraction

    def dated(self, day: date) -> bool:
        """A single day (a holiday) inside the general claim period, by its own date."""
        return (self._dated is None or day >= self._dated) and (self.filing is None or day <= self.filing)

    def window_start(self, type_id: str = "general") -> date | None:
        return self._ws.get(type_id)

    def employed(self, month) -> Decimal:
        """The share of the calendar month's days inside the employment periods."""
        y, m = int(month[0]), int(month[1])
        n = calendar.monthrange(y, m)[1]
        first, last = date(y, m, 1), date(y, m, n)
        days = 0
        for s, e in self._employed:
            lo, hi = max(first, s), min(last, e)
            if hi >= lo:
                days += (hi - lo).days + 1
        return min(ONE, Decimal(days) / Decimal(n))


def month_start(month) -> date:
    return date(int(month[0]), int(month[1]), 1)


def month_end(month) -> date:
    y, m = int(month[0]), int(month[1])
    return date(y, m, calendar.monthrange(y, m)[1])


def month_rows(entries: Iterable[tuple], share: MonthShare) -> list[list]:
    """(month, monthly salary, job scope, the month's base) → [salary, scope, months, base,
    [months]] per run of months with the same salary and job scope. The months a row counts =
    its base ÷ (salary × scope), so a month cut by limitation or split between periods counts in
    part. A month worked in part holds the part in its stored job scope, which would read as a
    smaller job: it is shown as part of a month at the real scope instead."""
    rows: list[list] = []
    for month, sal, scope, b in entries:
        if sal <= 0 or scope <= 0 or b <= 0:
            continue
        part = share.employed(month)
        if 0 < part < 1 and scope / part <= Decimal("1.0001"):
            scope = min(ONE, scope / part)
        w = b / (sal * scope)
        if rows and abs(rows[-1][0] - sal) < Decimal("0.005") and abs(rows[-1][1] - scope) < Decimal("1e-6"):
            rows[-1][2] += w
            rows[-1][3] += b
            rows[-1][4].append(month)
        else:
            rows.append([sal, scope, w, b, [month]])
    return rows


def months_lines(entries: Iterable[tuple], share: MonthShare, key: str = "months") -> LineGroup:
    """The base of a contributions cause: "months × monthly salary × job scope = base", one line
    per run of months with the same salary and job scope."""
    lines = [CalcLine(key=key, start=month_start(ms[0]), end=month_end(ms[-1]),
                      factors=[Factor("months", w, 4), Factor("salary", sal, 2, basis="monthly"),
                               Factor("scope", scope, 6)],
                      amount=b)
             for sal, scope, w, b, ms in month_rows(entries, share)]
    return group(key, lines)


def group(key: str, lines: list[CalcLine], deduction: Decimal | None = None) -> LineGroup:
    total = sum((ln.amount for ln in lines), ZERO)
    g = LineGroup(key=key, lines=lines, total=total if len(lines) > 1 else None)
    if deduction is not None:
        g.deduction = deduction
        g.due = total - deduction
    return g


def shown(x, places: int) -> Decimal:
    """A figure as the documents print it: the exact value rounded half up (933.125 → 933.13).
    Only here, at the end: the values themselves are never rounded."""
    return Decimal(x).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _round_for_print(p: Presentation) -> None:
    """Every factor and amount gets the figure the documents print (Factor.shown,
    CalcLine.amount_shown). Rounding the exact value here, and not a float in the export, keeps
    a half (3.675) from printing as 3.67 (22.12.2026 before/after comparison)."""
    for rp in p.rights.values():
        for g in rp.groups:
            for ln in g.lines:
                ln.amount_shown = shown(ln.amount, ln.amount_places)
                for f in ln.factors:
                    f.shown = shown(f.value, f.places)


def exact_places(x: Decimal, mult, total: Decimal, lo: int = 2, default: int = 5) -> int:
    """The digits of x (lo to 6) with which "x × mult = total" checks out on a calculator, as the
    line prints them (the rule of exact_factor in the claim). mult as the line prints it."""
    for places in range(lo, 7):
        if shown(shown(x, places) * Decimal(mult), 2) == shown(total, 2):
            return places
    return default


def limitation_by_right(summary: ClaimSummary, lim: LimitationResults) -> LimitationByRight:
    out = LimitationByRight()
    windows = lim.timeline_data.limitation_windows or lim.windows
    for w in windows:
        out.excluded_by_type[w.type_id] = sum((r.limitation_excluded for r in summary.per_right
                                               if r.limitation_type == w.type_id), ZERO)
        out.freeze_days[w.type_id] = sum(f.days for f in w.freeze_periods_applied)
        if w.base_window_start and w.effective_window_start:
            out.extension_days[w.type_id] = (w.base_window_start - w.effective_window_start).days
    rows = sorted((r for r in summary.per_right if r.show and r.full_amount > 0), key=lambda r: -r.full_amount)
    if not rows:
        return out
    top = rows[0].full_amount
    for r in rows:
        out.rows.append({"right_id": r.right_id, "claim_share": r.after_limitation / r.full_amount,
                         "bar_share": r.full_amount / top})
        out.total_full += r.full_amount
        out.total_after += r.after_limitation
    out.total_expired = out.total_full - out.total_after
    return out


def compute_presentation(
    input: SSOTInput,
    period_month_records: list,
    month_aggregates: list,
    rights_results: RightsResults,
    limitation_results: LimitationResults,
    deduction_results: dict,
    claim_summary: ClaimSummary,
    settings: object = None,
    static: object = None,
    shifts: list | None = None,
    effective_periods: list | None = None,
    total_employment: object = None,
) -> Presentation:
    """SSOT layer 8. The module does not touch the SSOT: pipeline.py passes the layers in and
    stores the result in SSOT.presentation. The layers that no right reads yet (wages, month
    aggregates, deductions, settings, static data) are passed already, by the skill's signature."""
    from .presentation_contributions import pension_lines, severance_lines, training_fund_lines
    from .presentation_yearly import holidays_lines, recreation_lines, vacation_lines

    filing = input.filing_date or limitation_results.timeline_data.filing_date
    share = MonthShare(limitation_results, input, filing)
    claimed = {r.right_id: r for r in claim_summary.per_right}
    out = Presentation()
    for rid, build, source in (("pension", pension_lines, rights_results.pension),
                               ("severance", severance_lines, rights_results.severance),
                               ("training_fund", training_fund_lines, rights_results.training_fund),
                               ("recreation", recreation_lines, rights_results.recreation),
                               ("vacation", vacation_lines, rights_results.vacation),
                               ("holidays", holidays_lines, rights_results.holidays)):
        summary = claimed.get(rid)
        if source is None or summary is None:
            continue
        rp = build(source, share, input)
        rp.right_id = rid
        rp.claimed = summary.after_deductions
        out.rights[rid] = rp
    from .presentation_hourly import overtime_lines
    from .presentation_payments import (allowance_lines, meal_allowance_lines, salary_completion_lines,
                                        seniority_bonus_lines, travel_lines, travel_time_lines, unlawful_deductions_lines)
    lim = limitation_results
    for rid, source, build in (
            ("overtime", rights_results.overtime, lambda r: overtime_lines(r, shifts or [], share)),
            ("travel", rights_results.travel, lambda r: travel_lines(r, share, lim, input)),
            ("salary_completion", rights_results.salary_completion, lambda r: salary_completion_lines(r, share, lim)),
            ("unlawful_deductions", rights_results.unlawful_deductions,
             lambda r: unlawful_deductions_lines(r, share, lim)),
            ("meal_allowance", rights_results.meal_allowance, lambda r: meal_allowance_lines(r, share, lim)),
            ("daily_meals", rights_results.daily_meals, lambda r: allowance_lines(r, share, lim, "daily_meals")),
            ("travel_time", rights_results.travel_time, lambda r: travel_time_lines(r, share, lim, input)),
            ("shift_supplement", rights_results.shift_supplement,
             lambda r: allowance_lines(r, share, lim, "shift_supplement")),
            ("seniority_bonus", rights_results.seniority_bonus, lambda r: seniority_bonus_lines(r, share, lim)),
            ("annual_grant", rights_results.annual_grant, lambda r: allowance_lines(r, share, lim, "annual_grant")),
            ("meal_money", rights_results.meal_money, lambda r: allowance_lines(r, share, lim, "meal_money")),
            ("family_allowance", rights_results.family_allowance,
             lambda r: allowance_lines(r, share, lim, "family_allowance"))):
        summary = claimed.get(rid)
        if source is None or summary is None:
            continue
        rp = build(source)
        rp.claimed = summary.after_deductions
        out.rights[rid] = rp
    from .presentation_facts import compute_facts
    out.facts = compute_facts(input, effective_periods or [], period_month_records or [], month_aggregates or [],
                              shifts or [], claim_summary.monthly_hours, share)
    from .presentation_gross import gross_up_rows
    starts = [w.effective_window_start for w in limitation_results.windows if w.effective_window_start]
    out.gross_up = gross_up_rows(period_month_records, min(starts) if starts else None)
    out.gross_up_all = gross_up_rows(period_month_records)
    out.limitation_by_right = limitation_by_right(claim_summary, limitation_results)
    from .presentation_screen import contribution_screens, monthly_screens, summary_cuts, yearly_screens
    out.screen.update(contribution_screens(rights_results, limitation_results))
    out.screen.update(yearly_screens(rights_results, limitation_results))
    out.screen.update(monthly_screens(rights_results, limitation_results))
    out.summary_cuts = summary_cuts(claim_summary)
    from .presentation_claim_items import claim_items
    from .presentation_minwage import minimum_wage_rows
    out.minimum_wages = minimum_wage_rows(period_month_records, share.window_start(), share.claimed)
    ci = out.claim_items = claim_items(input, rights_results, period_month_records)
    if ci.notice_days is not None and "prior_notice" in ci.amounts:
        ci.notice_days_places = exact_day_places(ci.notice_days, ci.notice_daily, ci.amounts["prior_notice"])
    from .presentation_screen_ot import overtime_screen
    out.overtime_screen = overtime_screen(shifts or [], period_month_records, effective_periods or [], limitation_results)
    _round_for_print(out)
    return out


def exact_day_places(days: Decimal, rate: Decimal, total: Decimal) -> int:
    """The digits of days (2 to 6) with which "days × rate = total" checks out, the rate as the
    line prints it (a partial year: 1.17 × 378.00 is not 441.00). The rule of exact_days."""
    r = shown(rate, 2)
    for places in range(2, 7):
        if shown(shown(days, places) * r, 2) == shown(total, 2):
            return places
    return 4
