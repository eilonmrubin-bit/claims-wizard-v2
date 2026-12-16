/**
 * Week editor state: the selected days, the shared day clipboard, the edits
 * to days and shifts, keyboard shortcuts and the day menu.
 */

import React, { useState, useRef, useEffect, useId, useMemo } from 'react';
import type { MenuProps } from 'antd';
import { DeleteOutlined, CopyOutlined, SnippetsOutlined } from '@ant-design/icons';
import { setDayClip, useDayClip } from '../dayClipboard';
import { materializeWeek } from '../../app/helpers';
import type { PerDayShifts, ShiftType, ShiftEntry, TimeRange } from '../../types';
import {
  deepClone,
  DEFAULT_SHIFT,
  timeToMinutes,
  minutesToTime,
  durationView,
  isTyping,
} from './weekUtils';

/** Menu label with its keyboard shortcut */
export const menuLabel = (text: string, keys: string) => (
  <span className="wp-menu-item">
    <span>{text}</span>
    <kbd dir="ltr">{keys}</kbd>
  </span>
);

interface WeekEditorArgs {
  rawWorkDays: number[];
  rawPerDay: Record<number, PerDayShifts>;
  defaultShifts: TimeRange[];
  defaultBreaks: TimeRange[];
  perDayUsesDefaultBreaks: boolean;
  onChange: (workDays: number[], perDay: Record<number, PerDayShifts>) => void;
}

