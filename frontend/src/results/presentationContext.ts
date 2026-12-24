import { createContext, useContext } from 'react';
import type { PresentationData, RightScreenData } from './presentationTypes';

/** SSOT layer 8 for every results section (provided once by ResultsView). */
export const PresentationContext = createContext<PresentationData | undefined>(undefined);

export const usePresentation = (): PresentationData => useContext(PresentationContext) ?? {};

/** The amount claimed for each right (after limitation and deductions), as in the rights table */
export const ClaimAmountsContext = createContext<Record<string, number>>({});

export const useClaimAmount = (rightId: string): number | undefined => useContext(ClaimAmountsContext)[rightId];

const EMPTY_SCREEN: RightScreenData = {
  years: [], active_years: [], expired_years: [], expired_total: 0, expired_days: 0, rates: [], month_values: {}, flags: {},
};

/** A right's results-screen figures from layer 8 (presentation.screen). */
export const useRightScreen = (rightId: string): RightScreenData =>
  usePresentation().screen?.[rightId] ?? EMPTY_SCREEN;

/** "YYYY-MM", the key of RightScreenData.month_values */
export const monthKey = (m: [number, number]): string => `${m[0]}-${String(m[1]).padStart(2, '0')}`;
