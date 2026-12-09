/** Optional deduction of vacation days the worker already used.
 *  Stored in right_specific_inputs.vacation (vacation/SKILL.md §Used Days). */
export type UsedDaysOrder = 'claim_period_only' | 'oldest_first';

export interface VacationUsedDaysValue {
  deduct_used_days?: boolean;
  used_days_total?: number | null;
  used_days_order?: UsedDaysOrder;
}

export const DEFAULT_USED_DAYS_ORDER: UsedDaysOrder = 'claim_period_only';

export function readUsedDays(rightSpecificInputs: Record<string, Record<string, unknown>> | undefined): VacationUsedDaysValue {
  const v = (rightSpecificInputs?.vacation || {}) as VacationUsedDaysValue;
  return {
    deduct_used_days: !!v.deduct_used_days,
    used_days_total: v.used_days_total ?? null,
    used_days_order: v.used_days_order || DEFAULT_USED_DAYS_ORDER,
  };
}

/** True when two used-days settings lead to the same calculation input. */
export function sameUsedDays(a: VacationUsedDaysValue, b: VacationUsedDaysValue): boolean {
  if (!!a.deduct_used_days !== !!b.deduct_used_days) return false;
  if (!a.deduct_used_days) return true;
  return (a.used_days_total ?? null) === (b.used_days_total ?? null)
    && (a.used_days_order || DEFAULT_USED_DAYS_ORDER) === (b.used_days_order || DEFAULT_USED_DAYS_ORDER);
}
