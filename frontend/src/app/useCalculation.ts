import type { Dispatch, SetStateAction } from 'react';
import { message } from 'antd';
import { breakToTimeRange, convertPerDayForBackend, weekUsesDefaults } from './helpers';
import type { AutoSave } from './types';
import type { SSOTInput, PatternType } from '../types';
import { scrollBehavior } from '../guide/anchors';

/** Scroll so the element's top sits just under the sticky toolbar (after React has rendered it) */
function scrollToWhenRendered(selector: string) {
  window.setTimeout(() => {
    const el = document.querySelector(selector);
    if (!el) return;
    const zoom = parseFloat(getComputedStyle(document.documentElement).zoom) || 1;
    const top = el.getBoundingClientRect().top + window.scrollY - 112 * zoom;
    window.scrollTo({ top: Math.max(0, top), behavior: scrollBehavior() });
  }, 60);
}

/** Show a calculation error: toast with the first message, and bring the error box into view */
function announceError(messages: string[]) {
  const first = messages[0] ?? 'שגיאה בחישוב';
  const more = messages.length > 1 ? ` (ועוד ${messages.length - 1})` : '';
  message.error({ content: `שגיאה בחישוב: ${first}${more}`, duration: 6 });
  scrollToWhenRendered('.error-container');
}

export function useCalculation({ formData, caseId, save, setLoading, setError, setResult }: {
  formData: SSOTInput;
  caseId: AutoSave['caseId'];
  save: AutoSave['save'];
  setLoading: Dispatch<SetStateAction<boolean>>;
  setError: Dispatch<SetStateAction<string | null>>;
  setResult: Dispatch<SetStateAction<Record<string, unknown> | null>>;
}) {
  // Build pattern_sources for patterns that need translation
  // Returns backend-compatible format (may differ from frontend types)
  const buildPatternSources = () => {
    return formData.work_patterns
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
  };

  // Submit handler
  // dataOverride: calculate with this input (used by the results screen); keepResult: don't blank the results while recalculating
  const handleCalculate = async (dataOverride?: SSOTInput, keepResult = false) => {
    const formData_ = dataOverride ?? formData;
    setLoading(true);
    setError(null);
    if (!keepResult) setResult(null);

    try {
      const patternSources = buildPatternSources();

      // Convert per_day for all work patterns before sending
      const convertedWorkPatterns = formData_.work_patterns.map(wp => {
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

      const requestBody = {
        ...formData_,
        work_patterns: convertedWorkPatterns,
        pattern_sources: patternSources.length > 0 ? patternSources : undefined,
      };

      const response = await fetch('/calculate', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(requestBody),
      });

      const data = await response.json();

      if (!response.ok) {
        // Handle error response
        const errorDetail = data.detail;
        if (errorDetail && errorDetail.errors) {
          const messages: string[] = errorDetail.errors.map((e: { message: string }) => e.message);
          setError(messages.join('\n'));
          announceError(messages);
        } else {
          setError('שגיאה בחישוב');
          announceError([]);
        }
      } else {
        setResult(data.ssot);
        message.success({ content: 'החישוב הושלם בהצלחה', key: 'calc-done' });
        // A new calculation from the form: take the user to the results (recalculation in place stays put)
        if (!keepResult) scrollToWhenRendered('.results-view');

        // Save the case with the results (kept only while the form still matches this input)
        if (caseId) {
          await save({
            cache: {
              input_hash: '', // Will be computed by backend
              computed_at: new Date().toISOString(),
              ssot: data.ssot,
            },
            cacheInput: formData_,
          });
        }
      }
    } catch (err) {
      setError('אין חיבור לשרת החישוב. נסה שוב.');
      announceError(['אין חיבור לשרת החישוב']);
      console.error('Calculation request failed:', err);
    } finally {
      setLoading(false);
    }
  };

  return {
    buildPatternSources,
    handleCalculate,
  };
}

export type Calculation = ReturnType<typeof useCalculation>;
