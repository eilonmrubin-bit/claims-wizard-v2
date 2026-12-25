import { InputNumber, Select, Row, Col, Switch, Radio } from 'antd';
import Field from '../../components/Field';
import type { EditorSectionProps } from '../types';
import DateInput from '../../components/DateInput';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import { filingBeforeEndError } from '../formValidation';
import type { RestDay, District, TerminationReason, HolidayEveWork } from '../../types';
import { holidayWorkMode, setHolidayWorkMode } from '../holidayWork';
import type { HolidayWork, HolidayWorkMode } from '../holidayWork';
import HolidayWorkTable from './HolidayWorkTable';
import { asksShiftWork } from '../seniorityBonus';
import { nearYearDismissal, pensionWaitingApplies, rsiValue, withRsi } from './conditionFields';


export type SettingsSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateField'
  | 'updateRightToggle'
>;

export default function SettingsSection({ formData, updateField, updateRightToggle }: SettingsSectionProps) {
  const filingError = filingBeforeEndError(formData);
  const holidayWork: HolidayWork = {
    worked_on_holidays: formData.worked_on_holidays,
    worked_holidays: formData.worked_holidays,
    worked_holiday_exceptions: formData.worked_holiday_exceptions,
  };
  const updateHolidayWork = (w: HolidayWork) => {
    updateField('worked_on_holidays', w.worked_on_holidays);
    updateField('worked_holidays', w.worked_holidays);
    updateField('worked_holiday_exceptions', w.worked_holiday_exceptions);
  };
  return (
    <>
      <Row gutter={16} className="wrap-row">
        <Col span={6}>
          <Field label={<HelpLabel text="יום מנוחה" help={fieldHelp.restDay} />}>
            <Select
              value={formData.rest_day}
              onChange={(v: RestDay) => updateField('rest_day', v)}
              style={{ width: '100%' }}
            >
              <Select.Option value="saturday">שבת</Select.Option>
              <Select.Option value="friday">שישי</Select.Option>
              <Select.Option value="sunday">ראשון</Select.Option>
            </Select>
          </Field>
          {formData.rest_day === 'saturday' && (
            <label className="rights-toggle" style={{ marginBottom: 12 }}>
              <Switch
                checked={formData.rest_hours_notice === true}
                onChange={(checked) => updateField('rest_hours_notice', checked)}
              />
              <HelpLabel text="המעסיק הודיע על שעות המנוחה" help={fieldHelp.restHoursNotice} />
            </label>
          )}
        </Col>
        <Col span={6}>
          <Field label={<HelpLabel text="מחוז" help={fieldHelp.district} />}>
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
          </Field>
        </Col>
        <Col span={6}>
          <Field label={<HelpLabel text="ענף" help={fieldHelp.industry} />}>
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
          </Field>
          {formData.industry === 'cleaning' && (
            <label className="rights-toggle" style={{ marginBottom: 12 }}>
              <Switch
                checked={!!formData.is_cleaning_supervisor}
                onChange={(checked) => updateField('is_cleaning_supervisor', checked)}
              />
              <HelpLabel text="אחראי ניקיון" help={fieldHelp.cleaningSupervisor} />
            </label>
          )}
          {formData.industry === 'construction' && (
            <label className="rights-toggle" style={{ marginBottom: 12 }}>
              <Switch
                checked={!!formData.is_renovation_worker}
                onChange={(checked) => updateField('is_renovation_worker', checked)}
              />
              <HelpLabel text="עובד שיפוצים" help={fieldHelp.renovationWorker} />
            </label>
          )}
          {formData.industry === 'construction' && formData.is_renovation_worker && (
            <Field label={<HelpLabel text="ימים בשבוע עם ארוחה מהנתבעת" help={fieldHelp.employerMealDays} />}>
              <InputNumber
                value={formData.employer_meal_days ?? null}
                onChange={(v) => updateField('employer_meal_days', v)}
                min={0}
                max={7}
                precision={0}
                style={{ width: '100%' }}
              />
            </Field>
          )}
          {(formData.industry === 'wood' || formData.industry === 'wood_large') && (
            <Field label={<HelpLabel text="גודל המעסיק" help={fieldHelp.woodEmployerSize} />}>
              <Radio.Group
                value={formData.industry}
                onChange={(e) => updateField('industry', e.target.value)}
              >
                <Radio.Button value="wood">עד 20 עובדים</Radio.Button>
                <Radio.Button value="wood_large">מעל 20 עובדים</Radio.Button>
              </Radio.Group>
            </Field>
          )}
          {formData.industry === 'metal' && (
            <Field label={<HelpLabel text="גודל המעסיק" help={fieldHelp.metalEmployerSize} />}>
              <Radio.Group
                value={rsiValue(formData, 'industry', 'employer_size') === 'large' ? 'large' : 'small'}
                onChange={(e) => updateField('right_specific_inputs',
                  withRsi(formData, 'industry', 'employer_size', e.target.value))}
              >
                <Radio.Button value="small">עד 20 עובדים</Radio.Button>
                <Radio.Button value="large">מעל 20 עובדים</Radio.Button>
              </Radio.Group>
            </Field>
          )}
          {asksShiftWork(formData) && (
            <label className="rights-toggle" style={{ marginBottom: 12 }}>
              <Switch
                checked={rsiValue(formData, 'industry', 'shift_work') === true}
                onChange={(checked) => updateField('right_specific_inputs',
                  withRsi(formData, 'industry', 'shift_work', checked))}
              />
              <HelpLabel text="עבד במשמרת שנייה או במשמרת לילה" help={fieldHelp.shiftWork} />
            </label>
          )}
        </Col>
        <Col span={6}>
          <Field
            label={<HelpLabel text="תאריך הגשת תביעה" help={fieldHelp.filingDate} />}
            validateStatus={filingError ? 'error' : undefined}
            help={filingError}
          >
            <DateInput
              value={formData.filing_date || ''}
              onChange={(v) => updateField('filing_date', v || null)}
              style={{ width: '100%' }}
            />
          </Field>
        </Col>
      </Row>
      <Row gutter={16} className="wrap-row">
        <Col span={6}>
          <Field label={<HelpLabel text="סיבת סיום העסקה" help={fieldHelp.terminationReason} />} required>
            <Select
              value={formData.termination_reason ?? undefined}
              placeholder="יש לבחור"
              onChange={(v: TerminationReason) => updateField('termination_reason', v)}
              style={{ width: '100%' }}
            >
              <Select.Option value="fired">פוטר</Select.Option>
              <Select.Option value="resigned_as_fired">התפטר בדין מפוטר</Select.Option>
              <Select.Option value="resigned">התפטר</Select.Option>
              <Select.Option value="other_stop">הפסקת עבודה אחרת</Select.Option>
            </Select>
          </Field>
          {nearYearDismissal(formData) && (
            <label className="rights-toggle" style={{ marginBottom: 12 }}>
              <Switch
                checked={rsiValue(formData, 'near_year_dismissal', 'recreation') !== false}
                onChange={(checked) => updateField('right_specific_inputs',
                  withRsi(formData, 'near_year_dismissal', 'recreation', checked))}
              />
              <HelpLabel text="הבראה לשנה הראשונה" help={fieldHelp.nearYearRecreation} />
            </label>
          )}
        </Col>
        <Col span={6}>
          <Field label={<HelpLabel text="עבודה בחגים" help={fieldHelp.workedOnHolidays} />}>
            <Select
              value={holidayWorkMode(formData)}
              onChange={(mode: HolidayWorkMode) => updateHolidayWork(setHolidayWorkMode(holidayWork, mode))}
              style={{ width: '100%' }}
            >
              <Select.Option value="none">לא עבד</Select.Option>
              <Select.Option value="all">עבד בכל החגים</Select.Option>
              <Select.Option value="some">עבד בחלק מהחגים</Select.Option>
            </Select>
          </Field>
        </Col>
        <Col span={6}>
          <Field label={<HelpLabel text="עבודה בערב חג" help={fieldHelp.holidayEveWork} />}>
            <Select
              value={formData.holiday_eve_work ?? 'as_eve_of_rest'}
              onChange={(v: HolidayEveWork) => updateField('holiday_eve_work', v)}
              style={{ width: '100%' }}
            >
              <Select.Option value="as_eve_of_rest">כמו בערב המנוחה</Select.Option>
              <Select.Option value="regular">לפי הדפוס</Select.Option>
              <Select.Option value="none">לא עבד</Select.Option>
            </Select>
          </Field>
        </Col>
        {pensionWaitingApplies(formData) && (
          <Col span={6}>
            <Field label={<HelpLabel text="מבוטח בפנסיה בתחילת העבודה" help={fieldHelp.insuredAtStart} />}>
              <Switch
                checked={rsiValue(formData, 'pension', 'insured_at_start') === true}
                onChange={(checked) => updateField('right_specific_inputs',
                  withRsi(formData, 'pension', 'insured_at_start', checked))}
              />
            </Field>
          </Col>
        )}
      </Row>
      {holidayWorkMode(formData) === 'some' && (
        <Field group label="החגים שהעובד עבד בהם">
          <HolidayWorkTable work={holidayWork} periods={formData.employment_periods} onChange={updateHolidayWork} />
        </Field>
      )}
    </>
  );
}
