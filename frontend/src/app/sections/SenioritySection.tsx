import { Form, InputNumber, Select, Radio, Space } from 'antd';
import { formatMonthsDisplay } from '../helpers';
import type { SeniorityUnit, EditorSectionProps } from '../types';
import { HelpLabel } from '../../components/Help';
import { RecTag } from '../../components/RecommendedMark';
import { fieldHelp } from '../../helpTexts';
import type { SeniorityMethod } from '../../types';

export type SenioritySectionProps = Pick<EditorSectionProps, 'formData' | 'updateField'>;

/**
 * Seniority amount, stored in months. The unit only changes how the value is shown and
 * entered: switching it never changes the stored months (18 months = 1.5 years).
 */
function SeniorityAmount({ months, unit, onMonths, onUnit }: {
  /** undefined = not answered yet (shown empty) */
  months: number | undefined;
  unit: SeniorityUnit;
  onMonths: (months: number) => void;
  onUnit: (unit: SeniorityUnit) => void;
}) {
  const inYears = unit === 'years';
  return (
    <Space>
      <InputNumber
        value={months === undefined ? 0 : inYears ? Math.round((months / 12) * 100) / 100 : months}
        className={months === undefined ? 'rec-pending' : undefined}
        // The 0 shown is the default: leaving the field after visiting it confirms it
        onBlur={() => { if (months === undefined) onMonths(0); }}
        onChange={(v) => {
          const value = v || 0;
          onMonths(inYears ? Math.round(value * 12) : Math.round(value));
        }}
        min={0}
        max={inYears ? 50 : 600}
        precision={inYears ? undefined : 0}
        step={inYears ? 0.5 : 1}
        style={{ width: 100 }}
      />
      <Select value={unit} onChange={onUnit} style={{ width: 100 }}>
        <Select.Option value="months">חודשים</Select.Option>
        <Select.Option value="years">שנים</Select.Option>
      </Select>
      {!inYears && months !== undefined && months >= 12 && (
        <span style={{ color: 'var(--c-text-2)' }}>= {formatMonthsDisplay(months)}</span>
      )}
    </Space>
  );
}

export default function SenioritySection({ formData, updateField }: SenioritySectionProps) {
  const seniority = formData.seniority_input;
  const update = (patch: Partial<typeof seniority>) => updateField('seniority_input', { ...seniority, ...patch });
  return (
    <div>
      <Form.Item label={<HelpLabel text="שיטת חישוב ותק" help={fieldHelp.seniorityMethod} />}>
        <Radio.Group
          value={seniority.method}
          onChange={(e) => update({ method: e.target.value as SeniorityMethod })}
        >
          <Space direction="vertical">
            <Radio value="prior_plus_pattern">
              ותק קודם + חישוב מדפוס העבודה
            </Radio>
            <Radio value="total_plus_pattern">
              סה״כ ותק ענפי + חישוב מדפוס העבודה
            </Radio>
          </Space>
        </Radio.Group>
      </Form.Item>

      {seniority.method === 'prior_plus_pattern' && (
        <Form.Item label={<><span className="rec-text">ותק קודם בענף (לפני הנתבע)</span><RecTag field="industry_seniority" formData={formData} /></>}>
          <SeniorityAmount
            months={seniority.prior_months ?? undefined}
            unit={seniority.prior_unit ?? 'months'}
            onMonths={(m) => update({ prior_months: m })}
            onUnit={(u) => update({ prior_unit: u })}
          />
        </Form.Item>
      )}

      {seniority.method === 'total_plus_pattern' && (
        <Form.Item label={"סה״כ ותק ענפי (כולל כל המעסיקים בענף)"}>
          <SeniorityAmount
            months={seniority.total_industry_months ?? undefined}
            unit={seniority.total_unit ?? 'months'}
            onMonths={(m) => update({ total_industry_months: m })}
            onUnit={(u) => update({ total_unit: u })}
          />
        </Form.Item>
      )}
    </div>
  );
}
