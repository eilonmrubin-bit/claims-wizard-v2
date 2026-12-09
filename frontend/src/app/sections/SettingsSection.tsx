import { Form, Select, Row, Col, Switch } from 'antd';
import type { EditorSectionProps } from '../types';
import DateInput from '../../components/DateInput';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import { setTerminationReasonConfirmed } from '../../hooks/useFormProgress';
import { filingBeforeEndWarning } from '../formValidation';
import type { RestDay, District, TerminationReason } from '../../types';

export type SettingsSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateField'
  | 'updateRightToggle'
>;

export default function SettingsSection({ formData, updateField, updateRightToggle }: SettingsSectionProps) {
  const filingWarning = filingBeforeEndWarning(formData);
  return (
    <>
      <Row gutter={16} className="wrap-row">
        <Col span={6}>
          <Form.Item label={<HelpLabel text="יום מנוחה" help={fieldHelp.restDay} />}>
            <Select
              value={formData.rest_day}
              onChange={(v: RestDay) => updateField('rest_day', v)}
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
              value={formData.industry}
              onChange={(v) => {
                if (v === formData.industry) return;
                updateField('industry', v);
                // Training fund default per industry (training-fund/SKILL.md): on where the
                // industry has a training fund (construction, cleaning); off for general
                // (custom tiers only) and agriculture (regular workers are not eligible)
                const hasTrainingFund = v === 'construction' || v === 'cleaning';
                updateRightToggle('training_fund', 'enabled', hasTrainingFund);
              }}
              style={{ width: '100%' }}
            >
              <Select.Option value="general">כללי</Select.Option>
              <Select.Option value="construction">בנייה</Select.Option>
              <Select.Option value="cleaning">ניקיון</Select.Option>
              <Select.Option value="agriculture">חקלאות</Select.Option>
            </Select>
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item
            label={<HelpLabel text="תאריך הגשת תביעה" help={fieldHelp.filingDate} />}
            validateStatus={filingWarning ? 'warning' : undefined}
            help={filingWarning}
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
          <Form.Item label={<HelpLabel text="העובד עבד בחגים" help={fieldHelp.workedOnHolidays} />}>
            <Switch
              checked={formData.worked_on_holidays !== false}
              onChange={(checked) => updateField('worked_on_holidays', checked)}
            />
          </Form.Item>
        </Col>
        {formData.worked_on_holidays !== false && (
          <Col span={6}>
            <Form.Item label={<HelpLabel text="דמי חגים גם על חג שעבד בו" help={fieldHelp.holidayPayWhenWorked} />}>
              <Switch
                checked={formData.right_toggles.holidays?.pay_when_worked !== false}
                onChange={(checked) => updateRightToggle('holidays', 'pay_when_worked', checked)}
              />
            </Form.Item>
          </Col>
        )}
      </Row>
    </>
  );
}
