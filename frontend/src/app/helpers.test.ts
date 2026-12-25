import { describe, expect, it } from 'vitest';
import { createEmptyInput, materializeWeek, normalizeInput } from './helpers';

// User decision 12.12.2026: a client did not work on holidays and works the holiday eve as on
// Friday, unless chosen otherwise. Saved clients that never chose get the new defaults too.
describe('holiday settings', () => {
  it('new client: not worked on holidays, eve as on the eve of rest', () => {
    const empty = createEmptyInput();
    expect(empty.worked_on_holidays).toBe(false);
    expect(empty.holiday_eve_work).toBe('as_eve_of_rest');
  });

  it('a saved choice is kept', () => {
    const loaded = normalizeInput({ ...createEmptyInput(), worked_on_holidays: true, holiday_eve_work: 'none' });
    expect(loaded.worked_on_holidays).toBe(true);
    expect(loaded.holiday_eve_work).toBe('none');
  });
});

// User decision 21.12.2026: the settings seed a new client; the amounts then belong to the client
describe('new-client defaults', () => {
  it('a new client gets the settings, saved in the client', () => {
    const fresh = createEmptyInput({ netToGross: 'fixed_12', noticeLaw: 7500, workedHolidays: ['yom_kippur'] });
    expect(fresh.personal_details.net_to_gross_method).toBe('fixed_12');
    expect(fresh.claim_document?.manual_items?.notice_law).toBe(7500);
    // user, 24.12.2026: claimed unless a contract or a notice was given
    expect(fresh.claim_document?.no_employment_notice).toBe(true);
    expect(fresh.worked_holidays).toEqual(['yom_kippur']);
  });

  it('opening a saved client never adds this computer\'s settings', () => {
    const loaded = normalizeInput({ ...createEmptyInput(), claim_document: { no_employment_notice: true } });
    expect(loaded.claim_document?.manual_items).toBeUndefined();
  });
});

describe('the termination reason', () => {
  it('of a client who still works there is left for the lawyer to choose', () => {
    expect(normalizeInput({ termination_reason: null }).termination_reason).toBeNull();
  });

  it('is "fired" in a new client and in a file that never had the field', () => {
    expect(createEmptyInput().termination_reason).toBe('fired');
    expect(normalizeInput({}).termination_reason).toBe('fired');
  });
});

describe('the filing date', () => {
  it('a cleared date stays empty when the client is opened again', () => {
    expect(normalizeInput({ filing_date: null }).filing_date).toBeNull();
  });
  it('an old client without the field gets the default', () => {
    expect(normalizeInput({}).filing_date).toBe(createEmptyInput().filing_date);
  });
});

describe('a day with its own shifts and no break', () => {
  it('has no break, though the pattern has a default one (as weaver/daily_records.py)', () => {
    const { perDay } = materializeWeek([0, 5], { 5: { shifts: [{ start_time: '07:00', end_time: '13:00', break_minutes: 0 }], breaks: [] } },
      [{ start_time: '07:00', end_time: '17:00' }], [{ start_time: '12:00', end_time: '12:30' }]);
    expect(perDay[5].shifts[0].break_minutes).toBe(0);
    expect(perDay[0].shifts[0].break_minutes).toBe(30);
  });
});
