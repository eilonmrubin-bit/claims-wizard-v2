import { describe, expect, it } from 'vitest';
import { createEmptyInput, normalizeInput } from './helpers';

// User decision 12.12.2026: a new client did not work on holidays and works the holiday eve as
// on Friday. (Clients saved before keep their old values: backend cases.py.)
describe('holiday settings', () => {
  it('new client: not worked on holidays, eve as on Friday', () => {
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
