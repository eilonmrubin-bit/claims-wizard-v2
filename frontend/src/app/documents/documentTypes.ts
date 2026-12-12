/** Shapes of the "מסמכים" tab (docs/skills/document-import/SKILL.md). Values come from the server. */
import type { SalaryTier, WorkPattern } from '../../types';

export type RateType = 'hourly' | 'daily' | 'monthly';

/** One payslip month as typed (or read) in the payslips table; kept with the client */
export interface PayslipRowInput {
  key: string;
  month: string;          // YYYY-MM
  rate_type: RateType;
  rate: string;
  gross_total?: string;
  source?: string;
}

export interface DocumentsInput {
  payslips?: PayslipRowInput[];
}

export interface ReadIssue { row: number; message: string }

export interface StatsRow {
  covered_from: string;
  covered_to: string;
  covered_days: number;
  work_days: number;
  hours: number;
  weeks: number;
  rest_day_days: number;
  eve_of_rest_days: number;
  avg_days_per_week: number;
  avg_hours_per_day: number;
  avg_hours_per_week: number;
  explain: Record<string, string>;
  month?: string;
  label?: string;
}

export interface AttendanceDayRow {
  date: string;
  shifts: { start_time: string; end_time: string }[];
  break_minutes: number;
  hours_only: number | null;
  net_hours: number;
  source_rows: number[];
}

export interface AttendanceResult {
  error: string | null;
  file_name: string;
  sheet?: string;
  header_row?: number;
  columns?: Record<string, string>;
  issues?: ReadIssue[];
  days?: AttendanceDayRow[];
  summary?: {
    first_day: string;
    last_day: string;
    months: StatsRow[];
    missing_months: string[];
    segments: StatsRow[];
    years: StatsRow[];
    total: StatsRow;
  };
  proposal?: {
    employment_period: { start: string; end: string };
    work_patterns: WorkPattern[];
  };
}

export interface PayslipResult {
  tiers: { tier: SalaryTier; months: string[]; explain: string }[];
  missing_months: string[];
  issues: string[];
}
