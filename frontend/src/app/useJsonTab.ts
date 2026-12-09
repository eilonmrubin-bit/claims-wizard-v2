import type { Dispatch, SetStateAction } from 'react';
import { message } from 'antd';
import { EXAMPLE_JSON_INPUT, EXAMPLE_REST_WINDOW, EXAMPLE_CLEANING_SEVERANCE_RECREATION, EXAMPLE_GENERAL_RECREATION, EXAMPLE_GENERAL_VACATION, EXAMPLE_CONSTRUCTION_VACATION, EXAMPLE_CONSTRUCTION_LODGING_WEEKLY, EXAMPLE_CONSTRUCTION_LODGING_CYCLIC } from './exampleCases';
import type { SetFormData, AutoSave } from './types';
import type { SSOTInput } from '../types';

export function useJsonTab({ jsonInput, setJsonInput, setJsonError, setLoading, setError, setResult, setFormData, cancelPendingSave, resetHistory, createNewCase }: {
  jsonInput: string;
  setJsonInput: Dispatch<SetStateAction<string>>;
  setJsonError: Dispatch<SetStateAction<string | null>>;
  setLoading: Dispatch<SetStateAction<boolean>>;
  setError: Dispatch<SetStateAction<string | null>>;
  setResult: Dispatch<SetStateAction<Record<string, unknown> | null>>;
  setFormData: SetFormData;
  cancelPendingSave: AutoSave['cancelPendingSave'];
  resetHistory: () => void;
  createNewCase: AutoSave['createNewCase'];
}) {
  // JSON tab handlers
  const handleJsonCalculate = async () => {
    setJsonError(null);
    let parsed;
    try {
      parsed = JSON.parse(jsonInput);
    } catch (e) {
      setJsonError(`שגיאת פרסור JSON: ${e instanceof Error ? e.message : 'לא ידוע'}`);
      return;
    }

    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const response = await fetch('/calculate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(parsed),
      });
      const data = await response.json();
      if (!response.ok) {
        const errorDetail = data.detail;
        if (errorDetail?.errors) {
          setError(errorDetail.errors.map((e: { message: string }) => e.message).join('\n'));
        } else {
          setError('שגיאה בחישוב');
        }
      } else {
        setResult(data.ssot);
        message.success('החישוב הושלם בהצלחה');
      }
    } catch (err) {
      setError(`שגיאת תקשורת: ${err instanceof Error ? err.message : 'לא ידוע'}`);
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
      setJsonError(`שגיאת פרסור JSON: ${e instanceof Error ? e.message : 'לא ידוע'}`);
      return;
    }

    // 1. Cancel any pending auto-save
    cancelPendingSave();

    // 2. Reset undo/redo history
    resetHistory();

    // 3. Create new case ID for this loaded data
    createNewCase();

    // 4. Load the parsed JSON into the form
    setFormData(parsed as SSOTInput);
    setResult(null);
    setError(null);
    setJsonError(null);

    // 5. Switch to form tab would be nice but Tabs doesn't expose this easily
    message.success('הנתונים נטענו לטופס בהצלחה');
  };

  const saveJsonToFile = () => {
    if (!jsonInput) return;
    const blob = new Blob([jsonInput], { type: 'application/json' });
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
