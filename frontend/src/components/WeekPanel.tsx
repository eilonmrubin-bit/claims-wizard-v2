/**
 * WeekPanel - Week day selection and shift configuration panel.
 * Used for Level A (weekly_simple) and Level B (cyclic) patterns.
 */

import React, { useState, useRef, useEffect } from 'react';
import { Checkbox, Radio, InputNumber, Select, Button, Row, Col, Tooltip, Dropdown } from 'antd';
import type { MenuProps } from 'antd';
import { DeleteOutlined, PlusOutlined, CopyOutlined, SnippetsOutlined, EllipsisOutlined, ClearOutlined } from '@ant-design/icons';
import TimeInput from './TimeInput';
import type { PerDayShifts, ShiftInputMode, ShiftType, RestDay, ShiftEntry } from '../types';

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

const DEFAULT_SHIFT: ShiftEntry = {
  start_time: '07:00:00',
  end_time: '16:00:00',
  break_minutes: 0,
  shift_type: 'day',
  duration_hours: 9,
};

const formatShiftSummary = (shift: ShiftEntry): string => {
  const start = shift.start_time.substring(0, 5);
  const end = shift.end_time.substring(0, 5);
  return `${start}-${end}`;
};

const timeToMinutes = (t: string): number => {
  if (!t) return 0;
  const parts = t.split(':');
  return parseInt(parts[0], 10) * 60 + parseInt(parts[1] || '0', 10);
};

const isOvernightShift = (shift: ShiftEntry): boolean => {
  if (!shift.start_time || !shift.end_time) return false;
  const startMins = timeToMinutes(shift.start_time);
  const endMins = timeToMinutes(shift.end_time);
  // Overnight = end time is earlier than start time (and not equal)
  return endMins < startMins;
};

