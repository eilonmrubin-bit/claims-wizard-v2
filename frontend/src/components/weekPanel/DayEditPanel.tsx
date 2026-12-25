/**
 * Editor for the selected day. It opens on the day itself (pop-up with an arrow, see DayCell):
 * work or off, input mode and the day's shifts. Changes apply to this day only.
 * Closes with ✕, Esc, or a click outside the editor and the week.
 */

import React, { useEffect, useRef } from 'react';
import { Radio, Button, Segmented } from 'antd';
import { PlusOutlined, CopyOutlined, CloseOutlined } from '@ant-design/icons';
import type { ShiftInputMode } from '../../types';
import type { WeekEditor } from './useWeekEditor';
import { DAY_NAMES, dayWarnings, overlappingDays } from './weekUtils';
import ShiftRow from './ShiftRow';

interface DayEditPanelProps {
  day: number;
  /** "שבוע 2" in a cyclic pattern */
  weekLabel?: string;
  inputMode: ShiftInputMode;
  onInputModeChange: (mode: ShiftInputMode) => void;
  editor: WeekEditor;
}

/** Clicks here don't close the editor: the editor itself, the pop-ups it opens, and this week's days */
const INSIDE = '.wp-day-popover, .ant-select-dropdown, .ant-dropdown, .ant-tooltip, .ant-popover';

export const DayEditPanel: React.FC<DayEditPanelProps> = ({ day: selectedDay, weekLabel, inputMode, onInputModeChange, editor }) => {
  const { isWorkDay, dayData, copyDay, setSelection, toggleDay, addShiftToDay, weekRef } = editor;
  const editWarnings = isWorkDay(selectedDay) ? dayWarnings(dayData(selectedDay).shifts) : null;
  const shifts = dayData(selectedDay).shifts;
  const overlapDays = isWorkDay(selectedDay)
    ? overlappingDays(selectedDay, (d) => (isWorkDay(d) ? dayData(d).shifts : []), !weekLabel) : [];
  const rootRef = useRef<HTMLDivElement>(null);

  const close = (refocus: boolean) => {
    setSelection([]);
    if (refocus) weekRef.current?.querySelector<HTMLElement>(`[data-day="${selectedDay}"]`)?.focus();
  };

  // A click outside the editor and outside this week closes it
  // (a click on another day of the week opens that day instead)
  useEffect(() => {
    const onDown = (e: MouseEvent) => {
      const t = e.target as Element | null;
      if (!t?.closest) return;
      if (t.closest(INSIDE)) return;
      if (weekRef.current?.contains(t)) return;
      setSelection([]);
    };
    document.addEventListener('mousedown', onDown);
    return () => document.removeEventListener('mousedown', onDown);
  }, [setSelection, weekRef]);

  // Open with the focus on the first field, so typing starts right away
  useEffect(() => {
    const first = rootRef.current?.querySelector<HTMLInputElement>('.wp-shift-edit input');
    first?.focus({ preventScroll: true });
    first?.select();
  }, []);

  return (
    <div
      ref={rootRef}
      className="wp-edit-panel"
      role="dialog"
      aria-label={`עריכת יום ${DAY_NAMES[selectedDay]}`}
      // The pop-up sits in the page body, but React still passes its events to the day cell and
      // the week: stop them, so a click here doesn't toggle the day and Delete doesn't clear it
      onClick={(e) => e.stopPropagation()}
      onContextMenu={(e) => e.stopPropagation()}
      onKeyDown={(e) => {
        e.stopPropagation();
        if (e.key === 'Escape') close(true);
      }}
    >
      <div className="wp-edit-head">
        <span className="wp-edit-title">
          {weekLabel && <span className="wp-edit-week">{weekLabel}, </span>}
          יום {DAY_NAMES[selectedDay]}
        </span>
        <Button
          size="small"
          type="text"
          className="wp-edit-close"
          aria-label="סגור"
          icon={<CloseOutlined />}
          onClick={() => close(true)}
        />
      </div>

      <Segmented
        className="wp-edit-status"
        value={isWorkDay(selectedDay) ? 'work' : 'off'}
        onChange={(v) => toggleDay(selectedDay, v === 'work')}
        options={[
          { value: 'work', label: 'עובד' },
          { value: 'off', label: 'לא עובד' },
        ]}
      />

      {isWorkDay(selectedDay) && (
        <>
          <div className="wp-edit-mode">
            <span>אופן הזנה</span>
            <Radio.Group
              value={inputMode}
              onChange={(e) => onInputModeChange(e.target.value)}
              size="small"
            >
              <Radio value="time_range">טווח (שעה-שעה)</Radio>
              <Radio value="duration">אורך (שעות)</Radio>
            </Radio.Group>
          </div>

          <div className="wp-shift-edit">
            {shifts.map((shift, sIndex) => (
              <ShiftRow
                key={sIndex}
                day={selectedDay}
                shift={shift}
                sIndex={sIndex}
                shiftCount={shifts.length}
                inputMode={inputMode}
                fullDay={!!editWarnings?.fullDay.includes(sIndex)}
                editor={editor}
              />
            ))}
          </div>
          {editWarnings?.overlaps.map(([a, b]) => (
            <div key={`${a}-${b}`} className="wp-warn" role="alert">
              משמרות {a + 1} ו-{b + 1} חופפות בזמן, והשעות החופפות נספרות פעמיים.
            </div>
          ))}
          {overlapDays.map((d) => (
            <div key={`day-${d}`} className="wp-warn" role="alert">
              יש חפיפה עם משמרת של יום {DAY_NAMES[d]}, והשעות החופפות נספרות פעמיים.
            </div>
          ))}

          <div className="wp-edit-foot">
            <Button
              type="dashed"
              size="small"
              onClick={() => addShiftToDay(selectedDay)}
              icon={<PlusOutlined />}
            >
              הוסף משמרת
            </Button>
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
          </div>
        </>
      )}
    </div>
  );
};

export default DayEditPanel;
