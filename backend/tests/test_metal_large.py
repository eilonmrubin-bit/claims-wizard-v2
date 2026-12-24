"""Metal >20 workers: order 1979 + industry pension order 2006 (user, 20.12.2026)."""
from datetime import date
from decimal import Decimal as D

from tests.test_golden_rules import run, amounts, near


def _s(**kw):
    return run(date(2020, 1, 1), date(2024, 12, 31), filing=date(2025, 6, 1), industry="metal_large",
               insured=False, term="fired", **kw)


def test_vacation_table_work_days_one_column():
    s = _s()
    yrs = {y.year: y for y in s.rights_results.vacation.years}
    # years at the plant: 2020 = 1st → 12; 2022 = 3rd → 13; 2024 = 5th → 14 (5-day week, same column)
    base = lambda y: yrs[y].week_type_segments[0].base_days
    assert base(2020) == 12 and base(2022) == 13 and base(2024) == 14


def test_recreation_table():
    s = _s()
    days = [y.base_days for y in s.rights_results.recreation.years]
    # Clause 18 (1-2: 5, 3-5: 6), never below the general order (2: 6, 4-5: 7; user, 22.12.2026)
    assert days == [5, 6, 6, 7, 7]


def test_no_industry_below_the_general_recreation_table():
    """The general order is a floor in every industry (recreation/SKILL.md, רצפה)."""
    from app.utils.static_data import get_static_data
    data = get_static_data()
    industries = {row.industry for row in data._recreation_days}
    assert "metal_large" in industries
    for industry in industries:
        for year in range(1, 41):
            assert data.get_recreation_days(industry, year) >= data.get_recreation_days("general", year), (industry, year)


def test_holidays_paid_on_shabbat():
    s = _s()
    hs = [hd for y in s.rights_results.holidays.per_year for hd in y.holidays]
    sat = [hd for hd in hs if hd.gregorian_date.weekday() == 5 and hd.gregorian_date >= date(2020, 4, 1)]
    assert sat and all(hd.entitled for hd in sat)


def test_pension_day_one_no_waiting_and_the_usual_rate():
    s = _s()
    p = s.rights_results.pension
    first = next(m for m in p.months if m.month == (2020, 1))
    assert first.eligible_fraction == 1 and first.first_months_share == 0
    assert first.pension_rate == D("0.065")  # from 2017 in the first 6 months too (user, 24.12.2026)
    assert p.waiting_end is None


def test_pension_ceiling_twice_average_wage():
    s = run(date(2025, 1, 1), date(2025, 12, 31), filing=date(2026, 1, 1), industry="metal_large",
            amount=30000, stype="monthly")
    june = next(m for m in s.rights_results.pension.months if m.month == (2025, 6))
    assert june.wage_ceiling == D("13316") * 2


def test_metal_large_exports():
    import io
    from fastapi.testclient import TestClient
    import zipfile
    from app.main import app
    from tests.test_api import create_valid_input
    client = TestClient(app)
    data = create_valid_input()
    data["industry"] = "metal"
    data["right_specific_inputs"] = {**(data.get("right_specific_inputs") or {}),
                                     "industry": {"employer_size": "large"}}
    data["termination_reason"] = "fired"
    ssot = client.post("/calculate", json=data).json()["ssot"]
    assert ssot["input"]["industry"] == "metal_large"
    r = client.post("/export/excel", json={"ssot": ssot})
    assert r.status_code == 200
    c = client.post("/export/claim", json={"ssot": ssot})
    assert c.status_code == 200
    xml = zipfile.ZipFile(io.BytesIO(c.content)).read("word/document.xml").decode("utf-8")
    assert "1979" in xml
