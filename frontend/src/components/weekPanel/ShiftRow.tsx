/**
 * One shift in the day editor: times (or type + hours), break, delete,
 * the overnight anchor and the 24-hour warning.
 */

import React from 'react';
import { Radio, InputNumber, Select, Button, Row, Col } from 'antd';
import { DeleteOutlined } from '@ant-design/icons';
import TimeInput from '../TimeInput';
import type { ShiftEntry, ShiftInputMode } from '../../types';
import type { WeekEditor } from './useWeekEditor';
import { DAY_NAMES, durationView, isOvernightShift } from './weekUtils';

interface ShiftRowProps {
  day: number;
  shift: ShiftEntry;
  sIndex: number;
  shiftCount: number;
  inputMode: ShiftInputMode;
  fullDay: boolean;
  editor: WeekEditor;
}

export const ShiftRow: React.FC<ShiftRowProps> = ({ day: selectedDay, shift, sIndex, shiftCount, inputMode, fullDay, editor }) => {
  const { updateDayShift, updateDayBreak, updateShiftAnchor, updateDayDuration, removeShiftFromDay } = editor;
  const view = durationView(shift);
  const name = `יום ${DAY_NAMES[selectedDay]}, משמרת ${sIndex + 1}`;
  return (
    <>
      <Row gutter={8} align="middle" style={{ marginBottom: 8 }}>
        <Col>
          <span style={{ fontSize: 12 }}>משמרת {sIndex + 1}</span>
        </Col>
        {inputMode === 'time_range' ? (
          <>
            <Col>
              <TimeInput
                aria-label={`${name}: שעת התחלה`}
                value={shift.start_time}
                onChange={(v) => updateDayShift(selectedDay, sIndex, 'start_time', v)}
                size="small"
              />
            </Col>
            <Col style={{ textAlign: 'center' }}>-</Col>
            <Col>
              <TimeInput
                aria-label={`${name}: שעת סיום`}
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
                aria-label={`${name}: יום או לילה`}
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
                aria-label={`${name}: מספר שעות`}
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
            aria-label={`${name}: הפסקה בדקות`}
            value={shift.break_minutes}
            onChange={(v) => updateDayBreak(selectedDay, sIndex, v ?? 0)}
            min={0}
            max={180}
            precision={0}
            size="small"
            style={{ width: 140 }}
            addonBefore="הפסקה"
            addonAfter="דק'"
          />
        </Col>
        <Col>
          {shiftCount > 1 && (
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
      {fullDay && (
        <div className="wp-warn" role="alert">
          שעת ההתחלה זהה לשעת הסיום: המשמרת תיחשב 24 שעות.
        </div>
      )}
    </>
  );
};

export default ShiftRow;
