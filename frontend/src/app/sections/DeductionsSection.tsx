import { InputNumber, Row, Col } from 'antd';
import Field from '../../components/Field';
import type { EditorSectionProps } from '../types';
import VacationUsedDays from '../../components/VacationUsedDays';
import { readUsedDays } from '../../utils/vacationUsedDays';
import { SENIORITY_BONUS_INDUSTRIES, industryAllowances } from '../seniorityBonus';

export type DeductionsSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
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
  { right: 'seniority_bonus', label: 'תוספת ותק ששולמה' },
  { right: 'annual_grant', label: 'מענק שנתי ששולם' },
  { right: 'meal_money', label: 'דמי כלכלה ששולמו' },
  { right: 'family_allowance', label: 'תוספת משפחה ששולמה' },
];
const ALLOWANCE_RIGHTS = ['daily_meals', 'annual_grant', 'meal_money', 'family_allowance'];

export default function DeductionsSection({ formData, updateDeduction, updateVacationUsedDays }: DeductionsSectionProps) {
  return (
    <Row gutter={16} className="wrap-row">
      {DEDUCTION_FIELDS
        .filter(f => formData.right_toggles[f.right]?.enabled !== false)
        .filter(f => f.right !== 'meal_allowance' || formData.industry === 'construction')
        .filter(f => f.right !== 'seniority_bonus' || SENIORITY_BONUS_INDUSTRIES.includes(formData.industry))
        .filter(f => !ALLOWANCE_RIGHTS.includes(f.right)
          || industryAllowances(formData).some(a => a.right === f.right))
        .map(f => (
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
