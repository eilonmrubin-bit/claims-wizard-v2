"""Severance pay (פיצויי פיטורין) calculation module.

Calculates severance pay entitlement based on Israeli labor law.
Supports three computation paths based on termination reason and Section 14 status.

See docs/skills/severance/SKILL.md for complete documentation.
"""

import calendar
import json
import logging
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.utils.ot_pay import full_ot_and_rest_monthly_pay
from app.utils.pmr_weights import compute_pmr_weights

# Fired after this many months → the §3 presumption completes the first year
SECTION_3_MONTHS = Decimal("11")
from app.ssot import (
    TerminationReason,
    SeverancePath,
    Section14Status,
    SeveranceLimitationType,
    LastSalaryMethod,
    SeveranceData,
    LastSalaryInfo,
    LastSalaryPMRUsed,
    SeveranceMonthlyDetail,
    SeverancePeriodSummary,
    FullSeveranceData,
    RequiredContributionsData,
    OTAdditionData,
    OTAdditionMonthlyDetail,
    RecreationAdditionData,
    RecreationAdditionMonthlyDetail,
    Section14Comparison,
    SeveranceMonthlyBreakdown,
    PeriodMonthRecord,
    MonthAggregate,
    EffectivePeriod,
    Shift,
)


logger = logging.getLogger(__name__)


@dataclass
class IndustryConfig:
    """Industry configuration for severance calculation."""
    name: str
    severance_rate: Decimal
    contribution_rate: Decimal
    ot_addition: bool
    recreation_addition: bool
    min_months: int
    ot_addition_rate: Decimal | None = None
    recreation_addition_rate: Decimal | None = None


def load_industry_config(settings_path: Path | None = None) -> dict[str, IndustryConfig]:
    """Load industry configurations from settings.json."""
    if settings_path is None:
        settings_path = Path(__file__).parent.parent.parent / "settings.json"

    with open(settings_path, "r", encoding="utf-8") as f:
        settings = json.load(f)

    severance_config = settings.get("severance_config", {})
    industries = severance_config.get("industries", {})

    result = {}
    for industry_id, config in industries.items():
        result[industry_id] = IndustryConfig(
            name=config.get("name", industry_id),
            severance_rate=Decimal(str(config.get("severance_rate", "0.08333"))),
            contribution_rate=Decimal(str(config.get("contribution_rate", "0.06"))),
            ot_addition=config.get("ot_addition", False),
            recreation_addition=config.get("recreation_addition", False),
            min_months=config.get("min_months", 12),
            ot_addition_rate=Decimal(str(config.get("ot_addition_rate", "0.06")))
            if config.get("ot_addition") else None,
            recreation_addition_rate=Decimal(str(config.get("recreation_addition_rate", "0.08333")))
            if config.get("recreation_addition") else None,
        )

    # Add default general config if not present
    if "general" not in result:
        result["general"] = IndustryConfig(
            name="כללי",
            severance_rate=Decimal("0.08333"),
            contribution_rate=Decimal("0.06"),
            ot_addition=False,
            recreation_addition=False,
            min_months=12,
        )

    return result


def _get_calendar_days_in_month(year: int, month: int) -> int:
    """Get the number of days in a month."""
    return calendar.monthrange(year, month)[1]


def _compute_partial_fraction(
    month: tuple[int, int],
    effective_periods: list[EffectivePeriod],
    effective_period_id: str,
) -> tuple[int, int, Decimal]:
    """Compute partial fraction for a month based on employment.

    Returns:
        Tuple of (calendar_days_employed, total_calendar_days, partial_fraction)
    """
    year, mon = month
    total_days = _get_calendar_days_in_month(year, mon)
    month_start = date(year, mon, 1)
    month_end = date(year, mon, total_days)

    # Find the effective period
    ep = None
    for period in effective_periods:
        if period.id == effective_period_id:
            ep = period
            break

    if ep is None:
        return 0, total_days, Decimal("0")

    # Calculate days employed in this month
    employed_start = max(month_start, ep.start)
    employed_end = min(month_end, ep.end)

    if employed_start > employed_end:
        return 0, total_days, Decimal("0")

    days_employed = (employed_end - employed_start).days + 1
    fraction = Decimal(days_employed) / Decimal(total_days)

    return days_employed, total_days, fraction


