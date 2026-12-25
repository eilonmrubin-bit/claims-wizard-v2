/**
 * TypeScript types for Claims Wizard frontend.
 * Maps to backend SSOT structures.
 */

import type { IntakeData } from './app/intake/intake';

export interface CaseMetadata {
  case_name: string;
  notes: string;
  /** Free notes of the other form sections, by section key (app/constants.ts FORM_SECTIONS) */
  section_notes?: Record<string, string>;
}

export type WorkerStatus = 'resident' | 'foreign_care' | 'foreign_other' | 'palestinian' | 'no_permit';

export type NetToGrossMethod = 'brackets' | 'fixed_12';

export interface PersonalDetails {
  id_number?: string;
  first_name?: string;
  last_name?: string;
  birth_year: number;
  /** Full birth date (ISO), optional: asked for when the worker may have started under 18. Its year = birth_year */
  birth_date?: string | null;
  /** Net → gross gross-up only (user, 13.12.2026). Default: non-resident, no credit points */
  residency?: 'resident' | 'non_resident' | 'area';
  tax_credit_points?: number | null;
  /** Credit points per tax year by worker type (helper table, user 16.12.2026); null = tax_credit_points */
  worker_status?: WorkerStatus | null;
  /** How a net wage becomes gross: by the tax brackets (default) or a fixed 12% (user, 13.12.2026) */
  net_to_gross_method?: NetToGrossMethod;
  marital_status?: 'single' | 'married' | 'divorced' | 'widowed' | null;
}

/** Defendant's role in a claim against several defendants (statement of claim only) */
export type DefendantRole = 'employer' | 'owner' | 'manpower' | 'user_company';

/** How the claim refers to a defendant: a company (נתבעת, ח.פ), a man (נתבע) or a woman (נתבעת) */
export type DefendantKind = 'company' | 'male' | 'female';

export interface DefendantDetails {
  name?: string;
  id_number?: string;
  address?: string;
  notes?: string;
  role?: DefendantRole;
  /** Chosen by hand in an older version (further defendants; the first one's is
   *  claim_document.defendant_gender). Replaced by kind. */
  gender?: 'male' | 'female';
  /** Company / man / woman, chosen by hand. Absent = detected from the name and id. */
  kind?: DefendantKind;
}

export interface TimeRange {
  start_time: string; // HH:MM:SS
  end_time: string;
}

// Pattern types for Level A/B/C patterns
export type PatternType = 'weekly_simple' | 'cyclic' | 'statistical';
export type HolidayEveWork = 'as_eve_of_rest' | 'regular' | 'none';

export type DayType = 'regular' | 'eve_of_rest' | 'rest_day' | 'night';
export type CountPeriod = 'weekly' | 'monthly';
export type NightPlacement = 'employer_favor' | 'employee_favor' | 'average';
export type ShiftInputMode = 'time_range' | 'duration';
export type ShiftType = 'day' | 'night';

// Level C (Statistical) input structures
export interface DayTypeInput {
  type_id: DayType;
  count: number;           // average days per week/month
  count_period: CountPeriod;
  hours: number;           // gross hours including break (duration mode)
  break_minutes: number;   // 0-180, integer
  shift_start?: string;    // HH:mm:ss — for time_range mode
  shift_end?: string;      // HH:mm:ss — for time_range mode
}

export interface PatternLevelC {
  day_types: DayTypeInput[];
  night_placement: NightPlacement;
  input_mode?: ShiftInputMode;  // 'time_range' | 'duration' — default 'duration'
}

// Shift entry with per-shift break
export interface ShiftEntry {
  start_time: string;
  end_time: string;
  break_minutes: number;        // 0 = no break
  // Duration mode fields (optional)
  shift_type?: ShiftType;       // 'day' | 'night'
  duration_hours?: number;      // gross hours
  anchor?: 'starts_here' | 'ends_here';  // for overnight shifts — default 'starts_here'
  break_start?: string;         // exact break start kept from an imported break (else the break is centred)
}

// Level A per-day structure
export interface PerDayShifts {
  shifts: ShiftEntry[];
  breaks?: TimeRange[];         // imported (backend-format) days: breaks as time ranges, shifts without break_minutes
}

