/**
 * useFormProgress - Hook for checking form completion status.
 *
 * Checks which required and recommended fields are filled.
 * Does NOT perform any calculations - just checks if fields are empty or not.
 */

import { useMemo } from 'react';
import type { SSOTInput } from '../types';

export interface ProgressItem {
  key: string;           // Collapse panel key
  label: string;         // Hebrew label
  type: 'required' | 'recommended';
  fulfilled: boolean;    // Is filled?
}

export interface ValidationWarning {
  key: string;
  message: string;       // Warning message in Hebrew
  panelKey: string;      // Panel to navigate to on click
}

interface UseFormProgressReturn {
  items: ProgressItem[];
  warnings: ValidationWarning[];
  canCalculate: boolean;
  requiredProgress: number;  // 0-100
  requiredFilled: number;
  requiredTotal: number;
}

export function useFormProgress(formData: SSOTInput): UseFormProgressReturn {
  return useMemo(() => {
    const items: ProgressItem[] = [];
    const warnings: ValidationWarning[] = [];

    // === Required fields ===

    // 1. Birth year
    const hasBirthYear = (formData.personal_details?.birth_year ?? 0) > 0;
    items.push({
      key: 'birth_year',
      label: 'שנת לידה',
      type: 'required',
      fulfilled: hasBirthYear,
    });

    // 2. At least one employment period with start and end
    const hasEmploymentPeriod =
      (formData.employment_periods?.length ?? 0) > 0 &&
      !!formData.employment_periods?.[0]?.start &&
      !!formData.employment_periods?.[0]?.end;
    items.push({
      key: 'employment_period',
      label: 'תקופת העסקה',
      type: 'required',
      fulfilled: hasEmploymentPeriod,
    });

    // 3. At least one work pattern with work days
    const hasWorkPattern =
      (formData.work_patterns?.length ?? 0) > 0 &&
      (formData.work_patterns?.[0]?.work_days?.length ?? 0) > 0;
    items.push({
      key: 'work_pattern',
      label: 'דפוס עבודה',
      type: 'required',
      fulfilled: hasWorkPattern,
    });

    // 4. At least one salary tier with amount, start, and end
    const hasSalaryTier =
      (formData.salary_tiers?.length ?? 0) > 0 &&
      !!formData.salary_tiers?.[0]?.amount &&
      !!formData.salary_tiers?.[0]?.start &&
      !!formData.salary_tiers?.[0]?.end;
    items.push({
      key: 'salary_tier',
      label: 'מדרגת שכר',
      type: 'required',
      fulfilled: hasSalaryTier,
    });

    // 5. Filing date
    const hasFilingDate = !!formData.filing_date;
    items.push({
      key: 'filing_date',
      label: 'תאריך הגשה',
      type: 'recommended',
      fulfilled: hasFilingDate,
    });

    // 6. Termination reason
    const hasTerminationReason = !!formData.termination_reason;
    items.push({
      key: 'termination_reason',
      label: 'סיבת סיום',
      type: 'required',
      fulfilled: hasTerminationReason,
    });

    // === Recommended fields ===

    // Case name
    const hasCaseName = (formData.case_metadata?.case_name?.trim().length ?? 0) > 0;
    items.push({
      key: 'case_name',
      label: 'שם התיק',
      type: 'recommended',
      fulfilled: hasCaseName,
    });

    // Employee name
    const hasEmployeeName =
      !!formData.personal_details?.first_name ||
      !!formData.personal_details?.last_name;
    items.push({
      key: 'employee_name',
      label: 'שם עובד',
      type: 'recommended',
      fulfilled: hasEmployeeName,
    });

    // Employee ID number
    const hasIdNumber = !!formData.personal_details?.id_number;
    items.push({
      key: 'id_number',
      label: 'ת"ז עובד',
      type: 'recommended',
      fulfilled: hasIdNumber,
    });

    // Defendant name
    const hasDefendantName = !!formData.defendant_details?.name;
    items.push({
      key: 'defendant_name',
      label: 'פרטי נתבע',
      type: 'recommended',
      fulfilled: hasDefendantName,
    });

    // === Validation warnings ===

    // Check if employment periods overlap
    if ((formData.employment_periods?.length ?? 0) > 1) {
      const periods = formData.employment_periods || [];
      for (let i = 0; i < periods.length; i++) {
        for (let j = i + 1; j < periods.length; j++) {
          const p1 = periods[i];
          const p2 = periods[j];
          if (p1.start && p1.end && p2.start && p2.end) {
            // Simple overlap check
            if (p1.start <= p2.end && p2.start <= p1.end) {
              warnings.push({
                key: 'employment_overlap',
                message: 'תקופות העסקה חופפות',
                panelKey: 'employment',
              });
              break;
            }
          }
        }
        if (warnings.some(w => w.key === 'employment_overlap')) break;
      }
    }

    // Check if work patterns have shifts with hours
    if (hasWorkPattern) {
      const patterns = formData.work_patterns || [];
      for (const pattern of patterns) {
        // Only weekly patterns are checked; cyclic/statistical patterns define shifts elsewhere
        const isWeekly = !pattern.pattern_type || pattern.pattern_type === 'weekly_simple';
        const hasShifts = !isWeekly
          || (pattern.default_shifts?.length ?? 0) > 0
          || Object.values(pattern.per_day ?? {}).some(d => (d?.shifts?.length ?? 0) > 0);
        if (!hasShifts) {
          warnings.push({
            key: 'pattern_no_shifts',
            message: 'דפוס עבודה ללא משמרות',
            panelKey: 'patterns',
          });
          break;
        }
      }
    }

    // Calculate progress
    const requiredItems = items.filter(item => item.type === 'required');
    const requiredFilled = requiredItems.filter(item => item.fulfilled).length;
    const requiredTotal = requiredItems.length;
    const requiredProgress = requiredTotal > 0
      ? Math.round((requiredFilled / requiredTotal) * 100)
      : 0;

    const canCalculate = requiredFilled === requiredTotal;

    return {
      items,
      warnings,
      canCalculate,
      requiredProgress,
      requiredFilled,
      requiredTotal,
    };
  }, [formData]);
}