def _month_fully_employed(month: tuple[int, int], effective_periods: list[EffectivePeriod]) -> bool:
    """True if employment covers every day of the calendar month.

    A month is partial only when employment started or ended inside it (or a gap falls in
    it). A mid-month change of salary or pattern splits the month into several effective
    periods, but the month is still a full month of employment (severance/SKILL.md).
    """
    year, mon = month
    total_days = _get_calendar_days_in_month(year, mon)
    month_start = date(year, mon, 1)
    month_end = date(year, mon, total_days)
    covered: set[int] = set()
    for ep in effective_periods:
        a = max(month_start, ep.start)
        b = min(month_end, ep.end)
        if a <= b:
            covered.update(range(a.day, b.day + 1))
    return len(covered) == total_days


def _determine_last_salary(
    period_month_records: list[PeriodMonthRecord],
    effective_periods: list[EffectivePeriod],
    pmr_weights: dict[tuple[str, tuple[int, int]], Decimal] | None = None,
) -> LastSalaryInfo:
    """Determine the last salary.

    Rule (severance/SKILL.md §Last Salary Determination):
    1. One data point per calendar month of the last 12: a month split by a mid-month
       change counts once, its salary = the PMRs' salary_monthly weighted by their share
       of the month (user decision 10.12.2026: each part of the month counts proportionally).
    2. Keep full months only (employment covers the whole month); none → all months.
    3. Salary did NOT change across them → the last month's salary.
    4. Salary DID change → simple average of the monthly salaries.
    """
    if not period_month_records:
        return LastSalaryInfo()

    # Monthly salary: weighted PMR salaries (a single PMR has weight 1)
    month_salary: dict[tuple[int, int], Decimal] = {}
    for pmr in period_month_records:
        w = (pmr_weights or {}).get((pmr.effective_period_id, pmr.month), Decimal("1"))
        month_salary[pmr.month] = month_salary.get(pmr.month, Decimal("0")) + pmr.salary_monthly * w

    months_desc = sorted(month_salary, reverse=True)
    last_year, last_mon = months_desc[0]

    # Calculate 12 months ago (start of the 12-month window)
    target_mon = last_mon - 11
    if target_mon <= 0:
        twelve_months_ago = (last_year - 1, target_mon + 12)
    else:
        twelve_months_ago = (last_year, target_mon)

    recent = [m for m in months_desc if m >= twelve_months_ago]
    full = [m for m in recent if _month_fully_employed(m, effective_periods)]
    working = full if full else recent

    pmrs_used = [LastSalaryPMRUsed(month=m, salary_monthly=month_salary[m]) for m in working]

    # Weighted sums can differ from the input by a rounding residue: compare to the agora
    distinct = {month_salary[m].quantize(Decimal("0.01")) for m in working}

    if len(distinct) == 1:
        return LastSalaryInfo(
            last_salary=month_salary[working[0]],
            method=LastSalaryMethod.LAST_FULL_PMR,
            salary_changed_in_last_year=False,
            pmrs_used=pmrs_used,
        )
    avg_salary = sum((month_salary[m] for m in working), Decimal("0")) / len(working)
    return LastSalaryInfo(
        last_salary=avg_salary,
        method=LastSalaryMethod.AVG_12_MONTHS,
        salary_changed_in_last_year=True,
        pmrs_used=pmrs_used,
    )


def _compute_full_ot_monthly_pay(
    shifts: list[Shift],
    month: tuple[int, int],
) -> Decimal:
    """Full OT and rest-day pay of the month for the cleaning industry (utils/ot_pay.py)."""
    return full_ot_and_rest_monthly_pay(shifts, month)


