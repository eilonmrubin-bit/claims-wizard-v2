"""Tests for FastAPI endpoints."""

from datetime import date, time
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


# =============================================================================
# Test fixtures
# =============================================================================


def create_valid_input() -> dict:
    """Create a valid SSOT input for testing (John Doe scenario)."""
    return {
        "case_metadata": {
            "case_name": "Test Case",
            "notes": "",
        },
        "personal_details": {
            "id_number": "123456789",
            "first_name": "John",
            "last_name": "Doe",
            "birth_year": 1980,
        },
        "defendant_details": {
            "name": "ABC Company",
            "id_number": "987654321",
        },
        "employment_periods": [
            {
                "id": "ep1",
                "start": "2023-01-01",
                "end": "2023-06-30",
            },
        ],
        "work_patterns": [
            {
                "id": "wp1",
                "start": "2023-01-01",
                "end": "2023-06-30",
                "work_days": [0, 1, 2, 3, 4],  # Sunday-Thursday
                "default_shifts": [
                    {"start_time": "08:00:00", "end_time": "17:00:00"},
                ],
                "default_breaks": [
                    {"start_time": "12:00:00", "end_time": "12:30:00"},
                ],
            },
        ],
        "salary_tiers": [
            {
                "id": "st1",
                "start": "2023-01-01",
                "end": "2023-06-30",
                "amount": "50",
                "type": "hourly",
                "net_or_gross": "gross",
            },
        ],
        "rest_day": "saturday",
        "district": "tel_aviv",
        "industry": "general",
        "filing_date": "2024-01-15",
        "seniority_input": {
            "method": "prior_plus_pattern",
            "prior_months": 0,
        },
        "right_toggles": {},
        "deductions_input": {},
        # insured at start: pension from day one (sample built before the 6-month waiting, 17.12.2026)
        "right_specific_inputs": {"pension": {"insured_at_start": True}},
    }


# =============================================================================
# /health endpoint
# =============================================================================


class TestHealthEndpoint:
    """Tests for /health endpoint."""

    def test_health_returns_ok(self):
        """Health check should return status ok."""
        response = client.get("/health")

        assert response.status_code == 200
        assert response.json()["status"] == "ok"


# =============================================================================
# /calculate endpoint
# =============================================================================


class TestCalculateEndpoint:
    """Tests for /calculate endpoint."""

    def test_calculate_with_valid_input_returns_full_ssot(self):
        """Calculate with valid input should return full SSOT."""
        input_data = create_valid_input()

        response = client.post("/calculate", json=input_data)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["ssot"] is not None

        ssot = data["ssot"]

        # Verify SSOT structure
        assert "input" in ssot
        assert "effective_periods" in ssot
        # Internal to the calculation, not returned (user decision 10.12.2026)
        assert "daily_records" not in ssot
        assert "shifts" in ssot
        assert "weeks" in ssot
        assert "period_month_records" in ssot
        assert "month_aggregates" in ssot
        assert "seniority_monthly" in ssot
        assert "rights_results" in ssot
        assert "limitation_results" in ssot
        assert "deduction_results" in ssot
        assert "claim_summary" in ssot

        # Verify data was calculated
        assert len(ssot["effective_periods"]) > 0
        assert len(ssot["shifts"]) > 0
        assert len(ssot["weeks"]) > 0

    def test_calculate_with_missing_employment_periods(self):
        """An empty form returns 400 with everything that is missing: the birth year and the three axes."""
        input_data = {
            "employment_periods": [],
            "work_patterns": [],
            "salary_tiers": [],
            "rest_day": "saturday",
            "district": "tel_aviv",
            "filing_date": "2024-01-15",
        }

        response = client.post("/calculate", json=input_data)

        assert response.status_code == 400
        data = response.json()
        assert data["detail"]["phase"] == "input_validation"
        types = [e["type"] for e in data["detail"]["errors"]]
        assert types == ["missing_field", "missing_axis", "missing_axis", "missing_axis"]

    def test_calculate_with_invalid_rest_day_returns_400(self):
        """Calculate with invalid rest_day should return 400."""
        input_data = create_valid_input()
        input_data["rest_day"] = "invalid_day"

        response = client.post("/calculate", json=input_data)

        assert response.status_code == 400
        data = response.json()
        assert "detail" in data
        assert data["detail"]["errors"][0]["type"] == "parse_error"

    def test_calculate_with_overlapping_patterns_returns_400(self):
        """Calculate with overlapping work patterns should return 400."""
        input_data = create_valid_input()
        # Add overlapping pattern
        input_data["work_patterns"].append({
            "id": "wp2",
            "start": "2023-03-01",
            "end": "2023-05-31",
            "work_days": [0, 1, 2, 3, 4],
            "default_shifts": [
                {"start_time": "09:00:00", "end_time": "18:00:00"},
            ],
        })

        response = client.post("/calculate", json=input_data)

        assert response.status_code == 400
        data = response.json()
        assert "detail" in data
        # Should have errors about overlap
        assert len(data["detail"]["errors"]) > 0

    def test_calculate_with_deductions(self):
        """Calculate with deductions should apply them."""
        input_data = create_valid_input()
        input_data["deductions_input"] = {
            "overtime": "500",
        }

        response = client.post("/calculate", json=input_data)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

        ssot = data["ssot"]
        assert "overtime" in ssot["deduction_results"]
        assert ssot["deduction_results"]["overtime"]["deduction_amount"] == 500.0