// Level B (Cyclic) structures
export interface WeekPattern {
  work_days: number[];
  per_day: Record<number, PerDayShifts>;
  repeats?: number;  // default 1, min 1 — number of times this week appears in cycle
}

export interface PatternLevelB {
  cycle: WeekPattern[];
  cycle_length: number;
}

// Pattern source for backend
export interface PatternSource {
  id: string;
  type: PatternType;
  start: string;
  end: string;
  level_c_data?: PatternLevelC;
  level_b_data?: PatternLevelB;
}

export interface EmploymentPeriod {
  id: string;
  start: string; // YYYY-MM-DD
  end: string;
}

export interface WorkPattern {
  id: string;
  start: string;
  end: string;
  /** Employment periods these dates follow (app/snapDates.ts). Form only: the calculation reads the dates */
  snap_ids?: string[];
  pattern_type?: PatternType;     // default 'weekly_simple'
  work_days: number[];            // 0=Sunday..6=Saturday
  default_shifts: TimeRange[];
  default_breaks: TimeRange[];
  // Level A enhanced - per-day overrides
  input_mode?: ShiftInputMode;    // 'time_range' or 'duration'
  per_day?: Record<number, PerDayShifts>;
  // Level B - cyclic patterns
  level_b?: PatternLevelB;
  // Level C - statistical patterns
  level_c?: PatternLevelC;
}

export interface SalaryTier {
  id: string;
  start: string;
  end: string;
  /** Employment periods these dates follow (app/snapDates.ts). Form only: the calculation reads the dates */
  snap_ids?: string[];
  amount: string;
  type: 'hourly' | 'daily' | 'monthly' | 'per_shift';
  net_or_gross: 'net' | 'gross';
  /** Global pay: a fixed amount that does not grow with overtime (base of OT hours claimed too) */
  is_global?: boolean;
  /** Daily / per-shift wage: the hours it is divided by. Missing = 'regular' (the regular work day) */
  /** 'regular' (default) = a legal full day, 8 / 8.4 h (user decision 20.12.2026); 'average' = the pattern average */
  day_hours_basis?: 'regular' | 'average';
  /** Monthly wage cut for every day not worked: monthly ÷ absence_divisor_days a day */
  absence_deduction?: boolean;
  /** The days the monthly wage was divided by for each absence (e.g. 24) */
  absence_divisor_days?: string;
}

export type SeniorityMethod = 'prior_plus_pattern' | 'total_plus_pattern' | 'matash_pdf';

export interface SeniorityInput {
  method: SeniorityMethod;
  prior_months?: number;              // Method א - prior seniority before defendant
  total_industry_months?: number;     // Method ב - total industry seniority
  // UI only (the calculation ignores them): the unit each value is shown and entered in.
  // The value itself is always stored in months.
  prior_unit?: 'months' | 'years';
  total_unit?: 'months' | 'years';
}

export type RestDay = 'saturday' | 'friday' | 'sunday';

export type District = 'jerusalem' | 'tel_aviv' | 'haifa' | 'south' | 'galil';

export type TerminationReason = 'fired' | 'resigned_as_fired' | 'resigned' | 'other_stop';

export type SeniorityType = 'industry' | 'employer';

export interface TrainingFundTier {
  seniority_type: SeniorityType;  // industry = ותק ענפי, employer = ותק אצל מעסיק
  from_months: number;     // Starting seniority in months
  to_months: number | null;  // Ending seniority in months, null = infinity
  employer_rate: string;   // Decimal as string, e.g. "0.075"
}

// Travel allowance types - Period-based LodgingInput with VisitGroups
export type LodgingPatternType = 'none' | 'weekly' | 'monthly';

export interface VisitGroup {
  id: string;
  nights_per_visit: number;  // >= 1
  count: number;             // >= 1, visits per week or month
}

export interface LodgingPeriod {
  id: string;
  start: string | null;      // YYYY-MM-DD or null
  end: string | null;        // YYYY-MM-DD or null
  snap_to: 'employment_period' | 'work_pattern' | null;
  snap_ref_id: string | null;
  pattern_type: LodgingPatternType;
  cycle_weeks: number;       // relevant only when pattern_type === 'weekly'. Default: 1
  visit_groups: VisitGroup[];
}

