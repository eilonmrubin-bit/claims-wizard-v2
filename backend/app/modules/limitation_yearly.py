"""Limitation of the rights that are counted by year: holidays, recreation and vacation.

Used by apply_limitation (limitation_apply.py; limitation/SKILL.md). Each function also fills the
year's claimed part, for display, on the result it is given (a copy).
"""

from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from ..ssot import RightLimitationResult
from .limitation import employed_days_between, filter_monthly_results, filter_period_by_window
from .limitation_scope import Scope
from .vacation import apply_used_days


def limit_holidays(holidays, scope: Scope, employment_periods, pmrs) -> RightLimitationResult:
    """Each holiday by its date; the election day whole when he worked in the year inside the window."""
    claimable_dur, excluded_dur = scope.durations()

    # full_amount is ALWAYS grand_total_claim (before limitation)
    full_amount = holidays.grand_total_claim

    # Filter holidays by date - each holiday is either in or out of the window
    claimable_amount = Decimal("0")

    for year_result in holidays.per_year:
        year_claimable_before = claimable_amount
        # Check individual holidays
        for holiday in year_result.holidays:
            if holiday.claim_amount and holiday.gregorian_date:
                # Holiday is claimable if its date is within the limitation window
                if scope.window_start <= holiday.gregorian_date <= scope.filing_date:
                    claimable_amount += holiday.claim_amount

        # "Election day" (יום בחירה) has no specific date.
        # Claimable if any part of the year overlaps with the limitation window.
        if year_result.election_day_entitled and year_result.election_day_value:
            # Check if any part of this year is within the limitation window
            year_start = date(year_result.year, 1, 1)
            year_end = date(year_result.year, 12, 31)
            if year_start <= scope.filing_date and year_end >= scope.window_start:
                # The choice day could be taken until the end of the year, so it is claimed whole
                # when he worked in that year inside the window (user decision 25.12.2026)
                employed_in_year = 0
                employed_in_window = 0
                for ep in employment_periods:
                    a_ = max(year_start, ep.start)
                    b_ = min(year_end, ep.end)
                    if b_ < a_:
                        continue
                    employed_in_year += (b_ - a_).days + 1
                    w_a = max(a_, scope.window_start)
                    w_b = min(b_, scope.filing_date)
                    if w_b >= w_a:
                        employed_in_window += (w_b - w_a).days + 1
                # Value: the highest daily salary among the months of the year that
                # are inside the window (limitation/SKILL.md edge case 10).
                day_value = year_result.election_day_value
                if employed_in_window < employed_in_year:
                    in_window = [
                        pmr.salary_daily for pmr in pmrs
                        if pmr.month[0] == year_result.year
                        and date(pmr.month[0], pmr.month[1], monthrange(*pmr.month)[1]) >= scope.window_start
                    ]
                    if in_window:
                        day_value = max(in_window)
                year_result.election_day_claimed = employed_in_window > 0
                if employed_in_window > 0:
                    claimable_amount += day_value
        # Temporary worker's monthly pay instead of holidays (agriculture /
        # gardening): monthly, like pension
        if year_result.temp_pay_months:
            temp_claimable, _, _ = filter_monthly_results(
                {t.month: t.amount for t in year_result.temp_pay_months},
                scope.wage_start, scope.filing_date,
                employed_ranges=scope.employed_ranges,
            )
            claimable_amount += temp_claimable
        # Display only: the year's claimed part (the same sum, per year)
        year_result.claimable_claim = claimable_amount - year_claimable_before

    excluded_amount = full_amount - claimable_amount

    return RightLimitationResult(
        limitation_type_id="general",
        full_amount=full_amount,
        claimable_amount=claimable_amount,
        excluded_amount=excluded_amount,
        claimable_duration=claimable_dur,
        excluded_duration=excluded_dur,
    )


