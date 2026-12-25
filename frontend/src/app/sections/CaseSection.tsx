import { Row, Col } from 'antd';
import Field from '../../components/Field';
import { DraftInput, DraftTextArea } from '../../components/DraftText';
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
          <DraftInput
            value={formData.case_metadata.case_name}
            onText={(v) => updateNestedField('case_metadata', 'case_name', v)}
            placeholder="לדוגמא: אחמד נגד חברה בע״מ"
            className="bidi-auto"
          />
        </Field>
      </Col>
      <Col span={12}>
        <Field label="הערות">
          <DraftTextArea
            value={formData.case_metadata.notes}
            onText={(v) => updateNestedField('case_metadata', 'notes', v)}
            placeholder="הערות נוספות..."
            className="bidi-auto"
            rows={2}
          />
        </Field>
      </Col>
    </Row>
  );
}
