/**
 * Calculation errors from POST /calculate: ranked by how much they block, and mapped to the
 * form section where they are fixed. Ranking (first = most critical):
 * 0 a whole input axis is missing (employment, then patterns, then salary): nothing can be calculated;
 * 1 missing required fields, missing or invalid dates; 2 overlaps and uncovered periods; 3 invalid amounts, shifts and seniority;
 * 4 everything else the user can fix; 5 internal errors (not fixable in the form).
 */
export interface CalcError {
  type: string;
  message: string;
  details?: Record<string, unknown>;
}

const AXIS_ORDER = ['employment_periods', 'work_patterns', 'salary_tiers'];

function rank(e: CalcError): number {
  const t = e.type || '';
  if (t === 'missing_axis') return 0;
  if (t === 'missing_date' || t === 'missing_field' || t === 'invalid_date' || t === 'invalid_range') return 1;
  if (/overlap|gap|coverage|uncovered/.test(t) || /חפיפה|לא מכוסה/.test(e.message)) return 2;
  if (/^(invalid|negative)_/.test(t)) return 3;
  if (t === 'internal_error' || t === 'parse_error' || t === 'connection') return 5;
  return 4;
}

function axisIndex(e: CalcError): number {
  const axis = e.details?.axis;
  const i = typeof axis === 'string' ? AXIS_ORDER.indexOf(axis) : -1;
  return i < 0 ? AXIS_ORDER.length : i;
}

/** Most critical first; ties keep the server's order. */
export function rankErrors(errors: CalcError[]): CalcError[] {
  return errors
    .map((e, i) => ({ e, i }))
    .sort((a, b) => rank(a.e) - rank(b.e) || axisIndex(a.e) - axisIndex(b.e) || a.i - b.i)
    .map((x) => x.e);
}

const AXIS_SECTION: Record<string, string> = {
  employment_periods: 'employment',
  work_patterns: 'patterns',
  salary_tiers: 'salary',
};

const TEXT_SECTION: [RegExp, string][] = [
  [/תקופ(ת|ות) העסקה/, 'employment'],
  [/דפוס/, 'patterns'],
  [/מדרג(ת|ות) שכר/, 'salary'],
  [/לינה/, 'toggles'],
  [/ותק/, 'seniority'],
  [/תאריך הגשת|סיבת סיום|מחוז|ענף/, 'settings'],
  [/שנת לידה/, 'personal'],
];

/** Form section (FORM_SECTIONS key) where this error is fixed, if known. */
export function sectionOf(e: CalcError): string | null {
  const axis = e.details?.axis;
  if (typeof axis === 'string' && AXIS_SECTION[axis]) return AXIS_SECTION[axis];
  for (const [re, key] of TEXT_SECTION) if (re.test(e.message)) return key;
  return null;
}

// The error list shown in the dialog (opened from the error toast)
type Listener = (errors: CalcError[] | null) => void;
const listeners = new Set<Listener>();
export function openCalcErrors(errors: CalcError[] | null) {
  listeners.forEach((l) => l(errors));
}
export function onCalcErrors(l: Listener) {
  listeners.add(l);
  return () => { listeners.delete(l); };
}
