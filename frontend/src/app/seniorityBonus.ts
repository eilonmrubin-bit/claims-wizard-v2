import { rsiValue } from './sections/conditionFields';
import type { SSOTInput as FormData } from '../types';

// Industries whose extension order gives a seniority bonus (backend settings.json
// "seniority_bonus_config"; keep in sync)
export const SENIORITY_BONUS_INDUSTRIES = ['cleaning', 'metal', 'garages', 'agriculture', 'gardening'];

// Industry allowances by the order (backend settings.json "annual_grant_config",
// "meal_money_config", "family_allowance_config"; keep in sync)
const AGRI_ALLOWANCES = [
  { right: 'annual_grant', label: 'מענק שנתי' },
  { right: 'meal_money', label: 'דמי כלכלה' },
  { right: 'family_allowance', label: 'תוספת משפחה' },
];
export const INDUSTRY_ALLOWANCES: Record<string, { right: string; label: string }[]> = {
  agriculture: AGRI_ALLOWANCES,
  gardening: AGRI_ALLOWANCES,
  halls: [{ right: 'family_allowance', label: 'תוספת משפחה' }],
};
// Renovation workers only (construction order, the renovation chapter)
const RENOVATION = [{ right: 'daily_meals', label: 'אש״ל ליום עבודה' }, { right: 'travel_time', label: 'זמן נסיעה' }];
const SHIFT_SUPPLEMENT = [{ right: 'shift_supplement', label: 'תוספת משמרות' }];  // metal, more than 20 workers
type AllowanceForm = Pick<FormData, 'industry'> & Partial<Pick<FormData, 'is_renovation_worker' | 'right_specific_inputs'>>;

/** The shifts question is asked only of a metal plant with more than 20 workers */
export const asksShiftWork = (form: AllowanceForm) => form.industry === 'metal'
  && rsiValue(form as FormData, 'industry', 'employer_size') === 'large';
export const worksInShifts = (form: AllowanceForm) => asksShiftWork(form)
  && rsiValue(form as FormData, 'industry', 'shift_work') === true;

export const industryAllowances = (form: AllowanceForm) => {
  if (form.industry === 'construction' && form.is_renovation_worker) return RENOVATION;
  return worksInShifts(form) ? SHIFT_SUPPLEMENT : INDUSTRY_ALLOWANCES[form.industry] ?? [];
};
