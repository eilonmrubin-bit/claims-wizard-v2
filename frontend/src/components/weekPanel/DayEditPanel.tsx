/**
 * Editor for the selected day, opened under the week strip:
 * work-day checkbox, input mode and the day's shifts.
 */

import React from 'react';
import { Checkbox, Radio, Button } from 'antd';
import { PlusOutlined, CopyOutlined } from '@ant-design/icons';
import type { ShiftInputMode } from '../../types';
import type { WeekEditor } from './useWeekEditor';
import { DAY_NAMES, dayWarnings } from './weekUtils';
import ShiftRow from './ShiftRow';

interface DayEditPanelProps {
  day: number;
  inputMode: ShiftInputMode;
  onInputModeChange: (mode: ShiftInputMode) => void;
  editor: WeekEditor;
}

export const DayEditPanel: React.FC<DayEditPanelProps> = ({ day: selectedDay, inputMode, onInputModeChange, editor }) => {
  const { isWorkDay, dayData, copyDay, setSelection, toggleDay, addShiftToDay } = editor;
  const editWarnings = isWorkDay(selectedDay) ? dayWarnings(dayData(selectedDay).shifts) : null;
  const shifts = dayData(selectedDay).shifts;

  return (
    <div className="wp-edit-panel" style={{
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
            <span style={{ marginInlineEnd: 8 }}>אופן הזנה</span>
            <Radio.Group
              value={inputMode}
              onChange={(e) => onInputModeChange(e.target.value)}
              size="small"
            >
              <Radio value="time_range">טווח (שעה-שעה)</Radio>
              <Radio value="duration">אורך (שעות)</Radio>
            </Radio.Group>
          </div>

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
  );
};

export default DayEditPanel;
