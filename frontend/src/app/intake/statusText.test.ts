import { describe, expect, it } from 'vitest';
import type { CaseStatus } from '../../components/questionnaireInbox';
import { statusLine } from './statusText';

const base: CaseStatus = {
  state: 'waiting', waiting_days: 9, stale: true, asleep: null, update: false,
  filled_at: null, from_folder: true, items: [], open_flags: 0, differences: [],
};

describe('questionnaire status line', () => {
  it('says how long an incomplete questionnaire waits', () => {
    expect(statusLine(base)).toBe('השאלון ממתין להשלמה, 9 ימים');
    expect(statusLine({ ...base, waiting_days: 1 })).toBe('השאלון ממתין להשלמה, יום אחד');
    expect(statusLine({ ...base, waiting_days: null })).toBe('השאלון ממתין להשלמה');
  });
  it('open flags keep it from being complete', () => {
    expect(statusLine({ ...base, state: 'review', open_flags: 4 })).toBe('כל התשובות התקבלו. נשארו 4 אזהרות לטיפול');
    expect(statusLine({ ...base, state: 'review', open_flags: 1 })).toBe('כל התשובות התקבלו. נשארה אזהרה אחת לטיפול');
  });
  it('a complete one shows no waiting time; an asleep one shows why', () => {
    expect(statusLine({ ...base, state: 'complete' })).toBe('השאלון הושלם');
    expect(statusLine({ ...base, state: 'asleep', asleep: 'תלושים' })).toBe('השאלון מורדם אצל נסרין: תלושים');
  });
});
