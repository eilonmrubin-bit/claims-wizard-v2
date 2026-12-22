/**
 * The half-yearly full review of the legal text against Nevo AI (user, 22.12.2026).
 * The next date is written in docs/legal/LEGAL_TEXT.md and moves only when a review ends,
 * so the reminder stays until a version with a finished review is installed.
 */
import { LEGAL_TEXT } from './legalText';

export const SNOOZE_DAYS = 7;
const SNOOZE_KEY = 'claims-wizard-legal-review-snooze';

const iso = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

/** ISO dates compare as text. */
export function reviewDue(today: Date, snoozedUntil: string | null, next: string = LEGAL_TEXT.nextReview): boolean {
  const now = iso(today);
  return now >= next && !(snoozedUntil && now < snoozedUntil);
}

export function snoozeUntil(today: Date): string {
  return iso(new Date(today.getFullYear(), today.getMonth(), today.getDate() + SNOOZE_DAYS));
}

export function readSnooze(): string | null {
  try {
    return localStorage.getItem(SNOOZE_KEY);
  } catch {
    return null;
  }
}

export function saveSnooze(until: string) {
  try {
    localStorage.setItem(SNOOZE_KEY, until);
  } catch {
    // ignore storage errors: the reminder only returns sooner
  }
}

/** DD.MM.YYYY, as shown on the screen */
export const nextReviewText = LEGAL_TEXT.nextReview.split('-').reverse().join('.');
