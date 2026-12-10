import { Form, Input, InputNumber, Row, Col, Typography } from 'antd';
import type { EditorSectionProps } from '../types';
import type { ClaimDocumentInput } from '../../types';

export type ClaimDocumentSectionProps = Pick<EditorSectionProps, 'formData' | 'updateNestedField'>;

// Default court by the district already chosen in the form (can be changed)
const COURT_BY_DISTRICT: Record<string, string> = {
  jerusalem: 'ירושלים',
  tel_aviv: 'תל אביב',
  haifa: 'חיפה',
  south: 'באר שבע',
  galil: 'נצרת',
};

// Components the app does not calculate: the amount goes into the claim document as is
const MANUAL_ITEMS: { key: string; label: string }[] = [
  { key: 'unpaid_wages', label: 'שכר שלא שולם' },
  { key: 'prior_notice', label: 'הודעה מוקדמת' },
  { key: 'unlawful_dismissal', label: 'פיטורים שלא כדין' },
  { key: 'section_26', label: 'פיצויים לפי סעיף 26 לחוק הגנת השכר' },
  { key: 'notice_law', label: 'פיצויים לפי חוק הודעה לעובד' },
];

// Free-text facts: each fills a [..] placeholder in the claim document
const FACTS: { key: 'work_conditions' | 'additional_facts' | 'termination_details'; label: string }[] = [
  { key: 'work_conditions', label: 'תנאי העבודה' },
  { key: 'additional_facts', label: 'פירוט עובדתי נוסף' },
  { key: 'termination_details', label: 'נסיבות הפסקת העבודה' },
];

export default function ClaimDocumentSection({ formData, updateNestedField }: ClaimDocumentSectionProps) {
  const doc: ClaimDocumentInput = formData.claim_document || {};
  const items = doc.manual_items || {};
  const setText = (key: keyof ClaimDocumentInput) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    updateNestedField('claim_document', key, e.target.value);
  const setItem = (key: string, value: number | null) => {
    const next = { ...items };
    if (value && value > 0) next[key] = value;
    else delete next[key];
    updateNestedField('claim_document', 'manual_items', next);
  };

  return (
    <>
      <Row gutter={16} className="wrap-row">
        <Col span={6}>
          <Form.Item label="בית הדין (עיר)">
            <Input
              value={doc.court_city || ''}
              onChange={setText('court_city')}
              placeholder={COURT_BY_DISTRICT[formData.district] || 'עיר'}
              className="bidi-auto"
            />
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label="מספר תיק">
            <Input value={doc.case_number || ''} onChange={setText('case_number')} placeholder="ריק עד הגשה" className="bidi-auto" />
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label="תפקיד העובד">
            <Input value={doc.job_title || ''} onChange={setText('job_title')} placeholder="למשל: מאבטח" className="bidi-auto" />
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label="מקום מגורים של העובד">
            <Input value={doc.plaintiff_residence || ''} onChange={setText('plaintiff_residence')} placeholder="יישוב" className="bidi-auto" />
          </Form.Item>
        </Col>
      </Row>
      <Typography.Text strong>עובדות</Typography.Text>
      <Typography.Text type="secondary"> · העובדות נכנסות לכתב התביעה כפי שנכתבו. כל שורה היא פסקה.</Typography.Text>
      <Row gutter={16} className="wrap-row" style={{ marginTop: 8 }}>
        {FACTS.map((f) => (
          <Col span={8} key={f.key}>
            <Form.Item label={f.label}>
              <Input.TextArea
                value={(doc[f.key] as string | undefined) || ''}
                onChange={setText(f.key)}
                autoSize={{ minRows: 3, maxRows: 10 }}
                className="bidi-auto"
              />
            </Form.Item>
          </Col>
        ))}
      </Row>
      <Typography.Text strong>רכיבים נוספים</Typography.Text>
      <Typography.Text type="secondary"> · התוכנה אינה מחשבת רכיבים אלה. סכום שמוזן נכנס לכתב התביעה ולסכום התביעה.</Typography.Text>
      <Row gutter={16} className="wrap-row" style={{ marginTop: 8 }}>
        {MANUAL_ITEMS.map((m) => (
          <Col span={8} key={m.key}>
            <Form.Item label={m.label}>
              <InputNumber
                value={items[m.key] || undefined}
                onChange={(v) => setItem(m.key, typeof v === 'number' ? v : null)}
                min={0}
                style={{ width: '100%' }}
                placeholder="סכום בש״ח"
                addonAfter="₪"
              />
            </Form.Item>
          </Col>
        ))}
      </Row>
    </>
  );
}
