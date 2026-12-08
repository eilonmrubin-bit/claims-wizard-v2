import type { ProgressItem } from '../hooks/useFormProgress';
import { scrollBehavior } from '../guide/anchors';

export interface FormSection {
  key: string;
  title: string;
}

export type SectionState = 'done' | 'missing' | 'optional' | 'none';

export interface SectionStatus {
  state: SectionState;
  missingRequired: string[];
  missingRecommended: string[];
}

// Which form section each progress item belongs to
export const ITEM_SECTION: Record<string, string> = {
  birth_year: 'personal',
  employment_period: 'employment',
  work_pattern: 'patterns',
  salary_tier: 'salary',
  filing_date: 'settings',
  termination_reason: 'settings',
  case_name: 'case',
  employee_name: 'personal',
  id_number: 'personal',
  defendant_name: 'defendant',
};

export function computeSectionStatus(sectionKey: string, items: ProgressItem[]): SectionStatus {
  const own = items.filter((i) => ITEM_SECTION[i.key] === sectionKey);
  const missingRequired = own.filter((i) => i.type === 'required' && !i.fulfilled).map((i) => i.label);
  const missingRecommended = own.filter((i) => i.type === 'recommended' && !i.fulfilled).map((i) => i.label);
  const hasRequired = own.some((i) => i.type === 'required');
  if (own.length === 0) return { state: 'none', missingRequired, missingRecommended };
  let state: SectionState = 'optional';
  if (missingRequired.length > 0) state = 'missing';
  else if (hasRequired || (own.length > 0 && missingRecommended.length === 0)) state = 'done';
  return { state, missingRequired, missingRecommended };
}

export function scrollToSection(key: string) {
  const el = document.querySelector(`.form-section-${key}`);
  if (el) el.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
}

