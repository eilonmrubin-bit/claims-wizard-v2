import { Form, Input, InputNumber, Button, Select, Row, Col, Typography, Checkbox } from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import { DeleteItemButton } from './listItemControls';
import type { EditorSectionProps } from '../types';
import type { OvertimeAlternative } from '../../types';
import { generateId } from '../helpers';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';

export const MAX_ALTERNATIVES = 3;
export const AMENDMENT_24_CAP = 60;

export type AlternativesSectionProps = Pick<EditorSectionProps, 'formData' | 'updateField' | 'updateNestedField'>;

export default function AlternativesSection({ formData, updateField, updateNestedField }: AlternativesSectionProps) {
  const hasNet = (formData.salary_tiers ?? []).some((t) => t.net_or_gross === 'net');
  const alternatives = formData.overtime_alternatives ?? [];
  const otOff = formData.right_toggles.overtime?.enabled === false;

  const setAll = (next: OvertimeAlternative[]) => updateField('overtime_alternatives', next);
  const update = (id: string, patch: Partial<OvertimeAlternative>) =>
    setAll(alternatives.map((a) => (a.id === id ? { ...a, ...patch } : a)));
  const remove = (id: string) => setAll(alternatives.filter((a) => a.id !== id));
  const add = () => {
    const used = new Set(alternatives.map((a) => a.name));
    let n = 1;
    while (used.has(`חלופה ${n}`)) n += 1;
    setAll([
      ...alternatives,
      { id: generateId(), name: `חלופה ${n}`, hourly_basis: 'legal', claim_scope: 'legal', monthly_ot_cap: null },
    ]);
  };

  return (
    <div>
      <Typography.Paragraph type="secondary">
        {hasNet
          ? 'החלופה הראשונה, נטו כברוטו, מחושבת מעצמה כי הוזן שכר נטו. כאן מגדירים את חלופות השעות הנוספות שאחריה.'
          : 'החלופה נטו כברוטו לא רלוונטית: כל השכר הוזן כברוטו. כאן מגדירים את חלופות השעות הנוספות.'}
      </Typography.Paragraph>
      {hasNet && (
        <Form.Item>
          <Checkbox
            checked={formData.claim_document?.net_as_gross_alternative === true}
            onChange={(e) => updateNestedField('claim_document', 'net_as_gross_alternative', e.target.checked)}
          >
            <HelpLabel text="להכליל את נטו כברוטו בכתב התביעה, כטענה חלופית" help={fieldHelp.netAsGrossInClaim} />
          </Checkbox>
        </Form.Item>
      )}
      {otOff && <Typography.Paragraph type="secondary">שעות נוספות אינן מסומנות בזכויות הנתבעות, ולכן לא יחושבו חלופות.</Typography.Paragraph>}
      {alternatives.map((alt) => (
        <div key={alt.id} className="dynamic-list-item">
          <Row gutter={16} align="middle">
            <Col span={3}>
              <Form.Item label="שם">
                <Input value={alt.name} onChange={(e) => update(alt.id, { name: e.target.value })} />
              </Form.Item>
            </Col>
            <Col span={5}>
              <Form.Item label={<HelpLabel text="ערך שעתי" help={fieldHelp.altHourlyBasis} />}>
                <Select
                  value={alt.hourly_basis}
                  onChange={(v) => update(alt.id, { hourly_basis: v })}
                  options={[
                    { value: 'legal', label: 'לפי החוק' },
                    { value: 'actual_hours', label: 'לפי השעות בפועל' },
                  ]}
                />
              </Form.Item>
            </Col>
            <Col span={5}>
              <Form.Item label={<HelpLabel text="מה נתבע" help={fieldHelp.altClaimScope} />}>
                <Select
                  value={alt.claim_scope}
                  onChange={(v) => update(alt.id, { claim_scope: v })}
                  options={[
                    { value: 'legal', label: 'לפי החוק' },
                    { value: 'premium_only', label: 'תוספות בלבד' },
                  ]}
                />
              </Form.Item>
            </Col>
            <Col span={5}>
              <Form.Item label={<HelpLabel text="שעות נוספות" help={fieldHelp.altCap} />}>
                <Select
                  value={alt.monthly_ot_cap == null ? 'all' : 'cap'}
                  onChange={(v) => update(alt.id, { monthly_ot_cap: v === 'all' ? null : AMENDMENT_24_CAP })}
                  options={[
                    { value: 'all', label: 'כל השעות' },
                    { value: 'cap', label: 'תקרה (תיקון 24)' },
                  ]}
                />
              </Form.Item>
            </Col>
            <Col span={4}>
              {alt.monthly_ot_cap != null && (
                <Form.Item label="תקרה בחודש">
                  <InputNumber
                    value={alt.monthly_ot_cap}
                    min={0}
                    max={AMENDMENT_24_CAP}
                    onChange={(v) => update(alt.id, { monthly_ot_cap: v ?? AMENDMENT_24_CAP })}
                    style={{ width: '100%' }}
                    addonAfter="שעות"
                  />
                </Form.Item>
              )}
            </Col>
            <Col span={2}>
              <DeleteItemButton onDelete={() => remove(alt.id)} confirm={false} ariaLabel={`מחק ${alt.name || 'חלופה'}`} />
            </Col>
          </Row>
        </div>
      ))}
      {alternatives.length < MAX_ALTERNATIVES && (
        <Button type="dashed" onClick={add} icon={<PlusOutlined />} block>
          הוסף חלופה
        </Button>
      )}
    </div>
  );
}
