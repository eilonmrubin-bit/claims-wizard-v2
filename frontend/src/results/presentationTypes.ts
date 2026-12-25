import type { NetToGrossData } from './types';

/**
 * SSOT layer 8 (presentation/SKILL.md): the figures the results screen shows, worked out once in
 * the backend module `presentation`. The screen only picks and formats them.
 */

/** A run of consecutive months with the same net wage and gross-up (backend modules/presentation_gross.py). */
export interface GrossUpRowData {
  first: [number, number];
  last: [number, number];
  months: [number, number][];
  tax_year: number;
  input_amount: number;
  input_type: string;
  net_month: number;
  gross_month: number;
  ratio: number;
  residency: string;
  details: NetToGrossData;
  gross_amount: number;
  total_deductions: number;
  units_per_month: number | null;
}

/** A period × month's figures for the "איך חושב השכר" steps */
export interface SalaryRecordFactsData {
  effective_period_id: string;
  month: [number, number];
  pattern_days: number;
  regular_days: number | null;
  regular_share: number | null;
  weekly_units: number;
  full_time_hours: number;
  monthly_scope: number;
  net_as_gross: boolean;
}

export interface FactsData {
  job_scope_average?: number | null;
  salary_records?: SalaryRecordFactsData[];
}

export interface LimitationByRightData {
  rows: { right_id: string; claim_share: number; bar_share: number }[];
  total_full: number;
  total_after: number;
  total_expired: number;
  excluded_by_type: Record<string, number>;
  freeze_days: Record<string, number>;
  extension_days: Record<string, number>;
}

export type ClaimStatusData = 'claimable' | 'partial' | 'excluded';

/** A year row of a right's breakdown (backend modules/presentation_screen.py) */
export interface ScreenYearData {
  year: number;
  months: number;
  status: ClaimStatusData;
  total: number;
  claimed: number;
  averages: Record<string, number>;
  counts: Record<string, number>;
  expired_part: number;
}

export interface RightScreenData {
  years: ScreenYearData[];
  active_years: ScreenYearData[];
  expired_years: ScreenYearData[];
  expired_total: number;
  expired_days: number;
  rates: number[];
  month_values: Record<string, number>;
  flags: Record<string, boolean>;
}

/** Overtime breakdown (backend modules/presentation_screen_ot.py) */
export interface OtTierData {
  tier: number;
  in_rest: boolean;
  full_hour: boolean;
  rate_pct: number;
  hours: number;
  amount: number;
  hour_claim: number;
  hours_after: number;
  amount_after: number;
}

export interface OtHoursData {
  shifts: number;
  regular: number;
  /** Regular hours of a Friday the industry order pays at 150% (agriculture, gardening) */
  order_friday?: number;
  rest_regular: number;
  /** 150, or the industry order's rate (agriculture and gardening: 175, metal over 20 workers: 200) */
  rest_regular_pct?: number;
  ot1: number;
  rest_ot1: number;
  ot2: number;
  rest_ot2: number;
  claim: number;
}

export interface OtPeriodData {
  period_id: string;
  first_month: [number, number] | null;
  last_month: [number, number] | null;
  last_shift_month: [number, number] | null;
  hourly_wage: number;
  salary_input: number;
  minimum_applied: boolean;
  completion_amount: number;
  shifts: number;
  total_hours: number;
  regular_hours: number;
  ot_hours: number;
  total_claim: number;
  status: ClaimStatusData;
  tiers: OtTierData[];
  tier_hours: number;
  tier_hours_after: number;
}

export interface OvertimeScreenData {
  total: OtPeriodData;
  periods: OtPeriodData[];
  expired_total: number;
  expired_shifts_total: number;
  hours: Record<string, OtHoursData>;
}

export interface PresentationData {
  summary_cuts?: { limitation: number; deductions: number };
  overtime_screen?: OvertimeScreenData;
  screen?: Record<string, RightScreenData>;
  limitation_by_right?: LimitationByRightData;
  facts?: FactsData;
  gross_up?: GrossUpRowData[];
  gross_up_all?: GrossUpRowData[];
}
