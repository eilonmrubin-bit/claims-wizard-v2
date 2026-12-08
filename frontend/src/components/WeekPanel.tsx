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
    if (day === 6) return 'מנוחה';
    if (day === 5) return 'ע.מנוחה';
  } else if (restDay === 'friday') {
    if (day === 5) return 'מנוחה';
    if (day === 4) return 'ע.מנוחה';
  } else if (restDay === 'sunday') {
    if (day === 0) return 'מנוחה';
    if (day === 6) return 'ע.מנוחה';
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
      {/* Week-level buttons */}
      <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 4, marginBottom: 8 }}>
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

      {/* 7-day cell row */}
      <div style={{ display: 'flex', gap: 4, marginBottom: 16 }}>
        {[0, 1, 2, 3, 4, 5, 6].map(day => {
          const active = isWorkDay(day);
          const statusTag = getStatusTag(day, restDay);
          const data = dayData(day);
          const isSelected = selectedDay === day;
          const isSource = copySourceDay === day;
          const isTarget = copiedDay !== null && day !== copySourceDay;

          // Determine cell styling based on clipboard state
          let cellBorder = '1px solid #303030';
          let cellBackground = active ? '#1a3a1a' : '#1f1f1f';
          let cellCursor = 'pointer';

          if (isSelected) {
            cellBorder = '2px solid #1890ff';
          } else if (isSource) {
            cellBorder = '2px solid #1890ff';
          } else if (isTarget) {
            cellBorder = '1px dashed #52c41a';
            cellBackground = active ? '#1a3a1a' : '#1a2a1a';
            cellCursor = 'copy';
          }

          return (
            <Dropdown key={day} menu={dayContextMenu(day)} trigger={['contextMenu']}>
              <Tooltip title={isTarget ? 'לחץ להדביק (Esc או לחיצה מחוץ ללוח לסיום)' : 'לחץ לעריכה'}>
                <div
                  onClick={() => isTarget ? pasteToDay(day) : handleCellClick(day)}
                  style={{
                    flex: 1,
                    padding: '8px 4px',
                    textAlign: 'center',
                    cursor: cellCursor,
                    borderRadius: 6,
                    border: cellBorder,
                    background: cellBackground,
                    opacity: active ? 1 : 0.6,
                    minHeight: 80,
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'flex-start',
                    position: 'relative',
                  }}
                >
                  {/* Action menu button for active days */}
                  {active && (
                    <Dropdown menu={dayContextMenu(day)} trigger={['click']}>
                      <Button
                        size="small"
                        type="text"
                        icon={<EllipsisOutlined />}
                        style={{ position: 'absolute', top: 2, left: 2, fontSize: 10, padding: 2, minWidth: 20, height: 20 }}
                        onClick={(e) => e.stopPropagation()}
                      />
                    </Dropdown>
                  )}

                  {/* Source badge */}
                  {isSource && (
                    <div style={{ position: 'absolute', top: 2, right: 2, fontSize: 9, color: '#1890ff' }}>✓ מועתק</div>
                  )}

                  <div style={{ fontWeight: 600, marginBottom: 4 }}>{DAY_NAMES[day]}</div>
                  {statusTag && (
                    <div style={{
                      fontSize: 10,
                      color: statusTag === 'מנוחה' ? '#ff7875' : '#faad14',
                      marginBottom: 4,
                    }}>
                      {statusTag}
                    </div>
                    )}
                  {active ? (
                    <>
                      {[...data.shifts]
                        .sort((a, b) => {
                          const aKey = a.anchor === 'ends_here' ? '00:00:00' : a.start_time;
                          const bKey = b.anchor === 'ends_here' ? '00:00:00' : b.start_time;
                          return aKey.localeCompare(bKey);
                        })
                        .map((s, i) => (
                          <div key={i} style={{ fontSize: 11 }}>
                            {isOvernightShift(s) && (s.anchor || 'starts_here') === 'starts_here' && (
                              <span style={{ display: 'inline-block', width: 6, height: 6, borderRadius: '50%', backgroundColor: '#69c0ff', marginLeft: 4, verticalAlign: 'middle' }} />
                            )}
                            {formatShiftSummary(s)}
                            {isOvernightShift(s) && s.anchor === 'ends_here' && (
                              <span style={{ display: 'inline-block', width: 6, height: 6, borderRadius: '50%', backgroundColor: '#69c0ff', marginRight: 4, verticalAlign: 'middle' }} />
                            )}
                            {s.break_minutes > 0 && (
                              <span style={{ fontSize: 10, color: '#888' }}> הפ{s.break_minutes}'</span>
                            )}
                          </div>
                        ))}
                    </>
                  ) : (
                    <div style={{ fontSize: 18, color: '#555' }}>—</div>
                  )}
                </div>
              </Tooltip>
            </Dropdown>
          );
        })}
      </div>

      {/* Accordion edit panel */}
      {selectedDay !== null && (
        <div style={{
          background: '#262626',
          border: '1px solid #404040',
          borderRadius: 8,
          padding: 16,
          marginBottom: 16,
        }}>
          <div style={{ fontWeight: 600, marginBottom: 12, borderBottom: '1px solid #404040', paddingBottom: 8 }}>
            {DAY_NAMES[selectedDay]}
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
                <span style={{ marginLeft: 8 }}>מצב הזנה:</span>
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
