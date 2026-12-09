/**
 * WeekPanel - Week day selection and shift configuration panel.
 * Used for Level A (weekly_simple) and Level B (cyclic) patterns.
 */

import React, { useState, useRef, useEffect, useId, useMemo } from 'react';
import { Checkbox, Radio, InputNumber, Select, Button, Row, Col, Tooltip, Dropdown, Popconfirm } from 'antd';
import type { MenuProps } from 'antd';
import { DeleteOutlined, PlusOutlined, CopyOutlined, SnippetsOutlined, EllipsisOutlined, ClearOutlined } from '@ant-design/icons';
import TimeInput from './TimeInput';
import { setDayClip, useDayClip } from './dayClipboard';
import { materializeWeek } from '../app/helpers';
import type { PerDayShifts, ShiftInputMode, ShiftType, RestDay, ShiftEntry, TimeRange } from '../types';

const deepClone = <T,>(obj: T): T => JSON.parse(JSON.stringify(obj));

const DAY_NAMES: Record<number, string> = {
  0: 'ראשון',
  1: 'שני',
  2: 'שלישי',
  3: 'רביעי',
  4: 'חמישי',
  5: 'שישי',
  6: 'שבת',
};

interface WeekPanelProps {
  workDays: number[];                           // active days (0=Sunday..6=Saturday)
  perDay: Record<number, PerDayShifts>;         // shift config per day
  defaultShifts?: TimeRange[];                  // used by work days without per_day
  defaultBreaks?: TimeRange[];                  // used by days without their own breaks
  perDayUsesDefaultBreaks?: boolean;            // per_day days without breaks get the default breaks (weekly)
  restDay: RestDay;                             // from formData — for status tags
  inputMode: ShiftInputMode;                    // 'time_range' | 'duration'
  onInputModeChange: (mode: ShiftInputMode) => void;
  onChange: (workDays: number[], perDay: Record<number, PerDayShifts>) => void;
  // Week-level copy/paste (for cyclic patterns)
  weekIndex?: number;                           // index of this week in cyclic pattern
  onCopyWeek?: () => void;                      // callback to copy this week
  onPasteWeek?: () => void;                     // callback to paste clipboard week
  hasCopiedWeek?: boolean;                      // whether clipboard has a week
  // Calendar layout (for stacked cyclic weeks)
  showDayHeader?: boolean;                      // show the day-name header row (default true)
  rowLabel?: React.ReactNode;                   // label shown at the start of the week row
}

const NO_RANGES: TimeRange[] = [];

const DEFAULT_SHIFT: ShiftEntry = {
  start_time: '07:00:00',
  end_time: '16:00:00',
  break_minutes: 0,
  shift_type: 'day',
  duration_hours: 9,
};

const timeToMinutes = (t: string): number => {
  if (!t) return 0;
  const parts = t.split(':');
  return parseInt(parts[0], 10) * 60 + parseInt(parts[1] || '0', 10);
};

/** Ends on the next calendar day. Equal start and end = a 24-hour shift, also overnight. */
const isOvernightShift = (shift: ShiftEntry): boolean => {
  if (!shift.start_time || !shift.end_time) return false;
  return timeToMinutes(shift.end_time) <= timeToMinutes(shift.start_time);
};

/** Length in minutes as the calculation reads it (end <= start runs into the next day) */
const shiftLengthMinutes = (shift: ShiftEntry): number => {
  const d = timeToMinutes(shift.end_time) - timeToMinutes(shift.start_time);
  return d > 0 ? d : d + 24 * 60;
};

