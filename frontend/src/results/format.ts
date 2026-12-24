/**
 * Round half away from zero to `digits` decimals, on the decimal value as printed
 * (so 1.005 -> 1.01). Display only: never feed the result back into calculations.
 */
export const roundForDisplay = (value: number, digits = 2): number => {
  if (!Number.isFinite(value)) return value;
  const sign = value < 0 ? -1 : 1;
  const abs = Math.abs(value);
  const text = String(abs);
  const shifted = text.includes('e')
    ? Math.round(abs * 10 ** digits)
    : Math.round(Number(`${text}e${digits}`));
  return sign * Number(`${shifted}e-${digits}`);
};

/** Number with thousands separators and a fixed number of decimals (rounded, never truncated). */
export const formatNumber = (value: number | undefined | null, digits = 2): string => {
  if (value === undefined || value === null || Number.isNaN(value)) return '0';
  return roundForDisplay(value, digits).toLocaleString('he-IL', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
};

/** Hours: thousands separators, one decimal. */
// Two decimals, as entered (7.75 hours, not 7.8)
export const formatHours = (value: number | undefined | null): string => formatNumber(value ?? 0, 2);

// Helper: format currency
export const formatCurrency = (amount: number | undefined): string => {
  // "14,092.40 ₪": the sign is to the LEFT of the number on screen, also inside left-to-right
  // containers (.ltr-number cells). The whole amount is a right-to-left isolate, the number
  // (with its minus) a left-to-right isolate inside it.
  const n = amount === undefined || amount === null ? '0' : formatNumber(amount, 2);
  return `\u2067\u2066${n}\u2069 ₪\u2069`;
};

/**
 * Formatter for AntD <Statistic> money values. AntD `precision` truncates
 * (207900.2098 -> 207,900.20), so money statistics must use this instead.
 */
export const moneyFormatter = (value: number | string | undefined): string =>
  `\u2066${formatNumber(Number(value ?? 0), 2)}\u2069`;

/** Same as moneyFormatter for non-money values with a given number of decimals. */
export const numberFormatter = (digits: number) => (value: number | string | undefined): string =>
  `\u2066${formatNumber(Number(value ?? 0), digits)}\u2069`;

/** Parse 'YYYY-MM-DD' (optionally followed by a time) without timezone shifts. */
export const parseIsoDate = (dateStr: string): { year: number; month: number; day: number } | null => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(dateStr);
  if (!m) return null;
  return { year: Number(m[1]), month: Number(m[2]), day: Number(m[3]) };
};

/** Comparable day number for an ISO date string (days since epoch, UTC based, no timezone shift). */
export const isoDayNumber = (dateStr: string): number => {
  const p = parseIsoDate(dateStr);
  if (!p) return NaN;
  return Date.UTC(p.year, p.month - 1, p.day) / 86400000;
};

/** Day of week 0=Sunday .. 6=Saturday for an ISO date, independent of the browser timezone. */
export const isoDayOfWeek = (dateStr: string): number => {
  const p = parseIsoDate(dateStr);
  if (!p) return NaN;
  return new Date(Date.UTC(p.year, p.month - 1, p.day)).getUTCDay();
};

// Helper: format date
export const formatDate = (dateStr: string | undefined): string => {
  if (!dateStr) return '-';
  const p = parseIsoDate(dateStr);
  if (!p) return dateStr;
  return `${String(p.day).padStart(2, '0')}.${String(p.month).padStart(2, '0')}.${p.year}`;
};

/** Duration text from the backend ("3 שנים ו6 חודשים") -> "3 שנים ו-6 חודשים". */
export const formatDurationDisplay = (display: string | undefined | null): string =>
  display ? display.replace(/(^|\s)ו(\d)/g, '$1ו-$2') : '';

// Helper: format month
export const formatMonth = (month: [number, number]): string => {
  const monthNames = ['ינואר', 'פברואר', 'מרץ', 'אפריל', 'מאי', 'יוני', 'יולי', 'אוגוסט', 'ספטמבר', 'אוקטובר', 'נובמבר', 'דצמבר'];
  return `${monthNames[month[1] - 1]} ${month[0]}`;
};

/** "03/2020" or "03/2020–12/2020": the months a row covers, the same in every table */
export const monthSpan = (first: [number, number], last: [number, number]): string => {
  const text = (m: [number, number]) => `${String(m[1]).padStart(2, '0')}/${m[0]}`;
  return first[0] === last[0] && first[1] === last[1] ? text(first) : `${text(first)}–${text(last)}`;
};

// Helper: translate day of week
export const translateDayOfWeek = (day: string): string => {
  const days: Record<string, string> = {
    Sunday: 'ראשון',
    Monday: 'שני',
    Tuesday: 'שלישי',
    Wednesday: 'רביעי',
    Thursday: 'חמישי',
    Friday: 'שישי',
    Saturday: 'שבת',
  };
  return days[day] || day;
};

// Helper: translate salary type
export const translateSalaryType = (type: string): string => {
  const map: Record<string, string> = {
    hourly: 'שעתי',
    daily: 'יומי',
    monthly: 'חודשי',
    per_shift: 'למשמרת',
  };
  return map[type] || type;
};

// Helper: translate net/gross
export const translateNetGross = (ng: string): string => (ng === 'net' ? 'נטו' : 'ברוטו');

export const PATTERN_HOLIDAY_NOTE =
  'החג חל ביום שבו העובד עובד לפי דפוס העבודה. בחג לא עובדים, ולכן היום לא נספר כיום עבודה: ' +
  'לא חושבו עליו שעות נוספות ודמי נסיעות. החג לא מקטין את היקף המשרה, ' +
  'ועל החג עצמו נתבעים דמי חגים.';

/** "3 משמרות" / "משמרת אחת": Hebrew count with the singular form for 1. */
export const countText = (n: number, one: string, many: string): string => (n === 1 ? one : `${n} ${many}`);
