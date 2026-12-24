import type { Dispatch, SetStateAction } from 'react';
import type { SSOTInput, PerDayShifts } from '../types';
import type { useAutoSave } from '../hooks/useAutoSave';
import type { LodgingHandlers } from './useLodgingHandlers';
import type { PatternHandlers } from './usePatternHandlers';
import type { SnapHandlers } from './useSnapHandlers';
import type { ListHandlers } from './useListHandlers';
import type { Calculation } from './useCalculation';
import type { JsonTabHandlers } from './useJsonTab';

export type SeniorityUnit = 'months' | 'years';

export type ViewMode = 'home' | 'list' | 'editor';
/** Inside the editor: the input form or the results screen */
export type EditorView = 'form' | 'questionnaire' | 'results';

export type AutoSave = ReturnType<typeof useAutoSave>;

export type UpdateField = <K extends keyof SSOTInput>(key: K, value: SSOTInput[K]) => void;

export type UpdateNestedField = <K extends keyof SSOTInput>(parentKey: K, childKey: string, value: unknown) => void;

// Clipboard contents for cyclic-pattern week copy/paste (null = empty)
export type CopiedWeek = {
  workDays: number[];
  perDay: Record<number, PerDayShifts>;
} | null;

/** Everything the editor form sections may receive; each section picks what it uses. */
export type EditorSectionProps = {
  formData: SSOTInput;
  updateField: UpdateField;
  updateNestedField: UpdateNestedField;
  copiedWeek: CopiedWeek;
  jsonInput: string;
  setJsonInput: Dispatch<SetStateAction<string>>;
  jsonError: string | null;
  loading: boolean;
} & LodgingHandlers & PatternHandlers & SnapHandlers & ListHandlers & Calculation & JsonTabHandlers;

/** Dates offered to a first pattern, tier or lodging period, and the employment periods they come from */
export interface DefaultSpan { start: string; end: string; snap_ids?: string[] }