export function useWeekEditor({
  rawWorkDays,
  rawPerDay,
  defaultShifts,
  defaultBreaks,
  perDayUsesDefaultBreaks,
  onChange,
}: WeekEditorArgs) {
  // Show and edit the week as the calculation reads it: work days without per_day get the
  // pattern's default shifts/breaks, so an edit never leaves other days with hidden hours
  const { workDays, perDay } = useMemo(
    () => materializeWeek(rawWorkDays, rawPerDay, defaultShifts, defaultBreaks, perDayUsesDefaultBreaks),
    [rawWorkDays, rawPerDay, defaultShifts, defaultBreaks, perDayUsesDefaultBreaks],
  );

  // Selected days. One selected day opens its edit panel; Ctrl/Shift+click selects more.
  const [selection, setSelection] = useState<number[]>([]);
  const anchorDay = useRef<number | null>(null);
  const selectedDay = selection.length === 1 ? selection[0] : null;
  const weekRef = useRef<HTMLDivElement>(null);

  // Day clipboard (shared with the other weeks on the page)
  const panelId = useId();
  const clip = useDayClip();
  const copiedDay = clip?.data ?? null;
  const copySourceDay = clip && clip.panelId === panelId ? clip.day : null;

  // Copy mode ends on Esc or a click outside the week tables
  useEffect(() => {
    if (!clip) return;
    const handleClickOutside = (e: MouseEvent) => {
      const t = e.target as Element | null;
      if (t?.closest?.('.week-panel, .wp-day-dropdown, .wp-day-popover')) return;
      setDayClip(null);
    };
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setDayClip(null);
    };
    // Outside the panels the cursor shows "cancel": a click there exits copy mode
    document.body.classList.add('wp-copy-mode');
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleEscape);
    return () => {
      document.body.classList.remove('wp-copy-mode');
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleEscape);
    };
  }, [clip]);

  const isWorkDay = (day: number) => workDays.includes(day);
  const dayData = (day: number): PerDayShifts => perDay[day] || { shifts: [{ ...DEFAULT_SHIFT }] };

  const toggleDay = (day: number, checked: boolean) => {
    let newWorkDays: number[];
    const newPerDay = { ...perDay };

    if (checked) {
      newWorkDays = [...workDays, day].sort((a, b) => a - b);
      if (!newPerDay[day]) {
        newPerDay[day] = { shifts: [{ ...DEFAULT_SHIFT }] };
      }
    } else {
      newWorkDays = workDays.filter(d => d !== day);
      delete newPerDay[day];
    }

    onChange(newWorkDays, newPerDay);
  };

  const setShift = (day: number, shiftIndex: number, next: ShiftEntry) => {
    // A changed shift or break length drops the imported break position (the break is centred again)
    const prev = shiftAt(day, shiftIndex);
    let shift = next;
    if (shift.break_start && (prev.start_time !== shift.start_time || prev.end_time !== shift.end_time || prev.break_minutes !== shift.break_minutes)) {
      shift = { ...shift };
      delete shift.break_start;
    }
    const newPerDay = { ...perDay };
    const shifts = [...(newPerDay[day]?.shifts || [{ ...DEFAULT_SHIFT }])];
    shifts[shiftIndex] = shift;
    newPerDay[day] = { shifts };
    onChange(workDays, newPerDay);
  };

  const shiftAt = (day: number, shiftIndex: number): ShiftEntry =>
    dayData(day).shifts[shiftIndex] || { ...DEFAULT_SHIFT };

  const updateDayShift = (day: number, shiftIndex: number, field: 'start_time' | 'end_time', value: string) =>
    setShift(day, shiftIndex, { ...shiftAt(day, shiftIndex), [field]: value });

  const updateDayBreak = (day: number, shiftIndex: number, value: number) =>
    setShift(day, shiftIndex, { ...shiftAt(day, shiftIndex), break_minutes: value });

  const updateShiftAnchor = (day: number, shiftIndex: number, anchor: 'starts_here' | 'ends_here') =>
    setShift(day, shiftIndex, { ...shiftAt(day, shiftIndex), anchor });

  // Duration mode edits the real times: hours move the end, the type moves the start
  const updateDayDuration = (day: number, shiftIndex: number, field: 'shift_type' | 'duration_hours', value: ShiftType | number) => {
    const shift = { ...shiftAt(day, shiftIndex) };
    const view = durationView(shift);
    let startMins = timeToMinutes(shift.start_time);
    let hours = view.hours;
    let type = view.type;

    if (field === 'duration_hours') {
      hours = value as number;
    } else {
      type = value as ShiftType;
      if (type === view.type) return;
      startMins = type === 'night' ? 22 * 60 : 6 * 60;
      if (type === 'day') hours = Math.min(hours, 18);
    }

    shift.start_time = minutesToTime(startMins);
    shift.end_time = minutesToTime(startMins + hours * 60);
    shift.shift_type = type;
    shift.duration_hours = hours;
    setShift(day, shiftIndex, shift);
  };

  const addShiftToDay = (day: number) => {
    const newPerDay = { ...perDay };
    const shifts = [...(newPerDay[day]?.shifts || [])];
    shifts.push({
      start_time: '18:00:00',
      end_time: '22:00:00',
      break_minutes: 0,
      shift_type: 'day',
      duration_hours: 4,
    });
    newPerDay[day] = { shifts };
    onChange(workDays, newPerDay);
  };

  const removeShiftFromDay = (day: number, shiftIndex: number) => {
    const newPerDay = { ...perDay };
    const shifts = newPerDay[day]?.shifts || [];
    if (shifts.length > 1) {
      newPerDay[day] = { shifts: shifts.filter((_, i) => i !== shiftIndex) };
      onChange(workDays, newPerDay);
    }
  };

  // ---- Day actions (menu, keyboard, multi-selection) ----

  const copyDay = (day: number) => {
    if (!isWorkDay(day)) return;
    setDayClip({ data: deepClone(dayData(day)), panelId, day });
  };

  const pasteToDays = (days: number[]) => {
    if (!copiedDay) return;
    const targets = days.filter((d) => d !== copySourceDay);
    if (targets.length === 0) return;
    const newPerDay = { ...perDay };
    const newWorkDays = [...new Set([...workDays, ...targets])].sort((a, b) => a - b);
    targets.forEach((d) => { newPerDay[d] = deepClone(copiedDay); });
    onChange(newWorkDays, newPerDay);
    // The clipboard stays, so the same day can be pasted again
  };

  const clearDays = (days: number[]) => {
    const remove = days.filter(isWorkDay);
    if (remove.length === 0) return;
    const newPerDay = { ...perDay };
    remove.forEach((d) => { delete newPerDay[d]; });
    onChange(workDays.filter((d) => !remove.includes(d)), newPerDay);
  };

  // Clear all days
  const clearAllDays = () => {
    onChange([], {});
    setSelection([]);
    if (clip?.panelId === panelId) setDayClip(null);
  };

  /** "+ הוסף" on an off day: make it a work day and open its editor */
  const startWorkDay = (day: number) => {
    toggleDay(day, true);
    anchorDay.current = day;
    setSelection([day]);
  };

  /** The days an action on `day` applies to: the whole selection if `day` is in it */
  const actionDays = (day: number) => (selection.length > 1 && selection.includes(day) ? selection : [day]);

  const handleCellClick = (day: number, e: React.MouseEvent | React.KeyboardEvent) => {
    if (e.shiftKey && anchorDay.current !== null) {
      const [a, b] = [anchorDay.current, day].sort((x, y) => x - y);
      setSelection(Array.from({ length: b - a + 1 }, (_, i) => a + i));
      return;
    }
    if (e.ctrlKey || e.metaKey) {
      anchorDay.current = day;
      setSelection((sel) => (sel.includes(day) ? sel.filter((d) => d !== day) : [...sel, day].sort((x, y) => x - y)));
      return;
    }
    anchorDay.current = day;
    if (copiedDay && day !== copySourceDay) {
      pasteToDays([day]);
      return;
    }
    setSelection((sel) => (sel.length === 1 && sel[0] === day ? [] : [day]));
  };

  const focusDay = (day: number) => {
    weekRef.current?.querySelector<HTMLElement>(`[data-day="${day}"]`)?.focus();
  };

  // Keyboard shortcuts on the day cells. Matched on the physical key (event.code),
  // so they also work with a Hebrew keyboard layout.
  const handleWeekKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (isTyping(e.target)) return;
    const cell = (e.target as HTMLElement).closest<HTMLElement>('[data-day]');
    const focused = cell ? Number(cell.dataset.day) : null;
    const days = focused !== null && !selection.includes(focused)
      ? [focused]
      : selection.length > 0 ? selection : [];
    const mod = (e.ctrlKey || e.metaKey) && !e.altKey;

    if (mod && e.code === 'KeyC') {
      const source = focused !== null && days.includes(focused) ? focused : days[0];
      if (source === undefined || !isWorkDay(source)) return;
      e.preventDefault();
      copyDay(source);
    } else if (mod && e.code === 'KeyV') {
      if (!copiedDay || days.length === 0) return;
      e.preventDefault();
      pasteToDays(days);
    } else if (!mod && (e.code === 'Delete' || e.code === 'Backspace')) {
      if (days.length === 0) return;
      e.preventDefault();
      clearDays(days);
    } else if (e.code === 'Escape') {
      if (selection.length > 0) setSelection([]);
    } else if (!mod && focused !== null && (e.code === 'ArrowLeft' || e.code === 'ArrowRight')) {
      // Right to left: the left arrow moves to the next day
      const next = focused + (e.code === 'ArrowLeft' ? 1 : -1);
      if (next < 0 || next > 6) return;
      e.preventDefault();
      focusDay(next);
      if (e.shiftKey) {
        if (anchorDay.current === null) anchorDay.current = focused;
        const [a, b] = [anchorDay.current, next].sort((x, y) => x - y);
        setSelection(Array.from({ length: b - a + 1 }, (_, i) => a + i));
      }
    }
  };

  // Menu for a day cell (the "⋯" button and right-click)
  const dayContextMenu = (day: number): MenuProps => {
    const days = actionDays(day);
    const items: MenuProps['items'] = [];
    if (isWorkDay(day)) items.push({ key: 'copy', label: menuLabel('העתק', 'Ctrl+C'), icon: <CopyOutlined /> });
    if (copiedDay && day !== copySourceDay) {
      items.push({ key: 'paste', label: menuLabel(days.length > 1 ? `הדבק (${days.length} ימים)` : 'הדבק', 'Ctrl+V'), icon: <SnippetsOutlined /> });
    }
    if (days.some(isWorkDay)) {
      items.push({ key: 'clear', label: menuLabel(days.length > 1 ? `נקה (${days.length} ימים)` : 'נקה', 'Delete'), icon: <DeleteOutlined />, danger: true });
    }
    return {
      items,
      onClick: ({ key, domEvent }) => {
        // The menu is rendered in the page body, but React still bubbles its
        // click to the day cell: stop it so the cell doesn't react too.
        domEvent.stopPropagation();
        if (key === 'copy') copyDay(day);
        if (key === 'paste') pasteToDays(days);
        if (key === 'clear') clearDays(days);
      },
    };
  };

  return {
    workDays,
    selection,
    setSelection,
    selectedDay,
    weekRef,
    copiedDay,
    copySourceDay,
    isWorkDay,
    dayData,
    toggleDay,
    updateDayShift,
    updateDayBreak,
    updateShiftAnchor,
    updateDayDuration,
    addShiftToDay,
    removeShiftFromDay,
    copyDay,
    pasteToDays,
    clearDays,
    clearAllDays,
    startWorkDay,
    handleCellClick,
    handleWeekKeyDown,
    dayContextMenu,
  };
}

export type WeekEditor = ReturnType<typeof useWeekEditor>;
