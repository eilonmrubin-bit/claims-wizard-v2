"""Layer 5: all the rights together."""

from dataclasses import dataclass

from .layer5_severance import SeveranceData
from .layer5_work_rest import HolidaysResult, OvertimeResult, RecreationResult, VacationResult
from .layer5_contributions import PensionResult, TrainingFundData
from .layer5_payments import (
    IndustryAllowanceResult,
    MealAllowanceData,
    SalaryCompletionResult,
    SeniorityBonusResult,
    TravelData,
    TravelTimeResult,
    UnlawfulDeductionsResult,
)


@dataclass
class RightsResults:
    """Results for all rights (Phase 2)."""
    overtime: OvertimeResult | None = None
    holidays: HolidaysResult | None = None
    vacation: VacationResult | None = None
    severance: SeveranceData | None = None
    pension: PensionResult | None = None
    recreation: RecreationResult | None = None
    training_fund: TrainingFundData | None = None
    salary_completion: 'SalaryCompletionResult | None' = None
    seniority_bonus: 'SeniorityBonusResult | None' = None
    travel: 'TravelData | None' = None
    meal_allowance: 'MealAllowanceData | None' = None
    daily_meals: 'IndustryAllowanceResult | None' = None  # renovation workers
    travel_time: 'TravelTimeResult | None' = None  # renovation workers
    shift_supplement: 'IndustryAllowanceResult | None' = None  # metal, more than 20 workers
    annual_grant: 'IndustryAllowanceResult | None' = None
    meal_money: 'IndustryAllowanceResult | None' = None
    family_allowance: 'IndustryAllowanceResult | None' = None
    unlawful_deductions: 'UnlawfulDeductionsResult | None' = None
