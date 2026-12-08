import { InputNumber, Radio, Switch } from 'antd';
import { HelpLabel } from './Help';
import { fieldHelp } from '../helpTexts';

import { DEFAULT_USED_DAYS_ORDER } from '../utils/vacationUsedDays';
import type { VacationUsedDaysValue } from '../utils/vacationUsedDays';

interface Props {
  value: VacationUsedDaysValue;
  onChange: (next: VacationUsedDaysValue) => void;
  disabled?: boolean;
}

export default function VacationUsedDays({ value, onChange, disabled }: Props) {
  const on = !!value.deduct_used_days;
  return (
    <div className="used-days">
      <div className="used-days-row">
        <Switch
          checked={on}
          disabled={disabled}
          onChange={(checked) => onChange({ ...value, deduct_used_days: checked })}
          aria-label="ניכוי ימי חופשה שנוצלו"
        />
        <HelpLabel text="ניכוי ימי חופשה שנוצלו" help={fieldHelp.vacationUsedDays} />
      </div>
      {on && (
        <div className="used-days-row used-days-fields">
          <InputNumber
            value={value.used_days_total ?? undefined}
            onChange={(v) => onChange({ ...value, used_days_total: v === null ? null : Number(v) })}
            min={0}
            step={0.5}
            disabled={disabled}
            placeholder="מספר ימים"
            addonAfter="ימים"
            style={{ width: 170 }}
          />
          <span className="used-days-order">
            <HelpLabel text="לנכות מ:" help={fieldHelp.vacationUsedDaysOrder} />
            <Radio.Group
              value={value.used_days_order || DEFAULT_USED_DAYS_ORDER}
              disabled={disabled}
              onChange={(e) => onChange({ ...value, used_days_order: e.target.value })}
              optionType="button"
              size="small"
            >
              <Radio.Button value="claim_period_only">שנות התביעה בלבד</Radio.Button>
              <Radio.Button value="oldest_first">כל השנים, מהישנה</Radio.Button>
            </Radio.Group>
          </span>
        </div>
      )}
    </div>
  );
}
