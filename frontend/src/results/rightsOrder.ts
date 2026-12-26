/**
 * Order of the rights everywhere in the results (rights table and breakdown sections): the order
 * of the components in the statement of claim (user, 12.12.2026). Kept equal to the backend's
 * app/rights_order.py by rightsOrder.test.ts.
 */
export const RIGHTS_ORDER = [
  'unpaid_wages', 'overtime', 'severance', 'pension', 'training_fund', 'recreation', 'vacation',
  'holidays', 'travel', 'salary_completion', 'unlawful_deductions', 'meal_allowance', 'daily_meals', 'travel_time', 'shift_supplement', 'seniority_bonus', 'annual_grant',
  'meal_money', 'family_allowance', 'section_26', 'notice_law', 'prior_notice', 'unlawful_dismissal',
] as const;

const rank = (id: string): number => {
  const i = (RIGHTS_ORDER as readonly string[]).indexOf(id);
  return i < 0 ? RIGHTS_ORDER.length : i;
};

/** A copy sorted by the claim order; unknown rights keep their order, at the end. */
export function sortByRightsOrder<T>(items: readonly T[], idOf: (item: T) => string): T[] {
  return items.map((item, i) => ({ item, i }))
    .sort((a, b) => rank(idOf(a.item)) - rank(idOf(b.item)) || a.i - b.i)
    .map(({ item }) => item);
}
