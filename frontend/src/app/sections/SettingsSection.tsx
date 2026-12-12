import { Form, Select, Row, Col, Radio } from 'antd';
import type { EditorSectionProps } from '../types';
import DateInput from '../../components/DateInput';
import { HelpLabel } from '../../components/Help';
import { RecRadio, RecTag } from '../../components/RecommendedMark';
import { fieldHelp } from '../../helpTexts';
import { setTerminationReasonConfirmed } from '../../hooks/useFormProgress';
import { filingBeforeEndError } from '../formValidation';
import type { RestDay, District, TerminationReason, HolidayEveWork } from '../../types';


export type SettingsSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateField'
  | 'updateRightToggle'
>;

const YES_NO = [
  { value: true, label: 'כן' },
  { value: false, label: 'לא' },
];

export default function SettingsSection({ formData, updateField, updateRightToggle }: SettingsSectionProps) {
  const filingError = filingBeforeEndError(formData);
  return (
    <>
      <Row gutter={16} className="wrap-row">
        <Col span={6}>
          <Form.Item label={<><HelpLabel text="יום מנוחה" help={fieldHelp.restDay} /><RecTag field="rest_day" formData={formData} /></>}>
            <Select
              value={formData.rest_day ?? 'saturday'}
              // onSelect also fires when the default shown is picked again: that confirms it
              onSelect={(v: RestDay) => updateField('rest_day', v)}
              className={formData.rest_day ? undefined : 'rec-pending'}
              style={{ width: '100%' }}
            >
              <Select.Option value="saturday">שבת</Select.Option>
              <Select.Option value="friday">שישי</Select.Option>
              <Select.Option value="sunday">ראשון</Select.Option>
            </Select>
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label={<HelpLabel text="מחוז" help={fieldHelp.district} />}>
            <Select
              value={formData.district}
              onChange={(v: District) => updateField('district', v)}
              style={{ width: '100%' }}
            >
              <Select.Option value="tel_aviv">תל אביב</Select.Option>
              <Select.Option value="jerusalem">ירושלים</Select.Option>
              <Select.Option value="haifa">חיפה</Select.Option>
              <Select.Option value="south">דרום</Select.Option>
              <Select.Option value="galil">גליל</Select.Option>
            </Select>
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label={<HelpLabel text="ענף" help={fieldHelp.industry} />}>
            <Select
              value={formData.industry === 'wood_large' ? 'wood' : formData.industry}
              onChange={(v) => {
                if (v === formData.industry) return;
                updateField('industry', v);
                // Training fund default per industry (training-fund/SKILL.md): on where the
                // industry order sets a rate (construction, cleaning, agriculture, gardening);
                // off where only a personal contract creates it (custom tiers)
                const hasTrainingFund = ['construction', 'cleaning', 'agriculture', 'gardening'].includes(v);
                updateRightToggle('training_fund', 'enabled', hasTrainingFund);
              }}
              style={{ width: '100%' }}
            >
              <Select.Option value="general">כללי</Select.Option>
              <Select.Option value="construction">בנייה</Select.Option>
              <Select.Option value="cleaning">ניקיון</Select.Option>
              <Select.Option value="agriculture">חקלאות</Select.Option>
              <Select.Option value="gardening">גננות ונוי</Select.Option>
              <Select.Option value="metal">מתכת, חשמל ואלקטרוניקה</Select.Option>
              <Select.Option value="wood">עץ</Select.Option>
              <Select.Option value="garages">מוסכים</Select.Option>
              <Select.Option value="halls">אולמות וגני אירועים</Select.Option>
            </Select>
          </Form.Item>
          {formData.industry === 'cleaning' && (
            <Form.Item label={<><HelpLabel text="אחראי ניקיון" help={fieldHelp.cleaningSupervisor} /><RecTag field="cleaning_supervisor" formData={formData} /></>}>
              <RecRadio
                value={formData.is_cleaning_supervisor ?? undefined}
                fallback={false}
                options={YES_NO}
                onChange={(v) => updateField('is_cleaning_supervisor', v)}
              />
            </Form.Item>
          )}
          {(formData.industry === 'wood' || formData.industry === 'wood_large') && (
            <Form.Item label={<HelpLabel text="גודל המעסיק" help={fieldHelp.woodEmployerSize} />}>
              <Radio.Group
                value={formData.industry}
                onChange={(e) => updateField('industry', e.target.value)}
              >
                <Radio.Button value="wood">עד 20 עובדים</Radio.Button>
                <Radio.Button value="wood_large">מעל 20 עובדים</Radio.Button>
              </Radio.Group>
            </Form.Item>
          )}
        </Col>
        <Col span={6}>
          <Form.Item
            label={<HelpLabel text="תאריך הגשת תביעה" help={fieldHelp.filingDate} />}
            validateStatus={filingError ? 'error' : undefined}
            help={filingError}
          >
            <DateInput
              value={formData.filing_date || ''}
              onChange={(v) => updateField('filing_date', v || undefined)}
              style={{ width: '100%' }}
            />
          </Form.Item>
        </Col>
      </Row>
      <Row gutter={16} className="wrap-row">
        <Col span={6}>
          <Form.Item label={<HelpLabel text="סיבת סיום העסקה" help={fieldHelp.terminationReason} />}>
            <Select
              value={formData.termination_reason}
              onChange={(v: TerminationReason) => updateField('termination_reason', v)}
              onSelect={() => setTerminationReasonConfirmed(true)}
              style={{ width: '100%' }}
              placeholder="בחר סיבה"
              allowClear
            >
              <Select.Option value="fired">פוטר</Select.Option>
              <Select.Option value="resigned_as_fired">התפטר בדין מפוטר</Select.Option>
              <Select.Option value="resigned">התפטר</Select.Option>
            </Select>
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label={<><HelpLabel text="העובד עבד בחגים" help={fieldHelp.workedOnHolidays} /><RecTag field="worked_on_holidays" formData={formData} /></>}>
            <RecRadio
              value={formData.worked_on_holidays ?? undefined}
              fallback={false}
              options={YES_NO}
              onChange={(v) => updateField('worked_on_holidays', v)}
            />
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label={<><HelpLabel text="עבודה בערב חג" help={fieldHelp.holidayEveWork} /><RecTag field="holiday_eve_work" formData={formData} /></>}>
            <Select
              value={formData.holiday_eve_work ?? 'as_eve_of_rest'}
              onSelect={(v: HolidayEveWork) => updateField('holiday_eve_work', v)}
              className={formData.holiday_eve_work ? undefined : 'rec-pending'}
              style={{ width: '100%' }}
            >
              <Select.Option value="as_eve_of_rest">כמו בערב המנוחה</Select.Option>
              <Select.Option value="regular">לפי הדפוס</Select.Option>
              <Select.Option value="none">לא עבד</Select.Option>
            </Select>
          </Form.Item>
        </Col>
      </Row>
    </>
  );
}
