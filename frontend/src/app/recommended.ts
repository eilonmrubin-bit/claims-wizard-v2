/**
 * Recommended fields ("מומלץ למלא"): not needed to calculate, but they change the result and
 * the calculation assumes a default for them. Until the user answers, the step navigator and
 * the field itself show them. A field counts as answered once it holds a value of its own
 * (a new client starts with these fields empty; the default applies only in the calculation).
 * Claim-only text fields are never here (user decision: no "missing for the claim" marks).
 */
import type { SSOTInput } from '../types';
import { industryAllowances } from './seniorityBonus';

export interface RecommendedField {
  key: string;
  /** Form section the field is in (FORM_SECTIONS key) */
  section: string;
  /** Short name for the navigator ("מומלץ: ...") */
  label: string;
  /** What the calculation uses while the field is empty, shown under the field */
  defaultText: string | ((d: SSOTInput) => string);
  applies: (d: SSOTInput) => boolean;
  answered: (d: SSOTInput) => boolean;
}

const isSet = (v: unknown) => v !== undefined && v !== null;
const always = () => true;
const familyAllowanceOn = (d: SSOTInput) =>
  industryAllowances(d.industry).some((a) => a.right === 'family_allowance')
  && d.right_toggles?.family_allowance?.enabled !== false;

export const RECOMMENDED_FIELDS: RecommendedField[] = [
  {
    key: 'rest_day', section: 'settings', label: 'יום מנוחה', defaultText: 'שבת',
    applies: always, answered: (d) => isSet(d.rest_day),
  },
  {
    key: 'worked_on_holidays', section: 'settings', label: 'עבודה בחגים', defaultText: 'לא',
    applies: always, answered: (d) => isSet(d.worked_on_holidays),
  },
  {
    key: 'holiday_eve_work', section: 'settings', label: 'עבודה בערב חג', defaultText: 'כמו בערב המנוחה',
    applies: always, answered: (d) => isSet(d.holiday_eve_work),
  },
  {
    key: 'cleaning_supervisor', section: 'settings', label: 'אחראי ניקיון', defaultText: 'לא',
    applies: (d) => d.industry === 'cleaning', answered: (d) => isSet(d.is_cleaning_supervisor),
  },
  {
    key: 'industry_seniority', section: 'seniority', label: 'ותק קודם בענף', defaultText: 'אין ותק קודם',
    // Industry seniority matters outside the general industry; "סה״כ ותק ענפי" is typed by whoever picks it
    applies: (d) => d.industry !== 'general' && d.seniority_input?.method !== 'total_plus_pattern',
    answered: (d) => isSet(d.seniority_input?.prior_months),
  },
  {
    key: 'travel_distance', section: 'toggles', label: 'מרחק מהבית לאתר', defaultText: 'מתחת 40 ק״מ',
    applies: (d) => d.industry === 'construction' && d.right_toggles?.travel?.enabled !== false,
    answered: (d) => isSet(d.travel_distance_km),
  },
  {
    key: 'lodging_place', section: 'toggles', label: 'היכן לן העובד',
    defaultText: (d) => ((d.lodging_input?.periods || []).length > 0 ? 'באתרי הנתבעת' : 'בביתו'),
    // A saved client with lodging periods and no answer is calculated as before (lodging at the sites)
    applies: (d) => d.industry === 'construction',
    answered: (d) => isSet(d.claim_document?.lodging_place),
  },
  {
    key: 'spouse_status', section: 'toggles', label: 'בן/בת זוג', defaultText: 'אין',
    applies: familyAllowanceOn,
    // null = "אין" was chosen; a missing key = never answered
    answered: (d) => d.right_specific_inputs?.family_allowance?.spouse_status !== undefined,
  },
];

const BY_KEY = new Map(RECOMMENDED_FIELDS.map((f) => [f.key, f]));

/** The field's default text while it applies and is unanswered, else undefined */
export function pendingDefault(key: string, d: SSOTInput): string | undefined {
  const f = BY_KEY.get(key);
  if (!f || !f.applies(d) || f.answered(d)) return undefined;
  return typeof f.defaultText === 'function' ? f.defaultText(d) : f.defaultText;
}
