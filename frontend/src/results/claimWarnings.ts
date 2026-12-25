/**
 * Warnings shown before the claim is exported (the export itself is not changed).
 */

type Period = { start?: string | null; end?: string | null };
type ClaimDocument = { no_employment_notice?: boolean | null; contract_hebrew_only?: boolean | null };
export type ClaimInput = { employment_periods?: Period[]; filing_date?: string | null; claim_document?: ClaimDocument | null };

const SEVEN_YEARS = 7;
/** Days from the start of work within which the employer had to give the notice (Notice to Worker Law §1) */
const NOTICE_DUTY_DAYS = 30;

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
  const limit = `${Number(last.slice(0, 4)) + SEVEN_YEARS}${last.slice(4, 10)}`;
  return filing.slice(0, 10) > limit;
}

export const SEVEN_YEARS_WARNING =
  'התביעה מוגשת יותר מ-7 שנים אחרי סיום העבודה. כתב התביעה עדיין תובע פיצויי פיטורים ואת הרכיבים שהוזנו ידנית ' +
  '(סעיף 26 לחוק הגנת השכר, חוק הודעה לעובד, הודעה מוקדמת ופיטורים שלא כדין). כדאי לבדוק אם הם התיישנו לפני ההגשה.';

/**
 * Separate jobs at the same employer that ended more than 7 years before the filing, while a later one
 * goes on: the last day of each (user, 25.12.2026: warning only). Separate = a break of more than 6
 * months after it, which starts the seniority again; the severance of such a job is claimed with the rest.
 */
export function oldSeparateJobs(input: ClaimInput | undefined | null, filing: string | null | undefined): string[] {
  const periods = (input?.employment_periods ?? [])
    .filter((p): p is { start: string; end: string } => !!p.start && !!p.end)
    .sort((a, b) => a.start.localeCompare(b.start));
  if (!filing) return [];
  return periods.slice(0, -1).filter((p, i) => {
    const [y, m, d] = p.end.slice(0, 10).split('-').map(Number);
    const off = new Date(Date.UTC(y, m - 1, d + 1)); // the first day of the break, and 6 months on from it
    const lastDay = new Date(Date.UTC(off.getUTCFullYear(), off.getUTCMonth() + 7, 0)).getUTCDate();
    const sixMonthsOn = new Date(Date.UTC(off.getUTCFullYear(), off.getUTCMonth() + 6, Math.min(off.getUTCDate(), lastDay)))
      .toISOString().slice(0, 10);
    const sevenYearsOn = `${y + SEVEN_YEARS}${p.end.slice(4, 10)}`;
    return periods[i + 1].start.slice(0, 10) > sixMonthsOn && filing.slice(0, 10) > sevenYearsOn;
  }).map(p => p.end.slice(0, 10));
}

/**
 * The compensation of the notice-to-worker law is claimed, and more than 7 years passed since the
 * notice was due: 30 days after the START of work, also when the work itself ended later
 * (user, 24.12.2026: warning only, the amount stays).
 */
export function noticeLawMayBeBarred(input: ClaimInput | undefined | null): boolean {
  const cd = input?.claim_document;
  if (!cd?.no_employment_notice && !cd?.contract_hebrew_only) return false;
  const starts = (input?.employment_periods ?? []).map(p => p.start).filter((s): s is string => !!s).sort();
  const filing = input?.filing_date;
  if (!starts.length || !filing) return false;
  const [y, m, d] = starts[0].slice(0, 10).split('-').map(Number);
  const due = new Date(Date.UTC(y, m - 1, d + NOTICE_DUTY_DAYS)).toISOString();
  return filing.slice(0, 10) > `${Number(due.slice(0, 4)) + SEVEN_YEARS}${due.slice(4, 10)}`;
}

export const NOTICE_LAW_WARNING =
  'חלפו יותר מ-7 שנים מהמועד שבו היה על המעסיק למסור הודעה על תנאי העבודה (30 ימים מתחילת העבודה). ' +
  'כתב התביעה עדיין תובע את הפיצוי לפי חוק הודעה לעובד, והנתבעת עשויה לטעון שהוא התיישן. כדאי לבדוק זאת לפני ההגשה.';

/** The warnings of a client, in the order shown before the export */
export function claimWarnings(input: ClaimInput | undefined | null): { title: string; text: string }[] {
  if (endedOverSevenYearsAgo(input)) {
    return [{ title: 'העבודה הסתיימה לפני יותר מ-7 שנים', text: SEVEN_YEARS_WARNING }];
  }
  return noticeLawMayBeBarred(input) ? [{ title: 'הפיצוי לפי חוק הודעה לעובד', text: NOTICE_LAW_WARNING }] : [];
}
