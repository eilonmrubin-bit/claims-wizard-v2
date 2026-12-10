import type { Dispatch, SetStateAction } from 'react';
import { message } from 'antd';
import { breakToTimeRange, convertPerDayForBackend, weekUsesDefaults } from './helpers';
import type { AutoSave } from './types';
import type { SSOTInput, PatternType } from '../types';
import { openCalcErrors, rankErrors } from './calcErrorRank';
import type { CalcError } from './calcErrorRank';

/** Show a calculation error: a toast with the most critical message; a click on it lists them all.
 *  The page does not move (the full list is also under the form). */
function announceError(errors: CalcError[]) {
  const ranked = rankErrors(errors);
  const first = ranked[0]?.message ?? 'שגיאה בחישוב';
  const more = ranked.length > 1 ? ` (ועוד ${ranked.length - 1}, לחצו לפירוט)` : '';
  message.error({
    content: <span className="toast-link">{`החישוב לא בוצע: ${first}${more}`}</span>,
    key: 'calc-error',
    duration: 8,
    onClick: () => { message.destroy('calc-error'); openCalcErrors(ranked); },
  });
}

/** Resolves once the browser has drawn the pending updates (at most 250 ms: a hidden window draws nothing). */
const afterPaint = () => new Promise<void>(resolve => {
  requestAnimationFrame(() => setTimeout(resolve, 0));
  setTimeout(resolve, 250);
});

export function useCalculation({ formData, save, setLoading, setError, setResult, showResults, onCalculated }: {
  formData: SSOTInput;
  save: AutoSave['save'];
  setLoading: Dispatch<SetStateAction<boolean>>;
  setError: Dispatch<SetStateAction<CalcError[] | null>>;
  setResult: Dispatch<SetStateAction<Record<string, unknown> | null>>;
  /** Switch to the results screen (after a calculation from the form) */
  showResults: () => void;
  /** The input the shown results were calculated from */
  onCalculated: (input: SSOTInput) => void;
}) {
  // Build pattern_sources for patterns that need translation
  // Returns backend-compatible format (may differ from frontend types)
  const buildPatternSources = (data: SSOTInput = formData) => {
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
  };

  // Submit handler
  // dataOverride: calculate with this input (used by the results screen); keepResult: don't blank the results while recalculating;
  // silent: no messages (results of a saved case, recalculated on opening after a program update)
  const handleCalculate = async (dataOverride?: SSOTInput, keepResult = false, silent = false) => {
    const formData_ = dataOverride ?? formData;
    setLoading(true);
    setError(null);
    if (!keepResult) setResult(null);

    try {
      const patternSources = buildPatternSources(formData_);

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
        const errors: CalcError[] = errorDetail?.errors?.length
          ? errorDetail.errors
          : [{ type: 'internal_error', message: 'שגיאה בחישוב' }];
        setError(errors);
        if (!silent) announceError(errors);
      } else {
        setResult(data.ssot);
        onCalculated(formData_);
        if (!silent) message.success({ content: 'החישוב הושלם בהצלחה', key: 'calc-done' });
        // A new calculation from the form opens the results screen (recalculation in place stays put)
        if (!keepResult) showResults();

        // Save the case with the results (kept only while the form still matches this input).
        // save() reads the open case itself: right after opening a case, caseId here is still the previous one.
        // Only after the results are on screen: encoding and sending a long case's results takes a moment
        await afterPaint();
        {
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
      const errors = [{ type: 'connection', message: 'אין חיבור לשרת החישוב. יש לנסות שוב.' }];
      setError(errors);
      if (!silent) announceError(errors);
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
