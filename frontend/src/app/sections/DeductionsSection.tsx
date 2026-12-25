import { Fragment } from 'react';
import { InputNumber, Row, Col, Divider } from 'antd';
import Field from '../../components/Field';
import type { EditorSectionProps } from '../types';
import DepositPeriods, { type DepositPeriod } from './DepositPeriods';
import { rsiValue, withRsi } from './conditionFields';
import VacationUsedDays from '../../components/VacationUsedDays';
import { readUsedDays } from '../../utils/vacationUsedDays';
import { SENIORITY_BONUS_INDUSTRIES, industryAllowances } from '../seniorityBonus';

export type DeductionsSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateField'
  | 'updateDeduction'
  | 'updateVacationUsedDays'
>;

// A deduction field is shown only while its right is claimed (switch on)
const DEDUCTION_FIELDS: { right: string; label: string }[] = [
  { right: 'overtime', label: 'שעות נוספות ששולמו' },
  { right: 'holidays', label: 'דמי חגים ששולמו' },
  { right: 'severance', label: 'פיצויים ששולמו' },
  { right: 'pension', label: 'פנסיה ששולמה' },
  { right: 'training_fund', label: 'קרן השתלמות ששולמה' },
  { right: 'vacation', label: 'חופשה ששולמה' },
  { right: 'recreation', label: 'הבראה ששולמה' },
  { right: 'travel', label: 'נסיעות ששולמו' },
  { right: 'meal_allowance', label: 'אש״ל ששולם' },
  { right: 'daily_meals', label: 'אש״ל ליום עבודה ששולם' },
  { right: 'travel_time', label: 'זמן נסיעה ששולם' },
  { right: 'shift_supplement', label: 'תוספת משמרות ששולמה' },
  { right: 'seniority_bonus', label: 'תוספת ותק ששולמה' },
  { right: 'annual_grant', label: 'מענק שנתי ששולם' },
  { right: 'meal_money', label: 'דמי כלכלה ששולמו' },
  { right: 'family_allowance', label: 'תוספת משפחה ששולמה' },
];
const ALLOWANCE_RIGHTS = ['daily_meals', 'travel_time', 'shift_supplement', 'annual_grant', 'meal_money', 'family_allowance'];

/** Resigned or another stop: only the order's contributions are claimed, and they lapse month by month */
const ORDER_ONLY = ['resigned', 'other_stop'];
/** The whole employment counts only here: a dismissed worker's severance does not lapse month by month */
const WHOLE_PERIOD = 'severance';

export default function DeductionsSection({ formData, updateField, updateDeduction, updateVacationUsedDays }: DeductionsSectionProps) {
  const fields = DEDUCTION_FIELDS
    .filter(f => formData.right_toggles[f.right]?.enabled !== false)
    .filter(f => f.right !== 'meal_allowance' || formData.industry === 'construction')
    .filter(f => f.right !== 'seniority_bonus' || SENIORITY_BONUS_INDUSTRIES.includes(formData.industry))
    .filter(f => !ALLOWANCE_RIGHTS.includes(f.right)
      || industryAllowances(formData).some(a => a.right === f.right));
  const groups = [
    { title: 'סכומים ששולמו בתקופה שלא התיישנה', fields: fields.filter(f => f.right !== WHOLE_PERIOD) },
    {
      title: ORDER_ONLY.includes(formData.termination_reason ?? '')
        ? 'הפקדות לפיצויים בתקופה שלא התיישנה' : 'פיצויים בכל תקופת העבודה',
      fields: fields.filter(f => f.right === WHOLE_PERIOD),
    },
  ].filter(g => g.fields.length > 0);
  return (
    <Row gutter={16} className="wrap-row">
      {groups.map(g => (
        <Fragment key={g.title}>
          <Col span={24}><Divider titlePlacement="start">{g.title}</Divider></Col>
          {g.fields.map(f => (
            <Col span={8} key={f.right}>
              <Field label={f.label}>
                <InputNumber
                  value={parseFloat(formData.deductions_input[f.right]) || null}
                  onChange={(v) => updateDeduction(f.right, String(v || 0))}
                  min={0}
                  style={{ width: '100%' }}
                  placeholder="סכום בש״ח"
                  addonAfter="₪"
                />
              </Field>
            </Col>
          ))}
          {g.fields.some(f => f.right === WHOLE_PERIOD) && !ORDER_ONLY.includes(formData.termination_reason ?? '') && (
            <Col span={24}>
              <DepositPeriods
                periods={(rsiValue(formData, 'severance', 'deposit_periods') as DepositPeriod[] | undefined) ?? []}
                onChange={(next) => updateField('right_specific_inputs',
                  withRsi(formData, 'severance', 'deposit_periods', next))}
              />
            </Col>
          )}
        </Fragment>
      ))}
      {formData.right_toggles.vacation?.enabled !== false && (
        <Col span={24}>
          <VacationUsedDays
            value={readUsedDays(formData.right_specific_inputs)}
            onChange={updateVacationUsedDays}
          />
        </Col>
      )}
    </Row>
  );
}
