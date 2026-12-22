import type { Dispatch, SetStateAction } from 'react';
import { message } from 'antd';
import { buildCalculateRequest } from './calcRequest';
import type { AutoSave } from './types';
import type { SSOTInput } from '../types';
import { openCalcErrors, rankErrors } from './calcErrorRank';
import type { CalcError } from './calcErrorRank';
import { closeEmptyFields } from './closeEmptyFields';
import { TRY_AGAIN, showError } from './notify';

const INTERNAL = `תקלה פנימית בחישוב. הנתונים לא נפגעו. ${TRY_AGAIN}`;

/** Show a calculation error: a toast with the most critical message; a click on it lists them all.
 *  The page does not move (the full list is also under the form). */
function announceError(errors: CalcError[]) {
  const ranked = rankErrors(errors);
  const first = ranked[0]?.message ?? INTERNAL;
  const more = ranked.length > 1 ? ` (ועוד ${ranked.length - 1}, לחצו לפירוט)` : '';
  showError(`החישוב לא בוצע: ${first}${more}`, { key: 'calc-error', onClick: () => openCalcErrors(ranked) });
}

/** Resolves once the browser has drawn the pending updates (at most 250 ms: a hidden window draws nothing). */
const afterPaint = () => new Promise<void>(resolve => {
  requestAnimationFrame(() => setTimeout(resolve, 0));
  setTimeout(resolve, 250);
});

export function useCalculation({ formData, save, setLoading, setError, setResult, showResults, onCalculated, onFieldsClosed }: {
  formData: SSOTInput;
  save: AutoSave['save'];
  setLoading: Dispatch<SetStateAction<boolean>>;
  setError: Dispatch<SetStateAction<CalcError[] | null>>;
  setResult: Dispatch<SetStateAction<Record<string, unknown> | null>>;
  /** Switch to the results screen (after a calculation from the form) */
  showResults: () => void;
  /** The input the shown results were calculated from */
  onCalculated: (input: SSOTInput) => void;
  /** Fields that were ticked without a number were closed: the form takes this input */
  onFieldsClosed: (input: SSOTInput) => void;
}) {
  // Submit handler
  // dataOverride: calculate with this input (used by the results screen); keepResult: don't blank the results while recalculating;
  // silent: no messages (results of a saved case, recalculated on opening after a program update)
  const handleCalculate = async (dataOverride?: SSOTInput, keepResult = false, silent = false) => {
    const { input: formData_, closed } = closeEmptyFields(dataOverride ?? formData);
    if (closed.length) {
      onFieldsClosed(formData_);
      message.info({ content: `${closed.join(', ')}: לא הוזן מספר, ולכן הסימון בוטל.`, key: 'fields-closed', duration: 8 });
    }
    setLoading(true);
    setError(null);
    if (!keepResult) setResult(null);

    try {
      const requestBody = buildCalculateRequest(formData_);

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
          : [{ type: 'internal_error', message: INTERNAL }];
        setError(errors);
        // A saved client that opens without its results says why, also when nothing was pressed
        if (!silent || errors.some((e) => e.type === 'missing_field')) announceError(errors);
      } else {
        setResult(data.ssot);
        onCalculated(formData_);
        message.destroy('calc-error');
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
    handleCalculate,
  };
}

export type Calculation = ReturnType<typeof useCalculation>;
