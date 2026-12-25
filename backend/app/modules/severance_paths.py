"""The last step of the severance module: which path the claim takes and what is claimed in each
month (docs/skills/severance/SKILL.md §Path Determination, §Section 14 by Deposit Periods)."""

from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from decimal import Decimal

from app.ssot import (
    EffectivePeriod, RequiredContributionsData, Section14Comparison, Section14Status, SeveranceData,
    SeveranceLimitationType, SeveranceMonthlyBreakdown, SeverancePath,
)
from app.utils.pension_eligibility import PensionEligibility

ZERO, ONE, CENT = Decimal("0"), Decimal("1"), Decimal("0.01")
Key = tuple[str, tuple[int, int]]  # (effective_period_id, month)


@dataclass
class DepositPeriods:
    """The periods in which the employer deposited severance contributions. Empty = not entered."""
    ranges: list[tuple[date, date]] = field(default_factory=list)
    effective_periods: dict[str, EffectivePeriod] = field(default_factory=dict)
    duty_from: date | None = None  # the order's duty starts on this day (waiting period, minimum age)

    def share(self, key: Key) -> Decimal:
        """The part of the month's employed days (in its effective period) that was deposited for."""
        ep_id, (year, month) = key
        ep = self.effective_periods[ep_id]
        first, last = self._month(year, month)
        return self._covered(max(first, ep.start), min(last, ep.end))

    def duty_share(self, key: Key) -> Decimal:
        """The part of a required contribution that was deposited for. In the month in which the duty starts
        the contribution is already only for the days from that day on, so only they are counted."""
        ep_id, (year, month) = key
        ep = self.effective_periods[ep_id]
        first, last = self._month(year, month)
        if self.duty_from is None or not first < self.duty_from <= last:
            return self.share(key)
        if ep.end < self.duty_from:  # the wage changed before that day: the month's share is spread on both
            return self._covered(self.duty_from, last)
        return self._covered(max(self.duty_from, ep.start), min(last, ep.end))

    @staticmethod
    def _month(year: int, month: int) -> tuple[date, date]:
        return date(year, month, 1), date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)

    def _covered(self, first: date, last: date) -> Decimal:
        days = (last - first).days + 1
        covered = {first + timedelta(days=i) for i in range(max(days, 0))
                   if any(a <= first + timedelta(days=i) <= b for a, b in self.ranges)}
        return Decimal(len(covered)) / Decimal(days) if days > 0 else ZERO


def _key(detail) -> Key:
    return detail.effective_period_id, tuple(detail.month)


def _undeposited(short: RequiredContributionsData, periods: DepositPeriods) -> RequiredContributionsData | None:
    """The contributions of the short employments for the months that were not deposited for."""
    details = [replace(d, amount=d.amount * (ONE - periods.duty_share(_key(d)))) for d in short.base_monthly_detail]
    total = sum((d.amount for d in details), ZERO)
    if total <= 0:
        return None
    summaries = [replace(s, subtotal=sum((d.amount for d in details if d.effective_period_id == s.effective_period_id), ZERO))
                 for s in short.period_summaries]
    return replace(short, base_total=total, grand_total=total, base_monthly_detail=details, period_summaries=summaries)


def _before(day: date, periods: DepositPeriods) -> DepositPeriods:
    """The part of the deposit periods before a day (nothing entered = the whole employment)."""
    ranges = periods.ranges or [(date.min, date.max)]
    return replace(periods, ranges=[(a, min(b, day - timedelta(days=1))) for a, b in ranges if a < day])


