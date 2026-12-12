import { describe, expect, it } from 'vitest';
import { createEmptyInput, normalizeInput } from './helpers';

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
