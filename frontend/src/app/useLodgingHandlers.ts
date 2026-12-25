import { message } from 'antd';
import { generateId } from './helpers';
import { mostWorkDays } from './lodgingDays';
import type { DefaultSpan, UpdateField } from './types';
import type { SSOTInput, LodgingPeriod, LodgingPatternType, VisitGroup } from '../types';

export function useLodgingHandlers({ formData, updateField, getDefaultSpan }: {
  formData: SSOTInput;
  updateField: UpdateField;
  /** The first item defaults to the whole employment span */
  getDefaultSpan: (existingCount: number) => DefaultSpan;
}) {
  // Lodging period handlers
  const addLodgingPeriod = () => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const span = getDefaultSpan(currentPeriods.length);
    const newPeriod: LodgingPeriod = {
      id: generateId(),
      start: span.start || null,
      end: span.end || null,
      // A lodging period follows one period at most
      snap_to: span.snap_ids?.length === 1 ? 'employment_period' : null,
      snap_ref_id: span.snap_ids?.length === 1 ? span.snap_ids[0] : null,
      pattern_type: 'weekly',
      cycle_weeks: 1,
      visit_groups: [{ id: generateId(), nights_per_visit: 4, count: 1 }],
    };
    updateField('lodging_input', { periods: [...currentPeriods, newPeriod] });
  };

  const updateLodgingPeriod = (index: number, field: keyof LodgingPeriod, value: unknown) => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const updated = [...currentPeriods];
    updated[index] = { ...updated[index], [field]: value };
    updateField('lodging_input', { periods: updated });
  };

  const removeLodgingPeriod = (index: number) => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const updated = currentPeriods.filter((_, i) => i !== index);
    updateField('lodging_input', updated.length > 0 ? { periods: updated } : null);
  };

  const snapLodgingPeriod = (index: number, snapTo: 'employment_period' | 'work_pattern', refId: string, start: string, end: string) => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const updated = [...currentPeriods];
    updated[index] = {
      ...updated[index],
      snap_to: snapTo,
      snap_ref_id: refId,
      start,
      end,
    };
    updateField('lodging_input', { periods: updated });
  };

  /** Stop following; the dates stay */
  const detachLodgingPeriod = (index: number) => updateField('lodging_input', {
    periods: (formData.lodging_input?.periods || []).map((p, i) => (i === index ? { ...p, snap_to: null, snap_ref_id: null } : p)),
  });

  // Visit group handlers
  const addVisitGroup = (periodIndex: number) => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const period = currentPeriods[periodIndex];
    if (!period) return;

    const newGroup: VisitGroup = {
      id: generateId(),
      nights_per_visit: 1,
      count: 1,
    };
    const updated = [...currentPeriods];
    updated[periodIndex] = {
      ...period,
      visit_groups: [...period.visit_groups, newGroup],
    };
    updateField('lodging_input', { periods: updated });
  };

  const updateVisitGroup = (periodIndex: number, groupIndex: number, field: keyof VisitGroup, value: unknown) => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const period = currentPeriods[periodIndex];
    if (!period) return;

    const workDaysPerUnit = getWorkDaysPerUnit(period, period.pattern_type as LodgingPatternType);

    // Compute other groups' contributions (excluding current group)
    const otherGroupsNights = period.visit_groups
      .filter((_, i) => i !== groupIndex)
      .reduce((sum, vg) => sum + vg.nights_per_visit * vg.count, 0);
    const otherGroupsVisits = period.visit_groups
      .filter((_, i) => i !== groupIndex)
      .reduce((sum, vg) => sum + vg.count, 0);

    const currentGroup = period.visit_groups[groupIndex];
    let finalValue = value as number;

    if (field === 'nights_per_visit') {
      // Validation: total_nights + total_visits <= work_days_per_unit
      // nights_max = work_days_per_unit - total_visits - nights_of_other_groups
      const currentCount = currentGroup.count;
      const totalVisitsWithThis = otherGroupsVisits + currentCount;
      // newNights * currentCount + otherGroupsNights + totalVisitsWithThis <= workDaysPerUnit
      // newNights * currentCount <= workDaysPerUnit - totalVisitsWithThis - otherGroupsNights
      const maxNightsTotal = workDaysPerUnit - totalVisitsWithThis - otherGroupsNights;
      const maxNightsPerVisit = currentCount > 0 ? Math.floor(maxNightsTotal / currentCount) : 0;
      const clampedMax = Math.max(1, maxNightsPerVisit);

      if (finalValue > clampedMax) {
        finalValue = clampedMax;
        message.warning(`מספר הלילות הוקטן ל-${clampedMax}, כי אי אפשר ללון יותר ממספר ימי העבודה פחות יום נסיעה לכל ביקור.`, 4);
      }
    } else if (field === 'count') {
      // Validation: total_nights + total_visits <= work_days_per_unit
      // count_max such that: nights_per_visit * count + otherGroupsNights + otherGroupsVisits + count <= workDaysPerUnit
      // count * (nights_per_visit + 1) <= workDaysPerUnit - otherGroupsNights - otherGroupsVisits
      const nightsPerVisit = currentGroup.nights_per_visit;
      const available = workDaysPerUnit - otherGroupsNights - otherGroupsVisits;
      const maxCount = nightsPerVisit + 1 > 0 ? Math.floor(available / (nightsPerVisit + 1)) : 0;
      const clampedMax = Math.max(1, maxCount);

      if (finalValue > clampedMax) {
        finalValue = clampedMax;
        message.warning(`מספר הביקורים הוקטן ל-${clampedMax}, כי אי אפשר ללון יותר ממספר ימי העבודה פחות יום נסיעה לכל ביקור.`, 4);
      }
    }

    const updatedGroups = [...period.visit_groups];
    updatedGroups[groupIndex] = { ...updatedGroups[groupIndex], [field]: finalValue };
    const updated = [...currentPeriods];
    updated[periodIndex] = { ...period, visit_groups: updatedGroups };
    updateField('lodging_input', { periods: updated });
  };

  const removeVisitGroup = (periodIndex: number, groupIndex: number) => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const period = currentPeriods[periodIndex];
    if (!period) return;

    const updatedGroups = period.visit_groups.filter((_, i) => i !== groupIndex);
    const updated = [...currentPeriods];
    updated[periodIndex] = { ...period, visit_groups: updatedGroups };
    updateField('lodging_input', { periods: updated });
  };

  // Helper to compute totals from visit groups
  const computeLodgingTotals = (groups: VisitGroup[]) => {
    const totalNights = groups.reduce((sum, vg) => sum + vg.nights_per_visit * vg.count, 0);
    const totalVisits = groups.reduce((sum, vg) => sum + vg.count, 0);
    return { totalNights, totalVisits };
  };

  // Helper to compute work_days_per_unit for lodging validation
  // Returns the minimum work days from overlapping work patterns (a cyclic one: the fullest
  // cycle_weeks weeks in a row of its cycle)
  // When cycle_weeks > 1, multiplies by cycle_weeks to get days per cycle
  const getWorkDaysPerUnit = (period: LodgingPeriod, patternType: LodgingPatternType): number => {
    if (patternType === 'none') return 0;

    const periodStart = period.start ? new Date(period.start) : null;
    const periodEnd = period.end ? new Date(period.end) : null;
    const cw = period.cycle_weeks ?? 1;

    // Find overlapping work patterns
    const overlappingPatterns = formData.work_patterns.filter(wp => {
      if (!wp.start || !wp.end || !periodStart || !periodEnd) return true; // If dates missing, assume overlap
      const wpStart = new Date(wp.start);
      const wpEnd = new Date(wp.end);
      return wpStart <= periodEnd && wpEnd >= periodStart;
    });

    if (patternType === 'weekly') {
      return overlappingPatterns.length ? Math.min(...overlappingPatterns.map((wp) => mostWorkDays(wp, cw))) : 5 * cw;
    } else {
      // Get minimum work days from overlapping patterns (none: 5 days a week)
      const workDaysPerWeek = overlappingPatterns.length ? overlappingPatterns.map((wp) => mostWorkDays(wp, 1)) : [5];
      const minWorkDaysPerWeek = Math.min(...workDaysPerWeek);
      // Outside construction the nights only decide the travel days: up to the most work days a
      // month can have (5 a week = 23, 6 = 27), so that a worker who went home once a month gets
      // two travel days in the long months as well (travel/SKILL.md Step 2)
      if (formData.industry !== 'construction') return minWorkDaysPerWeek * 4 + Math.min(minWorkDaysPerWeek, 3);
      // Monthly: multiply by 4.33 and floor
      return Math.floor(minWorkDaysPerWeek * 4.33);
    }
  };

  // Check if a lodging period overlaps with any cyclic work pattern
  // Returns true if monthly lodging is NOT allowed (because cyclic pattern exists)
  const lodgingOverlapsCyclicPattern = (period: LodgingPeriod): boolean => {
    const periodStart = period.start ? new Date(period.start) : null;
    const periodEnd = period.end ? new Date(period.end) : null;

    return formData.work_patterns.some(wp => {
      // Check if work pattern is cyclic
      if (wp.pattern_type !== 'cyclic') return false;

      // Check date overlap
      if (!periodStart || !periodEnd) return true; // If dates missing, assume overlap to be safe
      if (!wp.start || !wp.end) return true;

      const wpStart = new Date(wp.start);
      const wpEnd = new Date(wp.end);
      return wpStart <= periodEnd && wpEnd >= periodStart;
    });
  };

  return {
    addLodgingPeriod,
    updateLodgingPeriod,
    removeLodgingPeriod,
    snapLodgingPeriod,
    detachLodgingPeriod,
    addVisitGroup,
    updateVisitGroup,
    removeVisitGroup,
    computeLodgingTotals,
    getWorkDaysPerUnit,
    lodgingOverlapsCyclicPattern,
  };
}

export type LodgingHandlers = ReturnType<typeof useLodgingHandlers>;