def decide_path(result: SeveranceData, actual_deposits: Decimal, by_order: bool,
                effective_periods: list[EffectivePeriod], deposit_periods: list[tuple[date, date]] | None,
                eligibility: PensionEligibility | None = None) -> None:
    """Fill the path, the section 14 comparison, the claim and the monthly breakdown."""
    full, required = result.full_severance, result.required_contributions
    short = result.short_period_contributions
    # the cleaning additions of each row, in the order of the rows (the same in full and required)
    extra = [ZERO] * len(full.base_monthly_detail)
    for addition in (result.ot_addition, result.recreation_addition):
        if addition is not None:
            extra = [a + d.amount for a, d in zip(extra, addition.monthly_detail)]

    if result.contributions_only or by_order:
        # PATH C - Required contributions shortfall
        result.path = SeverancePath.CONTRIBUTIONS
        result.section_14_status = None
        result.limitation_type = SeveranceLimitationType.GENERAL
        result.claim_before_deductions = required.grand_total
        claims = [d.amount for d in required.base_monthly_detail]
    else:
        # Fired or resigned_as_fired - check Section 14
        result.limitation_type = SeveranceLimitationType.NONE
        short_details = short.base_monthly_detail if short else []
        short_total = short.grand_total if short else ZERO
        periods = DepositPeriods(deposit_periods or [], {ep.id: ep for ep in effective_periods},
                                 eligibility.eligible_from if eligibility else None)
        required_total = required.grand_total + short_total
        in_full = actual_deposits >= required_total
        needed = required_total
        if periods.ranges:
            in_periods = (sum(((d.amount + x) * periods.duty_share(_key(d)) for d, x in zip(required.base_monthly_detail, extra)), ZERO)
                          + sum((d.amount * periods.duty_share(_key(d)) for d in short_details), ZERO))
            # every month with a duty is inside the periods (e.g. from the order's age on): they hold as
            # entered, and the months outside them stay months without a deposit
            in_full = in_full and in_periods < required_total - CENT
            if not in_full:
                needed = in_periods
        holds = in_full or (periods.ranges and needed > 0 and actual_deposits >= needed)
        result.section_14_status = Section14Status.HOLDS if holds else Section14Status.FALLS
        result.section_14_comparison = Section14Comparison(
            actual_deposits=actual_deposits,
            required_contributions_total=required_total,
            required_in_deposit_periods=needed if holds and not in_full else None,
            difference=actual_deposits - (needed if holds else required_total),
            status=result.section_14_status,
        )
        claims = [d.amount for d in full.base_monthly_detail]
        if holds:
            # PATH A - in the months deposited for, the deposit replaces the part of the severance it
            # is a rate of (6% = 72%), by the last wage; the rest, and the other months, are claimed
            result.path = SeverancePath.SECTION_14_HOLDS
            result.section_14_partial = not in_full
            for i, (f, r) in enumerate(zip(full.base_monthly_detail, required.base_monthly_detail)):
                f.deposited_share = ONE if in_full else periods.share(_key(f))
                if r.salary_used > 0:
                    f.section_14_covered = r.amount * f.salary_used / r.salary_used * (ONE if in_full else periods.duty_share(_key(f)))
                claims[i] -= f.section_14_covered
                extra[i] *= ONE - f.deposited_share
            # The surplus over the required contributions is counted once. First, what was deposited before the
            # order's minimum age, when nothing was due: on account of the severance of those months
            surplus = max(result.section_14_comparison.difference, ZERO)
            owed = [ZERO] * len(claims)
            if eligibility is not None and eligibility.age_from:
                early = _before(eligibility.age_from, DepositPeriods([], periods.effective_periods) if in_full else periods)
                owed = [f.amount * early.share(_key(f)) for f in full.base_monthly_detail]
                result.on_account = min(surplus, sum(owed, ZERO))
                result.on_account_age = eligibility.age if result.on_account else None
            # The rest, deposits above the order's rate (up to 8.33%): on account of the top-up of the other months
            top_ups = [f.amount * f.deposited_share - f.section_14_covered - o for f, o in zip(full.base_monthly_detail, owed)]
            top_up = sum(top_ups, ZERO)
            result.section_14_excess = min(surplus - result.on_account, max(top_up, ZERO))
            if result.section_14_excess > 0:
                for i, (f, t) in enumerate(zip(full.base_monthly_detail, top_ups)):
                    f.section_14_covered += result.section_14_excess * t / top_up
                    claims[i] -= result.section_14_excess * t / top_up
            covered_extra = full.ot_total + full.recreation_total - sum(extra, ZERO)
            result.section_14_covered = sum((f.section_14_covered for f in full.base_monthly_detail), ZERO) + covered_extra
            if result.section_14_partial:
                result.deposit_periods = [{"start": a, "end": b} for a, b in sorted(periods.ranges)]
                if short:
                    result.short_period_contributions = short = _undeposited(short, periods)
            else:
                result.short_period_contributions = short = None  # deposited in full: nothing more is owed for them
            result.claim_before_deductions = (full.grand_total - result.section_14_covered
                                              + (short.grand_total if short else ZERO))
            # The fund belongs to the worker, and is not deducted, except what was deposited before the age
            result.deduction_override = result.on_account
        else:
            # PATH B - Section 14 falls: the deposits are deducted as on account
            result.path = SeverancePath.SECTION_14_FALLS
            result.claim_before_deductions = full.grand_total + short_total

    result.total_claim = result.claim_before_deductions
    # The additions belong to the month's claim, so that limitation keeps them inside the window
    result.monthly_breakdown = [SeveranceMonthlyBreakdown(month=d.month, claim_amount=c + x)
                                for d, c, x in zip(full.base_monthly_detail, claims, extra)]
