import { describe, expect, it } from 'vitest';
import { closeEmptyFields } from './closeEmptyFields';
import { rankErrors, sectionOf } from './calcErrorRank';
import { createEmptyInput } from './helpers';
import type { SSOTInput } from '../types';

const form = (over: Partial<SSOTInput>): SSOTInput => ({ ...createEmptyInput(), ...over });

describe('closeEmptyFields', () => {
  it('closes ticked fields that have no number', () => {
    const { input, closed } = closeEmptyFields(form({
      right_specific_inputs: { vacation: { deduct_used_days: true, used_days_total: null, used_days_order: 'oldest_first' } },
      claim_document: { job_title: 'טייח', permit_deduction: { monthly_amount: 0, start: '2024-01', end: '' } },
    }));
    expect(closed).toHaveLength(2);
    expect(input.right_specific_inputs?.vacation).toEqual({ deduct_used_days: false, used_days_total: null, used_days_order: 'oldest_first' });
    expect(input.claim_document).toEqual({ job_title: 'טייח', permit_deduction: null });
  });
  it('drops deposit periods without dates and keeps the others', () => {
    const row = { start: '2020-01-01', end: '2020-12-31' };
    const run = (deposit_periods: unknown[]) =>
      closeEmptyFields(form({ right_specific_inputs: { severance: { deposit_periods } } }));
    expect(run([{ start: '', end: '' }, row])).toMatchObject({
      input: { right_specific_inputs: { severance: { deposit_periods: [row] } } }, closed: [] });
    expect(run([{ start: '', end: '' }]).closed).toEqual(['הפקדות לפיצויים רק בחלק מתקופת העבודה']);
    expect(run([{ start: '2020-01-01', end: '' }]).input.right_specific_inputs?.severance.deposit_periods).toHaveLength(1);
  });
  it('leaves the same form when nothing is empty', () => {
    const filled = form({
      right_specific_inputs: { vacation: { deduct_used_days: true, used_days_total: 3 } },
      claim_document: { permit_deduction: { monthly_amount: 1500, start: '', end: '' } },
      training_fund_tiers: [{ seniority_type: 'industry', from_months: 0, to_months: 6, employer_rate: '0' }],
    });
    expect(closeEmptyFields(filled)).toEqual({ input: filled, closed: [] });
    expect(closeEmptyFields(filled).input).toBe(filled);
  });
});

describe('missing required fields', () => {
  const birth = { type: 'missing_field', message: 'יש להזין שנת לידה. חלק מהזכויות תלויות בגיל העובד.' };
  const hours = { type: 'missing_field', message: 'יש להזין ימי עבודה ושעות בדפוס עבודה 1.', details: { axis: 'work_patterns' } };
  it('lead to their form sections, before errors in amounts', () => {
    expect(sectionOf(birth)).toBe('personal');
    expect(sectionOf(hours)).toBe('patterns');
    expect(rankErrors([{ type: 'invalid_amount', message: 'x' }, birth])[0]).toBe(birth);
  });
});
