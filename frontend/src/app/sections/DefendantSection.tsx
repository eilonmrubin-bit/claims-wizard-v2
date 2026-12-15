import { Button, Form, Input, Radio, Row, Col, Select } from 'antd';
import { DeleteOutlined, PlusOutlined } from '@ant-design/icons';
import type { DefendantDetails, DefendantKind, DefendantRole } from '../../types';
import type { EditorSectionProps } from '../types';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import { detectedNote, shownKind, useDetected } from './defendantKind';
import DefendantPeriods from './DefendantPeriods';
import { withoutDefendant } from './defendantPeriodList';

export type DefendantSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateField'
  | 'updateNestedField'
>;

const ROLE_OPTIONS: { value: DefendantRole; label: string }[] = [
  { value: 'employer', label: 'מעסיק' },
  { value: 'owner', label: 'בעל מניות או מנהל' },
  { value: 'manpower', label: 'חברת כוח אדם' },
  { value: 'user_company', label: 'חברת משתמש' },
];

const KIND_OPTIONS: { value: DefendantKind; label: string }[] = [
  { value: 'company', label: 'חברה' },
  { value: 'male', label: 'גבר' },
  { value: 'female', label: 'אישה' },
];

/** One defendant's fields. */
function DefendantRow({
  n, numbered, value, legacyGender, onChange, onKind, onRemove,
}: {
  n: number;
  numbered: boolean;
  value: DefendantDetails;
  legacyGender?: 'male' | 'female';
  onChange: (key: keyof DefendantDetails, v: string) => void;
  onKind: (k: DefendantKind) => void;
  onRemove?: () => void;
}) {
  const found = useDetected(value.name, value.id_number);
  const chosen = !!value.kind || !!legacyGender;
  const kind = shownKind(value.kind, legacyGender, found, value.role);
  const note = chosen ? undefined : detectedNote(found, !!(value.name || '').trim());
  return (
    <div className="defendant-row">
      <Row gutter={16} className="wrap-row">
        <Col span={5}>
          <Form.Item label={numbered ? `שם הנתבע ${n}` : 'שם הנתבע'}>
            <Input
              value={value.name || ''}
              onChange={(e) => onChange('name', e.target.value)}
              placeholder="שם החברה או האדם"
              className="bidi-auto"
            />
          </Form.Item>
        </Col>
        <Col span={4}>
          <Form.Item label="ח.פ. / ע.מ. / ת.ז.">
            <Input
              value={value.id_number || ''}
              onChange={(e) => onChange('id_number', e.target.value)}
              placeholder="מספר"
            />
          </Form.Item>
        </Col>
        <Col span={4}>
          <Form.Item label="כתובת">
            <Input
              value={value.address || ''}
              onChange={(e) => onChange('address', e.target.value)}
              placeholder="כתובת הנתבע"
              className="bidi-auto"
            />
          </Form.Item>
        </Col>
        <Col span={4}>
          <Form.Item label={<HelpLabel text="תפקיד" help={fieldHelp.defendantRole} />}>
            <Select
              value={value.role || 'employer'}
              onChange={(v) => onChange('role', v)}
              options={ROLE_OPTIONS}
            />
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label={<HelpLabel text="סוג הנתבע" help={fieldHelp.defendantKind} />} extra={note}>
            <Radio.Group
              value={kind}
              onChange={(e) => onKind(e.target.value)}
              optionType="button"
              options={KIND_OPTIONS}
            />
          </Form.Item>
        </Col>
        {onRemove && (
          <Col span={1}>
            <Form.Item label=" ">
              <Button type="text" icon={<DeleteOutlined />} onClick={onRemove}
                aria-label={`הסר את הנתבע ${n}`} title={`הסר את הנתבע ${n}`} />
            </Form.Item>
          </Col>
        )}
      </Row>
    </div>
  );
}

export default function DefendantSection({ formData, updateField, updateNestedField }: DefendantSectionProps) {
  const first = formData.defendant_details;
  const more = formData.additional_defendants ?? [];
  const setMore = (next: DefendantDetails[]) => updateField('additional_defendants', next);
  const setOne = (i: number, key: keyof DefendantDetails, v: string) =>
    setMore(more.map((d, k) => (k === i ? { ...d, [key]: v } : d)));
  const periods = formData.claim_document?.defendant_periods ?? [];
  const setPeriods = (next: typeof periods) => updateNestedField('claim_document', 'defendant_periods', next);
  const remove = (i: number) => {
    setMore(more.filter((_, k) => k !== i));
    if (periods.length) setPeriods(more.length > 1 ? withoutDefendant(periods, i + 1) : []);
  };

  return (
    <>
      <DefendantRow
        n={1}
        numbered={more.length > 0}
        value={first}
        legacyGender={first.kind ? undefined : formData.claim_document?.defendant_gender}
        onChange={(key, v) => updateNestedField('defendant_details', key, v)}
        onKind={(k) => updateNestedField('defendant_details', 'kind', k)}
      />
      {more.map((d, i) => (
        <DefendantRow
          key={i}
          n={i + 2}
          numbered
          value={d}
          legacyGender={d.kind ? undefined : d.gender}
          onChange={(key, v) => setOne(i, key, v)}
          onKind={(k) => setOne(i, 'kind', k)}
          onRemove={() => remove(i)}
        />
      ))}
      <Button
        icon={<PlusOutlined />}
        onClick={() => setMore([...more, { role: 'owner' }])}
      >
        הוסף נתבע
      </Button>
      {more.length > 0 && (
        <DefendantPeriods all={[first, ...more]} periods={periods} onChange={setPeriods} />
      )}
    </>
  );
}
