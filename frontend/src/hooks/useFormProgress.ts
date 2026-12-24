/**
 * useFormProgress - Hook for checking form completion status.
 *
 * Checks which required and recommended fields are filled.
 * Does NOT perform any calculations - just checks if fields are empty or not.
 */

import { useMemo } from 'react';
import type { SSOTInput, WorkPattern } from '../types';
import { effectiveLodgingPlace } from '../app/lodgingPlace';
import { birthYearError, dateRangeError, filingBeforeEndError, firstOverlap, firstUncovered, minorAgeAtStart, salaryAmountError } from '../app/formValidation';

export interface ProgressItem {
  key: string;           // Collapse panel key
  label: string;         // Hebrew label
  type: 'required' | 'recommended';
  fulfilled: boolean;    // Is filled?
  issue?: string;        // Filled but invalid / needs confirming: full message shown instead of "יש להזין label"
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

/** Does the pattern define at least one work day? (per pattern type) */
function patternHasWorkDays(p: WorkPattern): boolean {
  if (p.pattern_type === 'cyclic') return (p.level_b?.cycle ?? []).some((w) => (w?.work_days?.length ?? 0) > 0);
  if (p.pattern_type === 'statistical') return (p.level_c?.day_types ?? []).some((dt) => (dt?.count ?? 0) > 0);
  return (p.work_days?.length ?? 0) > 0;
}

/** Fulfilled when the list is non-empty and every item is valid; the label names the first bad item */
function listItem<T>(
  key: string,
  label: string,
  itemName: string,
  list: T[] | undefined,
  problem: (item: T) => string | undefined,
): ProgressItem {
  const items = list ?? [];
  if (items.length === 0) return { key, label, type: 'required', fulfilled: false };
  for (let i = 0; i < items.length; i++) {
    const p = problem(items[i]);
    if (p) {
      const issue = items.length > 1 ? `${itemName} ${i + 1}: ${p}` : p;
      return { key, label, type: 'required', fulfilled: false, issue };
    }
  }
  return { key, label, type: 'required', fulfilled: true };
}

/** Marks a valid list item as not fulfilled with `issue` (overlap / coverage problems across items) */
function withIssue(item: ProgressItem, issue: string | undefined): ProgressItem {
  return item.fulfilled && issue ? { ...item, fulfilled: false, issue } : item;
}

const overlapIssue = (pair: [number, number] | undefined, plural: string, verb: string) =>
  pair ? `${plural} ${pair[0]} ו-${pair[1]} ${verb}` : undefined;

/** Lists without empty (null) items, so a damaged case file can't break the progress check */
const withoutEmptyItems = (formData: SSOTInput): SSOTInput => ({
  ...formData,
  employment_periods: (formData.employment_periods ?? []).filter(Boolean),
  work_patterns: (formData.work_patterns ?? []).filter(Boolean),
  salary_tiers: (formData.salary_tiers ?? []).filter(Boolean),
});

export function useFormProgress(rawFormData: SSOTInput): UseFormProgressReturn {
  return useMemo(() => {
    const formData = withoutEmptyItems(rawFormData);
    const items: ProgressItem[] = [];
    const warnings: ValidationWarning[] = [];

    // === Required fields ===

    // 1. Birth year (within the allowed range)
    const birthYear = formData.personal_details?.birth_year ?? 0;
    const yearProblem = birthYearError(formData);
    items.push({
      key: 'birth_year',
      label: 'שנת לידה',
      type: 'required',
      fulfilled: birthYear > 0 && !yearProblem,
      issue: yearProblem ? 'שנת לידה לא תקינה' : undefined,
    });

    // 2. Employment periods: every period has valid dates
    const employmentItem = withIssue(
      listItem('employment_period', 'תקופת העסקה', 'תקופה', formData.employment_periods,
        (p) => dateRangeError(p.start, p.end)),
      overlapIssue(firstOverlap(formData.employment_periods), 'תקופות', 'חופפות'),
    );
    items.push(employmentItem);
    const coverageIssue = (list: { start?: string; end?: string }[] | undefined, what: string) => {
      if (!employmentItem.fulfilled) return undefined;
      const gap = firstUncovered(formData.employment_periods, list);
      return gap ? `אין ${what} ${gap}` : undefined;
    };

    // 3. Work patterns: every pattern has valid dates and at least one work day
    const patternsItem = withIssue(
      withIssue(
        listItem('work_pattern', 'דפוס עבודה', 'דפוס', formData.work_patterns,
          (p) => dateRangeError(p.start, p.end) ?? (patternHasWorkDays(p) ? undefined : 'אין ימי עבודה')),
        overlapIssue(firstOverlap(formData.work_patterns), 'דפוסים', 'חופפים'),
      ),
      coverageIssue(formData.work_patterns, 'דפוס עבודה'),
    );
    items.push(patternsItem);
    const hasWorkPattern = patternsItem.fulfilled;

    // 4. Salary tiers: every tier has an amount above 0 and valid dates
    items.push(withIssue(
      withIssue(
        listItem('salary_tier', 'מדרגת שכר', 'מדרגה', formData.salary_tiers,
          (t) => salaryAmountError(t.amount) ?? dateRangeError(t.start, t.end)),
        overlapIssue(firstOverlap(formData.salary_tiers), 'מדרגות', 'חופפות'),
      ),
      coverageIssue(formData.salary_tiers, 'מדרגת שכר'),
    ));

    // 4b. Training fund in the general industry: no industry default, so a switched-on
    // right needs personal-contract tiers (training-fund SKILL edge case 8)
    if (formData.industry === 'general' && formData.right_toggles?.training_fund?.enabled) {
      items.push({
        key: 'training_fund_tiers',
        label: 'מדרגות קרן השתלמות',
        type: 'required',
        fulfilled: (formData.training_fund_tiers ?? []).length > 0,
      });
    }

    // 4c. Lodging periods: without dates the calculation stops. At home they are not used
    const lodgingPeriods = (formData.lodging_input?.periods ?? []).filter(Boolean);
    if (lodgingPeriods.length > 0 && effectiveLodgingPlace(formData) !== 'home') {
      const lodging = listItem('lodging_period', 'תקופת לינה', 'תקופת לינה', lodgingPeriods,
        (p) => dateRangeError(p.start ?? undefined, p.end ?? undefined));
      items.push(lodgingPeriods.length === 1 && lodging.issue
        ? { ...lodging, issue: `תקופת לינה: ${lodging.issue}` }
        : lodging);
    }

    // 5. Filing date
    const hasFilingDate = !!formData.filing_date;
    const filingError = filingBeforeEndError(formData);
    items.push({
      key: 'filing_date',
      label: 'תאריך הגשה',
      // A filing date before the end of work blocks the calculation
      type: filingError ? 'required' : 'recommended',
      fulfilled: hasFilingDate && !filingError,
      issue: filingError ? `תאריך הגשה ${filingError}` : undefined,
    });

    // 6. Termination reason: filled in advance with "fired" (user, 22.12.2026)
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
      label: 'שם הלקוח',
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
      label: 'שם הנתבע',
      type: 'recommended',
      fulfilled: hasDefendantName,
    });

    // === Validation warnings ===

    const minorAge = minorAgeAtStart(formData);
    if (minorAge !== undefined) {
      warnings.push({
        key: 'minor_at_start',
        message: `העובד היה מתחת לגיל 18 בתחילת העבודה (גיל ${minorAge})`,
        panelKey: 'personal',
      });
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
  }, [rawFormData]);
}
