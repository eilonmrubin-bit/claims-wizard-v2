import { Form, Input, Radio, Row, Col } from 'antd';
import type { EditorSectionProps } from '../types';
import { PARTY_FORMS, partyForm, type PartyForm } from './partyForm';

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
      <Col span={12}>
        <Form.Item label="בכתב התביעה">
          <Radio.Group
            value={partyForm(formData.claim_document?.defendant_gender !== 'male', formData.claim_document?.defendant_plural === true)}
            onChange={(e) => {
              const { female, plural } = PARTY_FORMS[e.target.value as PartyForm];
              updateNestedField('claim_document', 'defendant_gender', female ? 'female' : 'male');
              updateNestedField('claim_document', 'defendant_plural', plural);
            }}
            optionType="button"
            options={[
              { value: 'f', label: 'נתבעת' }, { value: 'm', label: 'נתבע' },
              { value: 'fp', label: 'נתבעות' }, { value: 'mp', label: 'נתבעים' },
            ]}
          />
        </Form.Item>
      </Col>
    </Row>
  );
}
