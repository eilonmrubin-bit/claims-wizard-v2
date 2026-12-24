import { describe, expect, it } from 'vitest';
import { salaryCalcSteps } from './salaryCalc';
import type { PeriodMonthRecord } from './types';
import type { SalaryRecordFactsData } from './presentationTypes';

const clean = (s: string) => s.replace(/[⁦-⁩]/g, '');

const yasser = {
  effective_period_id: 'ep1', month: [2016, 2], work_days_count: 22, shifts_count: 22,
  avg_regular_hours_per_day: 7.75, avg_regular_hours_per_shift: 7.75,
  salary_input_amount: 500, salary_input_type: 'daily', salary_input_net_or_gross: 'net',
  salary_gross_amount: 560, minimum_wage_value: 200, minimum_wage_type: 'hourly', minimum_applied: false,
  minimum_gap: 0, effective_amount: 560, salary_hourly: 560 / 7.75, salary_daily: 560,
  salary_monthly: (560 / 7.75) * 182, salary_unit_hours: 7.75, salary_day_hours: 7.75,
  salary_hours_basis: 'regular', pattern_day_lengths: [[7.75, 10], [4.75, 1]],
  net_monthly_basis: 10833.33, gross_monthly_basis: 12133.33,
  net_to_gross: { weekly_hours: 38.75, avg_day_hours: 7.75, avg_shift_hours: 7.75 },
} as unknown as PeriodMonthRecord;

// layer 8 figures of the record (backend presentation_facts.salary_record_facts)
const facts = {
  effective_period_id: 'ep1', month: [2016, 2], pattern_days: 11, regular_days: 10, regular_share: 10 / 11,
  weekly_units: 5, full_time_hours: 182, monthly_scope: 7.75 / 182, net_as_gross: false,
} as SalaryRecordFactsData;

describe('salaryCalcSteps', () => {
  it('daily net by the regular day (Yasser)', () => {
    const steps = salaryCalcSteps(yasser, facts).map(clean);
    // grossed up by the month's deductions, not a fixed 12% (user, 13.12.2026)
    // each number named (user, 20.12.2026)
    expect(steps).toContain('שכר נטו חודשי: 500.00 ₪ × 5 ימי עבודה בשבוע × 52 שבועות ÷ 12 חודשים = 10,833.33 ₪.');
    expect(steps).toContain('שכר ברוטו חודשי לאחר גילום (ראו "גילום נטו לברוטו"): 12,133.33 ₪.');
    expect(steps).toContain('שכר ברוטו: 500.00 ₪ × 12,133.33 ₪ ÷ 10,833.33 ₪ = 560.00 ₪ ליום.');
    expect(steps).toContain('השכר מחולק בשעות יום העבודה הרגיל, כלומר אורך היום שחל ברוב ימי הדפוס (10 מתוך 11 ימים בדפוס): 7.75 שעות ביום.');
    expect(steps).toContain('שכר שעתי: 560.00 ₪ ÷ 7.75 שעות = 72.26 ₪.');
    expect(steps).toContain('שכר חודשי למשרה מלאה: 72.26 ₪ × 182 שעות = 13,150.97 ₪.');
  });

  it('explains the average', () => {
    const steps = salaryCalcSteps({ ...yasser, salary_hours_basis: 'average', salary_unit_hours: 82.25 / 11 }, facts).map(clean);
    expect(steps.some((s) => s.includes('(10 ימים × 7.75 שעות + יום אחד × 4.75 שעות) ÷ 11 ימים = 7.48 שעות ביום'))).toBe(true);
  });

  it('daily by a legal full day (user, 20.12.2026)', () => {
    const r = { ...yasser, salary_input_net_or_gross: 'gross', salary_gross_amount: 510.19, effective_amount: 510.19,
      salary_hourly: 510.19 / 8, salary_daily: 510.19, salary_unit_hours: 8, salary_day_hours: 8,
      salary_hours_basis: 'full_day', pattern_day_lengths: [[9, 3], [16, 2], [12.5, 1]] } as PeriodMonthRecord;
    const steps = salaryCalcSteps(r, facts).map(clean);
    expect(steps).toContain('השכר מחולק ביום עבודה מלא (8.4 שעות, ובשבוע של שישה ימים 8 שעות), בלי קשר לאורך הימים בדפוס: 8 שעות ביום.');
    expect(steps).toContain('שכר שעתי: 510.19 ₪ ÷ 8 שעות = 63.77 ₪.');
  });

  it('hourly: a day = hourly × a legal full day', () => {
    const r = { ...yasser, salary_input_type: 'hourly', salary_input_net_or_gross: 'gross', salary_input_amount: 42.813,
      salary_gross_amount: 42.813, effective_amount: 42.813, salary_hourly: 42.813, salary_daily: 42.813 * 8,
      salary_unit_hours: 1, salary_day_hours: 8, salary_hours_basis: 'hourly_full_day' } as PeriodMonthRecord;
    const steps = salaryCalcSteps(r, facts).map(clean);
    expect(steps).toContain('שכר יום הוא השכר השעתי כפול יום עבודה מלא (8.4 שעות, ובשבוע של שישה ימים 8 שעות), בלי קשר לאורך הימים בדפוס: 8 שעות.');
    expect(steps).toContain('שכר יומי: 42.81 ₪ × 8 שעות = 342.50 ₪.');
  });

  it('hourly, under 18: a day is 8 hours', () => {
    const r = { ...yasser, salary_input_type: 'hourly', salary_input_net_or_gross: 'gross', salary_input_amount: 40,
      salary_gross_amount: 40, effective_amount: 40, salary_hourly: 40, salary_daily: 320,
      salary_unit_hours: 1, salary_day_hours: 8, salary_hours_basis: 'hourly_full_day_youth' } as PeriodMonthRecord;
    const steps = salaryCalcSteps(r, facts).map(clean);
    expect(steps.some((s) => s.endsWith('ולכן שכר יום הוא השכר השעתי כפול 8 שעות.'))).toBe(true);
    expect(steps.some((s) => s.includes('8.4'))).toBe(false);
  });
});
