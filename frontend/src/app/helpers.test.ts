import { describe, expect, it } from 'vitest';
import { createEmptyInput, normalizeInput } from './helpers';
import { pendingDefault } from './recommended';

// User decision 12.12.2026: a client did not work on holidays and works the holiday eve as on
// Friday, unless chosen otherwise. Saved clients that never chose get the new defaults too.
// Both are recommended fields: left empty until answered, and the calculation (backend) applies
// the defaults meanwhile; the form shows them under the field.
describe('holiday settings', () => {
  it('new client: unanswered, showing the defaults not worked / as on the eve of rest', () => {
    const empty = createEmptyInput();
    expect(empty.worked_on_holidays).toBeUndefined();
    expect(empty.holiday_eve_work).toBeUndefined();
    expect(pendingDefault('worked_on_holidays', empty)).toBe('לא');
    expect(pendingDefault('holiday_eve_work', empty)).toBe('כמו בערב המנוחה');
  });

  it('a saved choice is kept', () => {
    const loaded = normalizeInput({ ...createEmptyInput(), worked_on_holidays: true, holiday_eve_work: 'none' });
    expect(loaded.worked_on_holidays).toBe(true);
    expect(loaded.holiday_eve_work).toBe('none');
  });
});