# =============================================================================
# /snapshot/day endpoint
# =============================================================================


class TestDaySnapshotEndpoint:
    """Tests for /snapshot/day endpoint."""

    @pytest.fixture
    def computed_ssot(self) -> dict:
        """Get a computed SSOT for snapshot tests."""
        input_data = create_valid_input()
        response = client.post("/calculate", json=input_data)
        assert response.status_code == 200
        return response.json()["ssot"]

    def test_day_snapshot_returns_data(self, computed_ssot):
        """Day snapshot should return data for a valid date."""
        request = {
            "ssot": computed_ssot,
            "date": "2023-01-15",
        }

        response = client.post("/snapshot/day", json=request)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["snapshot"] is not None

        snapshot = data["snapshot"]
        assert snapshot["target_date"] == "2023-01-15"
        assert "daily_record" in snapshot
        assert "shifts" in snapshot
        assert "effective_period" in snapshot
        assert "total_hours" in snapshot
        assert "total_claim" in snapshot

    def test_day_snapshot_for_nonexistent_date(self, computed_ssot):
        """Day snapshot for date outside employment should return empty snapshot."""
        request = {
            "ssot": computed_ssot,
            "date": "2022-01-15",  # Before employment
        }

        response = client.post("/snapshot/day", json=request)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

        snapshot = data["snapshot"]
        assert snapshot["daily_record"] is None
        assert len(snapshot["shifts"]) == 0

    def test_day_snapshot_with_invalid_date_format(self, computed_ssot):
        """Day snapshot with invalid date format should return 400."""
        request = {
            "ssot": computed_ssot,
            "date": "invalid-date",
        }

        response = client.post("/snapshot/day", json=request)

        assert response.status_code == 400
        data = response.json()
        assert data["detail"]["errors"][0]["type"] == "invalid_date"


# =============================================================================
# /snapshot/week endpoint
# =============================================================================


class TestWeekSnapshotEndpoint:
    """Tests for /snapshot/week endpoint."""

    @pytest.fixture
    def computed_ssot(self) -> dict:
        """Get a computed SSOT for snapshot tests."""
        input_data = create_valid_input()
        response = client.post("/calculate", json=input_data)
        assert response.status_code == 200
        return response.json()["ssot"]

    def test_week_snapshot_returns_data(self, computed_ssot):
        """Week snapshot should return data for a valid week ID."""
        # Get a week ID from the SSOT
        assert len(computed_ssot["weeks"]) > 0
        week_id = computed_ssot["weeks"][0]["id"]

        request = {
            "ssot": computed_ssot,
            "week_id": week_id,
        }

        response = client.post("/snapshot/week", json=request)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["snapshot"] is not None

        snapshot = data["snapshot"]
        assert snapshot["week_id"] == week_id
        assert "week" in snapshot
        assert "daily_records" in snapshot
        assert "shifts" in snapshot
        assert "total_hours" in snapshot

    def test_week_snapshot_for_nonexistent_week(self, computed_ssot):
        """Week snapshot for nonexistent week should return empty snapshot."""
        request = {
            "ssot": computed_ssot,
            "week_id": "2020-W01",  # Before employment
        }

        response = client.post("/snapshot/week", json=request)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

        snapshot = data["snapshot"]
        assert snapshot["week"] is None


