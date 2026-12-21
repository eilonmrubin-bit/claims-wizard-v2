"""Wage-delay compensation (פיצויי הלנת שכר) in the statement of claim, per component.

Rules (Nevo AI research, 15.12.2026, thread "לבדוק בנבו את כללי ההלנה לפי רכיב"):
  - Which components: wage and payments for work (Wage Protection Law §1, §17; ע"ע 731/07
    אבראהים): unpaid wages, minimum-wage completion, overtime + weekly rest, holiday pay,
    and wage supplements (seniority bonus, family allowance). Severance has its own track,
    "הלנת פיצויי פיטורים" (§20). Not: vacation redemption (ע"ע 43694-12-11 אפי אבטחה),
    recreation (ע"ע 1182/02), travel and אש"ל (expense refunds), pension / training fund
    compensation (ע"ע 34111-07-15), notice in lieu, damages, annual grant, meal money.
  - Limitation (§17א(א)): a wage never paid → one year from the day it became "delayed":
    the month's wage is due at the month's end and delayed from the 10th of the next month
    (§1 "היום הקובע", §9). §17א(ב) (three years) is only for wages paid late at least three
    times in 12 months, never for wages not paid at all (ע"ע 402/07 ניצנים), so the claim
    never relies on it. Severance: one year from 15 days after the end of employment (§20(ב),
    (ד)). The war freeze (§15א of the Limitation Law) applies to §17א too.
  - A time-barred delay claim keeps interest and linkage (§18א): every line still ends with
    "בתוספת ריבית והצמדה כדין".
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.modules.limitation import FreezePeriod, compute_effective_window

# Components that carry wage-delay compensation (see the module docstring)
WAGE_DELAY_RIGHTS = ("unpaid_wages", "overtime", "salary_completion", "holidays",
                     "seniority_bonus", "family_allowance",
                     "unlawful_deductions")  # a wage withheld (user, 21.12.2026)
SEVERANCE_DELAY = "severance"
WAGE_SUFFIX = " ו/או הלנת שכר"
SEVERANCE_SUFFIX = " ו/או הלנת פיצויי פיטורים"


def _d(s: Any) -> date | None:
    if isinstance(s, date):
        return s
    try:
        return date.fromisoformat(str(s)[:10]) if s else None
    except ValueError:
        return None


def _one_year_back(day: date) -> date:
    try:
        return day.replace(year=day.year - 1)
    except ValueError:  # 29 February
        return date(day.year - 1, 2, 28)


def delayed_from(month: tuple[int, int]) -> date:
    """The day a month's unpaid wage becomes "שכר מולן": the 10th of the next month."""
    y, m = month
    return date(y + (m == 12), m % 12 + 1, 10)


def window_start(ssot: dict) -> date | None:
    """First day still inside the one-year delay limitation (§17א(א)), freezes included."""
    td = ((ssot.get("limitation_results") or {}).get("timeline_data") or {})
    filing = _d(td.get("filing_date")) or _d((ssot.get("input") or {}).get("filing_date"))
    if filing is None:
        return None
    freezes = []
    for i, f in enumerate(td.get("freeze_periods") or []):
        a, b = _d(f.get("start_date")), _d(f.get("end_date"))
        if a and b:
            freezes.append(FreezePeriod(id=f"f{i}", name=f.get("name") or "", start_date=a, end_date=b))
    start, _ = compute_effective_window(filing, _one_year_back(filing), freezes)
    return start


def _months(ssot: dict, rid: str) -> list[tuple[int, int]]:
    """Months in which the component has a claimed amount."""
    rr = (ssot.get("rights_results") or {}).get(rid) or {}
    if rid == "holidays":
        out = []
        for y in rr.get("per_year") or []:
            for h in y.get("holidays") or []:
                g = _d(h.get("gregorian_date"))
                if g and h.get("entitled") and not h.get("excluded") and float(h.get("claim_amount") or 0) > 0:
                    out.append((g.year, g.month))
        return out
    if rid == "unlawful_deductions":
        from app.export.claim_deductions import months
        return months(ssot)
    if rid == "unpaid_wages":  # typed as one amount: the last months of the employment
        last = _d((ssot.get("total_employment") or {}).get("last_day"))
        return [(last.year, last.month)] if last else []
    return [tuple(m["month"]) for m in rr.get("monthly_breakdown") or []
            if m.get("month") and float(m.get("claim_amount") or 0) > 0]


def delay_kind(ssot: dict, rid: str) -> str | None:
    """"wage" / "severance" when the component carries delay compensation that is not
    time-barred on the filing date, else None (interest and linkage only)."""
    start = window_start(ssot)
    if start is None:
        return None
    if rid == SEVERANCE_DELAY:
        last = _d((ssot.get("total_employment") or {}).get("last_day"))
        return "severance" if last and last + timedelta(days=15) >= start else None
    if rid not in WAGE_DELAY_RIGHTS:
        return None
    return "wage" if any(delayed_from(m) >= start for m in _months(ssot, rid)) else None
