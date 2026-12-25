"""The claim components the calculation does not compute (layer 8, presentation/SKILL.md
"רכיבים שאינם מחושבים"): unpaid wages, prior notice, unlawful dismissal, §26 and the notice law.

Each is included by the form's facts and its amount is the one typed, else the default the user
set. The rules (user's decisions, 10.12-12.12.2026, kept as they were in the claim export):
- §26 (Wage Protection Law §26א) when there were no payslips or fictitious ones; the notice law
  when no notice was given to the employee (or the contract is in Hebrew only). Default 5,000 /
  15,000; §26 at most 5,000 per payslip (a month of work), the notice law at most 15,000.
- Prior notice and unlawful dismissal only when fired: notice without notice (no_prior_notice),
  unlawful dismissal without a hearing (no_hearing, default 5,000).
- Prior notice not typed: the days of the Prior Notice Law 2001 by the months of work, a part of
  a month as its part (user, 25.12.2026, ע"ע (ארצי) 420/06 קוגן), and by the kind of wage at the end of the work: §3 for a worker paid by
  the month ("עובד במשכורת"), §4 for an hourly / daily / per-shift worker ("עובד בשכר"). The days
  × a day's wage (the last monthly salary ÷ 182 × 8.4), never more than the monthly salary; when
  the law gives a month, the last monthly salary.
  After a break of more than six months only the last continuous employment counts (user,
  24.12.2026; severance continuity gives none for notice, ד"מ (ב"ש) 69240-09-25).
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from ..ssot import ClaimItems
from ..utils.employment_breaks import add_months, split_continuous

MANUAL_IDS = ("unpaid_wages", "prior_notice", "unlawful_dismissal", "section_26", "notice_law")
DEFAULTS = {"section_26": Decimal(5000), "notice_law": Decimal(15000), "unlawful_dismissal": Decimal(5000)}
NOTICE_LAW_CEILING = Decimal(15000)
SECTION_26_PER_PAYSLIP = Decimal(5000)
MONTH_HOURS = Decimal(182)
DAY_HOURS = Decimal("8.4")
CALENDAR_MONTH_DAYS = Decimal(30)  # §4 days are calendar days: a day = 1/30 of the monthly wage


def payslip_months(periods: list) -> int:
    """Calendar months touched by the employment periods: one payslip per month."""
    months: set[tuple[int, int]] = set()
    for p in periods or []:
        a, b = p.start, p.end
        if not isinstance(a, date) or not isinstance(b, date):
            continue
        y, m = a.year, a.month
        while (y, m) <= (b.year, b.month):
            months.add((y, m))
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return len(months)


def notice_days(months_decimal: Decimal, monthly_paid: bool = True) -> Decimal | None:
    """The days of prior notice by the months of work; None when the law gives a month.

    Prior Notice Law 2001. §3, a worker paid by the month ("עובד במשכורת"): a day per month in
    the first 6 months, then 6 days + 2.5 per month, a month after one year. §4, any other worker
    ("עובד בשכר", Severance Pay Law §12: the main pay is not on a monthly basis): a day per month
    in the first year; 14 days + a day per two months of the second year; 21 days + a day per two
    months of the third year; a month after three years (בר"ע (ארצי) 33485-07-11 אורזך: 2 years
    and 5 months = 23 days).
    A part of a month gives its part of the month's days (ע"ע (ארצי) 420/06 קוגן). The pairs of
    months of §4 are completed ones (אורזך), and work of less than a month gives nothing."""
    whole = int(months_decimal + Decimal("1e-9"))
    m = Decimal(whole) if abs(months_decimal - whole) < Decimal("1e-9") else months_decimal
    if m < 1:
        return Decimal(0)
    if monthly_paid:
        if m >= 12:
            return None
        return m if m <= 6 else Decimal(6) + Decimal("2.5") * (m - 6)
    if m >= 36:
        return None
    if m < 12:
        return m
    return Decimal(14 + (whole - 12) // 2) if m < 24 else Decimal(21 + (whole - 24) // 2)


def paid_by_month(salary_tiers: list) -> bool:
    """True when the wage at the end of the work was a monthly one ("עובד במשכורת")."""
    tiers = [t for t in salary_tiers or [] if isinstance(getattr(t, "end", None), date)]
    if not tiers:
        return True
    return _value(max(tiers, key=lambda t: t.end).type) == "monthly"


def _calendar_months(start: date, end: date) -> Decimal:
    """Whole calendar months from start to end (both included), and the part of the last one."""
    after, whole = end + timedelta(days=1), 0
    while add_months(start, whole + 1) <= after:
        whole += 1
    last = add_months(start, whole)
    return whole + Decimal((after - last).days) / (add_months(start, whole + 1) - last).days


def notice_months(periods: list) -> Decimal:
    """The months of work the notice is counted by: the employment since the last break of more
    than six months, without the breaks."""
    groups = split_continuous([p for p in periods or [] if p.start and p.end])
    runs: list[list[date]] = []
    for p in groups[-1] if groups else []:
        if runs and p.start <= runs[-1][1] + timedelta(days=1):
            runs[-1][1] = max(runs[-1][1], p.end)
        else:
            runs.append([p.start, p.end])
    return sum((_calendar_months(a, b) for a, b in runs), Decimal(0))


def last_monthly_salary(rights_results, pmrs: list) -> Decimal:
    """The last monthly salary (gross): the severance module's, else the last month's. Severance
    leaves out a last employment short of a year (after a long break): then the last month's."""
    sv = getattr(rights_results, "severance", None)
    v = Decimal(getattr(getattr(sv, "last_salary_info", None), "last_salary", 0) or 0) if sv else Decimal(0)
    short = getattr(sv, "short_period_contributions", None)
    full = getattr(sv, "full_severance", None)
    left_out = bool(short and full and full.period_summaries and
                    max(x.end for x in short.period_summaries) > max(x.end for x in full.period_summaries))
    if v > 0 and not left_out:
        # the notice is paid by the wage itself, without the order's supplements
        last = sv.last_salary_info.pmrs_used[0] if sv.last_salary_info.pmrs_used else None
        return last.salary_alone if last else v
    pm = sorted(pmrs or [], key=lambda r: tuple(r.month))
    return Decimal(pm[-1].salary_monthly or 0) if pm else Decimal(0)


