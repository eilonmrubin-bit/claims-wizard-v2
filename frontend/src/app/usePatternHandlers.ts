import type { Dispatch, SetStateAction } from 'react';
import { generateId } from './helpers';
import type { UpdateField, CopiedWeek } from './types';
import type { SSOTInput, WorkPattern, PatternType, DayTypeInput, PatternLevelC, CountPeriod, NightPlacement, PerDayShifts, ShiftInputMode, WeekPattern, PatternLevelB } from '../types';

export function usePatternHandlers({ formData, updateField, copiedWeek, setCopiedWeek }: {
  formData: SSOTInput;
  updateField: UpdateField;
  copiedWeek: CopiedWeek;
  setCopiedWeek: Dispatch<SetStateAction<CopiedWeek>>;
}) {
  // Default Level C data
  const createDefaultLevelC = (): PatternLevelC => ({
    day_types: [
      { type_id: 'regular', count: 5, count_period: 'weekly', hours: 9, break_minutes: 0 },
      { type_id: 'eve_of_rest', count: 0, count_period: 'weekly', hours: 6, break_minutes: 0 },
      { type_id: 'rest_day', count: 0, count_period: 'weekly', hours: 0, break_minutes: 0 },
      { type_id: 'night', count: 0, count_period: 'weekly', hours: 0, break_minutes: 0 },
    ],
    night_placement: 'average',
  });

  // Work patterns handlers
  // The first pattern/tier defaults to the whole employment span (first start → last end)
  const getDefaultSpan = (existingCount: number): { start: string; end: string } => {
    const periods = formData.employment_periods.filter(p => p.start && p.end);
    if (existingCount > 0 || periods.length === 0) return { start: '', end: '' };
    return {
      start: periods.map(p => p.start).sort()[0],
      end: periods.map(p => p.end).sort().slice(-1)[0],
    };
  };

  const addWorkPattern = () => {
    const newPattern: WorkPattern = {
      id: generateId(),
      ...getDefaultSpan(formData.work_patterns.length),
      pattern_type: 'weekly_simple', // Default: weekly (user decision 09.12.2026)
      work_days: [0, 1, 2, 3, 4], // Default: Sunday-Thursday
      default_shifts: [{ start_time: '08:00:00', end_time: '17:00:00' }],
      default_breaks: [],  // No phantom breaks - user configures via per_day/level_c
      per_day: createDefaultPerDay(),
      input_mode: 'time_range',
    };
    updateField('work_patterns', [...formData.work_patterns, newPattern]);
  };

  const updateWorkPattern = (index: number, field: keyof WorkPattern, value: unknown) => {
    const updated = [...formData.work_patterns];
    updated[index] = { ...updated[index], [field]: value };
    updateField('work_patterns', updated);
  };

  const removeWorkPattern = (index: number) => {
    const updated = formData.work_patterns.filter((_, i) => i !== index);
    updateField('work_patterns', updated);
  };

  // Level C handlers
  const updateDayType = (
    patternIndex: number,
    dayTypeIndex: number,
    field: keyof DayTypeInput,
    value: number | CountPeriod | string
  ) => {
    const updated = [...formData.work_patterns];
    const pattern = updated[patternIndex];
    if (!pattern.level_c) return;
    const dayTypes = [...pattern.level_c.day_types];
    dayTypes[dayTypeIndex] = { ...dayTypes[dayTypeIndex], [field]: value };
    updated[patternIndex] = {
      ...pattern,
      level_c: { ...pattern.level_c, day_types: dayTypes },
    };
    updateField('work_patterns', updated);
  };

  const updateNightPlacement = (patternIndex: number, placement: NightPlacement) => {
    const updated = [...formData.work_patterns];
    const pattern = updated[patternIndex];
    if (!pattern.level_c) return;
    updated[patternIndex] = {
      ...pattern,
      level_c: { ...pattern.level_c, night_placement: placement },
    };
    updateField('work_patterns', updated);
  };

  const updateLevelCInputMode = (patternIndex: number, mode: ShiftInputMode) => {
    const updated = [...formData.work_patterns];
    const pattern = updated[patternIndex];
    if (!pattern.level_c) return;
    updated[patternIndex] = {
      ...pattern,
      level_c: { ...pattern.level_c, input_mode: mode },
    };
    updateField('work_patterns', updated);
  };

  // Create default per_day structure for weekly_simple
  const createDefaultPerDay = (): Record<number, PerDayShifts> => ({
    0: { shifts: [{ start_time: '07:00:00', end_time: '16:00:00', break_minutes: 0 }] },
    1: { shifts: [{ start_time: '07:00:00', end_time: '16:00:00', break_minutes: 0 }] },
    2: { shifts: [{ start_time: '07:00:00', end_time: '16:00:00', break_minutes: 0 }] },
    3: { shifts: [{ start_time: '07:00:00', end_time: '16:00:00', break_minutes: 0 }] },
    4: { shifts: [{ start_time: '07:00:00', end_time: '16:00:00', break_minutes: 0 }] },
  });

  // Create default week for cyclic patterns
  const createDefaultWeek = (): WeekPattern => ({
    work_days: [0, 1, 2, 3, 4],
    per_day: createDefaultPerDay(),
  });

  // Create default level_b structure for cyclic patterns
  const createDefaultLevelB = (): PatternLevelB => ({
    cycle_length: 2,
    cycle: [createDefaultWeek(), createDefaultWeek()],
  });

  // Switch pattern type and initialize appropriate data
  const switchPatternType = (patternIndex: number, newType: PatternType) => {
    const updated = [...formData.work_patterns];
    const pattern = updated[patternIndex];
    updated[patternIndex] = {
      ...pattern,
      pattern_type: newType,
      level_c: newType === 'statistical' && !pattern.level_c ? createDefaultLevelC() : pattern.level_c,
      level_b: newType === 'cyclic' && !pattern.level_b ? createDefaultLevelB() : pattern.level_b,
      per_day: newType === 'weekly_simple' && !pattern.per_day ? createDefaultPerDay() : pattern.per_day,
      work_days: newType === 'weekly_simple' && (!pattern.work_days || pattern.work_days.length === 0) ? [0, 1, 2, 3, 4] : pattern.work_days,
      input_mode: (newType === 'weekly_simple' || newType === 'cyclic') && !pattern.input_mode ? 'time_range' : pattern.input_mode,
    };
    updateField('work_patterns', updated);
  };

  // Update a week in the cyclic pattern
  const updateCycleWeek = (patternIndex: number, weekIndex: number, workDays: number[], perDay: Record<number, PerDayShifts>) => {
    const updated = [...formData.work_patterns];
    const levelB = { ...updated[patternIndex].level_b! };
    const cycle = [...levelB.cycle];
    cycle[weekIndex] = { ...cycle[weekIndex], work_days: workDays, per_day: perDay };
    levelB.cycle = cycle;
    updated[patternIndex] = { ...updated[patternIndex], level_b: levelB };
    updateField('work_patterns', updated);
  };

  // Update week repeats in cyclic pattern
  const updateWeekRepeats = (patternIndex: number, weekIndex: number, value: number) => {
    const updated = [...formData.work_patterns];
    const levelB = { ...updated[patternIndex].level_b! };
    const cycle = [...levelB.cycle];
    cycle[weekIndex] = { ...cycle[weekIndex], repeats: value };
    levelB.cycle = cycle;
    levelB.cycle_length = cycle.reduce((sum, w) => sum + (w.repeats || 1), 0);
    updated[patternIndex] = { ...updated[patternIndex], level_b: levelB };
    updateField('work_patterns', updated);
  };

  // Remove a specific week from cyclic pattern
  const removeCycleWeek = (patternIndex: number, weekIndex: number) => {
    const updated = [...formData.work_patterns];
    const levelB = { ...updated[patternIndex].level_b! };
    if (levelB.cycle.length <= 2) return;  // minimum 2 weeks
    const cycle = levelB.cycle.filter((_, i) => i !== weekIndex);
    levelB.cycle = cycle;
    levelB.cycle_length = cycle.reduce((sum, w) => sum + (w.repeats || 1), 0);
    updated[patternIndex] = { ...updated[patternIndex], level_b: levelB };
    updateField('work_patterns', updated);
  };

  // Copy a week from cyclic pattern to clipboard
  const copyWeek = (patternIndex: number, weekIndex: number) => {
    const week = formData.work_patterns[patternIndex].level_b!.cycle[weekIndex];
    setCopiedWeek({
      workDays: [...(week.work_days || [])],
      perDay: JSON.parse(JSON.stringify(week.per_day || {})),
    });
  };

  // Paste week from clipboard to cyclic pattern
  const pasteWeek = (patternIndex: number, weekIndex: number) => {
    if (!copiedWeek) return;
    const updated = [...formData.work_patterns];
    const levelB = { ...updated[patternIndex].level_b! };
    const cycle = [...levelB.cycle];
    cycle[weekIndex] = {
      ...cycle[weekIndex],
      work_days: [...copiedWeek.workDays],
      per_day: JSON.parse(JSON.stringify(copiedWeek.perDay)),
    };
    levelB.cycle = cycle;
    updated[patternIndex] = { ...updated[patternIndex], level_b: levelB };
    updateField('work_patterns', updated);
  };

  // Add a new week to cyclic pattern
  const addCycleWeek = (patternIndex: number) => {
    const updated = [...formData.work_patterns];
    const levelB = { ...updated[patternIndex].level_b! };
    levelB.cycle = [...levelB.cycle, createDefaultWeek()];
    levelB.cycle_length = levelB.cycle.reduce((sum, w) => sum + (w.repeats || 1), 0);
    updated[patternIndex] = { ...updated[patternIndex], level_b: levelB };
    updateField('work_patterns', updated);
  };

  return {
    createDefaultLevelC,
    getDefaultSpan,
    addWorkPattern,
    updateWorkPattern,
    removeWorkPattern,
    updateDayType,
    updateNightPlacement,
    updateLevelCInputMode,
    createDefaultPerDay,
    createDefaultWeek,
    createDefaultLevelB,
    switchPatternType,
    updateCycleWeek,
    updateWeekRepeats,
    removeCycleWeek,
    copyWeek,
    pasteWeek,
    addCycleWeek,
  };
}

export type PatternHandlers = ReturnType<typeof usePatternHandlers>;
