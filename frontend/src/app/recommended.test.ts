import { describe, expect, it } from 'vitest';
import { createEmptyInput } from './helpers';
import { RECOMMENDED_FIELDS, pendingDefault } from './recommended';
import { computeSectionStatus } from '../components/formSections';
import type { ProgressItem } from '../hooks/useFormProgress';
import type { SSOTInput } from '../types';

/** The progress items useFormProgress adds for recommended fields */
const recItems = (d: SSOTInput): ProgressItem[] => RECOMMENDED_FIELDS
  .filter((f) => f.applies(d))
  .map((f) => ({ key: f.key, label: f.label, type: 'recommended', fulfilled: f.answered(d) }));

const applying = (d: SSOTInput) => RECOMMENDED_FIELDS.filter((f) => f.applies(d)).map((f) => f.key);

describe('recommended fields', () => {
  it('general industry: rest day and the two holiday settings only', () => {
    expect(applying(createEmptyInput())).toEqual(['rest_day', 'worked_on_holidays', 'holiday_eve_work']);
  });

  it('construction adds prior seniority, distance to the site and where the worker slept', () => {
    const d = { ...createEmptyInput(), industry: 'construction' };
    expect(applying(d)).toEqual(expect.arrayContaining(['industry_seniority', 'travel_distance', 'lodging_place']));
    expect(applying({ ...d, right_toggles: { ...d.right_toggles, travel: { enabled: false } } })).not.toContain('travel_distance');
  });

  it('prior seniority: only the "ותק קודם" method; 0 typed counts as answered', () => {
    const d = { ...createEmptyInput(), industry: 'cleaning' };
    expect(pendingDefault('industry_seniority', d)).toBe('אין ותק קודם');
    expect(pendingDefault('industry_seniority', { ...d, seniority_input: { method: 'prior_plus_pattern', prior_months: 0 } })).toBeUndefined();
    expect(applying({ ...d, seniority_input: { method: 'total_plus_pattern' } })).not.toContain('industry_seniority');
  });

  it('a saved client with lodging periods and no place keeps the old calculation (at the sites)', () => {
    const d = { ...createEmptyInput(), industry: 'construction' } as SSOTInput;
    expect(pendingDefault('lodging_place', d)).toBe('בביתו');
    const withPeriods = { ...d, lodging_input: { periods: [{ id: 'a', start: '2020-01-01', end: '2020-12-31', pattern_type: 'weekly', visit_groups: [] }] } } as unknown as SSOTInput;
    expect(pendingDefault('lodging_place', withPeriods)).toBe('באתרי הנתבעת');
  });

  it('spouse: "אין" (null) is an answer, a missing key is not', () => {
    const d = { ...createEmptyInput(), industry: 'halls' } as SSOTInput;
    expect(applying(d)).toContain('spouse_status');
    expect(pendingDefault('spouse_status', d)).toBe('אין');
    const none = { ...d, right_specific_inputs: { family_allowance: { spouse_status: null } } };
    expect(pendingDefault('spouse_status', none)).toBeUndefined();
  });
});

describe('step status with recommended fields', () => {
  it('unanswered recommended fields: gold "מומלץ" state, never blocking', () => {
    const st = computeSectionStatus('settings', recItems(createEmptyInput()));
    expect(st.state).toBe('recommended');
    expect(st.summary).toBe('מומלץ: יום מנוחה, עבודה בחגים, עבודה בערב חג');
    expect(st.missingRequired).toEqual([]);
  });

  it('a missing required field wins over recommended ones', () => {
    const items: ProgressItem[] = [
      ...recItems(createEmptyInput()),
      { key: 'termination_reason', label: 'סיבת סיום', type: 'required', fulfilled: false },
    ];
    expect(computeSectionStatus('settings', items).state).toBe('missing');
  });

  it('all answered: done', () => {
    const d = { ...createEmptyInput(), rest_day: 'saturday', worked_on_holidays: false, holiday_eve_work: 'regular' } as SSOTInput;
    expect(computeSectionStatus('settings', recItems(d)).state).toBe('done');
  });

  it('"הושלם" only when every tracked field is filled: claim details missing = no mark', () => {
    const items: ProgressItem[] = [
      { key: 'birth_year', label: 'שנת לידה', type: 'required', fulfilled: true },
      { key: 'employee_first_name', label: 'שם פרטי', type: 'optional', fulfilled: true },
      { key: 'id_number', label: 'ת"ז עובד', type: 'optional', fulfilled: false },
    ];
    expect(computeSectionStatus('personal', items).state).toBe('partial');
    expect(computeSectionStatus('personal', items.map((i) => ({ ...i, fulfilled: true }))).state).toBe('done');
  });

  it('claim details only (client name): no mark until filled', () => {
    const empty: ProgressItem[] = [{ key: 'case_name', label: 'שם הלקוח', type: 'optional', fulfilled: false }];
    expect(computeSectionStatus('case', empty).state).toBe('optional');
    expect(computeSectionStatus('case', [{ ...empty[0], fulfilled: true }]).state).toBe('done');
  });
});
