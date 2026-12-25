"""The meals of a renovation worker's work day (construction order 2015 §65).

See docs/skills/meal-allowance/SKILL.md §14. ₪ 20 for every work day, full or partial, on which the
employer supplied no meal. A day whose lodging night is claimed (§47(א)) is left out: §47(ד) gives the
higher of the two, and a night is worth more. Limitation is applied later, month by month.
"""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from app.ssot import IndustryAllowanceMonthDetail, IndustryAllowanceResult, Shift


def days_without_a_meal(shifts: list[Shift], employer_meal_days: int) -> dict[tuple[tuple[int, int], str], int]:
    """(month, effective period) → work days with no meal. The employer's meals are taken off the first
    work days of each week (Sunday to Saturday)."""
    weeks: dict[date, dict[date, tuple[tuple[int, int], str]]] = defaultdict(dict)
    for s in sorted(shifts, key=lambda s: (s.assigned_day or s.date, s.shift_index)):
        day = s.assigned_day or s.date
        sunday = day - timedelta(days=(day.weekday() + 1) % 7)
        weeks[sunday].setdefault(day, (s.month, s.effective_period_id))
    out: dict[tuple[tuple[int, int], str], int] = defaultdict(int)
    for days in weeks.values():
        for day in sorted(days)[employer_meal_days:]:
            out[days[day]] += 1
    return out


def compute_daily_meals(
    config: dict | None,
    renovation_worker: bool,
    employer_meal_days: int,
    shifts: list[Shift],
    nights: dict[tuple[int, int], Decimal],
    right_enabled: bool = True,
) -> IndustryAllowanceResult:
    """nights: the lodging nights claimed in each month (none when that right is not claimed)."""
    result = IndustryAllowanceResult(right_id="daily_meals", industry="construction")
    if not config or not renovation_worker or not right_enabled:
        return result
    result.source = config.get("source", "")
    rate = Decimal(str(config["per_work_day"]))
    left = dict(nights)  # nights still to take off, within the month
    for (month, ep_id), days in sorted(days_without_a_meal(shifts, employer_meal_days).items()):
        lodged = min(Decimal(days), left.get(month, Decimal("0")))
        left[month] = left.get(month, Decimal("0")) - lodged
        base = Decimal(days) - lodged
        if base <= 0:
            continue
        result.monthly_breakdown.append(IndustryAllowanceMonthDetail(
            month=month, effective_period_id=ep_id, basis="work_days", base=base, rate=rate,
            claim_amount=base * rate))
        result.grand_total += base * rate
    result.entitled = result.grand_total > 0
    return result
