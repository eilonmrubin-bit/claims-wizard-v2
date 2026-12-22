import { createContext, useContext } from 'react';
import type { PresentationData } from './presentationTypes';

/** SSOT layer 8 for every results section (provided once by ResultsView). */
export const PresentationContext = createContext<PresentationData | undefined>(undefined);

export const usePresentation = (): PresentationData => useContext(PresentationContext) ?? {};