# =============================================================================
# /snapshot/month endpoint
# =============================================================================


class TestMonthSnapshotEndpoint:
    """Tests for /snapshot/month endpoint."""

    @pytest.fixture
    def computed_ssot(self) -> dict:
        """Get a computed SSOT for snapshot tests."""
        input_data = create_valid_input()
        response = client.post("/calculate", json=input_data)
        assert response.status_code == 200
        return response.json()["ssot"]

    def test_month_snapshot_returns_data(self, computed_ssot):
        """Month snapshot should return data for a valid month."""
        request = {
            "ssot": computed_ssot,
            "year": 2023,
            "month": 3,
        }

        response = client.post("/snapshot/month", json=request)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["snapshot"] is not None

        snapshot = data["snapshot"]
        assert snapshot["year"] == 2023
        assert snapshot["month"] == 3
        assert "month_aggregate" in snapshot
        assert "period_month_records" in snapshot
        assert "seniority" in snapshot
        assert "daily_records" in snapshot
        assert "shifts" in snapshot
        assert "total_hours" in snapshot

    def test_month_snapshot_for_nonexistent_month(self, computed_ssot):
        """Month snapshot for month outside employment should return empty snapshot."""
        request = {
            "ssot": computed_ssot,
            "year": 2022,
            "month": 6,  # Before employment
        }

        response = client.post("/snapshot/month", json=request)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True

        snapshot = data["snapshot"]
        assert snapshot["month_aggregate"] is None
        assert len(snapshot["daily_records"]) == 0

    def test_month_snapshot_with_invalid_month(self, computed_ssot):
        """Month snapshot with invalid month should return 422."""
        request = {
            "ssot": computed_ssot,
            "year": 2023,
            "month": 13,  # Invalid
        }

        response = client.post("/snapshot/month", json=request)

        assert response.status_code == 422  # Pydantic validation error


# =============================================================================
# Error handling tests
# =============================================================================


class TestErrorHandling:
    """Tests for error handling."""

    def test_pipeline_error_returns_400_with_hebrew_message(self):
        """PipelineError should return 400 with Hebrew error messages."""
        input_data = create_valid_input()
        # Create a situation that will cause a PipelineError
        # Uncovered range: employment period exists but no work pattern
        input_data["work_patterns"] = []
        input_data["salary_tiers"] = []

        response = client.post("/calculate", json=input_data)

        assert response.status_code == 400
        errors = response.json()["detail"]["errors"]
        assert [e["type"] for e in errors] == ["missing_axis", "missing_axis"]
        assert "דפוס עבודה" in errors[0]["message"]

    def _messages(self, input_data):
        response = client.post("/calculate", json=input_data)
        assert response.status_code == 400
        return [e["message"] for e in response.json()["detail"]["errors"]]

    def test_filing_date_before_end_of_work_is_rejected(self):
        input_data = create_valid_input()
        end = max(p["end"] for p in input_data["employment_periods"])
        input_data["filing_date"] = "2000-01-01" if end > "2000-01-01" else end
        messages = self._messages(input_data)
        assert len(messages) == 1 and "לפני סיום העבודה" in messages[0]

    def test_filing_date_on_end_of_work_is_accepted(self):
        input_data = create_valid_input()
        input_data["filing_date"] = max(p["end"] for p in input_data["employment_periods"])
        assert client.post("/calculate", json=input_data).status_code == 200

    def test_missing_filing_date_uses_calculation_date(self):
        # limitation/SKILL.md: no filing date -> limitation by the calculation date
        for value in (None, ""):
            input_data = create_valid_input()
            input_data["filing_date"] = value
            r = client.post("/calculate", json=input_data)
            assert r.status_code == 200
            assert r.json()["ssot"]["limitation_results"]["filing_date_is_calculation_date"] is True

    def test_empty_date_names_the_item_by_number(self):
        input_data = create_valid_input()
        input_data["employment_periods"].append({"id": "ep2", "start": "", "end": "2023-12-31"})
        assert self._messages(input_data) == ["בתקופת העסקה 2 יש להזין תאריך התחלה."]

    def test_negative_salary_rejected(self):
        input_data = create_valid_input()
        input_data["salary_tiers"][0]["amount"] = "-10"
        assert self._messages(input_data) == ["במדרגת שכר 1 הסכום שלילי."]

    def test_year_before_1948_rejected(self):
        input_data = create_valid_input()
        input_data["employment_periods"][0]["start"] = "1940-01-01"
        assert "01.01.1940" in self._messages(input_data)[0]

    def test_used_days_nan_rejected(self):
        for raw in ("NaN", "Infinity"):
            input_data = create_valid_input()
            input_data["right_specific_inputs"] = {"vacation": {"deduct_used_days": True, "used_days_total": raw}}
            assert self._messages(input_data) == ["מספר ימי החופשה שנוצלו אינו תקין."]

    def test_overlap_message_uses_numbers_and_display_dates(self):
        input_data = create_valid_input()
        input_data["employment_periods"].append({"id": "ep2", "start": "2023-03-01", "end": "2023-12-31"})
        message = self._messages(input_data)[0]
        assert "ep1" not in message and "ep2" not in message
        assert "תקופת העסקה 1" in message and "01.03.2023" in message

    def test_malformed_json_returns_422(self):
        """Malformed JSON should return 422."""
        response = client.post(
            "/calculate",
            content="not valid json",
            headers={"Content-Type": "application/json"},
        )

        assert response.status_code == 422


