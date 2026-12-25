/**
 * One day of the week strip: status tags, its shifts as calendar events,
 * and its menu ("⋯" button and right-click). A click opens the day's editor
 * right on the day, in a pop-up with an arrow pointing to it.
 */

import React from 'react';
import { Button, Tooltip, Dropdown, Popover } from 'antd';
import type { MenuProps } from 'antd';
import { PlusOutlined, EllipsisOutlined, EditOutlined } from '@ant-design/icons';
import type { RestDay } from '../../types';
import type { WeekEditor } from './useWeekEditor';
import { dayMenu, joinMenus } from './menus';
import { DAY_NAMES, dayWarnings, getStatusTag, isOvernightShift, overlappingDays } from './weekUtils';

interface DayCellProps {
  day: number;
  restDay: RestDay;
  /** In a cyclic pattern: the day's week, named in its menu */
  weekLabel?: string;
  editor: WeekEditor;
  /** Actions on the whole pattern, shown under the day's own actions */
  patternMenu?: MenuProps;
  /** The day's editor, when this day is the one selected */
  editPanel?: React.ReactNode;
}

export const DayCell: React.FC<DayCellProps> = ({ day, restDay, weekLabel, editor, patternMenu, editPanel }) => {
  const { isWorkDay, dayData, selection, copiedDay, copySourceDay, startWorkDay, handleCellClick, actionDays } = editor;
  const active = isWorkDay(day);
  const statusTag = getStatusTag(day, restDay);
  const data = dayData(day);
  const isSelected = selection.includes(day);
  const isSource = copySourceDay === day;
  const isTarget = copiedDay !== null && day !== copySourceDay;
  const warn = active ? dayWarnings(data.shifts) : null;
  const overlaps = !!warn && (warn.overlaps.length > 0
    || overlappingDays(day, (d) => (isWorkDay(d) ? dayData(d).shifts : []), !weekLabel).length > 0);
  const title = `${weekLabel ? `${weekLabel}, ` : ''}יום ${DAY_NAMES[day]}`;
  const days = actionDays(day);
  const menu = joinMenus(dayMenu({
    title,
    name: DAY_NAMES[day],
    isWorkDay: active,
    count: days.length,
    canPaste: copiedDay !== null && days.some((d) => d !== copySourceDay),
    hasWorkDays: days.some(isWorkDay),
    onAdd: () => startWorkDay(day),
    onCopy: () => editor.copyDay(day),
    onPaste: () => editor.pasteToDays(days),
    onClear: () => editor.clearDays(days),
  }), patternMenu);

  const cellClass = [
    'wp-day',
    active ? 'is-work' : 'is-off',
    isSelected ? 'is-selected' : '',
    isSource ? 'is-source' : '',
    !isSelected && !isSource && isTarget ? 'is-target' : '',
  ].filter(Boolean).join(' ');

  const editing = !!editPanel;
  const tip = isTarget
    ? 'לחיצה מדביקה את המשמרות. Esc או לחיצה מחוץ ללוח מסיימים.'
    : editing ? null : 'לחיצה פותחת את עריכת היום.';

  return (
    <Popover
      // Opened and closed by the selection (see useWeekEditor and DayEditPanel)
      open={editing}
      trigger={[]}
      placement="bottom"
      content={editPanel}
      rootClassName="wp-day-popover"
      destroyOnHidden
    >
    <Dropdown menu={menu} trigger={['contextMenu']} rootClassName="wp-day-dropdown">
      <Tooltip title={tip} mouseEnterDelay={0.6}>
        <div
          className={cellClass}
          role="button"
          tabIndex={0}
          data-day={day}
          aria-label={DAY_NAMES[day]}
          aria-pressed={isSelected}
          // The day opens its own menu: the pattern's menu around it must not open too
          onContextMenu={(e) => e.stopPropagation()}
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
            <span className="wp-day-edit-hint" aria-hidden="true"><EditOutlined /> עריכה</span>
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
            {overlaps && <span className="wp-tag wp-tag-warn">חפיפה</span>}
            {warn && !overlaps && warn.fullDay.length > 0 && (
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
                      <span className="wp-t">{s.start_time.substring(0, 5)}</span>
                      <span className="wp-t-sep">-</span>
                      <span className="wp-t wp-t-end">{s.end_time.substring(0, 5)}</span>
                    </bdi>
                    {s.break_minutes > 0 && (
                      <span className="wp-shift-break">
                        <span className="wp-break-long">הפסקה {s.break_minutes}{'\u00A0'}דק׳</span>
                        <span className="wp-break-short">הפ׳ {s.break_minutes}</span>
                      </span>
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
                      startWorkDay(day);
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
    </Popover>
  );
};

export default DayCell;
