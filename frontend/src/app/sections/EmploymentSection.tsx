import { Form, Button, Row, Col } from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import type { EditorSectionProps } from '../types';
import DateInput from '../../components/DateInput';
import { endBeforeStartError } from '../formValidation';
import { DeleteItemButton } from './listItemControls';
import { useClickGuard } from '../useClickGuard';

export type EmploymentSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'addEmploymentPeriod'
  | 'updateEmploymentPeriod'
  | 'removeEmploymentPeriod'
>;

export default function EmploymentSection({ formData, addEmploymentPeriod, updateEmploymentPeriod, removeEmploymentPeriod }: EmploymentSectionProps) {
  const addGuarded = useClickGuard(addEmploymentPeriod);
  return (
    <div>
      {formData.employment_periods.map((period, index) => {
        const rangeError = endBeforeStartError(period.start, period.end);
        return (
        <div key={period.id} className="dynamic-list-item">
          <Row gutter={16} align="middle">
            <Col span={10}>
              <Form.Item label="תאריך התחלה">
                <DateInput
                  value={period.start}
                  onChange={(v) => updateEmploymentPeriod(index, 'start', v)}
                  style={{ width: '100%' }}
                />
              </Form.Item>
            </Col>
            <Col span={10}>
              <Form.Item label="תאריך סיום" validateStatus={rangeError ? 'error' : undefined} help={rangeError}>
                <DateInput
                  value={period.end}
                  onChange={(v) => updateEmploymentPeriod(index, 'end', v)}
                  style={{ width: '100%' }}
                />
              </Form.Item>
            </Col>
            <Col span={4}>
              <DeleteItemButton
                onDelete={() => removeEmploymentPeriod(index)}
                confirm={!!(period.start || period.end)}
                ariaLabel={`מחיקת תקופה ${index + 1}`}
              >
                מחק
              </DeleteItemButton>
            </Col>
          </Row>
        </div>
        );
      })}
      <Button type="dashed" onClick={() => addGuarded()} icon={<PlusOutlined />} block>
        הוסף תקופת העסקה
      </Button>
    </div>
  );
}
