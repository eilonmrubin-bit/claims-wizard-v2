/**
 * "הוסף הפסקת עבודה": a stretch in which the worker did not work, cut out of the form.
 * The employment period, the work patterns and the lodging periods are split around it; both parts keep
 * the same data. Salary tiers stay whole: a tier may run over a gap (weaver/SKILL.md, full example).
 * Only edits the form's dates; the calculation reads the result as if it was typed.
 */
import { generateId } from './helpers';
import { addDays, displayIso, isIsoDate } from './formValidation';
import { deepClone } from '../components/weekPanel/weekUtils';
import type { EmploymentPeriod, LodgingPeriod, SalaryTier, SSOTInput, WorkPattern } from '../types';

export interface WorkBreakPlan {
  /** What changes, one sentence each, shown before confirming */
  lines: string[];
  employment_periods: EmploymentPeriod[];
  work_patterns: WorkPattern[];
  /** Same dates; a tier attached to a divided period follows both parts */
  salary_tiers: SalaryTier[];
  /** null = the form has no lodging */
  lodging_periods: LodgingPeriod[] | null;
}

interface Dated { id: string; start: string | null; end: string | null }

/** Name in the list, and whether it is feminine in Hebrew */
type Noun = [name: string, feminine: boolean];

const range = (start: string, end: string) => `${displayIso(start)} עד ${displayIso(end)}`;

/** Cut [from, to] out of every item; an item with work on both sides becomes two items in its place */
function cut<T extends Dated>(items: T[], from: string, to: string, noun: Noun, lines: string[], origins = new Map<string, string>()): T[] {
  const [name, feminine] = noun;
  return items.flatMap((item, i) => {
    const { start, end } = item;
    if (!start || !end || !isIsoDate(start) || !isIsoDate(end) || start > end || end < from || start > to) return [item];
    const before = start < from ? { ...item, end: addDays(from, -1) } : null;
    const after = end > to ? { ...item, start: addDays(to, 1) } : null;
    const label = `${name} ${i + 1}`;
    if (before && after) {
      lines.push(`${label} ${feminine ? 'תחולק לשתיים' : 'יחולק לשניים'}: עד ${displayIso(before.end!)}, ומ-${displayIso(after.start!)}.`);
      const id = generateId();
      origins.set(id, item.id);
      return [before, { ...deepClone(after), id }];
    }
    if (!before && !after) {
      lines.push(`${label} ${feminine ? 'כולה בתוך ההפסקה ולכן תימחק' : 'כולו בתוך ההפסקה ולכן יימחק'}.`);
      return [];
    }
    const kept = (before ?? after)!;
    lines.push(`${label} ${feminine ? 'תתקצר' : 'יתקצר'}: ${range(kept.start!, kept.end!)}.`);
    return [kept];
  });
}

/** The form after a break from `from` to `to` (both days are off), or why it can't be added */
export function planWorkBreak(input: SSOTInput, from: string, to: string): WorkBreakPlan | { error: string } {
  if (!isIsoDate(from) || !isIsoDate(to)) return { error: 'יש להזין את היום הראשון ואת היום האחרון של ההפסקה.' };
  if (to < from) return { error: 'היום האחרון של ההפסקה הוא לפני היום הראשון שלה.' };
  const dated = input.employment_periods.filter((p) => isIsoDate(p.start) && isIsoDate(p.end));
  if (dated.length === 0) return { error: 'יש להזין קודם את התאריכים בתקופות העסקה.' };
  if (!dated.some((p) => p.start < from && p.end > to)) {
    return { error: 'ההפסקה צריכה להיות באמצע תקופת העסקה אחת, כך שיש ימי עבודה לפניה ואחריה.' };
  }
  const lines: string[] = [];
  const parts = new Map<string, string>();
  const patternParts = new Map<string, string>();
  const employment_periods = cut(input.employment_periods, from, to, ['תקופת העסקה', true], lines, parts);
  // The parts of the attached periods that lie inside [start, end]: each part follows its own side of the break
  const relink = <T extends { start: string; end: string; snap_ids?: string[] }>(item: T): T => (item.snap_ids ? {
    ...item,
    snap_ids: employment_periods
      .filter((p) => item.snap_ids!.includes(parts.get(p.id) ?? p.id) && p.start <= item.end && p.end >= item.start)
      .map((p) => p.id),
  } : item);
  const work_patterns = cut(input.work_patterns, from, to, ['דפוס עבודה', false], lines, patternParts).map(relink);
  const salary_tiers = input.salary_tiers.map(relink);
  const lodging = input.lodging_input?.periods;
  const lodging_periods = lodging ? cut(lodging, from, to, ['תקופת לינה', true], lines).map((l) => {
    const [sources, origins] = l.snap_to === 'work_pattern' ? [work_patterns, patternParts] : [employment_periods, parts];
    const source = sources.find((s) => (origins.get(s.id) ?? s.id) === l.snap_ref_id && s.start <= l.end! && s.end >= l.start!);
    return source ? { ...l, snap_ref_id: source.id } : l;
  }) : null;
  return { lines, employment_periods, work_patterns, salary_tiers, lodging_periods };
}
