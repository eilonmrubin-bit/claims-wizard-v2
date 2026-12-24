import { spanOf } from './snapDates';
import type { UpdateField } from './types';
import type { SSOTInput } from '../types';

/** Attaching the dates of a pattern or a salary tier to employment periods (snapDates.ts) */
export function useSnapHandlers({ formData, updateField }: { formData: SSOTInput; updateField: UpdateField }) {
  /** Takes the dates of the periods and follows them. No ids = detach, and keep the dates */
  const snapped = <T extends { start: string; end: string; snap_ids?: string[] }>(items: T[], index: number, ids: string[]): T[] => {
    const span = spanOf(ids, formData.employment_periods);
    return items.map((item, i) => (i !== index ? item
      : span ? { ...item, ...span, snap_ids: ids } : { ...item, snap_ids: undefined }));
  };
  return {
    snapWorkPattern: (index: number, ids: string[]) => updateField('work_patterns', snapped(formData.work_patterns, index, ids)),
    snapSalaryTier: (index: number, ids: string[]) => updateField('salary_tiers', snapped(formData.salary_tiers, index, ids)),
  };
}

export type SnapHandlers = ReturnType<typeof useSnapHandlers>;