export interface LodgingInput {
  periods: LodgingPeriod[];
}

/** A work site of a renovation worker, for the travel time beyond 50 km each way (travel SKILL §Travel Time) */
export interface WorkSite {
  id: string;
  place?: string;
  /** Empty = from the start / to the end of the employment */
  start?: string | null;
  end?: string | null;
  /** Work days at the site each week or month. Empty = every work day not given to another site */
  days?: number | null;
  days_unit?: 'week' | 'month';
  /** Where the trip began: his home, an apartment, or where the employer picked him up */
  origin?: 'home' | 'employer_apartment' | 'own_apartment' | 'pickup';
  distance_km?: number | null;
  travel_minutes?: number | null;
  /** The distance and the time are the app's estimate, not yet checked (yellow in the claim) */
  estimated?: boolean;
}

/** Details used only by the statement-of-claim export (כתב תביעה) */
export interface ClaimManager {
  role: string;
  name: string;
}

export interface ClaimDocumentInput {
  court_city?: string;
  case_number?: string;
  plaintiff_residence?: string;
  /** The language of the affidavit's opening. Unset = asked at export */
  deponent_language?: 'arabic' | 'hebrew';
  job_title?: string;
  work_conditions?: string;
  additional_facts?: string;
  hours_full_version?: string;  // גרסת התובע המלאה לשעות העבודה, כשהוזן הצד הנמוך שלה
  termination_details?: string;
  /** Wording of the claim document only: תובע / תובעת (default male) */
  plaintiff_gender?: 'male' | 'female';
  /** נתבעת / נתבע (default female) */
  /** Chosen by hand in an older version; now defendant_details.kind */
  defendant_gender?: 'male' | 'female';
  /** with = a work permit from the defendant (the מת"ש reports paragraph) | without. Unset = not stated */
  work_permit?: 'with' | 'bought' | 'without';
  /** Who managed the plaintiff day to day */
  managers?: ClaimManager[];
  /** The defendant deducted the work-permit cost from the wage: nominal ₪ a month, months "YYYY-MM"
   *  (empty = the employment's first / last month). Unset = no deduction */
  permit_deduction?: { monthly_amount: number; start: string; end: string } | null;
  /** none / fictitious → §26 exemplary damages in the claim. Unset = not stated */
  payslips?: 'received' | 'none' | 'fictitious';
  /** Where the plaintiff slept. home = lodging periods not used; only sites reduces travel; own_apartment = no meal allowance. Unset + lodging periods = as sites (saved clients) */
  lodging_place?: 'home' | 'sites' | 'employer_apartment' | 'own_apartment';
  /** Construction, who demanded the lodging (meal-allowance SKILL §3.2). Unset = not stated */
  lodging_demand?: 'employer' | 'no_way_home' | 'own_choice';
  lodging_demand_details?: string;
  /** The employer drove the worker home every day. Unset = not stated */
  employer_transport?: boolean;
  /** Claim אש"ל although one of the three circumstances is missing */
  lodging_claim_anyway?: boolean;
  /** Round-trip cost of a trip home, ₪ */
  home_travel_cost?: number;
  /** No notice to the employee and no contract → notice-law damages in the claim */
  no_employment_notice?: boolean;
  /** Signed a contract in Hebrew only, which the worker cannot read: not a notice to the employee */
  contract_hebrew_only?: boolean;
  /** Resigned as if fired (section 11(a)): the reason */
  resignation_reason?: 'wage_withholding' | 'pay_cut' | 'no_payslips' | 'humiliation';
  /** Fired without prior notice (default true): notice pay = the monthly salary unless typed */
  no_prior_notice?: boolean;
  /** Fired without a hearing (default true): unlawful dismissal component, 5,000 ₪ unless typed */
  no_hearing?: boolean;
  /** unpaid_wages | prior_notice | unlawful_dismissal | section_26 | notice_law → amount.
   *  section_26 / notice_law: only when the facts above include them; no amount = 5,000 / 15,000.
   *  notice_law is written into a new client from the settings when it is created (user, 21.12.2026). */
  manual_items?: Record<string, number>;
  /** Different defendants in different periods: amounts split per group in the claim. Dates outside every range = all defendants */
  defendant_periods?: DefendantPeriod[];
}

