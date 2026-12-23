import { describe, expect, it } from 'vitest';
import { wordingMessage } from './wordingNote';

describe('wordingMessage', () => {
  it('is silent when everything was applied', () => {
    expect(wordingMessage(null, 'התצהיר')).toBeNull();
    expect(wordingMessage('affidavit-0', 'התצהיר')).toBeNull();
  });
  it('says what was not applied', () => {
    expect(wordingMessage('not-applied', 'כתב התביעה')).toContain('בנוסח הרגיל');
    expect(wordingMessage('outdated', 'כתב התביעה')).toContain('תיקונים שלא חלים');
    expect(wordingMessage('affidavit-1', 'התצהיר')).toContain('פסקה אחת מסומנת');
    expect(wordingMessage('affidavit-3', 'התצהיר')).toContain('3 פסקאות מסומנות');
  });
});
