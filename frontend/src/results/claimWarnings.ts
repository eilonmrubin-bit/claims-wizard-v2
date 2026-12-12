/**
 * Warnings shown before the claim is exported (the export itself is not changed).
 */

type Period = { end?: string | null };
type ClaimInput = { employment_periods?: Period[]; filing_date?: string | null };

/**
 * The work ended more than 7 years before the filing date (user, 12.12.2026: warning only).
 * Severance and the manual items (§26, the notice law, prior notice, unlawful dismissal) are not
 * time-barred in the calculation, so the claim still asks for them.
 */
export function endedOverSevenYearsAgo(input: ClaimInput | undefined | null): boolean {
  const ends = (input?.employment_periods ?? []).map(p => p.end).filter((e): e is string => !!e).sort();
  const filing = input?.filing_date;
  if (!ends.length || !filing) return false;
  const last = ends[ends.length - 1];
  const limit = `${Number(last.slice(0, 4)) + 7}${last.slice(4, 10)}`;
  return filing.slice(0, 10) > limit;
}

export const SEVEN_YEARS_WARNING =
  'התביעה מוגשת יותר מ-7 שנים אחרי סיום העבודה. כתב התביעה עדיין תובע פיצויי פיטורים ואת הרכיבים שהוזנו ידנית ' +
  '(סעיף 26 לחוק הגנת השכר, חוק הודעה לעובד, הודעה מוקדמת ופיטורים שלא כדין). כדאי לבדוק אם הם התיישנו לפני ההגשה.';
