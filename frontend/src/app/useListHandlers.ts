import { generateId } from './helpers';
import type { DefaultSpan, UpdateField } from './types';
import type { WorkBreakPlan } from './workBreak';
import type { SSOTInput, EmploymentPeriod, SalaryTier } from '../types';
import type { VacationUsedDaysValue } from '../utils/vacationUsedDays';

export function useListHandlers({ formData, updateField, getDefaultSpan }: {
  formData: SSOTInput;
  updateField: UpdateField;
  getDefaultSpan: (existingCount: number) => DefaultSpan;
}) {
  // Employment periods handlers
  const addEmploymentPeriod = () => {
    const newPeriod: EmploymentPeriod = {
      id: generateId(),
      start: '',
      end: '',
    };
    updateField('employment_periods', [...formData.employment_periods, newPeriod]);
  };

  const updateEmploymentPeriod = (index: number, field: keyof EmploymentPeriod, value: string) => {
    const updated = [...formData.employment_periods];
    updated[index] = { ...updated[index], [field]: value };
    updateField('employment_periods', updated);
  };

  const removeEmploymentPeriod = (index: number) => {
    const updated = formData.employment_periods.filter((_, i) => i !== index);
    updateField('employment_periods', updated);
  };

  /** A stretch without work, cut out of the employment period, the patterns and the lodging (workBreak.ts) */
  const applyWorkBreak = (plan: WorkBreakPlan) => {
    updateField('employment_periods', plan.employment_periods);
    updateField('work_patterns', plan.work_patterns);
    updateField('salary_tiers', plan.salary_tiers);
    if (plan.lodging_periods) updateField('lodging_input', plan.lodging_periods.length ? { periods: plan.lodging_periods } : null);
  };

  // Salary tiers handlers
  const addSalaryTier = () => {
    const newTier: SalaryTier = {
      id: generateId(),
      ...getDefaultSpan(formData.salary_tiers.length),
      amount: '0',
      type: 'hourly',
      net_or_gross: 'gross',
    };
    updateField('salary_tiers', [...formData.salary_tiers, newTier]);
  };

  const updateSalaryTier = (index: number, field: keyof SalaryTier, value: string | boolean | undefined) => {
    const updated = [...formData.salary_tiers];
    updated[index] = { ...updated[index], [field]: value };
    updateField('salary_tiers', updated);
  };

  const removeSalaryTier = (index: number) => {
    const updated = formData.salary_tiers.filter((_, i) => i !== index);
    updateField('salary_tiers', updated);
  };

  // Training fund tiers handlers
  const addTrainingFundTier = () => {
    updateField('training_fund_tiers', [
      ...(formData.training_fund_tiers || []),
      { seniority_type: 'industry' as const, from_months: 0, to_months: null, employer_rate: '0.075' }
    ]);
  };

  const updateTrainingFundTier = (index: number, field: keyof import('../types').TrainingFundTier, value: string | number | null) => {
    const updated = [...(formData.training_fund_tiers || [])];
    updated[index] = { ...updated[index], [field]: value };
    updateField('training_fund_tiers', updated);
  };

  const removeTrainingFundTier = (index: number) => {
    updateField('training_fund_tiers', (formData.training_fund_tiers || []).filter((_, i) => i !== index));
  };

  // Training fund tier validation
  const getTrainingFundTierErrors = (): string[] => {
    const tiers = formData.training_fund_tiers || [];
    const errors: string[] = [];

    // Check for multiple infinity tiers per seniority type
    const infinityByType: Record<string, number> = {};
    tiers.forEach((tier, idx) => {
      if (tier.to_months === null) {
        const key = tier.seniority_type;
        if (infinityByType[key] !== undefined) {
          errors.push(`לא ניתן להגדיר שתי מדרגות "עד אינסוף" לאותו סוג ותק (שורות ${infinityByType[key] + 1} ו-${idx + 1})`);
        } else {
          infinityByType[key] = idx;
        }
      }
    });

    // Check for from >= to (only if to_months is not null)
    tiers.forEach((tier, idx) => {
      if (tier.to_months !== null && tier.from_months >= tier.to_months) {
        errors.push(`שורה ${idx + 1}: "מ-ותק" חייב להיות קטן מ"עד ותק"`);
      }
    });

    // Check for overlapping ranges within same seniority type
    const tiersByType: Record<string, Array<{ idx: number; from: number; to: number | null }>> = {};
    tiers.forEach((tier, idx) => {
      const key = tier.seniority_type;
      if (!tiersByType[key]) tiersByType[key] = [];
      tiersByType[key].push({ idx, from: tier.from_months, to: tier.to_months });
    });

    Object.entries(tiersByType).forEach(([_type, typeTiers]) => {
      for (let i = 0; i < typeTiers.length; i++) {
        for (let j = i + 1; j < typeTiers.length; j++) {
          const a = typeTiers[i];
          const b = typeTiers[j];
          const aTo = a.to === null ? Infinity : a.to;
          const bTo = b.to === null ? Infinity : b.to;
          // Check if ranges overlap
          if (a.from < bTo && b.from < aTo) {
            errors.push(`חפיפה בין שורה ${a.idx + 1} לשורה ${b.idx + 1}`);
          }
        }
      }
    });

    return errors;
  };

  // Deductions handlers
  const updateDeduction = (rightId: string, value: string) => {
    updateField('deductions_input', {
      ...formData.deductions_input,
      [rightId]: value,
    });
  };

  // Used vacation days (optional, right_specific_inputs.vacation)
  const withVacationUsedDays = (data: SSOTInput, next: VacationUsedDaysValue): SSOTInput => ({
    ...data,
    right_specific_inputs: {
      ...data.right_specific_inputs,
      vacation: { ...(data.right_specific_inputs?.vacation || {}), ...next },
    },
  });
  const updateVacationUsedDays = (next: VacationUsedDaysValue) => {
    updateField('right_specific_inputs', withVacationUsedDays(formData, next).right_specific_inputs);
  };

  // Right toggles handlers
  const updateRightToggle = (rightId: string, toggleKey: string, value: boolean) => {
    const currentToggles = formData.right_toggles[rightId] || {};
    updateField('right_toggles', {
      ...formData.right_toggles,
      [rightId]: {
        ...currentToggles,
        [toggleKey]: value,
      },
    });
  };

  return {
    addEmploymentPeriod,
    updateEmploymentPeriod,
    removeEmploymentPeriod,
    applyWorkBreak,
    addSalaryTier,
    updateSalaryTier,
    removeSalaryTier,
    addTrainingFundTier,
    updateTrainingFundTier,
    removeTrainingFundTier,
    getTrainingFundTierErrors,
    updateDeduction,
    withVacationUsedDays,
    updateVacationUsedDays,
    updateRightToggle,
  };
}

export type ListHandlers = ReturnType<typeof useListHandlers>;