const minutesToTime = (mins: number): string => {
  const m = ((Math.round(mins) % 1440) + 1440) % 1440;
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}:00`;
};

/** Duration-mode view of a shift, read from its real times */
const durationView = (shift: ShiftEntry): { type: ShiftType; hours: number } => ({
  type: isOvernightShift(shift) ? 'night' : 'day',
  hours: shiftLengthMinutes(shift) / 60,
});

interface DayWarnings {
  fullDay: number[];             // shift indexes with start == end
  overlaps: [number, number][];  // pairs of shift indexes that overlap in time
}

const dayWarnings = (shifts: ShiftEntry[]): DayWarnings => {
  const fullDay: number[] = [];
  const spans = shifts.map((s, i) => {
    if (s.start_time && s.end_time && timeToMinutes(s.start_time) === timeToMinutes(s.end_time)) fullDay.push(i);
    const start = timeToMinutes(s.start_time) - (isOvernightShift(s) && s.anchor === 'ends_here' ? 24 * 60 : 0);
    return [start, start + shiftLengthMinutes(s)];
  });
  const overlaps: [number, number][] = [];
  for (let a = 0; a < spans.length; a++) {
    for (let b = a + 1; b < spans.length; b++) {
      if (spans[a][0] < spans[b][1] && spans[b][0] < spans[a][1]) overlaps.push([a, b]);
    }
  }
  return { fullDay, overlaps };
};

const isTyping = (el: EventTarget | null): boolean =>
  el instanceof HTMLElement &&
  (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName));

/** Menu label with its keyboard shortcut */
const menuLabel = (text: string, keys: string) => (
  <span className="wp-menu-item">
    <span>{text}</span>
    <kbd dir="ltr">{keys}</kbd>
  </span>
);

const getStatusTag = (day: number, restDay: RestDay): string | null => {
  if (restDay === 'saturday') {
    if (day === 6) return 'יום מנוחה';
    if (day === 5) return 'ערב מנוחה';
  } else if (restDay === 'friday') {
    if (day === 5) return 'יום מנוחה';
    if (day === 4) return 'ערב מנוחה';
  } else if (restDay === 'sunday') {
    if (day === 0) return 'יום מנוחה';
    if (day === 6) return 'ערב מנוחה';
  }
  return null;
};

export const WeekPanel: React.FC<WeekPanelProps> = ({
  workDays: rawWorkDays,
  perDay: rawPerDay,
  defaultShifts = NO_RANGES,
  defaultBreaks = NO_RANGES,
  perDayUsesDefaultBreaks = true,
  restDay,
  inputMode,
  onInputModeChange,
  onChange,
  onCopyWeek,
  onPasteWeek,
  hasCopiedWeek,
  showDayHeader = true,
  rowLabel,
}) => {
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
      if (t?.closest?.('.week-panel, .wp-day-dropdown')) return;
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

  const editWarnings = selectedDay !== null && isWorkDay(selectedDay) ? dayWarnings(dayData(selectedDay).shifts) : null;

  return (
    <div className="week-panel">
      {/* Week-level buttons (above the grid when there is no row label) */}
      {!rowLabel && (
        <div className="wp-week-actions">
        {onCopyWeek && (
          <>
            <Button size="small" icon={<CopyOutlined />} onClick={onCopyWeek}>
              העתק שבוע
            </Button>
            {hasCopiedWeek && (
              <Button size="small" icon={<SnippetsOutlined />} type="primary" ghost onClick={onPasteWeek}>
                הדבק שבוע
              </Button>
            )}
          </>
        )}
        {workDays.length > 0 && (
          <Popconfirm
            title="לנקות את כל ימי השבוע?"
            okText="נקה"
            cancelText="ביטול"
            okButtonProps={{ danger: true }}
            onConfirm={clearAllDays}
          >
            <Button size="small" icon={<ClearOutlined />} danger>
              נקה הכל
            </Button>
          </Popconfirm>
        )}
              </div>
      )}

      {/* Calendar strip: day-name header + one row of 7 days */}
      {showDayHeader && (
        <div className={`wp-cal-head${rowLabel ? ' has-label' : ''}`} aria-hidden="true">
          {rowLabel && <div className="wp-cal-corner" />}
          {[0, 1, 2, 3, 4, 5, 6].map((d) => (
            <div key={d} className="wp-cal-dayname">{DAY_NAMES[d]}</div>
          ))}
        </div>
      )}
      <div
        ref={weekRef}
        className={`wp-week${rowLabel ? ' has-label' : ''}${showDayHeader ? '' : ' no-head'}`}
        onKeyDown={handleWeekKeyDown}
      >
        {rowLabel && (
          <div className="wp-row-label">
            {rowLabel}
            <div className="wp-row-actions">
        {onCopyWeek && (
          <>
            <Button size="small" type="text" icon={<CopyOutlined />} onClick={onCopyWeek}>
              העתק שבוע
            </Button>
            {hasCopiedWeek && (
              <Button size="small" type="text" icon={<SnippetsOutlined />} onClick={onPasteWeek}>
                הדבק שבוע
              </Button>
            )}
          </>
        )}
        {workDays.length > 0 && (
          <Popconfirm
            title="לנקות את כל ימי השבוע?"
            okText="נקה"
            cancelText="ביטול"
            okButtonProps={{ danger: true }}
            onConfirm={clearAllDays}
          >
            <Button size="small" type="text" icon={<ClearOutlined />} danger>
              נקה הכל
            </Button>
          </Popconfirm>
        )}
                  </div>
          </div>
        )}
        {[0, 1, 2, 3, 4, 5, 6].map(day => {
          const active = isWorkDay(day);
          const statusTag = getStatusTag(day, restDay);
          const data = dayData(day);
          const isSelected = selection.includes(day);
          const isSource = copySourceDay === day;
          const isTarget = copiedDay !== null && day !== copySourceDay;
          const warn = active ? dayWarnings(data.shifts) : null;
          const menu = dayContextMenu(day);

          const cellClass = [
            'wp-day',
            active ? 'is-work' : 'is-off',
            isSelected ? 'is-selected' : '',
            isSource ? 'is-source' : '',
            !isSelected && !isSource && isTarget ? 'is-target' : '',
          ].filter(Boolean).join(' ');

          return (
            <Dropdown key={day} menu={menu} trigger={['contextMenu']} rootClassName="wp-day-dropdown">
              <Tooltip title={isTarget ? 'לחץ להדבקה (Esc או לחיצה מחוץ ללוח לסיום)' : 'לחץ לעריכה'} mouseEnterDelay={0.6}>
                <div
                  className={cellClass}
                  role="button"
                  tabIndex={0}
                  data-day={day}
                  aria-label={DAY_NAMES[day]}
                  aria-pressed={isSelected}
                  onClick={(e) => handleCellClick(day, e)}
                  onKeyDown={(e) => {
                    if (e.target !== e.currentTarget) return;
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      handleCellClick(day, e);
                    }
                  }}
                >
                  <div className="wp-day-head">
                    <span className="wp-day-name">{active ? 'עבודה' : 'חופש'}</span>
                    {(menu.items?.length ?? 0) > 0 && (
                      <Dropdown menu={menu} trigger={['click']} rootClassName="wp-day-dropdown">
                        <Button
                          size="small"
                          type="text"
                          className="wp-day-menu"
                          aria-label={`פעולות ליום ${DAY_NAMES[day]}`}
                          icon={<EllipsisOutlined />}
                          onClick={(e) => e.stopPropagation()}
                        />
                      </Dropdown>
                    )}
                  </div>

                  {/* Tag row is always present so shift times line up across all days */}
                  <div className="wp-day-tags">
                    {statusTag && (
                      <span className={`wp-tag ${statusTag === 'יום מנוחה' ? 'wp-tag-rest' : 'wp-tag-eve'}`}>{statusTag}</span>
                    )}
                    {isSource && <span className="wp-tag wp-tag-copied">הועתק</span>}
                    {warn && warn.overlaps.length > 0 && <span className="wp-tag wp-tag-warn">חפיפה</span>}
                    {warn && warn.overlaps.length === 0 && warn.fullDay.length > 0 && (
                      <span className="wp-tag wp-tag-warn">24 שעות</span>
                    )}
                  </div>

                  <div className="wp-day-body">
                    {active ? (
                      [...data.shifts]
                        .sort((a, b) => {
                          const aKey = a.anchor === 'ends_here' ? '00:00:00' : a.start_time;
                          const bKey = b.anchor === 'ends_here' ? '00:00:00' : b.start_time;
                          return aKey.localeCompare(bKey);
                        })
                        .map((s, i) => (
                          <div key={i} className={`wp-shift${isOvernightShift(s) ? ' is-night' : ''}`}>
                            <bdi className="wp-shift-time">
                              {s.start_time.substring(0, 5)}-<wbr />{s.end_time.substring(0, 5)}
                            </bdi>
                            {s.break_minutes > 0 && (
                              <span className="wp-shift-break">הפסקה {s.break_minutes} דק׳</span>
                            )}
                          </div>
                        ))
                    ) : (
                      <>
                        <span className="wp-off-label">לא עובד</span>
                        {!isTarget && (
                          <button
                            type="button"
                            className="wp-add-work"
                            onClick={(e) => {
                              e.stopPropagation();
                              toggleDay(day, true);
                              anchorDay.current = day;
                              setSelection([day]);
                            }}
                          >
                            <PlusOutlined /> הוסף
                          </button>
                        )}
                      </>
                    )}
                  </div>
                </div>
              </Tooltip>
            </Dropdown>
          );
        })}
      </div>

      {/* Several days selected: actions for all of them */}
      {selection.length > 1 && (
        <div className="wp-multi-bar">
          <span>נבחרו {selection.length} ימים</span>
          {copiedDay && (
            <Button size="small" icon={<SnippetsOutlined />} onClick={() => pasteToDays(selection)}>
              הדבק <kbd dir="ltr">Ctrl+V</kbd>
            </Button>
          )}
          {selection.some(isWorkDay) && (
            <Button size="small" danger icon={<DeleteOutlined />} onClick={() => clearDays(selection)}>
              נקה <kbd dir="ltr">Delete</kbd>
            </Button>
          )}
          <Button size="small" type="text" onClick={() => setSelection([])}>בטל בחירה</Button>
        </div>
      )}

      {/* Accordion edit panel */}
      {selectedDay !== null && (
        <div className="wp-edit-panel" key={selectedDay} style={{
          background: 'var(--c-surface)',
          border: '1px solid var(--c-border)',
          borderRadius: 8,
          padding: 16,
          marginBottom: 16,
        }}>
          <div className="wp-edit-head">
            <span>{DAY_NAMES[selectedDay]}</span>
            {isWorkDay(selectedDay) && (
              <Button
                size="small"
                icon={<CopyOutlined />}
                onClick={() => {
                  copyDay(selectedDay);
                  setSelection([]);
                }}
              >
                העתק יום זה לימים אחרים
              </Button>
            )}
          </div>

          {/* Work day checkbox */}
          <div style={{ marginBottom: 16 }}>
            <Checkbox
              checked={isWorkDay(selectedDay)}
              onChange={(e) => toggleDay(selectedDay, e.target.checked)}
            >
              יום עבודה
            </Checkbox>
          </div>

          {isWorkDay(selectedDay) && (
            <>
              {/* Input mode selector */}
              <div style={{ marginBottom: 16 }}>
                <span style={{ marginInlineEnd: 8 }}>אופן הזנה:</span>
                <Radio.Group
                  value={inputMode}
                  onChange={(e) => onInputModeChange(e.target.value)}
                  size="small"
                >
                  <Radio value="time_range">טווח</Radio>
                  <Radio value="duration">אורך</Radio>
                </Radio.Group>
              </div>

              {dayData(selectedDay).shifts.map((shift, sIndex) => {
                const view = durationView(shift);
                return (
                  <React.Fragment key={sIndex}>
                    <Row gutter={8} align="middle" style={{ marginBottom: 8 }}>
                      <Col>
                        <span style={{ fontSize: 12 }}>משמרת {sIndex + 1}:</span>
                      </Col>
                      {inputMode === 'time_range' ? (
                        <>
                          <Col>
                            <TimeInput
                              value={shift.start_time}
                              onChange={(v) => updateDayShift(selectedDay, sIndex, 'start_time', v)}
                              size="small"
                            />
                          </Col>
                          <Col style={{ textAlign: 'center' }}>-</Col>
                          <Col>
                            <TimeInput
                              value={shift.end_time}
                              onChange={(v) => updateDayShift(selectedDay, sIndex, 'end_time', v)}
                              size="small"
                            />
                          </Col>
                        </>
                      ) : (
                        <>
                          <Col>
                            <Select
                              value={view.type}
                              onChange={(v) => updateDayDuration(selectedDay, sIndex, 'shift_type', v)}
                              size="small"
                              style={{ width: 80 }}
                            >
                              <Select.Option value="day">יום</Select.Option>
                              <Select.Option value="night">לילה</Select.Option>
                            </Select>
                          </Col>
                          <Col>
                            <InputNumber
                              value={view.hours}
                              onChange={(v) => {
                                if (typeof v === 'number' && v > 0) updateDayDuration(selectedDay, sIndex, 'duration_hours', v);
                              }}
                              min={0.5}
                              max={view.type === 'night' ? 24 : 18}
                              step={0.5}
                              size="small"
                              style={{ width: 80 }}
                              addonAfter="שעות"
                            />
                          </Col>
                          <Col>
                            <bdi className="wp-duration-range">
                              {shift.start_time.substring(0, 5)}-{shift.end_time.substring(0, 5)}
                            </bdi>
                          </Col>
                        </>
                      )}
                      <Col>
                        <InputNumber
                          value={shift.break_minutes}
                          onChange={(v) => updateDayBreak(selectedDay, sIndex, v ?? 0)}
                          min={0}
                          max={180}
                          precision={0}
                          size="small"
                          style={{ width: 100 }}
                          addonBefore="הפ'"
                          addonAfter="דק'"
                        />
                      </Col>
                      <Col>
                        {dayData(selectedDay).shifts.length > 1 && (
                          <Button
                            type="text"
                            danger
                            size="small"
                            aria-label={`מחק משמרת ${sIndex + 1}`}
                            icon={<DeleteOutlined />}
                            onClick={() => removeShiftFromDay(selectedDay, sIndex)}
                          />
                        )}
                      </Col>
                    </Row>
                    {isOvernightShift(shift) && (
                      <Row style={{ marginBottom: 8, marginTop: -4 }}>
                        <Col offset={1}>
                          <Radio.Group
                            value={shift.anchor || 'starts_here'}
                            onChange={(e) => updateShiftAnchor(selectedDay, sIndex, e.target.value)}
                            size="small"
                          >
                            <Radio value="starts_here">מתחילה ביום הזה</Radio>
                            <Radio value="ends_here">מסתיימת ביום הזה</Radio>
                          </Radio.Group>
                        </Col>
                      </Row>
                    )}
                    {editWarnings?.fullDay.includes(sIndex) && (
                      <div className="wp-warn" role="alert">
                        שעת ההתחלה זהה לשעת הסיום: המשמרת תיחשב 24 שעות.
                      </div>
                    )}
                  </React.Fragment>
                );
              })}
              {editWarnings?.overlaps.map(([a, b]) => (
                <div key={`${a}-${b}`} className="wp-warn" role="alert">
                  משמרות {a + 1} ו-{b + 1} חופפות בזמן.
                </div>
              ))}
              <Button
                type="dashed"
                size="small"
                onClick={() => addShiftToDay(selectedDay)}
                icon={<PlusOutlined />}
              >
                הוסף משמרת
              </Button>
            </>
          )}
        </div>
      )}
    </div>
  );
};

export default WeekPanel;
