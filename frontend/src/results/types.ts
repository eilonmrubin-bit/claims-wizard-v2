// Types for SSOT data
export interface ClaimSummaryRight {
  right_id: string;
  name: string;
  full_amount: number;
  after_limitation: number;
  after_deductions: number;
  deduction_amount: number;
  show: boolean;
  limitation_type: string;
  limitation_excluded: number;
}

interface EmploymentSummary {
  worker_name?: string;
  defendant_name?: string;
  total_duration_display: string;
  worked_duration_display: string;
  filing_date?: string;
  filing_date_display: string;
}

/** A month of the monthly hours average (backend modules/monthly_hours.py) */
export interface MonthlyHoursRow {
  month: [number, number];
  employed_days: number;
  days_in_month: number;
  /** Share of the month inside the claim period */
  claim_share: number;
  /** employed_days ÷ days_in_month × claim_share */
  weight: number;
  regular_hours: number;
  ot_hours: number;
  total_hours: number;
}

/** The monthly averages the claim states; a partial month counts in proportion (16.12.2026) */
export interface MonthlyHoursAverage {
  months: MonthlyHoursRow[];
  weight_total: number;
  total_hours: number;
  regular_hours: number;
  ot_hours: number;
  avg_total_hours: number;
  avg_regular_hours: number;
  ot_months: number;
  avg_ot_hours: number;
}

export interface ClaimSummary {
  total_before_limitation: number;
  total_after_limitation: number;
  total_after_deductions: number;
  per_right: ClaimSummaryRight[];
  employment_summary: EmploymentSummary;
  /** Missing in a client calculated before 0.20.0 */
  monthly_hours?: MonthlyHoursAverage;
}

interface OvertimeMonthlyBreakdown {
  month: [number, number];
  claim_amount: number;
  regular_hours: number;
  ot_hours: number;
  shifts_count: number;
}


export interface OvertimeResult {
  total_claim: number;
  monthly_breakdown: OvertimeMonthlyBreakdown[];
}

// Shift pricing breakdown item
interface PricingBreakdownItem {
  hours: number;
  tier: 0 | 1 | 2;
  in_rest: boolean;
  rate_multiplier: number;
  claim_multiplier: number;
  hourly_wage: number;
  claim_amount: number;
  unpaid_base?: boolean;
}

// Full shift data from SSOT
export interface ShiftData {
  id: string;
  date: string;
  assigned_day: string;
  /** The month the shift is counted in (a last night shift stays in its period's month) */
  assigned_month?: [number, number] | null;
  shift_index: number;
  effective_period_id: string;
  week_id: string;
  assigned_week: string;
  start: string;
  end: string;
  net_hours: number;
  threshold: number;
  threshold_reason: string;
  /** Display: which eve of rest ("ערב שבת", "ערב יום כיפור"); empty if none */
  eve_name?: string;
  /** Display: which rest the rest-window hours fall in ("שבת", "שמחת תורה"); empty if none */
  rest_name?: string;
  /** A Friday of a five-day workplace, paid by the industry order at 150% for every hour */
  order_friday?: boolean;
  regular_hours: number;
  ot_tier1_hours: number;
  ot_tier2_hours: number;
  daily_ot_hours: number;
  weekly_ot_hours: number;
  rest_window_regular_hours: number;
  rest_window_ot_tier1_hours: number;
  rest_window_ot_tier2_hours: number;
  non_rest_regular_hours: number;
  non_rest_ot_tier1_hours: number;
  non_rest_ot_tier2_hours: number;
  claim_amount?: number;
  pricing_breakdown?: PricingBreakdownItem[];
}

// Week data from SSOT
export interface WeekData {
  id: string;
  year: number;
  week_number: number;
  start_date: string;
  end_date: string;
  distinct_work_days: number;
  week_type: 5 | 6;
  total_regular_hours: number;
  weekly_ot_hours: number;
  weekly_threshold: number;
  rest_window_start?: string;
  rest_window_end?: string;
  rest_window_work_hours: number;
  is_partial: boolean;
  partial_reason?: string;
  partial_detail?: string;
}

