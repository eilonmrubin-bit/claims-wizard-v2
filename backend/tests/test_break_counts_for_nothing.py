"""A break between employment periods counts for nothing (user, 10.12.2026 and 24.12.2026): a
pattern, a wage or a lodging period entered in one piece across the break gives the same rights
as the same data entered in separate parts before and after it."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.modules.meal_allowance import employed_ranges
from app.ssot import EmploymentPeriod

from .qa_cases import _lodging_break_case
from .test_claim_consistency import _calc

BREAK_START = date(2022, 3, 8)


def _split(case: dict, back: str) -> dict:
    def parts(items: list[dict]) -> list[dict]:
        return [{**x, "id": x["id"] + k, **d} for x in items
                for k, d in (("a", {"end": (BREAK_START - timedelta(days=1)).isoformat()}), ("b", {"start": back}))]
    return {**case, "work_patterns": parts(case["work_patterns"]), "salary_tiers": parts(case["salary_tiers"]),
            "lodging_input": {"periods": parts(case["lodging_input"]["periods"])}}


@pytest.mark.parametrize("pattern,back,nights", [
    ("monthly", "2022-06-01", 15), ("monthly", "2022-03-20", 15), ("monthly", "2022-12-01", 15), ("weekly", "2022-06-01", 3),
])
def test_one_piece_across_the_break_is_the_same_as_two(pattern, back, nights):
    case = _lodging_break_case(pattern, back, nights, 1)
    whole, split = _calc(case), _calc(_split(case, back))
    a, b = ({r["right_id"]: r for r in s["claim_summary"]["per_right"]} for s in (whole, split))
    assert a.keys() == b.keys()
    same = a.keys() - {"meal_allowance"}
    if (pattern, back) == ("monthly", "2022-03-20"):
        # A break inside one calendar month: travel lays the visits of a partial month over all its work
        # days (travel/SKILL.md §Partial Month), so the trip home at the break and the one back are counted
        # only when the lodging is entered in two parts. Open question to the user, 25.12.2026
        same -= {"travel"}
    for right in same:
        assert a[right] == b[right], right
    meal, meal_split = (s["rights_results"]["meal_allowance"] for s in (whole, split))
    # Each lodging period is rounded down to whole nights by itself: two parts may lose one more
    assert 0 <= Decimal(str(meal["grand_total_nights"])) - Decimal(str(meal_split["grand_total_nights"])) <= 1


def test_no_nights_in_a_month_inside_the_break():
    ssot = _calc(_lodging_break_case("monthly", "2022-06-01", 15, 1))
    months = {tuple(m["month"]): m["nights"] for m in ssot["rights_results"]["meal_allowance"]["monthly_breakdown"]}
    assert (2022, 3) in months
    assert not months.keys() & {(2022, 4), (2022, 5)}


def test_employed_ranges_join_adjacent_periods():
    eps = [EmploymentPeriod(id=str(i), start=a, end=b) for i, (a, b) in enumerate([
        (date(2022, 1, 1), date(2022, 1, 31)), (date(2022, 2, 1), date(2022, 2, 20)), (date(2022, 4, 1), date(2022, 5, 1))])]
    assert employed_ranges(date(2022, 1, 10), date(2022, 4, 5), eps) == [
        (date(2022, 1, 10), date(2022, 2, 20)), (date(2022, 4, 1), date(2022, 4, 5))]
