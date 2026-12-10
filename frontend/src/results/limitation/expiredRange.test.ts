import { describe, expect, it } from 'vitest';
import { monthsRange, yearsRange } from './expiredRange';

describe('expired drawer ranges', () => {
  it('years: single year or first–last', () => {
    expect(yearsRange([2015])).toBe('2015');
    expect(yearsRange([2016, 2014, 2015])).toBe('2014–2016');
    expect(yearsRange([])).toBe('');
  });
  it('months: first and last month names', () => {
    expect(monthsRange([[2014, 3], [2017, 10]])).toBe('מרץ 2014 – אוקטובר 2017');
    expect(monthsRange([[2014, 3]])).toBe('מרץ 2014');
  });
});
