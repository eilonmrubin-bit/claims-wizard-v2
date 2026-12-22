"""SSOT: the whole state of a claim calculation, layer by layer."""

from dataclasses import dataclass, field

from .layer0_input import InputNormalization, SSOTInput
from .layer1_periods import EffectivePeriod, EmploymentGap, TotalEmployment
from .layer2_days import DailyRecord, PatternHoliday, Shift, Week
from .layer3_period_months import PeriodMonthRecord
from .layer4_months import MonthAggregate, SeniorityMonthly, SeniorityTotals
from .layer5_rights import RightsResults
from .layer6_limitation import LimitationResults
from .layer7_summary import ClaimSummary, DeductionResult
from .layer8_presentation import Presentation


@dataclass
class SSOT:
    """Single Source of Truth - Complete state of a claim calculation."""

    # Layer 0 - Input
    input: SSOTInput = field(default_factory=SSOTInput)
    input_normalizations: list[InputNormalization] = field(default_factory=list)

    # Layer 1 - Weaver output
    effective_periods: list[EffectivePeriod] = field(default_factory=list)
    employment_gaps: list[EmploymentGap] = field(default_factory=list)
    total_employment: TotalEmployment = field(default_factory=TotalEmployment)

    # Layer 2 - Daily records and shifts
    daily_records: list[DailyRecord] = field(default_factory=list)
    pattern_holidays: list['PatternHoliday'] = field(default_factory=list)  # Holidays removed from the pattern
    shifts: list[Shift] = field(default_factory=list)
    weeks: list[Week] = field(default_factory=list)

    # Layer 3 - Period×Month records
    period_month_records: list[PeriodMonthRecord] = field(default_factory=list)

    # Layer 4 - Monthly aggregates and seniority
    month_aggregates: list[MonthAggregate] = field(default_factory=list)
    seniority_monthly: list[SeniorityMonthly] = field(default_factory=list)
    seniority_totals: SeniorityTotals = field(default_factory=SeniorityTotals)

    # Layer 5 - Rights results
    rights_results: RightsResults = field(default_factory=RightsResults)

    # Layer 6 - Limitation results
    limitation_results: LimitationResults = field(default_factory=LimitationResults)

    # Layer 7 - Deductions and claim summary
    deduction_results: dict[str, DeductionResult] = field(default_factory=dict)
    claim_summary: ClaimSummary = field(default_factory=ClaimSummary)

    # Layer 8 - Presentation (docs/skills/presentation/SKILL.md)
    presentation: Presentation = field(default_factory=Presentation)
