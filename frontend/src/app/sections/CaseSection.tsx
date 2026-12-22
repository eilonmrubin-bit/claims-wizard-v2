import { Input, Row, Col } from 'antd';
import Field from '../../components/Field';
import type { EditorSectionProps } from '../types';

export type CaseSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateNestedField'
>;

export default function CaseSection({ formData, updateNestedField }: CaseSectionProps) {
  return (
    <Row gutter={16} className="wrap-row">
      <Col span={12}>
        <Field label="שם הלקוח">
          <Input
            value={formData.case_metadata.case_name}
            onChange={(e) => updateNestedField('case_metadata', 'case_name', e.target.value)}
            placeholder="לדוגמה: אחמד נגד חברה בע״מ"
            className="bidi-auto"
          />
        </Field>
      </Col>
      <Col span={12}>
        <Field label="הערות">
          <Input.TextArea
            value={formData.case_metadata.notes}
            onChange={(e) => updateNestedField('case_metadata', 'notes', e.target.value)}
            placeholder="הערות נוספות..."
            className="bidi-auto"
            rows={2}
          />
        </Field>
      </Col>
    </Row>
  );
}
