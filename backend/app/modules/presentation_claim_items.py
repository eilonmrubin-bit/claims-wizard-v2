"""The claim components the calculation does not compute (layer 8, presentation/SKILL.md
"רכיבים שאינם מחושבים"): unpaid wages, prior notice, unlawful dismissal, §26 and the notice law.

Each is included by the form's facts and its amount is the one typed, else the default the user
set. The rules (user's decisions, 10.12-12.12.2026, kept as they were in the claim export):
- §26 (Wage Protection Law §26א) when there were no payslips or fictitious ones; the notice law
  when no notice was given to the employee (or the contract is in Hebrew only). Default 5,000 /
  15,000; §26 at most 5,000 per payslip (a month of work), the notice law at most 15,000.
- Prior notice and unlawful dismissal only when fired: notice without notice (no_prior_notice),
  unlawful dismissal without a hearing (no_hearing, default 5,000).
- Prior notice not typed: under a year of work, the days of the Prior Notice Law 2001 §3
  (monthly worker) by completed months, × a day's wage (the last monthly salary ÷ 182 × 8.4);
  a year or more, the last monthly salary. After a break of more than six months only the last
  continuous employment counts (user, 24.12.2026; severance continuity gives none for notice,
  ד"מ (ב"ש) 69240-09-25).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from ..ssot import ClaimItems
from ..utils.employment_breaks import split_continuous

MANUAL_IDS = ("unpaid_wages", "prior_notice", "unlawful_dismissal", "section_26", "notice_law")
DEFAULTS = {"section_26": Decimal(5000), "notice_law": Decimal(15000), "unlawful_dismissal": Decimal(5000)}
NOTICE_LAW_CEILING = Decimal(15000)
SECTION_26_PER_PAYSLIP = Decimal(5000)
MONTH_HOURS = Decimal(182)
DAY_HOURS = Decimal("8.4")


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


def notice_days(months_decimal: Decimal) -> Decimal | None:
    """Prior Notice Law 2001 §3 (monthly worker), by completed months; None from a year on."""
    m = int(months_decimal + Decimal("1e-9"))
    if m >= 12:
        return None
    return Decimal(m) if m <= 6 else Decimal(6) + Decimal("2.5") * (m - 6)


def notice_months(periods: list, total_employment) -> Decimal:
    """The months of work the notice is counted by: the employment since the last break of more
    than six months, else all of it (employed days ÷ 30, as total_employment counts them)."""
    groups = split_continuous([p for p in periods or [] if p.start and p.end])
    if len(groups) > 1:
        days = {date.fromordinal(n) for p in groups[-1] for n in range(p.start.toordinal(), p.end.toordinal() + 1)}
        return Decimal(len(days)) / 30
    return Decimal((total_employment.worked_duration.months_decimal if total_employment else 0) or 0)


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
        return v
    pm = sorted(pmrs or [], key=lambda r: tuple(r.month))
    return Decimal(pm[-1].salary_monthly or 0) if pm else Decimal(0)


def _value(t) -> str:
    return str(getattr(t, "value", t) or "")


def claim_items(inp, total_employment, rights_results, pmrs: list) -> ClaimItems:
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
            out.notice_days = notice_days(notice_months(inp.employment_periods, total_employment))
            out.notice_daily = monthly / MONTH_HOURS * DAY_HOURS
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
