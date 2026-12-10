/**
 * The body of POST /calculate for a form input: patterns converted to the backend's format.
 * Pure: used by the form's calculation and by exports from the saved-cases list.
 */
import { breakToTimeRange, convertPerDayForBackend, weekUsesDefaults } from './helpers';
import type { SSOTInput, PatternType } from '../types';

/** pattern_sources for patterns that need translation, in the backend's format (may differ from frontend types) */
function buildPatternSources(data: SSOTInput) {
  return data.work_patterns
    .filter(p => p.pattern_type && p.pattern_type !== 'weekly_simple')
    .map(p => {
      let level_c_data = p.pattern_type === 'statistical' ? p.level_c : undefined;

      // Convert time_range mode to shifts/breaks format for Level C
      if (level_c_data && level_c_data.input_mode === 'time_range') {
        level_c_data = {
          ...level_c_data,
          day_types: level_c_data.day_types.map(dt => {
            if (dt.shift_start && dt.shift_end) {
              const shifts = [{ start_time: dt.shift_start, end_time: dt.shift_end }];
              const breakRange = breakToTimeRange(dt.break_minutes, dt.shift_start, dt.shift_end);
              return {
                ...dt,
                hours: 0, // Backend will calculate from shifts
                shifts,
                breaks: breakRange ? [breakRange] : undefined,
              };
            }
            return dt;
          }),
        };
      }

      // Convert cyclic pattern to backend format
      const level_b_data = p.pattern_type === 'cyclic' && p.level_b ? {
        cycle_length: p.level_b.cycle.reduce((sum, w) => sum + (w.repeats || 1), 0),
        cycle: p.level_b.cycle.flatMap(week => {
          const reps = week.repeats || 1;
          // Work days without per_day use the pattern's default shifts (as shown in the editor)
          const usesDefaults = weekUsesDefaults(week.work_days || [], week.per_day);
          const defaultShifts = usesDefaults ? (p.default_shifts || []) : [];
          const convertedPerDay = convertPerDayForBackend(week.per_day || {}, week.work_days || [], defaultShifts.length > 0);
          const item = {
            id: p.id,
            start: p.start,
            end: p.end,
            work_days: convertedPerDay.work_days,
            default_shifts: defaultShifts,
            default_breaks: usesDefaults ? (p.default_breaks || []) : [],
            per_day: convertedPerDay.per_day,
          };
          return Array(reps).fill(item);
        }),
      } : undefined;

      return {
        id: p.id,
        type: p.pattern_type as PatternType,
        start: p.start,
        end: p.end,
        level_c_data,
        level_b_data,
      };
    });
}

export function buildCalculateRequest(input: SSOTInput) {
  const patternSources = buildPatternSources(input);

  // Convert per_day for all work patterns before sending
  const convertedWorkPatterns = input.work_patterns.map(wp => {
    if (wp.per_day) {
      const converted = convertPerDayForBackend(wp.per_day, wp.work_days || [], (wp.default_shifts?.length ?? 0) > 0);
      return {
        ...wp,
        per_day: converted.per_day,
        work_days: converted.work_days,
      };
    }
    return wp;
  });

  return {
    ...input,
    work_patterns: convertedWorkPatterns,
    pattern_sources: patternSources.length > 0 ? patternSources : undefined,
  };
}