def _value(t) -> str:
    return str(getattr(t, "value", t) or "")


def claim_items(inp, rights_results, pmrs: list) -> ClaimItems:
    cd = inp.claim_document
    out = ClaimItems()
    for k, v in (cd.manual_items or {}).items():
        try:
            amount = Decimal(str(v))
        except (ArithmeticError, ValueError, TypeError):
            continue
        if k in MANUAL_IDS and v and amount > 0:
            out.amounts[k] = amount
            out.typed.append(k)
    hebrew_only = cd.contract_hebrew_only is True
    for key, on in (("section_26", cd.payslips in ("none", "fictitious")),
                    ("notice_law", cd.no_employment_notice is True or hebrew_only)):
        if on:
            out.amounts.setdefault(key, DEFAULTS[key])
        else:
            out.amounts.pop(key, None)
    if "notice_law" in out.amounts:
        out.amounts["notice_law"] = min(out.amounts["notice_law"], NOTICE_LAW_CEILING)
    if "section_26" in out.amounts:
        cap = SECTION_26_PER_PAYSLIP * max(1, payslip_months(inp.employment_periods))
        out.amounts["section_26"] = min(out.amounts["section_26"], cap)
    out.notice_law_full = out.amounts.get("notice_law") == NOTICE_LAW_CEILING
    fired = _value(inp.termination_reason) == "fired"
    if fired and cd.no_prior_notice is not False:
        monthly = last_monthly_salary(rights_results, pmrs)
        if "prior_notice" not in out.typed and monthly > 0:
            months = notice_months(inp.employment_periods)
            out.notice_monthly_paid = paid_by_month(inp.salary_tiers)
            out.notice_days = notice_days(months, out.notice_monthly_paid)
            out.notice_daily = (monthly / MONTH_HOURS * DAY_HOURS if out.notice_monthly_paid
                                else monthly / CALENDAR_MONTH_DAYS)
            out.amounts["prior_notice"] = monthly if out.notice_days is None else out.notice_days * out.notice_daily
            if out.notice_days == 0:  # under a month of work the law gives no day of notice
                out.amounts.pop("prior_notice")
    else:
        out.amounts.pop("prior_notice", None)
    if fired and cd.no_hearing is not False:
        out.amounts.setdefault("unlawful_dismissal", DEFAULTS["unlawful_dismissal"])
    else:
        out.amounts.pop("unlawful_dismissal", None)
    return out
