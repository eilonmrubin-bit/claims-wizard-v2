import { describe, expect, it } from 'vitest';
import { cacheOfLoaded } from './useAutoSave';

const at = '2026-12-22T19:36:00';

describe('results stored with an opened client', () => {
  it('keeps valid results', () => {
    const cache = { input_hash: 'abc', computed_at: at, ssot: {} };
    expect(cacheOfLoaded({ cache, last_modified: at })).toBe(cache);
  });
  it('leaves the recalculation marker when the program dropped the results', () => {
    const marker = { input_hash: 'stale', computed_at: at, ssot: null };
    expect(cacheOfLoaded({ version_changed: true, last_modified: at })).toEqual(marker);
    expect(cacheOfLoaded({ results_outdated: true, last_modified: at })).toEqual(marker);
  });
  it('marks nothing for a client that was never calculated', () => {
    expect(cacheOfLoaded({ version_changed: false, results_outdated: false, last_modified: at })).toBeNull();
  });
});
