import type { ProgressItem } from '../hooks/useFormProgress';
import { scrollBehavior } from '../guide/anchors';
import { RECOMMENDED_FIELDS } from '../app/recommended';

export interface FormSection {
  key: string;
  title: string;
}

export type SectionState = 'done' | 'missing' | 'recommended' | 'optional' | 'none';

export interface SectionStatus {
  state: SectionState;
  missingRequired: string[];
  missingRecommended: string[];
  /** Short text for the chip / navigator: "חסר: x, y" and any invalid-input messages,
   *  or "מומלץ: x, y" when only recommended fields are left */
  summary: string;
}

// Which form section each progress item belongs to
export const ITEM_SECTION: Record<string, string> = {
  birth_year: 'personal',
  employment_period: 'employment',
  work_pattern: 'patterns',
  salary_tier: 'salary',
  training_fund_tiers: 'toggles',
  filing_date: 'settings',
  termination_reason: 'settings',
  case_name: 'case',
  employee_name: 'personal',
  id_number: 'personal',
  defendant_name: 'defendant',
  ...Object.fromEntries(RECOMMENDED_FIELDS.map((f) => [f.key, f.section])),
};

export function computeSectionStatus(sectionKey: string, items: ProgressItem[]): SectionStatus {
  const own = items.filter((i) => ITEM_SECTION[i.key] === sectionKey);
  const unmet = own.filter((i) => i.type === 'required' && !i.fulfilled);
  const missingRequired = unmet.map((i) => i.label);
  const missingRecommended = own.filter((i) => i.type === 'recommended' && !i.fulfilled).map((i) => i.label);
  const plainMissing = unmet.filter((i) => !i.issue).map((i) => i.label);
  const issues = unmet.filter((i) => i.issue).map((i) => i.issue as string);
  const summary = [...(plainMissing.length ? [`חסר: ${plainMissing.join(', ')}`] : []), ...issues].join(' · ');
  if (own.length === 0) return { state: 'none', missingRequired, missingRecommended, summary };
  if (missingRequired.length > 0) return { state: 'missing', missingRequired, missingRecommended, summary };
  if (missingRecommended.length > 0) {
    return { state: 'recommended', missingRequired, missingRecommended, summary: `מומלץ: ${missingRecommended.join(', ')}` };
  }
  // Required/recommended all answered, or (a step with claim details only) every detail filled
  const state: SectionState = own.some((i) => i.type !== 'optional') || own.every((i) => i.fulfilled) ? 'done' : 'optional';
  return { state, missingRequired, missingRecommended, summary };
}

export function scrollToSection(key: string) {
  const el = document.querySelector(`.form-section-${key}`);
  if (el) el.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
}

