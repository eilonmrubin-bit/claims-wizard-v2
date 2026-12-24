import { useRef } from 'react';
import { message } from 'antd';
import type { Dispatch, SetStateAction } from 'react';
import { generateId } from './helpers';
import { displayIso, firstUncoveredRange } from './formValidation';
import { getPatternClip, setPatternClip } from './patternClipboard';
import { deepClone } from '../components/weekPanel/weekUtils';
import { cycleFromWeek, enteredWeek, statisticsFromWeeks } from './patternConvert';
import type { DefaultSpan, UpdateField, CopiedWeek } from './types';
import type { SSOTInput, WorkPattern, PatternType, DayTypeInput, PatternLevelC, CountPeriod, NightPlacement, PerDayShifts, ShiftInputMode, WeekPattern } from '../types';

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
  // The first pattern/tier defaults to the whole employment span (first start → last end), and follows it
  const getDefaultSpan = (existingCount: number): DefaultSpan => {
    const periods = formData.employment_periods.filter(p => p.start && p.end);
    if (existingCount > 0 || periods.length === 0) return { start: '', end: '' };
    return {
      start: periods.map(p => p.start).sort()[0],
      end: periods.map(p => p.end).sort().slice(-1)[0],
      snap_ids: periods.map(p => p.id),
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

  // Whole-pattern copy and paste (right-click menu)
  const copyPattern = (index: number) => {
    setPatternClip(formData.work_patterns[index]);
    message.success(`דפוס עבודה ${index + 1} הועתק`);
  };

  /** Paste as a new pattern after `index` (default: last). Its dates: the first part of the employment
   *  that has no pattern yet; with none, the dates stay empty, since two patterns can't overlap */
  const pastePattern = (index = formData.work_patterns.length - 1) => {
    const clip = getPatternClip();
    if (!clip) return;
    const free = firstUncoveredRange(formData.employment_periods, formData.work_patterns);
    const pasted: WorkPattern = { ...deepClone(clip), id: generateId(), start: free?.start ?? '', end: free?.end ?? '' };
    updateField('work_patterns', [...formData.work_patterns.slice(0, index + 1), pasted, ...formData.work_patterns.slice(index + 1)]);
    message.success(free
      ? `נוסף דפוס עבודה ${index + 2}, מ-${displayIso(free.start)} עד ${displayIso(free.end)}`
      : `נוסף דפוס עבודה ${index + 2}. יש להזין לו תאריכים.`);
  };

  /** The copied days and hours instead of this pattern's; its own dates stay */
  const replacePattern = (index: number) => {
    const clip = getPatternClip();
    if (!clip) return;
    const { id, start, end, snap_ids } = formData.work_patterns[index];
    updateField('work_patterns', formData.work_patterns.map((p, i) => (i === index ? { ...deepClone(clip), id, start, end, snap_ids } : p)));
    message.success(`הימים והשעות בדפוס עבודה ${index + 1} הוחלפו. התאריכים שלו לא השתנו.`);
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

  // What a type switch filled in by itself, per pattern and type: while it is untouched, the next
  // switch fills it again, so hours entered after a look at another type are not left behind
  const filledIn = useRef(new Map<string, string>());

  // Switch pattern type: the new type starts from the hours already entered, and data entered
  // earlier in that type comes back
  const switchPatternType = (patternIndex: number, newType: PatternType) => {
    const pattern = formData.work_patterns[patternIndex];
    const oldType = pattern.pattern_type || 'weekly_simple';
    if (newType === oldType) return;
    const next: WorkPattern = { ...pattern, pattern_type: newType };
    const untouched = (type: PatternType, data: unknown) =>
      !data || filledIn.current.get(`${pattern.id}:${type}`) === JSON.stringify(data);
    const fill = <T,>(type: PatternType, data: T): T => {
      filledIn.current.set(`${pattern.id}:${type}`, JSON.stringify(data));
      return data;
    };

    if (newType === 'cyclic') {
      if (untouched('cyclic', pattern.level_b)) {
        // From the statistical form there are no days to copy: the weekly pattern is still there
        next.level_b = fill('cyclic', cycleFromWeek(pattern));
      }
      next.input_mode = pattern.input_mode ?? 'time_range';
    } else if (newType === 'statistical') {
      if (untouched('statistical', pattern.level_c)) {
        const weeks = oldType === 'cyclic' && pattern.level_b ? pattern.level_b.cycle : [enteredWeek(pattern)];
        next.level_c = fill('statistical', statisticsFromWeeks(weeks, formData.rest_day, createDefaultLevelC()));
      }
    } else {
      const week = { work_days: pattern.work_days ?? [], per_day: pattern.per_day };
      const firstWeek = oldType === 'cyclic' ? pattern.level_b?.cycle[0] : undefined;
      const isDefault = JSON.stringify(week) === JSON.stringify(createDefaultWeek());
      if (firstWeek?.work_days.length && (isDefault || week.work_days.length === 0)) {
        next.work_days = [...firstWeek.work_days];
        next.per_day = JSON.parse(JSON.stringify(firstWeek.per_day));
      } else if (week.work_days.length === 0) {
        next.work_days = [0, 1, 2, 3, 4];
        next.per_day = pattern.per_day ?? createDefaultPerDay();
      } else if (!pattern.per_day) {
        next.per_day = enteredWeek(pattern).per_day;
      }
      next.input_mode = pattern.input_mode ?? 'time_range';
    }
    updateField('work_patterns', formData.work_patterns.map((p, i) => (i === patternIndex ? next : p)));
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
    copyPattern,
    pastePattern,
    replacePattern,
    updateDayType,
    updateNightPlacement,
    updateLevelCInputMode,
    createDefaultPerDay,
    createDefaultWeek,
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
