import { useState } from 'react';
import { Button, Row, Col } from 'antd';
import Field from '../../components/Field';
import { PlusOutlined } from '@ant-design/icons';
import type { EditorSectionProps } from '../types';
import DateInput from '../../components/DateInput';
import { endBeforeStartError } from '../formValidation';
import { DeleteItemButton } from './listItemControls';
import { WorkBreakButton, WorkBreakDialog } from './WorkBreakDialog';
import { useClickGuard } from '../useClickGuard';

export type EmploymentSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'addEmploymentPeriod'
  | 'updateEmploymentPeriod'
  | 'removeEmploymentPeriod'
  | 'applyWorkBreak'
>;

export default function EmploymentSection({ formData, addEmploymentPeriod, updateEmploymentPeriod, removeEmploymentPeriod, applyWorkBreak }: EmploymentSectionProps) {
  const addGuarded = useClickGuard(addEmploymentPeriod);
  const [breakOpen, setBreakOpen] = useState(false);
  return (
    <div>
      {formData.employment_periods.map((period, index) => {
        const rangeError = endBeforeStartError(period.start, period.end);
        return (
        <div key={period.id} className="dynamic-list-item">
          <div className="list-item-title">תקופת העסקה {index + 1}</div>
          <Row gutter={16} align="middle">
            <Col span={10}>
              <Field label="תאריך התחלה" required>
                <DateInput
                  value={period.start}
                  onChange={(v) => updateEmploymentPeriod(index, 'start', v)}
                  style={{ width: '100%' }}
                />
              </Field>
            </Col>
            <Col span={10}>
              <Field label="תאריך סיום" required validateStatus={rangeError ? 'error' : undefined} help={rangeError}>
                <DateInput
                  value={period.end}
                  onChange={(v) => updateEmploymentPeriod(index, 'end', v)}
                  style={{ width: '100%' }}
                />
              </Field>
            </Col>
            <Col span={4}>
              <DeleteItemButton
                onDelete={() => removeEmploymentPeriod(index)}
                confirm={!!(period.start || period.end)}
                ariaLabel={`מחיקת תקופה ${index + 1}`}
              />
            </Col>
          </Row>
        </div>
        );
      })}
      <Button type="dashed" onClick={() => addGuarded()} icon={<PlusOutlined />} block>
        הוסף תקופת העסקה
      </Button>
      <div className="list-extra-actions">
        <WorkBreakButton onClick={() => setBreakOpen(true)} />
      </div>
      {breakOpen && <WorkBreakDialog formData={formData} onApply={applyWorkBreak} onClose={() => setBreakOpen(false)} />}
    </div>
  );
}
