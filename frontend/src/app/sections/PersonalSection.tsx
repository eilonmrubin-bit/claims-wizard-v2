import { Form, Input, InputNumber, Row, Col } from 'antd';
import type { EditorSectionProps } from '../types';

export type PersonalSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateNestedField'
>;

export default function PersonalSection({ formData, updateNestedField }: PersonalSectionProps) {
  return (
    <Row gutter={16}>
      <Col span={6}>
        <Form.Item label="שנת לידה" required extra="שנה בין 1940 ל-2010">
          <InputNumber
            value={formData.personal_details.birth_year || undefined}
            onChange={(v) => updateNestedField('personal_details', 'birth_year', v || 0)}
            min={1940}
            max={2010}
            style={{ width: '100%' }}
            placeholder="1980"
          />
        </Form.Item>
      </Col>
      <Col span={6}>
        <Form.Item label="שם פרטי">
          <Input
            value={formData.personal_details.first_name || ''}
            onChange={(e) => updateNestedField('personal_details', 'first_name', e.target.value)}
            placeholder="שם פרטי"
          />
        </Form.Item>
      </Col>
      <Col span={6}>
        <Form.Item label="שם משפחה">
          <Input
            value={formData.personal_details.last_name || ''}
            onChange={(e) => updateNestedField('personal_details', 'last_name', e.target.value)}
            placeholder="שם משפחה"
          />
        </Form.Item>
      </Col>
      <Col span={6}>
        <Form.Item label="תעודת זהות">
          <Input
            value={formData.personal_details.id_number || ''}
            onChange={(e) => updateNestedField('personal_details', 'id_number', e.target.value)}
            placeholder="מספר ת״ז"
          />
        </Form.Item>
      </Col>
    </Row>
  );
}