export interface HolidayEntry {
  name: string;
  hebrew_date: string;
  gregorian_date: string;
  employed_on_date: boolean;
  before_seniority?: boolean;
  day_of_week: string;
  week_type?: number;
  is_rest_day: boolean;
  is_eve_of_rest: boolean;
  excluded: boolean;
  exclude_reason?: string;
  removed_from_pattern?: boolean;
  entitled: boolean;
  day_value?: number;
  claim_amount?: number;
}

export interface HolidayYearResult {
  year: number;
  holidays: HolidayEntry[];
  election_day_entitled: boolean;
  election_day_value?: number;
  /** false: no day of choice inside the claim period (a monthly wage there) */
  election_day_claimed?: boolean | null;
  total_entitled_days: number;
  total_claim: number;
  /** Claimed part after limitation (holidays inside the window + election day share) */
  claimable_claim?: number | null;
  /** Agriculture / gardening temporary worker: 2% of the monthly wage instead of holidays */
  temp_pay_months?: { month: [number, number]; monthly_wage: number; rate: number; amount: number }[];
  temp_pay_total?: number;
}

export interface HolidaysResult {
  seniority_eligibility_date?: string;
  per_year: HolidayYearResult[];
  grand_total_days: number;
  grand_total_claim: number;
  industry?: string;
  /** "" | "election" (construction) | "choice" (industry orders with a day of choice) */
  extra_day_kind?: string;
  pay_on_rest_day?: boolean;
  gate_kind?: string;
  gate_count?: number;
}

interface SeverancePeriodSummary {
  effective_period_id: string;
  start: string;
  end: string;
  months_count: number;
  avg_job_scope: number;
  avg_salary_monthly: number | null;
  subtotal: number;
}

export interface SeveranceMonthlyDetail {
  month: [number, number];
  effective_period_id: string;
  calendar_days_employed: number;
  total_calendar_days: number;
  partial_fraction: number;
  job_scope: number;
  salary_used: number;
  amount: number;
}

interface SeveranceSectionData {
  base_total: number;
  ot_total: number;
  recreation_total: number;
  recreation_pending: boolean;
  grand_total: number;
  base_monthly_detail: SeveranceMonthlyDetail[];
  period_summaries: SeverancePeriodSummary[];
}

interface Section14Comparison {
  actual_deposits: number;
  required_contributions_total: number;
  required_in_deposit_periods?: number | null;
  difference: number;
  status: string; // "holds" | "falls"
}

export interface OtAdditionMonthlyDetail {
  month: [number, number];
  effective_period_id: string;
  full_ot_monthly_pay: number;
  job_scope: number;
  amount: number;
}

interface OtAdditionData {
  rate: number;
  total: number;
  monthly_detail: OtAdditionMonthlyDetail[];
}

interface RecreationAdditionMonthlyDetail {
  month: [number, number];
  annual_recreation_value: number;
  monthly_value: number;
  partial_fraction: number;
  amount: number;
}

interface RecreationAdditionData {
  rate: number;
  total: number;
  recreation_pending: boolean;
  monthly_detail: RecreationAdditionMonthlyDetail[];
}

