import { Form, InputNumber, Row, Col } from 'antd';
import type { EditorSectionProps } from '../types';
import VacationUsedDays from '../../components/VacationUsedDays';
import { readUsedDays } from '../../utils/vacationUsedDays';

export type DeductionsSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateDeduction'
  | 'updateVacationUsedDays'
>;

export default function DeductionsSection({ formData, updateDeduction, updateVacationUsedDays }: DeductionsSectionProps) {
  return (
    <Row gutter={16} className="wrap-row">
      {formData.right_toggles.overtime?.enabled !== false && (
        <Col span={8}>
          <Form.Item label="שעות נוספות ששולמו">
            <InputNumber
              value={parseFloat(formData.deductions_input.overtime) || undefined}
              onChange={(v) => updateDeduction('overtime', String(v || 0))}
              min={0}
              style={{ width: '100%' }}
              placeholder="סכום בש״ח"
              addonAfter="₪"
            />
          </Form.Item>
        </Col>
      )}
      {formData.right_toggles.holidays?.enabled !== false && (
        <Col span={8}>
          <Form.Item label="דמי חגים ששולמו">
            <InputNumber
              value={parseFloat(formData.deductions_input.holidays) || undefined}
              onChange={(v) => updateDeduction('holidays', String(v || 0))}
              min={0}
              style={{ width: '100%' }}
              placeholder="סכום בש״ח"
              addonAfter="₪"
            />
          </Form.Item>
        </Col>
      )}
      {formData.right_toggles.severance?.enabled !== false && (
        <Col span={8}>
          <Form.Item label="פיצויים ששולמו">
            <InputNumber
              value={parseFloat(formData.deductions_input.severance) || undefined}
              onChange={(v) => updateDeduction('severance', String(v || 0))}
              min={0}
              style={{ width: '100%' }}
              placeholder="סכום בש״ח"
              addonAfter="₪"
            />
          </Form.Item>
        </Col>
      )}
      {formData.right_toggles.pension?.enabled !== false && (
        <Col span={8}>
          <Form.Item label="פנסיה ששולמה">
            <InputNumber
              value={parseFloat(formData.deductions_input.pension) || undefined}
              onChange={(v) => updateDeduction('pension', String(v || 0))}
              min={0}
              style={{ width: '100%' }}
              placeholder="סכום בש״ח"
              addonAfter="₪"
            />
          </Form.Item>
        </Col>
      )}
      {formData.right_toggles.training_fund?.enabled !== false && (
        <Col span={8}>
          <Form.Item label="קרן השתלמות ששולמה">
            <InputNumber
              value={parseFloat(formData.deductions_input.training_fund) || undefined}
              onChange={(v) => updateDeduction('training_fund', String(v || 0))}
              min={0}
              style={{ width: '100%' }}
              placeholder="סכום בש״ח"
              addonAfter="₪"
            />
          </Form.Item>
        </Col>
      )}
      {formData.right_toggles.vacation?.enabled !== false && (
        <Col span={8}>
          <Form.Item label="חופשה ששולמה">
            <InputNumber
              value={parseFloat(formData.deductions_input.vacation) || undefined}
              onChange={(v) => updateDeduction('vacation', String(v || 0))}
              min={0}
              style={{ width: '100%' }}
              placeholder="סכום בש״ח"
              addonAfter="₪"
            />
          </Form.Item>
        </Col>
      )}
      {formData.right_toggles.recreation?.enabled !== false && (
        <Col span={8}>
          <Form.Item label="הבראה ששולמה">
            <InputNumber
              value={parseFloat(formData.deductions_input.recreation) || undefined}
              onChange={(v) => updateDeduction('recreation', String(v || 0))}
              min={0}
              style={{ width: '100%' }}
              placeholder="סכום בש״ח"
              addonAfter="₪"
            />
          </Form.Item>
        </Col>
      )}
      <Col span={8}>
        <Form.Item label="נסיעות ששולמו">
          <InputNumber
            value={parseFloat(formData.deductions_input.travel) || undefined}
            onChange={(v) => updateDeduction('travel', String(v || 0))}
            min={0}
            style={{ width: '100%' }}
            placeholder="סכום בש״ח"
            addonAfter="₪"
          />
        </Form.Item>
      </Col>
      {formData.industry === 'construction' && formData.right_toggles.meal_allowance?.enabled !== false && (
        <Col span={8}>
          <Form.Item label="אש״ל ששולם">
            <InputNumber
              value={parseFloat(formData.deductions_input.meal_allowance) || undefined}
              onChange={(v) => updateDeduction('meal_allowance', String(v || 0))}
              min={0}
              style={{ width: '100%' }}
              placeholder="סכום בש״ח"
              addonAfter="₪"
            />
          </Form.Item>
        </Col>
      )}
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
