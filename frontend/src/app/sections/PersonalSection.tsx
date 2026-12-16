import { useState } from 'react';
import { Button, Form, Input, InputNumber, Radio, Row, Col, Select } from 'antd';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import type { EditorSectionProps } from '../types';
import { birthYearError, birthYearRange, israeliIdWarning, parseInteger } from '../formValidation';
import { BackgroundLink } from '../../legal/background/BackgroundLink';
import CreditPointsHelper from './CreditPointsHelper';
import { WORKER_STATUS_LABELS } from './creditPoints';

export type PersonalSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateNestedField'
>;

export default function PersonalSection({ formData, updateNestedField }: PersonalSectionProps) {
  const range = birthYearRange(formData);
  const yearError = birthYearError(formData);
  const idWarning = israeliIdWarning(formData.personal_details.id_number);
  // Gross-up data: only when a net wage was entered (user, 13.12.2026)
  const hasNet = (formData.salary_tiers || []).some((t) => t.net_or_gross === 'net');
  // A fixed 12% needs no tax data (user, 13.12.2026)
  const fixed12 = formData.personal_details?.net_to_gross_method === 'fixed_12';
  const pd = formData.personal_details;
  const female = formData.claim_document?.plaintiff_gender === 'female';
  const [helperOpen, setHelperOpen] = useState(false);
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
            placeholder="לדוגמה: 1980"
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
        <Form.Item label="בכתב התביעה">
          <Radio.Group
            value={formData.claim_document?.plaintiff_gender === 'female' ? 'female' : 'male'}
            onChange={(e) => updateNestedField('claim_document', 'plaintiff_gender', e.target.value)}
            optionType="button"
            options={[{ value: 'male', label: 'תובע' }, { value: 'female', label: 'תובעת' }]}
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
      {hasNet && (
        <Col span={6}>
          <Form.Item
            label={<HelpLabel text="גילום לברוטו" help={fieldHelp.netToGrossMethod} />}
            extra={<BackgroundLink topic="net_gross" />}
          >
            <Radio.Group
              value={fixed12 ? 'fixed_12' : 'brackets'}
              onChange={(e) => updateNestedField('personal_details', 'net_to_gross_method', e.target.value)}
              optionType="button"
              options={[{ value: 'brackets', label: 'לפי מדרגות המס' }, { value: 'fixed_12', label: '12% קבוע' }]}
            />
          </Form.Item>
        </Col>
      )}
      {hasNet && !fixed12 && (
        <>
          <Col span={6}>
            <Form.Item label={<HelpLabel text="מעמד לעניין ביטוח לאומי" help={fieldHelp.residency} />}>
              <Radio.Group
                value={pd.residency === 'resident' ? 'resident' : 'non_resident'}
                onChange={(e) => updateNestedField('personal_details', 'residency', e.target.value)}
                optionType="button"
                options={[{ value: 'non_resident', label: 'תושב חוץ' }, { value: 'resident', label: 'תושב ישראל' }]}
              />
            </Form.Item>
          </Col>
          <Col span={6}>
            <Form.Item
              label={<HelpLabel text="נקודות זיכוי" help={fieldHelp.taxCreditPoints} />}
              extra={
                <Button type="link" size="small" style={{ padding: 0 }} onClick={() => setHelperOpen(!helperOpen)}>
                  {helperOpen ? 'הסתר טבלת עזר' : 'טבלת עזר לפי סוג העובד'}
                </Button>
              }
            >
              {pd.worker_status ? (
                <div>
                  לפי סוג העובד: {WORKER_STATUS_LABELS[pd.worker_status]}{' '}
                  <Button type="link" size="small" onClick={() => updateNestedField('personal_details', 'worker_status', null)}>
                    הזנה ידנית
                  </Button>
                </div>
              ) : (
                <InputNumber
                  value={pd.tax_credit_points ?? 0}
                  onChange={(v) => updateNestedField('personal_details', 'tax_credit_points', typeof v === 'number' ? v : 0)}
                  min={0}
                  max={20}
                  step={0.25}
                  precision={2}
                  style={{ width: '100%' }}
                />
              )}
            </Form.Item>
          </Col>
          <Col span={6}>
            <Form.Item label={<HelpLabel text="מצב משפחתי" help={fieldHelp.maritalStatus} />}>
              <Select
                value={pd.marital_status ?? undefined}
                onChange={(v) => updateNestedField('personal_details', 'marital_status', v ?? null)}
                allowClear
                placeholder="לא צוין"
                options={[
                  { value: 'single', label: 'רווק' },
                  { value: 'married', label: 'נשוי' },
                  { value: 'divorced', label: 'גרוש' },
                  { value: 'widowed', label: 'אלמן' },
                ]}
              />
            </Form.Item>
          </Col>
          {helperOpen && (
            <Col span={24}>
              <CreditPointsHelper
                female={female}
                status={pd.worker_status}
                onStatus={(st) => updateNestedField('personal_details', 'worker_status', st)}
                onPoints={(p) => {
                  updateNestedField('personal_details', 'worker_status', null);
                  updateNestedField('personal_details', 'tax_credit_points', p);
                }}
              />
            </Col>
          )}
        </>
      )}
    </Row>
  );
}