const isDurationOvernight = (shift: ShiftEntry): boolean => {
  // Check by calculated times only — not by shift type
  return isOvernightShift(shift);
};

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
  workDays,
  perDay,
  restDay,
  inputMode,
  onInputModeChange,
  onChange,
  weekIndex: _weekIndex,
  onCopyWeek,
  onPasteWeek,
  hasCopiedWeek,
  showDayHeader = true,
  rowLabel,
}) => {
  const [selectedDay, setSelectedDay] = useState<number | null>(null);

  // Day-level clipboard state
  const [copiedDay, setCopiedDay] = useState<PerDayShifts | null>(null);
  const [copySourceDay, setCopySourceDay] = useState<number | null>(null);
  const weekPanelRef = useRef<HTMLDivElement>(null);

  // Clear clipboard on click outside
  useEffect(() => {
    if (!copiedDay) return;
    const handleClickOutside = (e: MouseEvent) => {
      if (weekPanelRef.current && !weekPanelRef.current.contains(e.target as Node)) {
        setCopiedDay(null);
        setCopySourceDay(null);
      }
    };
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setCopiedDay(null);
        setCopySourceDay(null);
      }
    };
    // Outside the panel the cursor shows "cancel": a click there exits copy mode
    const previousCursor = document.body.style.cursor;
    document.body.style.cursor = 'not-allowed';
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleEscape);
    return () => {
      document.body.style.cursor = previousCursor;
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleEscape);
    };
  }, [copiedDay]);

  const toggleDay = (day: number, checked: boolean) => {
    let newWorkDays: number[];
    let newPerDay = { ...perDay };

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

  const updateDayShift = (day: number, shiftIndex: number, field: 'start_time' | 'end_time', value: string) => {
    const newPerDay = { ...perDay };
    const shifts = [...(newPerDay[day]?.shifts || [])];
    shifts[shiftIndex] = { ...shifts[shiftIndex], [field]: value };
    newPerDay[day] = { shifts };
    onChange(workDays, newPerDay);
  };

  const updateDayBreak = (day: number, shiftIndex: number, value: number) => {
    const newPerDay = { ...perDay };
    const shifts = [...(newPerDay[day]?.shifts || [])];
    shifts[shiftIndex] = { ...shifts[shiftIndex], break_minutes: value };
    newPerDay[day] = { shifts };
    onChange(workDays, newPerDay);
  };

  const updateShiftAnchor = (day: number, shiftIndex: number, anchor: 'starts_here' | 'ends_here') => {
    const newPerDay = { ...perDay };
    const shifts = [...(newPerDay[day]?.shifts || [])];
    shifts[shiftIndex] = { ...shifts[shiftIndex], anchor };
    newPerDay[day] = { shifts };
    onChange(workDays, newPerDay);
  };

  const updateDayDuration = (day: number, shiftIndex: number, field: 'shift_type' | 'duration_hours', value: ShiftType | number) => {
    const newPerDay = { ...perDay };
    const shifts = [...(newPerDay[day]?.shifts || [{ ...DEFAULT_SHIFT }])];
    const shift = { ...shifts[shiftIndex] };

    if (field === 'shift_type') shift.shift_type = value as ShiftType;
    else shift.duration_hours = value as number;

    // Recalculate time range for this shift only
    const shiftType = shift.shift_type || 'day';
    const hours = shift.duration_hours || 9;
    const startHour = shiftType === 'night' ? 22 : 6;
    const totalMinutes = Math.round(hours * 60);
    const endMinutes = (startHour * 60 + totalMinutes) % (24 * 60);
    shift.start_time = `${String(startHour).padStart(2, '0')}:00:00`;
    shift.end_time = `${String(Math.floor(endMinutes / 60)).padStart(2, '0')}:${String(endMinutes % 60).padStart(2, '0')}:00`;

    shifts[shiftIndex] = shift;
    newPerDay[day] = { shifts };
    onChange(workDays, newPerDay);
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

  const handleCellClick = (day: number) => {
    setSelectedDay(selectedDay === day ? null : day);
  };

  const isWorkDay = (day: number) => workDays.includes(day);
  const dayData = (day: number): PerDayShifts => perDay[day] || { shifts: [{ ...DEFAULT_SHIFT }] };

  // Paste day from clipboard
  const pasteToDay = (targetDay: number) => {
    if (!copiedDay) return;
    const newPerDay = { ...perDay };
    const newWorkDays = workDays.includes(targetDay)
      ? workDays
      : [...workDays, targetDay].sort((a, b) => a - b);
    newPerDay[targetDay] = deepClone(copiedDay);
    onChange(newWorkDays, newPerDay);
    // Don't clear clipboard — allow pasting to multiple days
  };

  // Clear all days
  const clearAllDays = () => {
    onChange([], {});
    setSelectedDay(null);
    setCopiedDay(null);
    setCopySourceDay(null);
  };

  // Context menu for day cell
  const dayContextMenu = (day: number): MenuProps => ({
    items: [
      isWorkDay(day) ? {
        key: 'copy',
        label: 'העתק יום',
        icon: <CopyOutlined />,
        onClick: () => {
          setCopiedDay(deepClone(dayData(day)));
          setCopySourceDay(day);
        },
      } : null,
      copiedDay && day !== copySourceDay ? {
        key: 'paste',
        label: 'הדבק יום',
        icon: <SnippetsOutlined />,
        onClick: () => pasteToDay(day),
      } : null,
      isWorkDay(day) ? {
        key: 'clear',
        label: 'נקה יום',
        icon: <DeleteOutlined />,
        danger: true,
        onClick: () => toggleDay(day, false),
      } : null,
    ].filter(Boolean) as MenuProps['items'],
  });

  return (
    <div className="week-panel" ref={weekPanelRef} style={copiedDay ? { cursor: 'default' } : undefined}>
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
          <Button size="small" icon={<ClearOutlined />} danger onClick={clearAllDays}>
            נקה הכל
          </Button>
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
      <div className={`wp-week${rowLabel ? ' has-label' : ''}${showDayHeader ? '' : ' no-head'}`}>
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
          <Button size="small" type="text" icon={<ClearOutlined />} danger onClick={clearAllDays}>
            נקה הכל
          </Button>
        )}
                  </div>
          </div>
        )}
        {[0, 1, 2, 3, 4, 5, 6].map(day => {
          const active = isWorkDay(day);
          const statusTag = getStatusTag(day, restDay);
          const data = dayData(day);
          const isSelected = selectedDay === day;
          const isSource = copySourceDay === day;
          const isTarget = copiedDay !== null && day !== copySourceDay;

          const cellClass = [
            'wp-day',
            active ? 'is-work' : 'is-off',
            isSelected ? 'is-selected' : '',
            isSource ? 'is-source' : '',
            !isSelected && !isSource && isTarget ? 'is-target' : '',
          ].filter(Boolean).join(' ');

          return (
            <Dropdown key={day} menu={dayContextMenu(day)} trigger={['contextMenu']}>
              <Tooltip title={isTarget ? 'לחץ להדבקה (Esc או לחיצה מחוץ ללוח לסיום)' : 'לחץ לעריכה'}>
                <div
                  className={cellClass}
                  role="button"
                  tabIndex={0}
                  aria-pressed={isSelected}
                  onClick={() => isTarget ? pasteToDay(day) : handleCellClick(day)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      if (isTarget) pasteToDay(day);
                      else handleCellClick(day);
                    }
                  }}
                >
                  <div className="wp-day-head">
                    <span className="wp-day-name">{active ? 'עבודה' : 'חופש'}</span>
                    {active && (
                      <Dropdown menu={dayContextMenu(day)} trigger={['click']}>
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
                            <bdi className="wp-shift-time">{formatShiftSummary(s)}</bdi>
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
                              setSelectedDay(day);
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
                  setCopiedDay(deepClone(dayData(selectedDay)));
                  setCopySourceDay(selectedDay);
                  setSelectedDay(null);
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

              {/* Shifts configuration */}
              {inputMode === 'time_range' ? (
                // Time range mode
                <>
                  {dayData(selectedDay).shifts.map((shift, sIndex) => (
                    <React.Fragment key={sIndex}>
                      <Row gutter={8} align="middle" style={{ marginBottom: 8 }}>
                        <Col>
                          <span style={{ fontSize: 12 }}>משמרת {sIndex + 1}:</span>
                        </Col>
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
                    </React.Fragment>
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
              ) : (
                // Duration mode
                <>
                  {dayData(selectedDay).shifts.map((shift, sIndex) => (
                    <React.Fragment key={sIndex}>
                      <Row gutter={8} align="middle" style={{ marginBottom: 8 }}>
                        <Col>
                          <span style={{ fontSize: 12 }}>משמרת {sIndex + 1}:</span>
                        </Col>
                        <Col>
                          <Select
                            value={shift.shift_type || 'day'}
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
                            value={shift.duration_hours || 9}
                            onChange={(v) => updateDayDuration(selectedDay, sIndex, 'duration_hours', v || 9)}
                            min={0.5}
                            max={(shift.shift_type || 'day') === 'night' ? 24 : 18}
                            precision={1}
                            step={0.5}
                            size="small"
                            style={{ width: 80 }}
                            addonAfter="שעות"
                          />
                        </Col>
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
                              icon={<DeleteOutlined />}
                              onClick={() => removeShiftFromDay(selectedDay, sIndex)}
                            />
                          )}
                        </Col>
                      </Row>
                      {isDurationOvernight(shift) && (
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
                    </React.Fragment>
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
            </>
          )}
        </div>
      )}
    </div>
  );
};

export default WeekPanel;
