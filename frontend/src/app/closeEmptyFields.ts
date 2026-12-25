/**
 * A field that was ticked but got no number is closed when calculating (user, 22.12.2026).
 * It never changed the calculation: an empty number counted as 0. A training fund tier of 0%
 * is a valid entry (training-fund/SKILL.md, edge case 5) and is not touched.
 */
import type { SSOTInput } from '../types';
import { readUsedDays } from '../utils/vacationUsedDays';

export function closeEmptyFields(input: SSOTInput): { input: SSOTInput; closed: string[] } {
  const closed: string[] = [];
  let out = input;
  const used = readUsedDays(input.right_specific_inputs);
  if (used.deduct_used_days && !(Number(used.used_days_total) > 0)) {
    out = {
      ...out,
      right_specific_inputs: {
        ...out.right_specific_inputs,
        vacation: { ...out.right_specific_inputs?.vacation, deduct_used_days: false },
      },
    };
    closed.push('ניכוי ימי חופשה שנוצלו');
  }
  // a deposit period with no dates at all; one date alone is an error the server names
  const rows = out.right_specific_inputs?.severance?.deposit_periods as { start?: string; end?: string }[] | undefined;
  if (rows?.some((r) => !r.start && !r.end)) {
    const kept = rows.filter((r) => r.start || r.end);
    out = {
      ...out,
      right_specific_inputs: {
        ...out.right_specific_inputs,
        severance: { ...out.right_specific_inputs?.severance, deposit_periods: kept },
      },
    };
    if (!kept.length) closed.push('הפקדות לפיצויים רק בחלק מתקופת העבודה');
  }
  const permit = input.claim_document?.permit_deduction;
  if (permit && !(Number(permit.monthly_amount) > 0)) {
    out = { ...out, claim_document: { ...out.claim_document, permit_deduction: null } };
    closed.push('ניכוי עלות אישורי העבודה');
  }
  return { input: out, closed };
}
