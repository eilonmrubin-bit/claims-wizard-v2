/**
 * Moving an approved proposal into the form. Pure functions (tested); the tab calls them
 * only when the user presses "החל על הטופס".
 */
import type { EmploymentPeriod, SalaryTier, SSOTInput, WorkPattern } from '../../types';

type Ranged = { start: string; end: string };

const overlaps = (a: Ranged, b: Ranged) => !!a.start && !!a.end && !!b.start && !!b.end
  && a.start <= b.end && b.start <= a.end;

export interface ApplyResult {
  patch?: Partial<Pick<SSOTInput, 'employment_periods' | 'work_patterns' | 'salary_tiers'>>;
  /** Why nothing was applied (Hebrew, for the UI) */
  blocked?: string;
}

const fmt = (iso: string) => iso.split('-').reverse().join('.');

/**
 * Documented-day patterns replace an earlier import of the same file. A manual pattern that
 * overlaps them blocks the import: the user shortens or removes it (nothing is cut silently).
 */
export function applyAttendance(
  form: SSOTInput,
  fileName: string,
  patterns: WorkPattern[],
  employment: Ranged,
): ApplyResult {
  const kept = form.work_patterns.filter(
    (p) => !(p.source?.kind === 'attendance' && p.source.file_name === fileName));
  const clash = kept.find((p) => patterns.some((n) => overlaps(p, n)));
  if (clash) {
    return {
      blocked: `דפוס עבודה ${form.work_patterns.indexOf(clash) + 1} (${fmt(clash.start)}–${fmt(clash.end)}) `
        + 'חופף לתקופה שבדוח. כדי להחיל את הדוח יש לקצר את הדפוס או למחוק אותו.',
    };
  }
  const patch: ApplyResult['patch'] = {
    work_patterns: [...kept, ...patterns].sort((a, b) => a.start.localeCompare(b.start)),
  };
  const hasPeriod = form.employment_periods.some((p) => p.start && p.end);
  if (!hasPeriod) {
    const period: EmploymentPeriod = { id: `ep-doc-${employment.start}`, start: employment.start, end: employment.end };
    patch.employment_periods = [period];
  }
  return { patch };
}

/** Salary tiers from payslips replace earlier payslip tiers; a manual tier that overlaps blocks. */
export function applyPayslipTiers(form: SSOTInput, tiers: SalaryTier[]): ApplyResult {
  const kept = form.salary_tiers.filter((t) => t.source?.kind !== 'payslips');
  const clash = kept.find((t) => tiers.some((n) => overlaps(t, n)));
  if (clash) {
    return {
      blocked: `מדרגת שכר ${form.salary_tiers.indexOf(clash) + 1} (${fmt(clash.start)}–${fmt(clash.end)}) `
        + 'חופפת לחודשים שבתלושים. כדי להחיל את התלושים יש לקצר את המדרגה או למחוק אותה.',
    };
  }
  return { patch: { salary_tiers: [...kept, ...tiers].sort((a, b) => a.start.localeCompare(b.start)) } };
}
