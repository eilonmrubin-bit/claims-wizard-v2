import { Button, Form, Input, Radio, Row, Col, Select } from 'antd';
import { DeleteOutlined, PlusOutlined } from '@ant-design/icons';
import type { DefendantDetails, DefendantRole } from '../../types';
import type { EditorSectionProps } from '../types';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';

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

const GENDER_OPTIONS = [{ value: 'female', label: 'נתבעת' }, { value: 'male', label: 'נתבע' }];

/** One defendant's fields. The first defendant's grammatical gender is kept in claim_document. */
function DefendantRow({
  n, numbered, value, gender, onChange, onGender, onRemove,
}: {
  n: number;
  numbered: boolean;
  value: DefendantDetails;
  gender: 'male' | 'female';
  onChange: (key: keyof DefendantDetails, v: string) => void;
  onGender: (g: 'male' | 'female') => void;
  onRemove?: () => void;
}) {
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
        <Col span={5}>
          <Form.Item label="כתובת">
            <Input
              value={value.address || ''}
              onChange={(e) => onChange('address', e.target.value)}
              placeholder="כתובת הנתבע"
              className="bidi-auto"
            />
          </Form.Item>
        </Col>
        <Col span={5}>
          <Form.Item label={<HelpLabel text="תפקיד" help={fieldHelp.defendantRole} />}>
            <Select
              value={value.role || 'employer'}
              onChange={(v) => onChange('role', v)}
              options={ROLE_OPTIONS}
            />
          </Form.Item>
        </Col>
        <Col span={4}>
          <Form.Item label="בכתב התביעה">
            <Radio.Group
              value={gender}
              onChange={(e) => onGender(e.target.value)}
              optionType="button"
              options={GENDER_OPTIONS}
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
    setMore(more.map((d, k) => {
      if (k !== i) return d;
      const next = { ...d, [key]: v };
      // A shareholder/manager is usually a man: the gender follows the role unless changed by hand
      const roleDefault = (role?: string) => (role === 'owner' ? 'male' : 'female');
      if (key === 'role' && (d.gender ?? roleDefault(d.role)) === roleDefault(d.role)) next.gender = roleDefault(v);
      return next;
    }));

  return (
    <>
      <DefendantRow
        n={1}
        numbered={more.length > 0}
        value={first}
        gender={formData.claim_document?.defendant_gender === 'male' ? 'male' : 'female'}
        onChange={(key, v) => updateNestedField('defendant_details', key, v)}
        onGender={(g) => updateNestedField('claim_document', 'defendant_gender', g)}
      />
      {more.map((d, i) => (
        <DefendantRow
          key={i}
          n={i + 2}
          numbered
          value={d}
          gender={d.gender === 'male' ? 'male' : 'female'}
          onChange={(key, v) => setOne(i, key, v)}
          onGender={(g) => setOne(i, 'gender', g)}
          onRemove={() => setMore(more.filter((_, k) => k !== i))}
        />
      ))}
      <Button
        icon={<PlusOutlined />}
        onClick={() => setMore([...more, { role: 'owner', gender: 'male' }])}
      >
        הוסף נתבע
      </Button>
    </>
  );
}