export interface SeveranceResult {
  eligible: boolean;
  ineligible_reason: string | null;
  termination_reason: string;
  industry: string;
  path: string; // "contributions" | "section_14_holds" | "section_14_falls"
  contributions_only?: boolean; // less than a year: the order's contributions only
  section_14_status: string | null;
  limitation_type: string;
  severance_rate: number;
  contribution_rate: number;
  last_salary_info: {
    last_salary: number;
    method: string;
    wage_rose?: boolean;
    /** [0] = the last wage; then going back: the eve of each reduction, the wages of an earlier employment */
    pmrs_used?: { month: [number, number]; salary_monthly: number; salary_alone?: number; seniority_supplement?: number; family_supplement?: number; period_end?: string | null; before_reduction?: boolean }[];
  };
  full_severance: SeveranceSectionData;
  required_contributions: SeveranceSectionData;
  /** After a break of more than 6 months: the order's contributions for an employment short of a year */
  short_period_contributions?: SeveranceSectionData | null;
  ot_addition: OtAdditionData | null;
  recreation_addition: RecreationAdditionData | null;
  section_14_comparison: Section14Comparison | null;
  /** Section 14 holds: what the deposits replace, and the periods when only a part was deposited for */
  section_14_covered?: number;
  section_14_partial?: boolean;
  deposit_periods?: { start: string; end: string }[];
  /** Section 14 holds: deposited before the order's minimum age, credited to the severance of those months */
  on_account?: number;
  on_account_age?: number | null;
  claim_before_deductions: number;
  deduction_override: number | null;
  total_claim: number;
}

export interface RecreationDayValueSegment {
  segment_start: string;
  segment_end: string;
  day_value: number;
  day_value_effective_date: string;
  weight: number;
  segment_value: number;
}

export interface RecreationYearData {
  year_number: number;
  year_start: string;
  year_end: string;
  is_partial: boolean;
  partial_fraction: number | null;
  seniority_years: number;
  base_days: number;
  avg_scope: number;
  entitled_days: number;
  segments: RecreationDayValueSegment[];
  entitled_value: number;
  /** Part of the year inside the limitation window (1 = whole, 0 = time-barred) */
  claimable_fraction?: number | null;
  /** entitled_value × claimable_fraction */
  claimable_value?: number | null;
}

export interface RecreationResult {
  entitled: boolean;
  not_entitled_reason: string | null;
  industry: string;
  industry_fallback_used: boolean;
  years: RecreationYearData[];
  grand_total_days: number;
  grand_total_value: number;
}

export interface VacationWeekTypeSegment {
  segment_start: string;
  segment_end: string;
  week_type: string;  // "five_day" | "six_day"
  weeks_count: number;
  weight: number;
  base_days: number;
  weighted_days: number;
}

export interface VacationYearData {
  year: number;
  year_start: string;
  year_end: string;
  is_partial: boolean;
  partial_fraction: number | null;
  partial_description: string;
  seniority_years: number;
  age_at_year_start: number | null;
  age_55_split: boolean;
  is_55_plus?: boolean;
  youth_days?: boolean;  // under 18: at least 18 calendar days (Youth Labour Law §27)
  turned_18?: string | null;  // the day inside the year on which youth_days stop
  week_type_segments: VacationWeekTypeSegment[];
  weighted_base_days: number;
  entitled_days: number;
  avg_daily_salary: number;
  year_value: number;
  claimable_fraction?: number | null;  // 1.0=full, 0.0=excluded, 0<x<1=partial (split by limitation)
  // Used-days deduction (backend Phase 3)
  used_days_applied?: number;
  used_days_value?: number;
  net_days?: number;
  net_value?: number;
  claimable_days?: number;
  claimable_value?: number;
}

export interface VacationResult {
  entitled: boolean;
  industry: string;
  seniority_basis: string;  // "employer" | "industry"
  years: VacationYearData[];
  grand_total_days: number;
  grand_total_value: number;
  claimable_total_days?: number;  // Days after limitation (computed by backend)
  deduct_used_days?: boolean;
  used_days_order?: string;
  used_days_input?: number;
  grand_total_used_days?: number;
  grand_total_used_value?: number;
  used_days_unallocated?: number;
  grand_total_net_days?: number;
  grand_total_net_value?: number;
}

export interface PensionMonthData {
  month: [number, number];
  month_start: string;
  salary_monthly: number;
  job_scope: number;
  pension_rate: number;
  base_value?: number;
  // Cleaning order §9(b): contributions on recreation, OT / rest-day pay and travel
  recreation_addition?: number;
  ot_addition?: number;
  travel_addition?: number;
  seniority_bonus_addition?: number;
  month_value: number;
}

