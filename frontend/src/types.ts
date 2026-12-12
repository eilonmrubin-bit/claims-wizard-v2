/**
 * TypeScript types for Claims Wizard frontend.
 * Maps to backend SSOT structures.
 */

import type { IntakeData } from './app/intake/intake';
import type { DocumentsInput } from './app/documents/documentTypes';

export interface CaseMetadata {
  case_name: string;
  notes: string;
}

export interface PersonalDetails {
  id_number?: string;
  first_name?: string;
  last_name?: string;
  birth_year: number;
}

/** Defendant's role in a claim against several defendants (statement of claim only) */
export type DefendantRole = 'employer' | 'owner' | 'manpower' | 'user_company';

export interface DefendantDetails {
  name?: string;
  id_number?: string;
  address?: string;
  notes?: string;
  role?: DefendantRole;
  /** Further defendants only; the first one's gender is claim_document.defendant_gender */
  gender?: 'male' | 'female';
}

export interface TimeRange {
  start_time: string; // HH:MM:SS
  end_time: string;
}

// Pattern types for Level A/B/C patterns
export type PatternType = 'weekly_simple' | 'cyclic' | 'statistical';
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
  /** Every documented day of an attendance report (document import): the only work days of the pattern */
  daily_overrides?: Record<string, { shifts: TimeRange[]; breaks?: TimeRange[] }>;
  /** Set when the pattern or tier was created from documents (document import) */
  source?: DocumentSource;
}

/** Where an imported pattern / tier came from (docs/skills/document-import/SKILL.md) */
export interface DocumentSource {
  kind: 'attendance' | 'payslips';
  file_name?: string;
  days?: number;     // attendance: documented days
  months?: number;   // payslips: payslip months
}

export interface SalaryTier {
  id: string;
  start: string;
  end: string;
  amount: string;
  type: 'hourly' | 'daily' | 'monthly' | 'per_shift';
  net_or_gross: 'net' | 'gross';
  /** Global pay: a fixed amount that does not grow with overtime (base of OT hours claimed too) */
  is_global?: boolean;
  /** Daily / per-shift wage: the hours it is divided by. Missing = 'regular' (the regular work day) */
  day_hours_basis?: 'regular' | 'average';
  /** Monthly wage cut for every day not worked: monthly ÷ absence_divisor_days a day */
  absence_deduction?: boolean;
  /** The days the monthly wage was divided by for each absence (e.g. 24) */
  absence_divisor_days?: string;
  source?: DocumentSource;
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

export type TerminationReason = 'fired' | 'resigned_as_fired' | 'resigned';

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

/** Details used only by the statement-of-claim export (כתב תביעה) */
export interface ClaimManager {
  role: string;
  name: string;
}

export interface ClaimDocumentInput {
  court_city?: string;
  case_number?: string;
  plaintiff_residence?: string;
  job_title?: string;
  work_conditions?: string;
  additional_facts?: string;
  termination_details?: string;
  /** Wording of the claim document only: תובע / תובעת (default male) */
  plaintiff_gender?: 'male' | 'female';
  /** נתבעת / נתבע (default female) */
  defendant_gender?: 'male' | 'female';
  /** with = a work permit from the defendant (the מת"ש reports paragraph) | without. Unset = not stated */
  work_permit?: 'with' | 'without';
  /** Who managed the plaintiff day to day */
  managers?: ClaimManager[];
  /** none / fictitious → §26 exemplary damages in the claim. Unset = not stated */
  payslips?: 'received' | 'none' | 'fictitious';
  /** Where the plaintiff slept (lodging fact paragraph; how often he went home comes from lodging_input) */
  lodging_place?: 'sites' | 'employer_apartment' | 'own_apartment';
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
   *  section_26 / notice_law: only when the facts above include them; no amount = 5,000 / the notice-law default in the settings (15,000) */
  manual_items?: Record<string, number>;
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
  district: District;
  industry: string;
  /** Certified construction foreman (training fund, construction only) */
  is_construction_foreman?: boolean;
  filing_date?: string;
  /** Worked on holidays that fell on pattern work days (default true) */
  worked_on_holidays?: boolean;
  termination_reason?: TerminationReason;
  seniority_input: SeniorityInput;
  right_toggles: Record<string, Record<string, boolean>>;
  deductions_input: Record<string, string>;
  right_specific_inputs: Record<string, Record<string, unknown>>;
  claim_document?: ClaimDocumentInput;
  pattern_sources?: PatternSource[];
  training_fund_tiers?: TrainingFundTier[];
  // Travel allowance (construction only)
  travel_distance_km?: number | null;
  /** Wood (up to 20 workers), agriculture, gardening: actual public-transport fare per work day */
  travel_daily_fare?: number | null;
  lodging_input?: LodgingInput | null;
  // Overtime alternative calculations (negotiation only, never in the claim)
  overtime_alternatives?: OvertimeAlternative[];
  /** Intake data from an external intake tool (e.g. WhatsApp bot): saved and shown, never calculated */
  intake?: IntakeData;
  /** Document import (tab "מסמכים"): payslip rows typed or read, kept with the client. Never calculated */
  documents?: DocumentsInput;
}

export type HourlyBasis = 'legal' | 'actual_hours';
export type ClaimScope = 'legal' | 'premium_only';

export interface OvertimeAlternative {
  id: string;
  name: string;
  hourly_basis: HourlyBasis;
  claim_scope: ClaimScope;
  monthly_ot_cap: number | null; // null = all hours; up to 60 (amendment 24)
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

export interface CalculateResponse {
  success: boolean;
  ssot?: Record<string, unknown>;
  errors?: ApiError;
}
