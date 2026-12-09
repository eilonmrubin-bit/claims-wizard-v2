// Helper: format currency
export const formatCurrency = (amount: number | undefined): string => {
  // Number is wrapped in a left-to-right isolate so a minus sign stays attached in RTL text
  if (amount === undefined || amount === null) return '\u20660\u2069 ₪';
  return `\u2066${amount.toLocaleString('he-IL', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}\u2069 ₪`;
};

// Helper: format date
export const formatDate = (dateStr: string | undefined): string => {
  if (!dateStr) return '-';
  const d = new Date(dateStr);
  return `${d.getDate().toString().padStart(2, '0')}.${(d.getMonth() + 1).toString().padStart(2, '0')}.${d.getFullYear()}`;
};

// Helper: format month
export const formatMonth = (month: [number, number]): string => {
  const monthNames = ['ינואר', 'פברואר', 'מרץ', 'אפריל', 'מאי', 'יוני', 'יולי', 'אוגוסט', 'ספטמבר', 'אוקטובר', 'נובמבר', 'דצמבר'];
  return `${monthNames[month[1] - 1]} ${month[0]}`;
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