export interface PensionResult {
  entitled: boolean;
  industry: string;
  months: PensionMonthData[];
  grand_total_value: number;
  /** Work that started again after a break of more than 6 months, where a waiting period applies */
  restarts_after_long_break?: string[];
}

// Training Fund types
interface TrainingFundSegment {
  days: number;
  days_total: number;
  employer_rate: number;
  employee_rate: number;
  eligible: boolean;
  tier_source: 'industry' | 'custom';
  segment_required: number;
}

export interface TrainingFundMonthDetail {
  month: [number, number];
  effective_period_id: string;
  salary_base: number;
  recreation_component: number;
  total_regular_hours: number;        // from PMR
  month_total_regular_hours: number;  // from MonthAggregate
  hours_weight: number;               // = total / month_total
  eligible_this_month: boolean;
  seniority_years: number | null;
  is_split_month: boolean;
  month_required: number;
  segments: TrainingFundSegment[];
}

interface TrainingFundMonthlyBreakdown {
  month: [number, number];
  claim_amount: number;
}

export interface TrainingFundResult {
  eligible: boolean;
  ineligible_reason: string | null;
  industry: string;
  is_construction_foreman: boolean;
  used_custom_tiers: boolean;
  recreation_pending: boolean;
  monthly_detail: TrainingFundMonthDetail[];
  required_total: number;
  actual_deposits: number;
  claim_before_deductions: number;
  monthly_breakdown: TrainingFundMonthlyBreakdown[];
}

interface TravelWeekDetail {
  week_start: string;
  week_end: string;
  effective_period_id: string;
  work_days: number;
  week_pattern: string;  // "full_lodging" | "daily_return" | "no_lodging"
  travel_days: number;
  daily_rate: number;
  week_travel_value: number;
}

export interface TravelMonthlyBreakdown {
  month: [number, number];
  travel_days: number;
  commute_days: number;  // of travel_days: daily trips from home (claim wording)
  claim_amount: number;
}

export interface TravelResult {
  industry: string;
  daily_rate: number;
  distance_km: number | null;
  distance_tier: string | null;  // "standard" | "far" | null
  /** Halls: split work days (two shifts on one date), paid twice (order §60) */
  split_days?: number;
  /** What the form lacks for travel: "route" | "daily_cost" | "home_cost" */
  missing_details?: string[];
  cost_day?: number | null;
  cost_one_way?: number | null;
  has_lodging: boolean;
  lodging_periods_count: number;
  weekly_detail: TravelWeekDetail[];
  monthly_breakdown: TravelMonthlyBreakdown[];
  grand_total_travel_days: number;
  grand_total_value: number;
  claim_before_deductions: number;
}

// Meal Allowance (אש"ל) types
export interface MealAllowanceMonthlyBreakdown {
  month: [number, number];
  nights: number;
  nightly_rate: number;
  claim_amount: number;
}

export interface MealAllowanceResult {
  entitled: boolean;
  not_entitled_reason: string | null;  // "not_construction" | "no_lodging_input" | "disabled" | "own_choice" | "demand_not_shown"
  demand_basis?: string | null;  // "employer" | "circumstances" | "lawyer"
  no_transport?: boolean | null;
  late_finish?: boolean | null;
  far_from_home?: boolean | null;
  industry: string;
  monthly_breakdown: MealAllowanceMonthlyBreakdown[];
  grand_total_nights: number;
  grand_total_value: number;
  claim_before_deductions: number;
}

// Seniority bonus (תוספת ותק) by the industry order
export interface SeniorityBonusMonthDetail {
  month: [number, number];
  effective_period_id: string;
  completed_years: number;
  counted_years: number;
  rate: number;
  base: number;
  offset?: number;  // tariff_gap: the wage's excess over the minimum (× scope)
  claim_amount: number;
}

export interface SeniorityBonusResult {
  entitled: boolean;
  industry: string;
  unit: string;  // "hour" | "month_fixed" | "percent" | "tariff_gap"
  source?: string;
  monthly_breakdown: SeniorityBonusMonthDetail[];
  grand_total: number;
}