# =============================================================================
# Integration test: full flow
# =============================================================================


class TestFullFlow:
    """Integration tests for complete API flow."""

    def test_calculate_then_snapshots(self):
        """Test full flow: calculate, then get various snapshots."""
        # Step 1: Calculate
        input_data = create_valid_input()
        response = client.post("/calculate", json=input_data)

        assert response.status_code == 200
        ssot = response.json()["ssot"]

        # Step 2: Get day snapshot
        day_response = client.post("/snapshot/day", json={
            "ssot": ssot,
            "date": "2023-03-15",
        })
        assert day_response.status_code == 200
        day_snapshot = day_response.json()["snapshot"]
        # /calculate no longer returns the internal daily records: the day's shifts remain
        assert day_snapshot["daily_record"] is None
        assert day_snapshot["shifts"]

        # Step 3: Get week snapshot
        week_id = ssot["weeks"][5]["id"]  # Get 6th week
        week_response = client.post("/snapshot/week", json={
            "ssot": ssot,
            "week_id": week_id,
        })
        assert week_response.status_code == 200
        week_snapshot = week_response.json()["snapshot"]
        assert week_snapshot["week"] is not None

        # Step 4: Get month snapshot
        month_response = client.post("/snapshot/month", json={
            "ssot": ssot,
            "year": 2023,
            "month": 4,
        })
        assert month_response.status_code == 200
        month_snapshot = month_response.json()["snapshot"]
        assert month_snapshot["month_aggregate"] is not None


def test_case_id_path_traversal_rejected():
    """A case id must not escape the cases folder."""
    from app.cases import load_case, save_case, delete_case

    bad = "../../evil"
    assert save_case(bad, {}).success is False
    assert load_case(bad).success is False
    assert delete_case(bad) is False


class TestSeveranceLimitationSplitMonth:
    """A month split into two PMRs (mid-month salary change) must be counted fully
    when severance is filtered by limitation (path C, resigned)."""

    def test_split_month_not_dropped(self):
        input_data = create_valid_input()
        input_data["employment_periods"][0].update(start="2024-01-01", end="2025-06-30")
        input_data["work_patterns"][0].update(start="2024-01-01", end="2025-06-30")
        input_data["salary_tiers"] = [
            {"id": "st1", "start": "2024-01-01", "end": "2024-06-14", "amount": "40",
             "type": "hourly", "net_or_gross": "gross"},
            {"id": "st2", "start": "2024-06-15", "end": "2025-06-30", "amount": "45",
             "type": "hourly", "net_or_gross": "gross"},
        ]
        input_data["termination_reason"] = "resigned"
        input_data["filing_date"] = "2025-12-01"
        response = client.post("/calculate", json=input_data)
        assert response.status_code == 200
        ssot = response.json()["ssot"]
        sev = ssot["limitation_results"]["per_right"]["severance"]
        assert sev["limitation_type_id"] == "general"
        assert sev["excluded_amount"] == pytest.approx(0, abs=1e-6)
        assert sev["claimable_amount"] == pytest.approx(sev["full_amount"], abs=1e-6)


