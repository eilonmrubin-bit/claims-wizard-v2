/**
 * Copied work day, shared by every week panel on the page, so a day copied in
 * one week of a cyclic pattern can be pasted into another week.
 */
import { useSyncExternalStore } from 'react';
import type { PerDayShifts } from '../types';

export interface DayClip {
  data: PerDayShifts;
  /** The panel and day it was copied from (that cell shows "הועתק") */
  panelId: string;
  day: number;
}

let clip: DayClip | null = null;
const listeners = new Set<() => void>();

export function setDayClip(next: DayClip | null) {
  clip = next;
  listeners.forEach((l) => l());
}

function subscribe(l: () => void) {
  listeners.add(l);
  return () => listeners.delete(l);
}

export function useDayClip(): DayClip | null {
  return useSyncExternalStore(subscribe, () => clip);
}
