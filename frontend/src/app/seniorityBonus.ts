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
export const industryAllowances = (form: { industry: string; is_renovation_worker?: boolean }) =>
  form.industry === 'construction' && form.is_renovation_worker ? RENOVATION : INDUSTRY_ALLOWANCES[form.industry] ?? [];