def compute_severance(
    termination_reason: TerminationReason | None,
    industry: str,
    period_month_records: list[PeriodMonthRecord],
    month_aggregates: list[MonthAggregate],
    effective_periods: list[EffectivePeriod],
    total_employment_months: Decimal,
    actual_deposits: Decimal,
    shifts: list[Shift] | None = None,
    recreation_annual_by_month: dict[tuple[int, int], Decimal] | None = None,
    settings_path: Path | None = None,
    employer_resets: list[date] | None = None,
    eligibility=None,
) -> SeveranceData:
    """Compute severance pay.

    Args:
        termination_reason: The reason for termination
        industry: The industry ID
        period_month_records: List of period-month records
        month_aggregates: List of month aggregates
        effective_periods: List of effective periods
        total_employment_months: Total months of employment (decimal)
        actual_deposits: Actual deposits made by employer (from deductions_input)
        shifts: List of shifts (for OT calculation in cleaning)
        recreation_annual_by_month: Dict mapping (year, month) to annual recreation value for that month
        settings_path: Optional path to settings.json
        eligibility: PensionEligibility (utils/pension_eligibility.py): the required
            contributions are owed only for the entitled share of each month (SKILL
            §Waiting Period for Required Contributions)

    Returns:
        SeveranceData with complete calculation
    """
    # Load industry config
    industry_configs = load_industry_config(settings_path)
    config = industry_configs.get(industry, industry_configs["general"])

    # Initialize result
    result = SeveranceData(
        termination_reason=termination_reason,
        industry=industry,
        severance_rate=config.severance_rate,
        contribution_rate=config.contribution_rate,
    )
    if eligibility is not None and eligibility.eligible_from == eligibility.waiting_end:
        result.waiting_end = eligibility.waiting_end

    # Set industry-specific rates
    if config.ot_addition:
        result.ot_addition_rate = config.ot_addition_rate
    if config.recreation_addition:
        result.recreation_addition_rate = config.recreation_addition_rate

    # Check eligibility
    if termination_reason is None:
        result.eligible = False
        result.ineligible_reason = "לא צוינה סיבת סיום העסקה"
        return result

    # A break longer than 6 months resets seniority at this employer (user decision
    # 10.12.2026): each continuous employment is a severance period of its own, with its own
    # minimum period and its own last salary; all periods are claimed together.
    resets = sorted(employer_resets or [])

    def group_of(ep_start: date) -> int:
        return sum(1 for r in resets if r <= ep_start)

    ep_group = {ep.id: group_of(ep.start) for ep in effective_periods}
    # Severance Pay Law §3: a worker dismissed shortly before completing a year is presumed
    # dismissed to avoid severance. Fired after 11 months or more = the presumption applies and
    # the minimum year is treated as completed (user decision 17.12.2026, after Nevo).
    def reaches_min(months: Decimal) -> bool:
        if months >= Decimal(config.min_months):
            return True
        return (termination_reason == TerminationReason.FIRED and config.min_months == 12
                and months >= SECTION_3_MONTHS)

    if resets:
        group_days: dict[int, int] = {}
        for ep in effective_periods:
            g = ep_group[ep.id]
            group_days[g] = group_days.get(g, 0) + (ep.end - ep.start).days + 1
        eligible_groups = {g for g, days in group_days.items()
                           if Decimal(days) / Decimal("30") >= Decimal(config.min_months)}
        last = max(group_days)
        if last not in eligible_groups and reaches_min(Decimal(group_days[last]) / Decimal("30")):
            eligible_groups.add(last)
            result.section_3_presumption = True
    else:
        eligible_groups = {0} if reaches_min(total_employment_months) else set()
        result.section_3_presumption = bool(eligible_groups) and total_employment_months < Decimal(config.min_months)

    if not eligible_groups:
        if config.min_months != 12:
            result.eligible = False
            result.ineligible_reason = "לא השלים את תקופת העבודה המינימלית"
            return result
        # Short of the year that statutory severance needs, the general pension order's
        # severance contributions are still owed (from the end of the waiting period, or from
        # the first day for an insured worker / day-one industry): claim them as in PATH C
        # (user decision 20.12.2026; severance/SKILL.md §Waiting Period for Required Contributions).
        result.contributions_only = True
        eligible_groups = set(ep_group.values()) or {0}

    result.eligible = True
    short_groups = set(ep_group.values()) - eligible_groups
    by_order = termination_reason in (TerminationReason.RESIGNED, TerminationReason.OTHER_STOP)
    if short_groups and config.min_months == 12:
        # A continuous employment short of the year gives no statutory severance, but the general
        # pension order's contributions are owed for it too (SKILL §Break, user 24.12.2026)
        if by_order:
            eligible_groups = eligible_groups | short_groups
        else:
            short_ids = {ep.id for ep in effective_periods if ep_group[ep.id] in short_groups}
            short = compute_severance(
                termination_reason=TerminationReason.RESIGNED,
                industry=industry,
                period_month_records=[p for p in period_month_records if p.effective_period_id in short_ids],
                month_aggregates=month_aggregates,
                effective_periods=[ep for ep in effective_periods if ep.id in short_ids],
                total_employment_months=total_employment_months,
                actual_deposits=Decimal("0"),
                settings_path=settings_path,
                employer_resets=employer_resets,
                eligibility=eligibility,
            )
            if short.eligible:
                result.short_period_contributions = short.required_contributions
    if len(eligible_groups) < len(set(ep_group.values())):
        # Drop the continuous employments that did not reach the minimum period
        effective_periods = [ep for ep in effective_periods if ep_group[ep.id] in eligible_groups]
        kept = {ep.id for ep in effective_periods}
        period_month_records = [p for p in period_month_records if p.effective_period_id in kept]
        if shifts:
            shifts = [sh for sh in shifts if sh.effective_period_id in kept]

    # Share of each PMR in its month (several PMRs when something changes mid-month)
    pmr_weights = compute_pmr_weights(period_month_records, month_aggregates)

    # Determine last salary, per continuous employment
    last_salary_by_group: dict[int, LastSalaryInfo] = {}
    for g in sorted(eligible_groups):
        g_eps = [ep for ep in effective_periods if ep_group[ep.id] == g]
        g_ids = {ep.id for ep in g_eps}
        g_pmrs = [p for p in period_month_records if p.effective_period_id in g_ids]
        if g_pmrs:
            last_salary_by_group[g] = _determine_last_salary(g_pmrs, g_eps, pmr_weights)
    # The result shows the last salary of the latest period; each month's salary_used shows its own
    last_salary_info = last_salary_by_group[max(last_salary_by_group)] if last_salary_by_group else LastSalaryInfo()
    result.last_salary_info = last_salary_info

    def last_salary_of(pmr: PeriodMonthRecord) -> Decimal:
        info = last_salary_by_group.get(ep_group.get(pmr.effective_period_id, 0))
        return info.last_salary if info else last_salary_info.last_salary

    # Build month_aggregate lookup
    ma_lookup = {ma.month: ma for ma in month_aggregates}

    # =========================================================================
    # Compute Full Severance
    # =========================================================================

    full_base_total = Decimal("0")
    full_monthly_details = []
    period_subtotals: dict[str, list[SeveranceMonthlyDetail]] = {}

    for pmr in period_month_records:
        month = pmr.month
        ma = ma_lookup.get(month)
        job_scope = ma.job_scope if ma else Decimal("1")

        # Compute partial fraction
        days_employed, total_days, partial_fraction = _compute_partial_fraction(
            month, effective_periods, pmr.effective_period_id
        )

        # month_full_base = last_salary × severance_rate × job_scope
        # (job_scope already reflects partial months naturally)
        amount = (
            last_salary_of(pmr) * config.severance_rate * job_scope
            * pmr_weights[(pmr.effective_period_id, month)]
        )
        full_base_total += amount

        detail = SeveranceMonthlyDetail(
            month=month,
            effective_period_id=pmr.effective_period_id,
            calendar_days_employed=days_employed,
            total_calendar_days=total_days,
            partial_fraction=partial_fraction,
            job_scope=job_scope,
            salary_used=last_salary_of(pmr),
            amount=amount,
        )
        full_monthly_details.append(detail)

        # Group by effective period
        if pmr.effective_period_id not in period_subtotals:
            period_subtotals[pmr.effective_period_id] = []
        period_subtotals[pmr.effective_period_id].append(detail)

    # Build period summaries for full severance
    full_period_summaries = []
    for ep in effective_periods:
        details = period_subtotals.get(ep.id, [])
        if not details:
            continue

        subtotal = sum(d.amount for d in details)
        # months_count = count of calendar months (including partial months)
        months_count = len(details)
        # avg_job_scope = weighted average by calendar_days_employed
        total_days = sum(d.calendar_days_employed for d in details)
        if total_days > 0:
            avg_job_scope = sum(d.job_scope * d.calendar_days_employed for d in details) / Decimal(total_days)
        else:
            avg_job_scope = Decimal("0")

        full_period_summaries.append(SeverancePeriodSummary(
            effective_period_id=ep.id,
            start=ep.start,
            end=ep.end,
            months_count=months_count,
            avg_job_scope=avg_job_scope,
            subtotal=subtotal,
        ))

    # =========================================================================
    # Compute Required Contributions
    # =========================================================================

    req_base_total = Decimal("0")
    req_monthly_details = []
    req_period_subtotals: dict[str, list[SeveranceMonthlyDetail]] = {}

    for pmr in period_month_records:
        month = pmr.month
        ma = ma_lookup.get(month)
        job_scope = ma.job_scope if ma else Decimal("1")

        # Compute partial fraction
        days_employed, total_days, partial_fraction = _compute_partial_fraction(
            month, effective_periods, pmr.effective_period_id
        )

        # month_required_base = salary_monthly × contribution_rate × job_scope
        # Note: uses actual salary_monthly, NOT last_salary
        # (job_scope already reflects partial months naturally)
        insured = pmr.salary_monthly * job_scope
        ceiling = eligibility.wage_ceiling(month) if eligibility is not None else None
        capped = ceiling is not None and insured > ceiling
        if capped:
            insured = ceiling  # general pension order: up to the average wage in the economy
        amount = insured * config.contribution_rate * pmr_weights[(pmr.effective_period_id, month)]
        if eligibility is not None:
            amount *= eligibility.fraction(month)
        req_base_total += amount

        detail = SeveranceMonthlyDetail(
            month=month,
            effective_period_id=pmr.effective_period_id,
            calendar_days_employed=days_employed,
            total_calendar_days=total_days,
            partial_fraction=partial_fraction,
            job_scope=job_scope,
            salary_used=pmr.salary_monthly,  # Actual salary
            wage_ceiling=ceiling if capped else None,
            amount=amount,
        )
        req_monthly_details.append(detail)

        # Group by effective period
        if pmr.effective_period_id not in req_period_subtotals:
            req_period_subtotals[pmr.effective_period_id] = []
        req_period_subtotals[pmr.effective_period_id].append(detail)

    # Build period summaries for required contributions
    req_period_summaries = []
    for ep in effective_periods:
        details = req_period_subtotals.get(ep.id, [])
        if not details:
            continue

        subtotal = sum(d.amount for d in details)
        # months_count = count of calendar months (including partial months)
        months_count = len(details)
        # avg_job_scope = weighted average by calendar_days_employed
        total_days = sum(d.calendar_days_employed for d in details)
        if total_days > 0:
            avg_job_scope = sum(d.job_scope * d.calendar_days_employed for d in details) / Decimal(total_days)
        else:
            avg_job_scope = Decimal("0")
        # avg_salary = weighted average by calendar_days_employed
        if total_days > 0:
            avg_salary = sum(d.salary_used * d.calendar_days_employed for d in details) / Decimal(total_days)
        else:
            avg_salary = Decimal("0")

        req_period_summaries.append(SeverancePeriodSummary(
            effective_period_id=ep.id,
            start=ep.start,
            end=ep.end,
            months_count=months_count,
            avg_job_scope=avg_job_scope,
            avg_salary_monthly=avg_salary,
            subtotal=subtotal,
        ))

    # =========================================================================
    # Cleaning Industry Additions (OT + Recreation)
    # =========================================================================

    ot_total = Decimal("0")
    recreation_total = Decimal("0")
    ot_addition_data = None
    recreation_addition_data = None

    if config.ot_addition and shifts:
        ot_monthly_details = []
        for pmr in period_month_records:
            month = pmr.month
            ma = ma_lookup.get(month)
            job_scope = ma.job_scope if ma else Decimal("1")

            full_ot_pay = _compute_full_ot_monthly_pay(shifts, month)
            # Month-level OT pay: split across the month's PMRs by hours weight
            amount = (
                full_ot_pay * config.ot_addition_rate * job_scope
                * pmr_weights[(pmr.effective_period_id, month)]
            )
            ot_total += amount

            ot_monthly_details.append(OTAdditionMonthlyDetail(
                month=month,
                effective_period_id=pmr.effective_period_id,
                full_ot_monthly_pay=full_ot_pay,
                job_scope=job_scope,
                amount=amount,
            ))

        ot_addition_data = OTAdditionData(
            rate=config.ot_addition_rate,
            total=ot_total,
            monthly_detail=ot_monthly_details,
        )

    if config.recreation_addition:
        rec_monthly_details = []
        recreation_pending = recreation_annual_by_month is None

        for pmr in period_month_records:
            month = pmr.month
            ma = ma_lookup.get(month)
            job_scope = ma.job_scope if ma else Decimal("1")

            # Compute partial fraction (for display only)
            days_employed, _, partial_fraction = _compute_partial_fraction(
                month, effective_periods, pmr.effective_period_id
            )

            # Look up annual recreation value for this specific month
            annual_value = (recreation_annual_by_month or {}).get(month, Decimal("0"))
            monthly_value = annual_value / Decimal("12")
            # Use job_scope instead of partial_fraction (job_scope already reflects partial months)
            amount = (
                monthly_value * config.recreation_addition_rate * job_scope
                * pmr_weights[(pmr.effective_period_id, month)]
            )

            if not recreation_pending:
                recreation_total += amount

            rec_monthly_details.append(RecreationAdditionMonthlyDetail(
                month=month,
                annual_recreation_value=annual_value,
                monthly_value=monthly_value,
                partial_fraction=partial_fraction,
                amount=amount if not recreation_pending else Decimal("0"),
            ))

        recreation_addition_data = RecreationAdditionData(
            rate=config.recreation_addition_rate,
            total=recreation_total,
            recreation_pending=recreation_pending,
            monthly_detail=rec_monthly_details,
        )

    # =========================================================================
    # Build Full Severance and Required Contributions Results
    # =========================================================================

    full_severance = FullSeveranceData(
        base_total=full_base_total,
        ot_total=ot_total,
        recreation_total=recreation_total,
        recreation_pending=recreation_addition_data.recreation_pending if recreation_addition_data else False,
        grand_total=full_base_total + ot_total + recreation_total,
        base_monthly_detail=full_monthly_details,
        period_summaries=full_period_summaries,
    )

    required_contributions = RequiredContributionsData(
        base_total=req_base_total,
        ot_total=ot_total,  # Same as full severance
        recreation_total=recreation_total,  # Same as full severance
        grand_total=req_base_total + ot_total + recreation_total,
        base_monthly_detail=req_monthly_details,
        period_summaries=req_period_summaries,
    )

    result.full_severance = full_severance
    result.required_contributions = required_contributions
    result.ot_addition = ot_addition_data
    result.recreation_addition = recreation_addition_data

    # =========================================================================
    # Path Determination
    # =========================================================================

    if result.contributions_only and required_contributions.grand_total <= 0:
        # Not even past the pension waiting period: nothing is owed
        result.eligible = False
        result.contributions_only = False
        result.ineligible_reason = "לא השלים את תקופת העבודה המינימלית"
        return result

    if result.contributions_only or by_order:
        # PATH C - Required contributions shortfall
        result.path = SeverancePath.CONTRIBUTIONS
        result.section_14_status = None
        result.limitation_type = SeveranceLimitationType.GENERAL
        result.claim_before_deductions = required_contributions.grand_total
        result.deduction_override = None  # Normal deduction
    else:
        # Fired or resigned_as_fired - check Section 14
        short_total = (result.short_period_contributions.grand_total
                       if result.short_period_contributions else Decimal("0"))
        required_total = required_contributions.grand_total + short_total
        s14_difference = actual_deposits - required_total

        result.section_14_comparison = Section14Comparison(
            actual_deposits=actual_deposits,
            required_contributions_total=required_total,
            difference=s14_difference,
            status=Section14Status.HOLDS if s14_difference >= 0 else Section14Status.FALLS,
        )

        if s14_difference >= 0:
            # PATH A - Section 14 holds
            result.path = SeverancePath.SECTION_14_HOLDS
            result.section_14_status = Section14Status.HOLDS
            result.limitation_type = SeveranceLimitationType.NONE
            # Never negative: when the last salary is lower than the salaries the
            # contributions were based on, the top-up is 0 (user decision 10.12.2026)
            result.claim_before_deductions = max(
                Decimal("0"),
                full_severance.grand_total - required_contributions.grand_total,
            )
            result.deduction_override = Decimal("0")  # Fund belongs to worker
            result.short_period_contributions = None  # deposited in full: nothing more is owed for them
        else:
            # PATH B - Section 14 falls
            result.path = SeverancePath.SECTION_14_FALLS
            result.section_14_status = Section14Status.FALLS
            result.limitation_type = SeveranceLimitationType.NONE
            result.claim_before_deductions = full_severance.grand_total + short_total
            result.deduction_override = None  # Normal deduction

    result.total_claim = result.claim_before_deductions

    # =========================================================================
    # Monthly Breakdown (for limitation module)
    # =========================================================================

    # For PATH A, keep monthly breakdown even if claim is 0
    # Cleaning additions belong to the month's claim (paths B and C), so that
    # limitation keeps them for months inside the window. Both addition loops
    # above iterate period_month_records in order, so index i matches.
    ot_by_index = (
        [d.amount for d in ot_addition_data.monthly_detail] if ot_addition_data else None
    )
    rec_by_index = (
        [d.amount for d in recreation_addition_data.monthly_detail]
        if recreation_addition_data else None
    )

    monthly_breakdown = []
    for i, pmr in enumerate(period_month_records):
        month = pmr.month

        # Find the corresponding detail
        full_detail = next(
            (d for d in full_monthly_details if d.month == month and d.effective_period_id == pmr.effective_period_id),
            None
        )
        req_detail = next(
            (d for d in req_monthly_details if d.month == month and d.effective_period_id == pmr.effective_period_id),
            None
        )

        if result.path == SeverancePath.SECTION_14_HOLDS:
            # PATH A: claim = full - required per month
            full_amt = full_detail.amount if full_detail else Decimal("0")
            req_amt = req_detail.amount if req_detail else Decimal("0")
            claim_amount = full_amt - req_amt
        elif result.path == SeverancePath.SECTION_14_FALLS:
            # PATH B: claim = full per month
            claim_amount = full_detail.amount if full_detail else Decimal("0")
        else:
            # PATH C: claim = required per month
            claim_amount = req_detail.amount if req_detail else Decimal("0")

        if result.path != SeverancePath.SECTION_14_HOLDS:
            # In path A the additions appear in both full and required and cancel out
            if ot_by_index is not None:
                claim_amount += ot_by_index[i]
            if rec_by_index is not None:
                claim_amount += rec_by_index[i]

        monthly_breakdown.append(SeveranceMonthlyBreakdown(
            month=month,
            claim_amount=claim_amount,
        ))

    result.monthly_breakdown = monthly_breakdown

    return result
