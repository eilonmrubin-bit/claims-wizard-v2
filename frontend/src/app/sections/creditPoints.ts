import type { WorkerStatus } from '../../types';

/** Basic tax credit points by worker type and tax year (user, 16.12.2026: manual field + a hidden helper
 *  table; a click on a value or a type fills the field). Same data as backend/data/credit_points_by_status.csv
 *  (creditPointsHelper.test.ts keeps them equal). */
export interface StatusPointsRow {
  status: WorkerStatus;
  years: string;
  male: number;
  female: number;
}

export const WORKER_STATUS_LABELS: Record<WorkerStatus, string> = {
  resident: 'תושב ישראל (ללא נקודות ילדים)',
  foreign_care: 'עובד זר בענף הסיעוד, באשרת עבודה',
  foreign_other: 'עובד זר בענף אחר, באשרת עבודה',
  palestinian: 'תושב האזור המועסק בהיתר',
  no_permit: 'עובד זר או תושב האזור ללא היתר',
};

/** Short names for the compact reference table */
export const WORKER_STATUS_SHORT: Record<WorkerStatus, string> = {
  resident: 'תושב ישראל',
  foreign_care: 'עובד זר, סיעוד',
  foreign_other: 'עובד זר, ענף אחר',
  palestinian: 'תושב האזור בהיתר',
  no_permit: 'ללא היתר',
};

export const STATUS_POINTS: StatusPointsRow[] = [
  { status: 'resident', years: 'כל השנים', male: 2.25, female: 2.75 },
  { status: 'foreign_care', years: 'כל השנים', male: 2.25, female: 2.75 },
  { status: 'foreign_other', years: 'עד 2014', male: 2.25, female: 2.75 },
  { status: 'foreign_other', years: '2015–2016', male: 0, female: 0.5 },
  { status: 'foreign_other', years: '2017', male: 0.5, female: 1 },
  { status: 'foreign_other', years: 'מ-2018', male: 1, female: 1.5 },
  { status: 'palestinian', years: 'כל השנים', male: 2.25, female: 2.75 },
  { status: 'no_permit', years: 'כל השנים', male: 0, female: 0 },
];
