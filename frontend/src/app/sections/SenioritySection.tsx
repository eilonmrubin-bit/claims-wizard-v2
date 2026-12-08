import { Form, InputNumber, Select, Radio, Space } from 'antd';
import { formatMonthsDisplay } from '../helpers';
import type { SeniorityUnit, EditorSectionProps } from '../types';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import type { SeniorityMethod } from '../../types';

export type SenioritySectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateField'
  | 'priorSeniorityUnit'
  | 'setPriorSeniorityUnit'
  | 'totalSeniorityUnit'
  | 'setTotalSeniorityUnit'
>;

export default function SenioritySection({
  formData,
  updateField,
  priorSeniorityUnit,
  setPriorSeniorityUnit,
  totalSeniorityUnit,
  setTotalSeniorityUnit,
}: SenioritySectionProps) {
  return (
    <div>
      <Form.Item label={<HelpLabel text="שיטת חישוב ותק" help={fieldHelp.seniorityMethod} />}>
        <Radio.Group
          value={formData.seniority_input.method}
          onChange={(e) =>
            updateField('seniority_input', {
              ...formData.seniority_input,
              method: e.target.value as SeniorityMethod,
            })
          }
        >
          <Space direction="vertical">
            <Radio value="prior_plus_pattern">
              ותק קודם + חישוב מדפוס העבודה
            </Radio>
            <Radio value="total_plus_pattern">
              סה״כ ותק ענפי + חישוב מדפוס העבודה
            </Radio>
            <Radio value="matash_pdf" disabled>חילוץ מקובץ מת״ש (בקרוב)</Radio>
          </Space>
        </Radio.Group>
      </Form.Item>

      {formData.seniority_input.method === 'prior_plus_pattern' && (
        <Form.Item label="ותק קודם בענף (לפני הנתבע)">
          <Space>
            <InputNumber
              value={
                priorSeniorityUnit === 'years'
                  ? (formData.seniority_input.prior_months || 0) / 12
                  : formData.seniority_input.prior_months || 0
              }
              onChange={(v) => {
                const value = v || 0;
                updateField('seniority_input', {
                  ...formData.seniority_input,
                  prior_months: priorSeniorityUnit === 'years' ? value * 12 : value,
                });
              }}
              min={0}
              max={priorSeniorityUnit === 'years' ? 50 : 600}
              precision={0}
              style={{ width: 100 }}
            />
            <Select
              value={priorSeniorityUnit}
              onChange={(unit: SeniorityUnit) => {
                const currentMonths = formData.seniority_input.prior_months || 0;
                setPriorSeniorityUnit(unit);
                if (unit === 'years') {
                  // Round to nearest year when switching
                  const years = Math.round(currentMonths / 12);
                  updateField('seniority_input', {
                    ...formData.seniority_input,
                    prior_months: years * 12,
                  });
                }
              }}
              style={{ width: 100 }}
            >
              <Select.Option value="months">חודשים</Select.Option>
              <Select.Option value="years">שנים</Select.Option>
            </Select>
            {priorSeniorityUnit === 'months' && (formData.seniority_input.prior_months || 0) >= 12 && (
              <span style={{ color: 'var(--c-text-2)' }}>
                = {formatMonthsDisplay(formData.seniority_input.prior_months || 0)}
              </span>
            )}
          </Space>
        </Form.Item>
      )}

      {formData.seniority_input.method === 'total_plus_pattern' && (
        <Form.Item label="סה״כ ותק ענפי (כולל כל המעסיקים בענף)">
          <Space>
            <InputNumber
              value={
                totalSeniorityUnit === 'years'
                  ? (formData.seniority_input.total_industry_months || 0) / 12
                  : formData.seniority_input.total_industry_months || 0
              }
              onChange={(v) => {
                const value = v || 0;
                updateField('seniority_input', {
                  ...formData.seniority_input,
                  total_industry_months: totalSeniorityUnit === 'years' ? value * 12 : value,
                });
              }}
              min={0}
              max={totalSeniorityUnit === 'years' ? 50 : 600}
              precision={0}
              style={{ width: 100 }}
            />
            <Select
              value={totalSeniorityUnit}
              onChange={(unit: SeniorityUnit) => {
                const currentMonths = formData.seniority_input.total_industry_months || 0;
                setTotalSeniorityUnit(unit);
                if (unit === 'years') {
                  const years = Math.round(currentMonths / 12);
                  updateField('seniority_input', {
                    ...formData.seniority_input,
                    total_industry_months: years * 12,
                  });
                }
              }}
              style={{ width: 100 }}
            >
              <Select.Option value="months">חודשים</Select.Option>
              <Select.Option value="years">שנים</Select.Option>
            </Select>
            {totalSeniorityUnit === 'months' && (formData.seniority_input.total_industry_months || 0) >= 12 && (
              <span style={{ color: 'var(--c-text-2)' }}>
                = {formatMonthsDisplay(formData.seniority_input.total_industry_months || 0)}
              </span>
            )}
          </Space>
        </Form.Item>
      )}
    </div>
  );
}