export interface IndustryAllowanceMonthDetail {
  month: [number, number];
  effective_period_id: string;
  basis: string;  // "work_days" | "monthly_wage" | "job_scope"
  base: number;
  rate: number;
  claim_amount: number;
  shifts?: number;  // shift supplement: shifts of the month and their working hours
  shift_hours?: number;
}

export interface IndustryAllowanceResult {
  entitled: boolean;
  right_id: string;  // "daily_meals" | "shift_supplement" | "annual_grant" | "meal_money" | "family_allowance"
  industry: string;
  source?: string;
  spouse_status?: string;
  monthly_breakdown: IndustryAllowanceMonthDetail[];
  grand_total: number;
}

export interface TravelTimeMonthDetail {
  month: [number, number];
  effective_period_id: string;
  site: number;  // place in input.work_sites
  days: number;
  trips: number;
  hours: number;
  rate: number;
  claim_amount: number;
}

export interface TravelTimeResult {
  entitled: boolean;
  source?: string;
  sites: { minutes_beyond: number | null; days: number; status: string }[];  // "counted" | "near" | "missing" | "no_days"
  monthly_breakdown: TravelTimeMonthDetail[];
  grand_total: number;
  not_entitled_reason?: string | null;  // "no_sites" | "missing" | "near" | "no_days"
}

export interface FreezePeriodApplied {
  name: string;
  start_date: string;
  end_date: string;
  days: number;
}

export interface LimitationWindow {
  type_id: string;
  type_name: string;
  base_window_start: string;
  effective_window_start: string;
  /** The first day claimed of what is paid by the month: the month at the window's start is whole */
  claim_start: string;
  freeze_periods_applied: FreezePeriodApplied[];
  claimable_duration?: { display: string; days?: number };
}

export interface TimelineWorkPeriod {
  start_date: string;
  end_date: string;
}

interface TimelineSummary {
  total_employment_days: number;
  claimable_days_general: number;
  excluded_days_general: number;
  claimable_days_vacation?: number;
  excluded_days_vacation?: number;
  total_freeze_days: number;
}

export interface PartialMonth {
  month: [number, number];  // (year, month)
  full_amount: number;
  fraction: number;
  claimable_amount: number;
}

export interface LimitationRightResult {
  limitation_type_id?: string;
  full_amount?: number;
  claimable_amount?: number;
  excluded_amount?: number;
  claimable_duration?: { display: string; days?: number; years_whole?: number; months_remainder?: number };
  excluded_duration?: { display: string; days?: number; years_whole?: number; months_remainder?: number } | null;
  partial_months?: PartialMonth[] | null;
}

export interface LimitationResults {
  windows: LimitationWindow[];
  timeline_data: {
    filing_date?: string;
    employment_start?: string;
    employment_end?: string;
    limitation_windows?: LimitationWindow[];
    freeze_periods?: FreezePeriodApplied[];
    work_periods?: TimelineWorkPeriod[];
    summary: TimelineSummary;
  };
  per_right?: Record<string, LimitationRightResult>;
}

export interface TotalEmployment {
  first_day?: string;
  last_day?: string;
  total_duration: { display: string };
  worked_duration: { display: string };
  gap_duration: { display: string };
  periods_count: number;
  gaps_count: number;
}

export interface SeniorityTotals {
  at_defendant_months: number;
  at_defendant_years: number;
  total_industry_months: number;
  total_industry_years: number;
  prior_seniority_months: number;
}

export interface DeductionResult {
  right_id?: string;
  calculated_amount?: number;
  deduction_amount?: number;
  net_amount?: number;
  show_deduction: boolean;
  show_right?: boolean;
  warning?: boolean;  // deduction ≥ calculated: the whole right is deducted
}

export interface EffectivePeriodData {
  id: string;
  start: string;
  end: string;
  salary_amount: number;
  salary_type: string;
  salary_net_or_gross: string;
}

