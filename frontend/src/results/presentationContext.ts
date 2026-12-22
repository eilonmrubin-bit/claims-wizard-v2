import { createContext, useContext } from 'react';
import type { PresentationData, RightScreenData } from './presentationTypes';

/** SSOT layer 8 for every results section (provided once by ResultsView). */
export const PresentationContext = createContext<PresentationData | undefined>(undefined);

export const usePresentation = (): PresentationData => useContext(PresentationContext) ?? {};

const EMPTY_SCREEN: RightScreenData = {
  years: [], active_years: [], expired_years: [], expired_total: 0, expired_days: 0, rates: [], month_values: {}, flags: {},
};

/** A right's results-screen figures from layer 8 (presentation.screen). */
export const useRightScreen = (rightId: string): RightScreenData =>
  usePresentation().screen?.[rightId] ?? EMPTY_SCREEN;

/** "YYYY-MM", the key of RightScreenData.month_values */
export const monthKey = (m: [number, number]): string => `${m[0]}-${String(m[1]).padStart(2, '0')}`;
