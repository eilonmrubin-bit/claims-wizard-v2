import { useState } from 'react';
import { Button, Checkbox, Col, Row } from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import Field from '../../components/Field';
import DateInput from '../../components/DateInput';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import { DeleteItemButton } from './listItemControls';

export interface DepositPeriod {
  start: string;
  end: string;
}

/** The periods in which severance contributions were deposited (severance/SKILL.md §Section 14 by Deposit Periods). */
export default function DepositPeriods({ periods, onChange }: {
  periods: DepositPeriod[];
  onChange: (next: DepositPeriod[]) => void;
}) {
  const [open, setOpen] = useState(false);
  const shown = open || periods.length > 0;
  const setOne = (i: number, patch: Partial<DepositPeriod>) =>
    onChange(periods.map((p, k) => (k === i ? { ...p, ...patch } : p)));
  const add = () => onChange([...periods, { start: '', end: '' }]);

  return (
    <div className="defendant-periods">
      <Checkbox
        checked={shown}
        onChange={(e) => {
          setOpen(e.target.checked);
          if (!e.target.checked) onChange([]);
          else if (!periods.length) add();
        }}
      >
        <HelpLabel text="הפקדות לפיצויים רק בחלק מתקופת העבודה" help={fieldHelp.depositPeriods} />
      </Checkbox>
      {shown && (
        <>
          {periods.map((p, i) => (
            <Row key={i} gutter={16} className="wrap-row" align="bottom">
              <Col>
                <Field label="הופקד מיום">
                  <DateInput value={p.start} onChange={(v) => setOne(i, { start: v })} />
                </Field>
              </Col>
              <Col>
                <Field label="עד יום">
                  <DateInput value={p.end} onChange={(v) => setOne(i, { end: v })} />
                </Field>
              </Col>
              <Col>
                <Field label=" ">
                  <DeleteItemButton
                    onDelete={() => onChange(periods.filter((_, k) => k !== i))}
                    confirm={!!(p.start || p.end)}
                    ariaLabel={`מחיקת תקופת הפקדה ${i + 1}`}
                  />
                </Field>
              </Col>
            </Row>
          ))}
          <Button icon={<PlusOutlined />} onClick={add}>הוסף תקופת הפקדה</Button>
        </>
      )}
    </div>
  );
}
