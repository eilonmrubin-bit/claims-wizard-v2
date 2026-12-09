import { Form, Input, Radio, Row, Col } from 'antd';
import type { EditorSectionProps } from '../types';

export type DefendantSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateNestedField'
>;

export default function DefendantSection({ formData, updateNestedField }: DefendantSectionProps) {
  return (
    <Row gutter={16} className="wrap-row">
      <Col span={6}>
        <Form.Item label="שם הנתבע">
          <Input
            value={formData.defendant_details.name || ''}
            onChange={(e) => updateNestedField('defendant_details', 'name', e.target.value)}
            placeholder="שם החברה / המעסיק"
            className="bidi-auto"
          />
        </Form.Item>
      </Col>
      <Col span={6}>
        <Form.Item label="ח.פ. / ע.מ.">
          <Input
            value={formData.defendant_details.id_number || ''}
            onChange={(e) => updateNestedField('defendant_details', 'id_number', e.target.value)}
            placeholder="מספר חברה"
          />
        </Form.Item>
      </Col>
      <Col span={6}>
        <Form.Item label="כתובת">
          <Input
            value={formData.defendant_details.address || ''}
            onChange={(e) => updateNestedField('defendant_details', 'address', e.target.value)}
            placeholder="כתובת הנתבע"
            className="bidi-auto"
          />
        </Form.Item>
      </Col>
      <Col span={6}>
        <Form.Item label="בכתב התביעה">
          <Radio.Group
            value={formData.claim_document?.defendant_gender === 'male' ? 'male' : 'female'}
            onChange={(e) => updateNestedField('claim_document', 'defendant_gender', e.target.value)}
            optionType="button"
            options={[{ value: 'female', label: 'נתבעת' }, { value: 'male', label: 'נתבע' }]}
          />
        </Form.Item>
      </Col>
    </Row>
  );
}
