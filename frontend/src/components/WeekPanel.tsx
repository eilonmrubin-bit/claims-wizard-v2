/**
 * WeekPanel - Week day selection and shift configuration panel.
 * Used for Level A (weekly_simple) and Level B (cyclic) patterns.
 * Parts: weekPanel/useWeekEditor (state, shortcuts, menus), DayCell, DayEditPanel (opens on the
 * clicked day), ShiftRow, WeekActions.
 */

import React from 'react';
import { Button, Dropdown } from 'antd';
import type { MenuProps } from 'antd';
import { DeleteOutlined, SnippetsOutlined } from '@ant-design/icons';
import type { PerDayShifts, ShiftInputMode, RestDay, TimeRange } from '../types';
import { useWeekEditor } from './weekPanel/useWeekEditor';
import { joinMenus, weekMenu } from './weekPanel/menus';
import { DAY_NAMES, NO_RANGES, isTyping } from './weekPanel/weekUtils';
import DayCell from './weekPanel/DayCell';
import DayEditPanel from './weekPanel/DayEditPanel';
import WeekActions from './weekPanel/WeekActions';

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
  onDeleteWeek?: () => void;                    // missing = the week can't be deleted
  /** Actions on the whole pattern, added under the day's own actions in its menu */
  patternMenu?: MenuProps;
  // Calendar layout (for stacked cyclic weeks)
  showDayHeader?: boolean;                      // show the day-name header row (default true)
  rowLabel?: React.ReactNode;                   // label shown at the start of the week row
}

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
  weekIndex,
  onCopyWeek,
  onPasteWeek,
  hasCopiedWeek,
  onDeleteWeek,
  patternMenu,
  showDayHeader = true,
  rowLabel,
}) => {
  const editor = useWeekEditor({ rawWorkDays, rawPerDay, defaultShifts, defaultBreaks, perDayUsesDefaultBreaks, onChange });
  const { workDays, selection, setSelection, selectedDay, weekRef, copiedDay, isWorkDay, pasteToDays, clearDays, clearAllDays, handleWeekKeyDown } = editor;

  // Week header focused (click on it or Tab): Ctrl+C / Ctrl+V copy and paste the whole week.
  // Matched on the physical key (event.code), so they also work with a Hebrew keyboard layout.
  const handleRowLabelKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (e.target !== e.currentTarget) return;
    const mod = (e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey;
    if (mod && e.code === 'KeyC' && onCopyWeek) {
      e.preventDefault();
      e.stopPropagation();
      onCopyWeek();
    } else if (mod && e.code === 'KeyV' && onPasteWeek && hasCopiedWeek) {
      e.preventDefault();
      e.stopPropagation();
      onPasteWeek();
    }
  };

  const weekLabel = weekIndex !== undefined ? `שבוע ${weekIndex + 1}` : undefined;

  const weekActions = (variant: 'bar' | 'row') => (
    <WeekActions
      variant={variant}
      onCopyWeek={onCopyWeek}
      onPasteWeek={onPasteWeek}
      hasCopiedWeek={hasCopiedWeek}
      hasWorkDays={workDays.length > 0}
      onClearAll={clearAllDays}
      onDeleteWeek={onDeleteWeek}
    />
  );

  const rowMenu = joinMenus(
    onCopyWeek && onPasteWeek
      ? weekMenu({
        number: (weekIndex ?? 0) + 1,
        canPaste: !!hasCopiedWeek,
        hasWorkDays: workDays.length > 0,
        onCopy: onCopyWeek,
        onPaste: onPasteWeek,
        onClear: clearAllDays,
        onDelete: onDeleteWeek,
      })
      : {},
    patternMenu,
  );

  return (
    <div className="week-panel">
      {/* Week-level buttons (above the grid when there is no row label) */}
      {!rowLabel && weekActions('bar')}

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
          <Dropdown menu={rowMenu} trigger={['contextMenu']} rootClassName="wp-day-dropdown">
            <div
              className="wp-row-label"
              tabIndex={onCopyWeek ? 0 : undefined}
              role={onCopyWeek ? 'group' : undefined}
              aria-label={weekLabel}
              onKeyDown={onCopyWeek ? handleRowLabelKeyDown : undefined}
              // The week opens its own menu: the pattern's menu around it must not open too
              onContextMenu={(e) => e.stopPropagation()}
            >
              {/* The "repeats" box keeps the browser's text menu */}
              <div className="wp-row-label-body" onContextMenu={(e) => { if (isTyping(e.target)) e.stopPropagation(); }}>
                {rowLabel}
                {weekActions('row')}
              </div>
            </div>
          </Dropdown>
        )}
        {[0, 1, 2, 3, 4, 5, 6].map((day) => (
          <DayCell
            key={day}
            day={day}
            restDay={restDay}
            weekLabel={weekLabel}
            editor={editor}
            patternMenu={patternMenu}
            editPanel={selectedDay === day ? (
              <DayEditPanel
                day={day}
                weekLabel={weekLabel}
                inputMode={inputMode}
                onInputModeChange={onInputModeChange}
                editor={editor}
              />
            ) : null}
          />
        ))}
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

    </div>
  );
};

export default WeekPanel;