def limit_recreation(recreation, scope: Scope) -> RightLimitationResult:
    """General limitation, by the date the year's recreation was due (recreation/SKILL.md §Payment
    Date): a year due inside the window is claimed whole, one due before it is time-barred. Paid by
    the month (cleaning, hourly wage): the year's months from the window's boundary month."""
    full_amount = recreation.grand_total_value

    claimable_amount = Decimal("0")
    for year_data in recreation.years:
        if not year_data.year_end:
            continue
        year_start = year_data.year_start or year_data.year_end
        due = year_data.payment_due
        if due is None:
            claim_start = scope.wage_start
        else:
            claim_start = year_start if due >= scope.window_start else year_data.year_end + timedelta(days=1)
        filtered = filter_period_by_window(
            year_start, year_data.year_end, year_data.entitled_value,
            claim_start, scope.filing_date, scope.employed_ranges,
        )
        claimable_amount += filtered.claimable_amount
        # Display only: the year's claimed part
        year_data.claimable_fraction = filtered.fraction
        year_data.claimable_value = filtered.claimable_amount
    # Agriculture/gardening temporary months: monthly, like holidays' temp pay
    if recreation.temp_pay_months:
        temp_claimable, _, _ = filter_monthly_results(
            {t.month: t.amount for t in recreation.temp_pay_months},
            scope.wage_start, scope.filing_date,
            employed_ranges=scope.employed_ranges,
        )
        claimable_amount += temp_claimable

    excluded_amount = full_amount - claimable_amount

    claimable_dur, excluded_dur = scope.durations()
    return RightLimitationResult(
        limitation_type_id="general",
        full_amount=full_amount,
        claimable_amount=claimable_amount,
        excluded_amount=excluded_amount,
        claimable_duration=claimable_dur,
        excluded_duration=excluded_dur,
    )


def limit_vacation(vac, scope: Scope, effective_vac_window_start: date, used_total: Decimal | None,
                   used_order: str) -> RightLimitationResult:
    """The vacation window: 3 years + the year employment ended."""
    for year_data in vac.years:
        if not year_data.year_end or not year_data.year_start:
            year_data.claimable_fraction = None
            continue
        year_start_d = year_data.year_start if isinstance(year_data.year_start, date) else date.fromisoformat(str(year_data.year_start))
        year_end_d = year_data.year_end if isinstance(year_data.year_end, date) else date.fromisoformat(str(year_data.year_end))

        # Year is completely outside the window (excluded)
        if year_end_d < effective_vac_window_start:
            year_data.claimable_fraction = Decimal("0")
        # Year is completely inside the window
        elif year_start_d >= effective_vac_window_start:
            year_data.claimable_fraction = Decimal("1")
        # Year is split by the limitation boundary - proportional fraction
        else:
            total_days = employed_days_between(year_start_d, year_end_d, scope.employed_ranges)
            claimable_days = employed_days_between(effective_vac_window_start, year_end_d, scope.employed_ranges)
            if total_days == 0:
                total_days = (year_end_d - year_start_d).days + 1
                claimable_days = (year_end_d - effective_vac_window_start).days + 1
            year_data.claimable_fraction = Decimal(claimable_days) / Decimal(total_days)

    # Optional used-days deduction (vacation/SKILL.md §Used Days) — also fills
    # per-year net/claimable values and claimable_total_days
    apply_used_days(vac, used_total, used_order)

    # Amount claimed before limitation = net of used days (gross when off)
    full_amount = vac.grand_total_net_value
    claimable_amount = sum((y.claimable_value for y in vac.years), Decimal("0"))
    excluded_amount = full_amount - claimable_amount

    # From the vacation window (3 years + the year employment ended), not the general one
    claimable_dur, excluded_dur = scope.durations(effective_vac_window_start)

    return RightLimitationResult(
        limitation_type_id="vacation",
        full_amount=full_amount,
        claimable_amount=claimable_amount,
        excluded_amount=excluded_amount,
        claimable_duration=claimable_dur,
        excluded_duration=excluded_dur,
    )
