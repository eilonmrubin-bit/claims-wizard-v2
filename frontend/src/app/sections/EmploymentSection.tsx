import { Form, Button, Row, Col } from 'antd';
import { PlusOutlined, DeleteOutlined } from '@ant-design/icons';
import type { EditorSectionProps } from '../types';
import DateInput from '../../components/DateInput';

export type EmploymentSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'addEmploymentPeriod'
  | 'updateEmploymentPeriod'
  | 'removeEmploymentPeriod'
>;

export default function EmploymentSection({ formData, addEmploymentPeriod, updateEmploymentPeriod, removeEmploymentPeriod }: EmploymentSectionProps) {
  return (
    <div>
      {formData.employment_periods.map((period, index) => (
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
              <Form.Item label="תאריך סיום">
                <DateInput
                  value={period.end}
                  onChange={(v) => updateEmploymentPeriod(index, 'end', v)}
                  style={{ width: '100%' }}
                />
              </Form.Item>
            </Col>
            <Col span={4}>
              <Button
                type="text"
                danger
                icon={<DeleteOutlined />}
                onClick={() => removeEmploymentPeriod(index)}
              >
                מחק
              </Button>
            </Col>
          </Row>
        </div>
      ))}
      <Button type="dashed" onClick={addEmploymentPeriod} icon={<PlusOutlined />} block>
        הוסף תקופת העסקה
      </Button>
    </div>
  );
}