export interface PeriodMonthRecord {
  effective_period_id: string;
  month: [number, number];
  work_days_count: number;
  shifts_count: number;
  avg_regular_hours_per_day: number;
  avg_regular_hours_per_shift: number;
  salary_input_amount: number;
  salary_input_type: string;
  salary_input_net_or_gross: string;
  salary_gross_amount: number;
  /** Net wage only: the month's net, the gross that leaves it, gross ÷ net and every step */
  net_monthly_basis?: number | null;
  gross_monthly_basis?: number | null;
  net_to_gross_ratio?: number | null;
  net_to_gross?: NetToGrossData | null;
  net_to_gross_method?: 'brackets' | 'fixed_12' | null;
  minimum_wage_value: number;
  minimum_wage_type: string;
  minimum_applied: boolean;
  /** Construction: "tariff" when the order's tariff wage (industry minimum) was higher */
  minimum_source?: string;
  minimum_youth_factor?: number | string | null;
  /** Only in a month whose youth share changes at a birthday (factor null = from age 18) */
  minimum_youth_parts?: { days: number; factor: number | string | null; minimum: number }[] | null;
  tariff_grade?: number | null;
  tariff_monthly?: number | null;
  industry_min_monthly?: number | null;
  industry_min_hourly?: number | null;
  /** Global daily / per-shift wage: the hours of a full day it pays for (8.4 / 8; 8 for a minor) */
  daily_pay_covers_hours?: number | null;
  /** Daily / per-shift wage by the regular day, but no day length holds a majority of the pattern's days */
  no_regular_day?: boolean;
  minimum_gap: number;
  effective_amount: number;
  salary_hourly: number;
  salary_daily: number;
  salary_monthly: number;
  /** The hours the input was divided by (day / shift hours, 182 × scope, 1 for hourly) */
  salary_unit_hours?: number;
  /** hourly × these = salary_monthly: 182, fewer for a minor's monthly wage */
  salary_month_hours?: number;
  /** The hours of a day's pay (hourly × these = salary_daily) */
  salary_day_hours?: number;
  /** How the hours were chosen: full_day | full_day_youth | full_day_youth_18 (a minor's 8-hour day; the month of the 18th birthday) | longest_day | average | average_paid (daily / per shift; regular / no_regular_day in cases calculated before 20.12.2026), hourly_full_day | hourly_longest_day (hourly), else the salary type */
  salary_hours_basis?: string;
  /** The pattern's day lengths: [net hours, number of days] (daily / per shift) */
  pattern_day_lengths?: [number, number][];
}

export interface MonthAggregate {
  month: [number, number];
  total_regular_hours: number;
  total_ot_hours: number;
  total_work_days: number;
  total_shifts: number;
  full_time_weekly_hours: number;
  pattern_weekly_hours: number;
  employed_days: number;
  days_in_month: number;
  raw_scope: number;
  job_scope: number;
}

/** The gross-up of a net wage (backend modules/net_to_gross.py to_record) */
export interface NetToGrossData {
  tax_year: number;
  residency: 'resident' | 'non_resident' | 'area';
  /** A resident under 18: no national insurance and no health tax were deducted */
  ni_minor?: boolean;
  credit_points: number;
  credit_point_value: number;
  other_income: number;
  annual_income: number;
  brackets: { low: number; high: number | null; rate: number; income: number; tax: number }[];
  annual_tax_before_credits: number;
  annual_credit_points: number;
  annual_pension_credit: number;
  income_tax: number;
  ni_threshold: number;
  ni_reduced_part: number;
  ni_full_part: number;
  ni_reduced_rate: number;
  ni_full_rate: number;
  health_reduced_rate: number;
  health_full_rate: number;
  national_insurance: number;
  health: number;
  employee_pension_rate: number;
  employee_pension: number;
  total_deductions: number;
  check_net: number;
  weekly_hours: number;
  avg_day_hours: number;
  avg_shift_hours: number;
}
