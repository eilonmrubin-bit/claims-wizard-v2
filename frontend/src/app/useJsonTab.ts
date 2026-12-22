import type { CalcError } from './calcErrorRank';
import type { Dispatch, SetStateAction } from 'react';
import { message } from 'antd';
import { EXAMPLE_JSON_INPUT, EXAMPLE_REST_WINDOW, EXAMPLE_CLEANING_SEVERANCE_RECREATION, EXAMPLE_GENERAL_RECREATION, EXAMPLE_GENERAL_VACATION, EXAMPLE_CONSTRUCTION_VACATION, EXAMPLE_CONSTRUCTION_LODGING_WEEKLY, EXAMPLE_CONSTRUCTION_LODGING_CYCLIC } from './exampleCases';
import type { SSOTInput } from '../types';

/** Hebrew message for a JSON syntax error, with the line and column when the parser gives a position */
const jsonErrorText = (text: string, e: unknown): string => {
  const msg = e instanceof Error ? e.message : '';
  const lc = /line (\d+) column (\d+)/.exec(msg);
  if (lc) return `JSON לא תקין — שורה ${lc[1]}, עמודה ${lc[2]}`;
  const pos = /position (\d+)/.exec(msg);
  if (pos) {
    const before = text.slice(0, Number(pos[1])).split('\n');
    return `JSON לא תקין — שורה ${before.length}, עמודה ${before[before.length - 1].length + 1}`;
  }
  if (/end of JSON/i.test(msg)) return 'JSON לא תקין — הטקסט נגמר באמצע';
  return 'JSON לא תקין';
};

const isObject = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);

/**
 * The case input inside pasted JSON: a case input itself, or the `case_input` / `input` of an
 * exported file ("ייצא את כל נתוני החישוב" / .case file). A string describing the problem otherwise.
 */
const extractCaseInput = (parsed: unknown): Record<string, unknown> | string => {
  if (!isObject(parsed)) return 'הקובץ אינו קובץ נתוני לקוח';
  // The full export carries the form's case as case_input (exact) and the calculation's input
  const candidate = isObject(parsed.case_input) ? parsed.case_input : isObject(parsed.input) ? parsed.input : parsed;
  if (['employment_periods', 'work_patterns', 'salary_tiers'].some(k => Array.isArray(candidate[k]))) return candidate;
  if ('claim_summary' in parsed || 'rights_results' in parsed) return 'זהו קובץ תוצאות בלבד — אין בו נתוני לקוח לטעינה';
  return 'הקובץ אינו קובץ נתוני לקוח';
};

export function useJsonTab({ formData, jsonInput, setJsonInput, setJsonError, setLoading, setError, setResult, loadAsNewCase, showForm }: {
  /** The case currently in the form (saved by "שמור input לקובץ") */
  formData: SSOTInput;
  jsonInput: string;
  setJsonInput: Dispatch<SetStateAction<string>>;
  setJsonError: Dispatch<SetStateAction<string | null>>;
  setLoading: Dispatch<SetStateAction<boolean>>;
  setError: Dispatch<SetStateAction<CalcError[] | null>>;
  setResult: Dispatch<SetStateAction<Record<string, unknown> | null>>;
  loadAsNewCase: (input: SSOTInput) => void;
  /** Switch the editor to the form tab */
  showForm: () => void;
}) {
  // JSON tab handlers
  const handleJsonCalculate = async () => {
    setJsonError(null);
    let parsed;
    try {
      parsed = JSON.parse(jsonInput);
    } catch (e) {
      setJsonError(jsonErrorText(jsonInput, e));
      return;
    }
    const caseInput = extractCaseInput(parsed);
    if (typeof caseInput === 'string') {
      setJsonError(caseInput);
      return;
    }

    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const response = await fetch('/calculate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(caseInput),
      });
      const data = await response.json();
      if (!response.ok) {
        const errorDetail = data.detail;
        setError(errorDetail?.errors?.length ? errorDetail.errors : [{ type: 'internal_error', message: 'תקלה פנימית בחישוב. יש לנסות שוב.' }]);
      } else {
        setResult(data.ssot);
        message.success({ content: 'החישוב הושלם בהצלחה', key: 'calc-done' });
      }
    } catch (err) {
      setError([{ type: 'connection', message: `שגיאת תקשורת: ${err instanceof Error ? err.message : 'לא ידוע'}` }]);
    } finally {
      setLoading(false);
    }
  };

  const loadExample = (example: 'main' | 'rest_window' | 'cleaning_recreation' | 'general_recreation' | 'general_vacation' | 'construction_vacation' | 'construction_lodging_weekly' | 'construction_lodging_cyclic' = 'main') => {
    const examples = {
      main: EXAMPLE_JSON_INPUT,
      rest_window: EXAMPLE_REST_WINDOW,
      cleaning_recreation: EXAMPLE_CLEANING_SEVERANCE_RECREATION,
      general_recreation: EXAMPLE_GENERAL_RECREATION,
      general_vacation: EXAMPLE_GENERAL_VACATION,
      construction_vacation: EXAMPLE_CONSTRUCTION_VACATION,
      construction_lodging_weekly: EXAMPLE_CONSTRUCTION_LODGING_WEEKLY,
      construction_lodging_cyclic: EXAMPLE_CONSTRUCTION_LODGING_CYCLIC,
    };
    setJsonInput(JSON.stringify(examples[example], null, 2));
    setJsonError(null);
  };

  // Load JSON into the form
  const loadJsonToForm = () => {
    if (!jsonInput) {
      setJsonError('אין JSON לטעון');
      return;
    }

    let parsed;
    try {
      parsed = JSON.parse(jsonInput);
    } catch (e) {
      setJsonError(jsonErrorText(jsonInput, e));
      return;
    }

    // Only a case input (or an export that holds one) opens a new case: nothing is created otherwise
    const caseInput = extractCaseInput(parsed);
    if (typeof caseInput === 'string') {
      setJsonError(caseInput);
      return;
    }

    // Load the case input into the form as a new case (missing fields get defaults)
    loadAsNewCase(caseInput as unknown as SSOTInput);
    setJsonError(null);
    showForm();
    message.success('הנתונים נטענו לטופס בהצלחה');
  };

  // Saves the case as it is now in the form (not the text in the JSON box)
  const saveJsonToFile = () => {
    const blob = new Blob([JSON.stringify(formData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'claims-wizard-input.json';
    a.click();
    URL.revokeObjectURL(url);
  };

  return {
    handleJsonCalculate,
    loadExample,
    loadJsonToForm,
    saveJsonToFile,
  };
}

export type JsonTabHandlers = ReturnType<typeof useJsonTab>;
