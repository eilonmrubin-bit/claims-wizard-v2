"""A day of a monthly wage = the hourly wage × a legal full day, 8 / 8.4 hours (user, 24.12.2026)."""

import re

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.qa_cases import MONTHLY_DAY_CASES, _monthly_day_case
from tests.test_affidavit import _lines

client = TestClient(app)


@pytest.mark.parametrize("name, days, kw", MONTHLY_DAY_CASES, ids=[c[0] for c in MONTHLY_DAY_CASES])
def test_day_of_a_monthly_wage(name, days, kw):
    r = client.post("/calculate", json=_monthly_day_case(name, days, **kw))
    assert r.status_code == 200, r.text
    ssot = r.json()["ssot"]
    full = min(8.0 if len(days) > 5 else 8.4, max(days))
    for rec in ssot["period_month_records"]:
        assert float(rec["salary_day_hours"]) == pytest.approx(full)
        assert float(rec["salary_daily"]) == pytest.approx(float(rec["salary_hourly"]) * full)
    for path, body in (("claim", {}), ("affidavit", {"options": {"language": "arabic"}})):
        text = "\n".join(_lines(client.post(f"/export/{path}", json={"ssot": ssot, **body}).content))
        assert "ממוצע שעות העבודה" not in text and "בהיקף ממוצע" not in text
        assert not re.search(r"לפי ממוצע של כ-", text)
        if full in (8.0, 8.4) and len(set(days)) > 1:
            assert f"על בסיס יום עבודה מלא בן {full:g} שעות" in text or name.endswith("absence deduction")


def test_day_of_a_minors_monthly_wage():
    """173 hours a month = 40 a week, so a day is 8 hours in a 5-day week too; 8.4 from the 18th birthday."""
    case = _monthly_day_case("minor", (9,) * 5, wage=7000)
    case["personal_details"].update(birth_date="2005-07-01", birth_year=2005)
    ssot = client.post("/calculate", json=case).json()["ssot"]
    for rec in ssot["period_month_records"]:
        minor = tuple(rec["month"]) < (2023, 7)
        assert rec["salary_day_hours"] == pytest.approx(8 if minor else 8.4)
        assert rec["salary_daily"] == pytest.approx(7000 / (173 if minor else 182) * (8 if minor else 8.4))
    for path, body in (("claim", {}), ("affidavit", {"options": {"language": "arabic"}})):
        assert client.post(f"/export/{path}", json={"ssot": ssot, **body}).status_code == 200
