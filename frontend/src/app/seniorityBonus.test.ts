import { describe, expect, it } from 'vitest';
import type { SSOTInput } from '../types';
import { asksShiftWork, industryAllowances } from './seniorityBonus';

const form = (industry: string, rsi: object = {}) =>
  ({ industry, right_specific_inputs: { industry: rsi } }) as unknown as SSOTInput;
const has = (f: SSOTInput) => industryAllowances(f).some(a => a.right === 'shift_supplement');

describe('shift supplement question', () => {
  it('is asked only of metal with more than 20 workers', () => {
    expect(asksShiftWork(form('metal', { employer_size: 'large' }))).toBe(true);
    expect(asksShiftWork(form('metal', { employer_size: 'small' }))).toBe(false);
    expect(asksShiftWork(form('metal'))).toBe(false);
    expect(asksShiftWork(form('garages', { employer_size: 'large' }))).toBe(false);
  });
  it('shows the right and the paid sum only when marked', () => {
    expect(has(form('metal', { employer_size: 'large', shift_work: true }))).toBe(true);
    expect(has(form('metal', { employer_size: 'large' }))).toBe(false);
    expect(has(form('metal', { employer_size: 'small', shift_work: true }))).toBe(false);
  });
});