class TestDayHoursBasisApi:
    """Salary tier day_hours_basis reaches the conversion (10.12.2026)."""

    def _tier(self, **kw):
        data = create_valid_input()
        data["salary_tiers"][0].update(amount="600", type="daily", **kw)
        return data

    def test_average_basis(self):
        data = self._tier(day_hours_basis="average")
        data["work_patterns"][0]["work_days"] = [0, 1, 2, 3, 4, 5]
        data["work_patterns"][0]["per_day"] = {"5": {"shifts": [{"start_time": "08:00:00", "end_time": "11:30:00"}]}}
        regular = client.post("/calculate", json=self._tier()).json()["ssot"]["period_month_records"][0]
        r = client.post("/calculate", json=data)
        assert r.status_code == 200
        pmr = r.json()["ssot"]["period_month_records"][0]
        # 5 days of 8.5 net + Friday 3.5 → average 7.666…; default = a full day of 8.4 h
        # (the default pattern is a 5-day week; user decision 20.12.2026)
        assert abs(float(pmr["salary_hourly"]) - 600 / (46 / 6)) < 1e-6
        assert abs(float(regular["salary_hourly"]) - 600 / 8.4) < 1e-6


class TestMonthlyAbsenceDeduction:
    """Monthly wage cut by monthly ÷ N for every day not worked (user decision 10.12.2026)."""

    def _data(self, **kw):
        data = create_valid_input()
        data["employment_periods"][0].update(start="2023-01-01", end="2023-12-31")
        data["work_patterns"][0].update(start="2023-01-01", end="2023-12-31", work_days=[0, 1, 2, 3, 4, 5])
        data["salary_tiers"][0].update(start="2023-01-01", end="2023-12-31", amount="10000",
                                       type="monthly", net_or_gross="gross", **kw)
        return data

    def _holidays(self, data):
        r = client.post("/calculate", json=data)
        assert r.status_code == 200, r.json()
        return r.json()["ssot"]["rights_results"]["holidays"]

    def test_without_deduction_monthly_holidays_excluded(self):
        res = self._holidays(self._data())
        assert float(res["grand_total_claim"]) == 0

    def test_deduction_makes_holidays_due_at_monthly_over_n(self):
        res = self._holidays(self._data(absence_deduction=True, absence_divisor_days=24))
        days = [h for y in res["per_year"] for h in y["holidays"] if h.get("entitled")]
        assert days
        assert all(abs(float(h["day_value"]) - 10000 / 24) < 1e-6 for h in days)
        assert abs(float(res["grand_total_claim"]) - len(days) * 10000 / 24) < 1e-4

    def test_deduction_needs_days(self):
        r = client.post("/calculate", json=self._data(absence_deduction=True))
        assert r.status_code == 400
        assert "ניכוי על ימי היעדרות" in str(r.json())

    def test_monthly_is_global_by_default(self):
        r = client.post("/calculate", json=self._data())
        assert r.json()["ssot"]["period_month_records"][0]["overtime_base_unpaid"] is True
        r = client.post("/calculate", json=self._data(is_global=False))
        assert r.json()["ssot"]["period_month_records"][0]["overtime_base_unpaid"] is False


def test_monthly_absence_deduction_excel_method_line():
    import io
    import openpyxl
    data = TestMonthlyAbsenceDeduction()._data(absence_deduction=True, absence_divisor_days=24)
    ssot = client.post("/calculate", json=data).json()["ssot"]
    r = client.post("/export/excel", json={"ssot": ssot})
    assert r.status_code == 200
    ws = openpyxl.load_workbook(io.BytesIO(r.content))["דמי חגים"]
    text = " ".join(str(c.value) for row in ws.iter_rows() for c in row if c.value)
    assert "שווי יום = השכר החודשי ÷ 24 ימים" in text
