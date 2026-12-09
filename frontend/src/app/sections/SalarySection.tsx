import { Form, InputNumber, Button, Select, Space, Row, Col, Tooltip, Popover, Switch } from 'antd';
import { PlusOutlined, DeleteOutlined, PushpinOutlined } from '@ant-design/icons';
import { getSalaryAmountWarning } from '../helpers';
import type { EditorSectionProps } from '../types';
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
  return (
    <div>
      {formData.salary_tiers.map((tier, index) => (
        <div key={tier.id} className="dynamic-list-item">
          <Row gutter={16} align="middle">
            <Col span={3}>
              <Form.Item
                label="סכום"
                validateStatus={getSalaryAmountWarning(tier) ? 'warning' : undefined}
                help={getSalaryAmountWarning(tier)}
              >
                <InputNumber
                  value={parseFloat(tier.amount) || undefined}
                  onChange={(v) => updateSalaryTier(index, 'amount', String(v || 0))}
                  min={0}
                  style={{ width: '100%' }}
                  placeholder="0"
                />
              </Form.Item>
            </Col>
            <Col span={3}>
              <Form.Item label={<HelpLabel text="סוג שכר" help={fieldHelp.salaryType} />}>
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
              </Form.Item>
            </Col>
            <Col span={3}>
              <Form.Item label={<HelpLabel text="ברוטו / נטו" help={fieldHelp.netOrGross} />}>
                <Select
                  value={tier.net_or_gross}
                  onChange={(v) => updateSalaryTier(index, 'net_or_gross', v)}
                  style={{ width: '100%' }}
                >
                  <Select.Option value="gross">ברוטו</Select.Option>
                  <Select.Option value="net">נטו</Select.Option>
                </Select>
              </Form.Item>
            </Col>
            <Col span={5}>
              <Form.Item label="מתאריך">
                <DateInput
                  value={tier.start}
                  onChange={(v) => updateSalaryTier(index, 'start', v)}
                  style={{ width: '100%' }}
                />
              </Form.Item>
            </Col>
            <Col span={5}>
              <Form.Item label="עד תאריך">
                <DateInput
                  value={tier.end}
                  onChange={(v) => updateSalaryTier(index, 'end', v)}
                  style={{ width: '100%' }}
                />
              </Form.Item>
            </Col>
            <Col span={3} className="field-aside">
              <Popover
                content={renderSnapContent(
                  tier.id,
                  (indices) => snapSalaryTierToMultiple(index, indices),
                  () => snapSalaryTierToAll(index)
                )}
                trigger="click"
                placement="bottomRight"
              >
                <Tooltip title="הצמדה לתקופות העסקה: לחץ כדי להעתיק את תאריכי תקופה אחת או יותר לכאן">
                  <Button
                    type="default"
                    size="small"
                    icon={<PushpinOutlined />}
                  />
                </Tooltip>
              </Popover>
            </Col>
            <Col span={2}>
              <Button
                type="text"
                danger
                icon={<DeleteOutlined />}
                onClick={() => removeSalaryTier(index)}
              />
            </Col>
          </Row>
          {tier.type !== 'hourly' && (
            <Space style={{ marginBottom: 8 }}>
              <Switch
                size="small"
                checked={tier.is_global === true}
                onChange={(checked) => updateSalaryTier(index, 'is_global', checked)}
              />
              <HelpLabel text="שכר גלובלי" help={fieldHelp.globalSalary} />
            </Space>
          )}
        </div>
      ))}
      <Button type="dashed" onClick={addSalaryTier} icon={<PlusOutlined />} block>
        הוסף מדרגת שכר
      </Button>
      {formData.salary_tiers.some((t) => t.type === 'monthly') && (
        <div style={{ marginTop: 16 }}>
          <Space>
            <Switch
              checked={formData.right_toggles.holidays?.include_monthly === true}
              onChange={(checked) => updateRightToggle('holidays', 'include_monthly', checked)}
            />
            <HelpLabel text="לתבוע דמי חגים גם על תקופות בשכר חודשי" help={fieldHelp.monthlyHolidays} />
          </Space>
        </div>
      )}
    </div>
  );
}
