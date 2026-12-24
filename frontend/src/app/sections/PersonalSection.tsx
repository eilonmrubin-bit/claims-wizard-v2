import { InputNumber, Radio, Row, Col, Select, Tag } from 'antd';
import DateInput from '../../components/DateInput';
import Field from '../../components/Field';
import { DraftInput } from '../../components/DraftText';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import type { EditorSectionProps } from '../types';
import { asksBirthDate, birthYearError, birthYearRange, israeliIdWarning, minorAgeAtStart, parseInteger } from '../formValidation';
import CreditPointsField, { PointsTableButton } from './CreditPointsField';

export type PersonalSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateNestedField'
>;

export default function PersonalSection({ formData, updateNestedField }: PersonalSectionProps) {
  const range = birthYearRange(formData);
  const yearError = birthYearError(formData);
  const minorAge = minorAgeAtStart(formData);
  const idWarning = israeliIdWarning(formData.personal_details.id_number);
  // Gross-up data: only when a net wage was entered (user, 13.12.2026)
  const hasNet = (formData.salary_tiers || []).some((t) => t.net_or_gross === 'net');
  // A fixed 12% needs no tax data (user, 13.12.2026)
  const fixed12 = formData.personal_details?.net_to_gross_method === 'fixed_12';
  const pd = formData.personal_details;
  // The year and the full date always agree: a date sets the year, another year clears the date
  const setBirthYear = (year: number) => {
    updateNestedField('personal_details', 'birth_year', year);
    if (pd.birth_date && Number(pd.birth_date.slice(0, 4)) !== year) updateNestedField('personal_details', 'birth_date', null);
  };
  const setBirthDate = (iso: string) => {
    updateNestedField('personal_details', 'birth_date', iso || null);
    if (iso) updateNestedField('personal_details', 'birth_year', Number(iso.slice(0, 4)));
  };
  return (
    <Row gutter={16} className="wrap-row">
      <Col span={6}>
        <Field
          label="שנת לידה"
          required
          extra={`בין ${range.min} ל-${range.max}`}
          validateStatus={yearError ? 'error' : undefined}
          help={yearError}
        >
          <InputNumber
            value={formData.personal_details.birth_year || null}
            onChange={(v) => setBirthYear(typeof v === 'number' ? v : 0)}
            precision={0}
            controls={false}
            parser={parseInteger}
            style={{ width: '100%' }}
            placeholder="לדוגמה: 1980"
          />
        </Field>
      </Col>
      {asksBirthDate(formData) && (
        <Col span={6}>
          <Field
            label={<>
              <HelpLabel text="תאריך לידה" help={fieldHelp.birthDate} />
              {minorAge !== undefined && <Tag color="gold" style={{ marginInlineStart: 8 }}>גיל {minorAge} בתחילת העבודה</Tag>}
            </>}
          >
            <DateInput value={pd.birth_date ?? ''} onChange={setBirthDate} style={{ width: '100%' }} />
          </Field>
        </Col>
      )}
      <Col span={6}>
        <Field label="שם פרטי">
          <DraftInput
            value={formData.personal_details.first_name || ''}
            onText={(v) => updateNestedField('personal_details', 'first_name', v)}
            placeholder="שם פרטי"
            className="bidi-auto"
          />
        </Field>
      </Col>
      <Col span={6}>
        <Field label="שם משפחה">
          <DraftInput
            value={formData.personal_details.last_name || ''}
            onText={(v) => updateNestedField('personal_details', 'last_name', v)}
            placeholder="שם משפחה"
            className="bidi-auto"
          />
        </Field>
      </Col>
      <Col span={6}>
        <Field label={<HelpLabel text="מין" help={fieldHelp.plaintiffGender} />}>
          <Radio.Group
            value={formData.claim_document?.plaintiff_gender === 'female' ? 'female' : 'male'}
            onChange={(e) => updateNestedField('claim_document', 'plaintiff_gender', e.target.value)}
            optionType="button"
            options={[{ value: 'male', label: 'זכר' }, { value: 'female', label: 'נקבה' }]}
          />
        </Field>
      </Col>
      <Col span={6}>
        <Field
          label="תעודת זהות"
          validateStatus={idWarning ? 'warning' : undefined}
          help={idWarning}
        >
          <DraftInput
            value={formData.personal_details.id_number || ''}
            onText={(v) => updateNestedField('personal_details', 'id_number', v)}
            placeholder="מספר ת״ז"
            inputMode="numeric"
          />
        </Field>
      </Col>
      {hasNet && (
        <Col span={6}>
          <Field
            label={<HelpLabel text="גילום לברוטו" help={fieldHelp.netToGrossMethod} />}
          >
            <Radio.Group
              value={fixed12 ? 'fixed_12' : 'brackets'}
              onChange={(e) => updateNestedField('personal_details', 'net_to_gross_method', e.target.value)}
              optionType="button"
              options={[{ value: 'brackets', label: 'לפי מדרגות המס' }, { value: 'fixed_12', label: '12% קבוע' }]}
            />
          </Field>
        </Col>
      )}
      {hasNet && !fixed12 && (
        <>
          <Col span={6}>
            <Field label={<HelpLabel text="מעמד לעניין ביטוח לאומי" help={fieldHelp.residency} />}>
              <Select
                value={pd.residency === 'resident' || pd.residency === 'area' ? pd.residency : 'non_resident'}
                onChange={(v) => updateNestedField('personal_details', 'residency', v)}
                options={[
                  { value: 'non_resident', label: 'תושב חוץ' },
                  { value: 'area', label: 'תושב שטחים שעבד בהתנחלות' },
                  { value: 'resident', label: 'תושב ישראל' },
                ]}
              />
            </Field>
          </Col>
          <Col span={6}>
            <Field label={<HelpLabel text="נקודות זיכוי" help={fieldHelp.taxCreditPoints} tool={<PointsTableButton />} />}>
              <CreditPointsField
                status={pd.worker_status}
                points={pd.tax_credit_points}
                onStatus={(st) => updateNestedField('personal_details', 'worker_status', st)}
                onPoints={(p) => updateNestedField('personal_details', 'tax_credit_points', p)}
              />
            </Field>
          </Col>
          <Col span={6}>
            <Field label={<HelpLabel text="מצב משפחתי" help={fieldHelp.maritalStatus} />}>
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
            </Field>
          </Col>
        </>
      )}
    </Row>
  );
}
