"""Tests for pipeline orchestrator."""

from datetime import date

from app.pipeline import run_full_pipeline
from app.ssot import SSOTInput


def test_pipeline_empty_input():
    """Empty input stops at the weaver with a Hebrew error per missing axis (not a silent 0 result)."""
    ssot_input = SSOTInput()
    result = run_full_pipeline(ssot_input)

    assert result.success is False
    assert result.error.phase == "weaver"
    assert [e.details["axis"] for e in result.error.errors] == [
        "employment_periods", "work_patterns", "salary_tiers",
    ]


def test_pipeline_missing_salary_only():
    """Input without salary tiers reports only the missing axis."""
    ssot_input = SSOTInput(
        filing_date=date(2024, 1, 15),
        industry="general",
    )
    result = run_full_pipeline(ssot_input)

    assert result.success is False
    assert all(e.type == "missing_axis" for e in result.error.errors)
    assert "מדרגות שכר" in result.error.errors[-1].message
