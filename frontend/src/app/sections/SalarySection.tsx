import { Alert, InputNumber, Button, Select, Space, Row, Col, Tooltip, Popover, Switch } from 'antd';
import Field from '../../components/Field';
import { PlusOutlined, PushpinOutlined } from '@ant-design/icons';
import { getSalaryAmountWarning } from '../helpers';
import type { EditorSectionProps } from '../types';
import { DeleteItemButton } from './listItemControls';
import { useClickGuard } from '../useClickGuard';
import { endBeforeStartError, parseDecimal, salaryAmountInvalid } from '../formValidation';
import DateInput from '../../components/DateInput';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';

export type SalarySectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'snapSalaryTierToMultiple'
  | 'snapSalaryTierToAll'
  | 'renderSnapContent'
  | 'addSalaryTier'
  | 'updateSalaryTier'
  | 'removeSalaryTier'
  | 'updateRightToggle'
>;

export default function SalarySection({
  formData,
  snapSalaryTierToMultiple,
  snapSalaryTierToAll,
  renderSnapContent,
  addSalaryTier,
  updateSalaryTier,
  removeSalaryTier,
  updateRightToggle,
}: SalarySectionProps) {
  const addGuarded = useClickGuard(addSalaryTier);
  return (
    <div>
      {formData.salary_tiers.map((tier, index) => {
        const amountError = salaryAmountInvalid(tier.amount);
        const amountNote = amountError ?? getSalaryAmountWarning(tier);
        const rangeError = endBeforeStartError(tier.start, tier.end);
        return (
        <div key={tier.id} className="dynamic-list-item">
          <div className="list-item-title">מדרגת שכר {index + 1}</div>
          <Row gutter={16} align="middle" className="fields-row">
            <Col className="fc-main" span={3}>
              <Field
                label="סכום"
                required
                validateStatus={amountError ? 'error' : amountNote ? 'warning' : undefined}
              >
                <InputNumber
                  value={parseFloat(tier.amount) || null}
                  onChange={(v) => updateSalaryTier(index, 'amount', typeof v === 'number' ? String(v) : '0')}
                  parser={parseDecimal}
                  controls={false}
                  style={{ width: '100%' }}
                  placeholder="0"
                />
              </Field>
            </Col>
            <Col className="fc-main" span={3}>
              <Field label={<HelpLabel text="סוג שכר" help={fieldHelp.salaryType} />}>
                <Select
                  value={tier.type}
                  onChange={(v) => updateSalaryTier(index, 'type', v)}
                  style={{ width: '100%' }}
                >
                  <Select.Option value="hourly">שעתי</Select.Option>
                  <Select.Option value="daily">יומי</Select.Option>
                  <Select.Option value="monthly">חודשי</Select.Option>
                  <Select.Option value="per_shift">למשמרת</Select.Option>
                </Select>
              </Field>
            </Col>
            <Col className="fc-main" span={3}>
              <Field label={<HelpLabel text="ברוטו / נטו" help={fieldHelp.netOrGross} />}>
                <Select
                  value={tier.net_or_gross}
                  onChange={(v) => updateSalaryTier(index, 'net_or_gross', v)}
                  style={{ width: '100%' }}
                >
                  <Select.Option value="gross">ברוטו</Select.Option>
                  <Select.Option value="net">נטו</Select.Option>
                </Select>
              </Field>
            </Col>
            <Col className="fc-date" span={5}>
              <Field label="תאריך התחלה" required>
                <DateInput
                  value={tier.start}
                  onChange={(v) => updateSalaryTier(index, 'start', v)}
                  style={{ width: '100%' }}
                />
              </Field>
            </Col>
            <Col className="fc-date" span={5}>
              <Field label="תאריך סיום" required validateStatus={rangeError ? 'error' : undefined} help={rangeError}>
                <DateInput
                  value={tier.end}
                  onChange={(v) => updateSalaryTier(index, 'end', v)}
                  style={{ width: '100%' }}
                />
              </Field>
            </Col>
            <Col span={3} className="field-aside fc-tool">
              <Popover
                content={renderSnapContent(
                  tier.id,
                  (indices) => snapSalaryTierToMultiple(index, indices),
                  () => snapSalaryTierToAll(index)
                )}
                trigger="click"
                placement="bottomRight"
              >
                <Tooltip title="לחיצה מעתיקה לכאן את התאריכים של תקופת העסקה אחת או יותר.">
                  <Button
                    type="default"
                    size="small"
                    icon={<PushpinOutlined />} aria-label="העתקת תאריכים מתקופת העסקה"
                  />
                </Tooltip>
              </Popover>
            </Col>
            <Col span={2} className="fc-tool">
              <DeleteItemButton
                onDelete={() => removeSalaryTier(index)}
                confirm={!!(tier.start || tier.end || Number(tier.amount))}
                ariaLabel={`מחיקת מדרגה ${index + 1}`}
              />
            </Col>
          </Row>
          {/* Under the whole row: the amount's own column is too narrow for a sentence */}
          {amountNote && (
            <div role="alert" className="row-note" style={{ color: amountError ? 'var(--c-danger)' : 'var(--c-warn)' }}>
              סכום: {amountNote}
            </div>
          )}
          {tier.type !== 'hourly' && (
            <Space style={{ marginBottom: 8 }} wrap size={24}>
              <label className="inline-switch">
                <Switch
                  size="small"
                  checked={tier.type === 'monthly' ? tier.is_global !== false : tier.is_global === true}
                  onChange={(checked) => updateSalaryTier(index, 'is_global', checked)}
                />
                <HelpLabel text="שכר גלובלי" help={fieldHelp.globalSalary} />
              </label>
              {(tier.type === 'daily' || tier.type === 'per_shift') && (
                <Space>
                  <HelpLabel text="שעות ליום לחישוב שכר שעתי" help={fieldHelp.dayHoursBasis} />
                  <Select
                    size="small"
                    value={tier.day_hours_basis === 'average' ? 'average' : 'regular'}
                    onChange={(v) => updateSalaryTier(index, 'day_hours_basis', v)}
                    style={{ minWidth: 150 }}
                    aria-label="שעות ליום לחישוב שכר שעתי"
                  >
                    <Select.Option value="regular">יום עבודה מלא</Select.Option>
                    <Select.Option value="average">ממוצע הדפוס</Select.Option>
                  </Select>
                </Space>
              )}
              {tier.type === 'monthly' && (
                <label className="inline-switch">
                  <Switch
                    size="small"
                    checked={tier.absence_deduction === true}
                    onChange={(checked) => updateSalaryTier(index, 'absence_deduction', checked)}
                  />
                  <HelpLabel text="ניכוי על ימי היעדרות" help={fieldHelp.absenceDeduction} />
                </label>
              )}
              {tier.type === 'monthly' && tier.absence_deduction === true && (
                <Space>
                  <HelpLabel text="השכר החודשי מחולק ב-" help={fieldHelp.absenceDivisorDays} />
                  <InputNumber
                    size="small"
                    min={1}
                    max={31}
                    controls={false}
                    value={parseFloat(tier.absence_divisor_days ?? '') || null}
                    onChange={(v) => updateSalaryTier(index, 'absence_divisor_days', typeof v === 'number' ? String(v) : undefined)}
                    status={parseFloat(tier.absence_divisor_days ?? '') > 0 ? undefined : 'error'}
                    style={{ width: 64 }}
                    aria-label="השכר החודשי מחולק ב- ימים"
                  />
                  <span>ימים</span>
                </Space>
              )}
            </Space>
          )}
        </div>
        );
      })}
      <Button type="dashed" onClick={() => addGuarded()} icon={<PlusOutlined />} block>
        הוסף מדרגת שכר
      </Button>
      {formData.salary_tiers.some((t) => t.type === 'monthly') && (
        <div style={{ marginTop: 16 }}>
          <label className="inline-switch">
            <Switch
              checked={formData.right_toggles.holidays?.include_monthly === true}
              onChange={(checked) => updateRightToggle('holidays', 'include_monthly', checked)}
            />
            <HelpLabel text="לתבוע דמי חגים גם על תקופות בשכר חודשי" help={fieldHelp.monthlyHolidays} />
          </label>
          {formData.right_toggles.holidays?.include_monthly === true
            && formData.salary_tiers.some((t) => t.type === 'monthly' && !t.absence_deduction) && (
            <Alert
              type="warning"
              showIcon
              style={{ marginTop: 8 }}
              message="בשכר חודשי אפשר לתבוע רק ימי חג שנוכו מהשכר. אם השכר לא נוכה, דמי החגים כבר כלולים בו."
            />
          )}
        </div>
      )}
    </div>
  );
}
