"""Pipeline helper tests."""
from datetime import date


def test_recreation_annual_by_month_is_full_time_value():
    """Severance/training fund get base_days × day value, before scope and partial-year reductions."""
    from decimal import Decimal
    from types import SimpleNamespace
    from app.pipeline import _recreation_annual_by_month
    from app.ssot import RecreationResult, RecreationYearData, RecreationDayValueSegment

    year = RecreationYearData(
        year_number=1, year_start=date(2023, 1, 1), year_end=date(2023, 6, 30), is_partial=True,
        partial_fraction=Decimal("0.5"), seniority_years=1, base_days=7, avg_scope=Decimal("0.5"),
        entitled_days=Decimal("1.75"),
        segments=[RecreationDayValueSegment(segment_start=date(2023, 1, 1), segment_end=date(2023, 6, 30),
                                            day_value=Decimal("432"), day_value_effective_date=date(2022, 7, 1),
                                            weight=Decimal("1"), segment_value=Decimal("756"))],
        entitled_value=Decimal("756"))
    ssot = SimpleNamespace(input=SimpleNamespace(industry="cleaning"),
                           rights_results=SimpleNamespace(recreation=RecreationResult(entitled=True, years=[year])))
    m = _recreation_annual_by_month(ssot)
    assert m[(2023, 1)] == Decimal("3024") and m[(2023, 6)] == Decimal("3024")
    assert (2023, 7) not in m
    ssot.input.industry = "general"
    assert _recreation_annual_by_month(ssot) is None