export interface DefendantPeriod {
  start: string;
  end: string;
  /** Places in the form: 0 = defendant_details, k = additional_defendants[k-1] */
  defendants: number[];
}

export type HolidayId =
  | 'rosh_hashana_1' | 'rosh_hashana_2' | 'yom_kippur' | 'sukkot' | 'shmini_atzeret'
  | 'pesach' | 'pesach_7' | 'yom_haatzmaut' | 'shavuot';

export interface HolidayWorkException {
  year: number;
  holiday_id: HolidayId;
  worked: boolean;
}

export interface SSOTInput {
  case_metadata: CaseMetadata;
  personal_details: PersonalDetails;
  defendant_details: DefendantDetails;
  /** Defendants 2, 3, ... sued jointly and severally ("ביחד ולחוד"); statement of claim only */
  additional_defendants?: DefendantDetails[];
  employment_periods: EmploymentPeriod[];
  work_patterns: WorkPattern[];
  salary_tiers: SalaryTier[];
  rest_day: RestDay;
  /** The employer gave a clear notice of the weekly rest hours (user, 25.12.2026). Missing = no */
  rest_hours_notice?: boolean;
  district: District;
  industry: string;
  /** Certified construction foreman (training fund, construction only) */
  is_construction_foreman?: boolean;
  is_cleaning_supervisor?: boolean;
  /** Construction: renovation work at an employer whose main business is renovation (order 2015 §6(ו)-(ז)) */
  is_renovation_worker?: boolean;
  /** Renovation worker: work days a week with a meal from the employer (0-7). Unset = not stated */
  employer_meal_days?: number | null;
  filing_date?: string | null;
  /** Worked on holidays that fell on pattern work days (default false since 12.12.2026) */
  worked_on_holidays?: boolean;
  /** The holidays he worked, one by one (user, 24.12.2026). Missing = all or none, by worked_on_holidays */
  worked_holidays?: HolidayId[] | null;
  /** One holiday in one year that differs from worked_holidays */
  worked_holiday_exceptions?: HolidayWorkException[];
  /** Work on a holiday eve: as on the eve of the rest day (default), as the pattern, or not worked */
  holiday_eve_work?: HolidayEveWork;
  termination_reason?: TerminationReason | null;
  seniority_input: SeniorityInput;
  right_toggles: Record<string, Record<string, boolean>>;
  deductions_input: Record<string, string>;
  right_specific_inputs: Record<string, Record<string, unknown>>;
  claim_document?: ClaimDocumentInput;
  pattern_sources?: PatternSource[];
  training_fund_tiers?: TrainingFundTier[];
  // Travel allowance (the distance: construction only)
  travel_distance_km?: number | null;
  /** Actual cost of a work day's travel, home to work and back; the calculation takes the lower of it and the cap */
  travel_daily_fare?: number | null;
  /** The legs of the way to work and the cost of each, as written in the claim */
  travel_route?: string;
  lodging_input?: LodgingInput | null;
  /** Renovation worker only */
  work_sites?: WorkSite[];
  /** Intake data from an external intake tool (e.g. WhatsApp bot): saved and shown, never calculated */
  intake?: IntakeData;
}

export type HourlyBasis = 'legal' | 'actual_hours';
export type ClaimScope = 'legal' | 'premium_only';

/** The alternative calculation, chosen in the results side panel (never saved, never the claim) */
export interface AlternativeOptions {
  net_as_gross: boolean;
  /** the employee pension share in the gross-up: by the payslips fact (fictitious → with), or forced */
  employee_pension: 'auto' | 'with' | 'without';
  hourly_basis: HourlyBasis;
  claim_scope: ClaimScope;
  monthly_ot_cap: number | null;
  /** overtime in a 5-day week: above the law's 8.4 hours a day, or above 9 */
  daily_threshold: 'legal' | 'nine';
  /** gardening by the general law, without the agriculture order */
  gardening_general_law: boolean;
}

export interface ApiError {
  phase: string;
  module: string;
  errors: Array<{
    type: string;
    message: string;
    details: Record<string, unknown>;
  }>;
}

