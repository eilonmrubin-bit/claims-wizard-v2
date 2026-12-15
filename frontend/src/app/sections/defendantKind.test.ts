import { describe, expect, it } from 'vitest';
import { detectedNote, shownKind } from './defendantKind';

describe('defendant kind shown in the form (same order as the export)', () => {
  it('a choice made by hand wins', () => {
    expect(shownKind('company', 'male', 'male', 'employer')).toBe('company');
  });
  it('an older file: נתבע / נתבעת', () => {
    expect(shownKind(undefined, 'male', 'company', 'employer')).toBe('male');
    expect(shownKind(undefined, 'female', 'female', 'employer')).toBe('female');
    expect(shownKind(undefined, 'female', null, 'employer')).toBe('company');
  });
  it('detected', () => {
    expect(shownKind(undefined, undefined, 'male', 'employer')).toBe('male');
    expect(shownKind(undefined, undefined, 'company', 'owner')).toBe('company');
    expect(shownKind(undefined, undefined, 'person', 'employer')).toBe('male');
  });
  it('not detected: a company, or a man for a shareholder/manager', () => {
    expect(shownKind(undefined, undefined, null, 'employer')).toBe('company');
    expect(shownKind(undefined, undefined, null, 'owner')).toBe('male');
  });
  it('asks to choose when unsure', () => {
    expect(detectedNote('person', true)).toContain('יש לבחור');
    expect(detectedNote(null, true)).toContain('יש לבחור');
    expect(detectedNote(null, false)).toBeUndefined();
    expect(detectedNote('male', true)).toBe('זוהה לפי השם הפרטי.');
  });
});
