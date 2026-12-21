"""Wage-delay compensation (פיצויי הלנת שכר): which claimed components still carry it.

limitation/SKILL.md §"התיישנות פיצויי הלנה בכתב התביעה". Computed in the limitation phase and kept
in limitation_results.wage_delay; the statement of claim only reads it (ssot/SKILL.md layer 6).

Rules (Nevo AI research, 15.12.2026, thread "לבדוק בנבו את כללי ההלנה לפי רכיב"):
  - Which components: wage and payments for work (Wage Protection Law §1, §17; ע"ע 731/07
    אבראהים): unpaid wages, minimum-wage completion, overtime + weekly rest, holiday pay,
    and wage supplements (seniority bonus, family allowance), and a wage withheld by unlawful
    deductions (user, 21.12.2026). Severance has its own track, "הלנת פיצויי פיטורים" (§20).
    Not: vacation redemption (ע"ע 43694-12-11 אפי אבטחה), recreation (ע"ע 1182/02), travel
    and אש"ל (expense refunds), pension / training fund compensation (ע"ע 34111-07-15), notice
    in lieu, damages, annual grant, meal money.
  - Limitation (§17א(א)): a wage never paid → one year from the day it became "delayed":
    the month's wage is due at the month's end and delayed from the 10th of the next month
    (§1 "היום הקובע", §9). §17א(ב) (three years) is only for wages paid late at least three
    times in 12 months, never for wages not paid at all (ע"ע 402/07 ניצנים), so the claim
    never relies on it. Severance: one year from 15 days after the end of employment (§20(ב),
    (ד)). The war freeze (§15א of the Limitation Law) applies to §17א too.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from .limitation import FreezePeriod, compute_effective_window

WAGE_DELAY_RIGHTS = ("unpaid_wages", "overtime", "salary_completion", "holidays",
                     "seniority_bonus", "family_allowance", "unlawful_deductions")
SEVERANCE_DELAY = "severance"


@dataclass
class WageDelayResult:
    window_start: date | None = None
    # right id → "wage" / "severance" while the delay compensation is not time-barred
    per_right: dict[str, str] = field(default_factory=dict)


def _one_year_back(day: date) -> date:
    try:
        return day.replace(year=day.year - 1)
    except ValueError:  # 29 February
        return date(day.year - 1, 2, 28)


def delayed_from(month: tuple[int, int]) -> date:
    """The day a month's unpaid wage becomes "שכר מולן": the 10th of the next month."""
    y, m = month
    return date(y + (m == 12), m % 12 + 1, 10)


def permit_deduction_months(employed: list[tuple[date, date]], monthly_amount, start_ym, end_ym
                            ) -> list[tuple[int, int]]:
    """Calendar months in which the permit cost was deducted from the wage (inside the
    employment; an empty start/end = the employment's first/last month)."""
    if not monthly_amount or monthly_amount <= 0:
        return []
    worked: set[tuple[int, int]] = set()
    for a, b in employed:
        y, m = a.year, a.month
        while (y, m) <= (b.year, b.month):
            worked.add((y, m))
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    if not worked:
        return []
    lo = start_ym or min(worked)
    hi = end_ym or max(worked)
    return sorted(x for x in worked if lo <= x <= hi)


def compute_wage_delay(filing_date: date | None, freezes: list[FreezePeriod], last_day: date | None,
                       months_by_right: dict[str, list[tuple[int, int]]]) -> WageDelayResult:
    """The one-year delay window (freezes included) and the components whose delay is not
    time-barred: a component carries it when at least one claimed month was delayed on or
    after the window's start; severance when 15 days after the last day fall in the window."""
    if filing_date is None:
        return WageDelayResult()
    start, _ = compute_effective_window(filing_date, _one_year_back(filing_date), freezes)
    out: dict[str, str] = {}
    if last_day and last_day + timedelta(days=15) >= start:
        out[SEVERANCE_DELAY] = "severance"
    for rid in WAGE_DELAY_RIGHTS:
        if any(delayed_from(m) >= start for m in months_by_right.get(rid) or []):
            out[rid] = "wage"
    return WageDelayResult(window_start=start, per_right=out)
