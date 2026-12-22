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
}

export interface PresentationData {
  screen?: Record<string, RightScreenData>;
  limitation_by_right?: LimitationByRightData;
  facts?: FactsData;
  gross_up?: GrossUpRowData[];
  gross_up_all?: GrossUpRowData[];
}
