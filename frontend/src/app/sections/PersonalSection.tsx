import { Form, Input, InputNumber, Radio, Row, Col } from 'antd';
import type { EditorSectionProps } from '../types';
import AdditionalPlaintiffs from './AdditionalPlaintiffs';
import { birthYearError, birthYearRange, israeliIdWarning, parseInteger } from '../formValidation';

export type PersonalSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateNestedField'
>;

export default function PersonalSection({ formData, updateNestedField }: PersonalSectionProps) {
  const range = birthYearRange(formData);
  const yearError = birthYearError(formData);
  const idWarning = israeliIdWarning(formData.personal_details.id_number);
  return (
    <Row gutter={16} className="wrap-row">
      <Col span={6}>
        <Form.Item
          label="שנת לידה"
          required
          extra={`בין ${range.min} ל-${range.max}`}
          validateStatus={yearError ? 'error' : undefined}
          help={yearError}
        >
          <InputNumber
            value={formData.personal_details.birth_year || undefined}
            onChange={(v) => updateNestedField('personal_details', 'birth_year', typeof v === 'number' ? v : 0)}
            precision={0}
            controls={false}
            parser={parseInteger}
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
            className="bidi-auto"
          />
        </Form.Item>
      </Col>
      <Col span={6}>
        <Form.Item label="שם משפחה">
          <Input
            value={formData.personal_details.last_name || ''}
            onChange={(e) => updateNestedField('personal_details', 'last_name', e.target.value)}
            placeholder="שם משפחה"
            className="bidi-auto"
          />
        </Form.Item>
      </Col>
      <Col span={6}>
        <Form.Item
          label="תעודת זהות"
          validateStatus={idWarning ? 'warning' : undefined}
          help={idWarning}
        >
          <Input
            value={formData.personal_details.id_number || ''}
            onChange={(e) => updateNestedField('personal_details', 'id_number', e.target.value)}
            placeholder="מספר ת״ז"
            inputMode="numeric"
          />
        </Form.Item>
      </Col>
      <Col span={6}>
        <Form.Item label="בכתב התביעה">
          <Radio.Group
            value={formData.claim_document?.plaintiff_gender === 'female' ? 'female' : 'male'}
            onChange={(e) => updateNestedField('claim_document', 'plaintiff_gender', e.target.value)}
            optionType="button"
            options={[{ value: 'male', label: 'תובע' }, { value: 'female', label: 'תובעת' }]}
          />
        </Form.Item>
      </Col>
      <Col span={24}>
        <AdditionalPlaintiffs formData={formData} updateNestedField={updateNestedField} />
      </Col>
    </Row>
  );
}
