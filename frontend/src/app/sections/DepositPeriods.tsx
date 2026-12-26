import { useState } from 'react';
import { Button, Checkbox, Col, Row } from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import Field from '../../components/Field';
import DateInput from '../../components/DateInput';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import { DeleteItemButton } from './listItemControls';
import SnapButton from './SnapButton';
import { spanOf } from '../snapDates';
import { displayIso } from '../formValidation';
import { pensionAge, pensionAgeDate, type DepositPeriod } from '../depositDates';
import type { SSOTInput } from '../../types';

/** The periods in which severance contributions were deposited (severance/SKILL.md §Section 14 by Deposit Periods). */
export default function DepositPeriods({ formData, periods, onChange }: {
  formData: SSOTInput;
  periods: DepositPeriod[];
  onChange: (next: DepositPeriod[]) => void;
}) {
  const [open, setOpen] = useState(false);
  const shown = open || periods.length > 0;
  const setOne = (i: number, patch: Partial<DepositPeriod>) =>
    onChange(periods.map((p, k) => (k === i ? { ...p, ...patch } : p)));
  const age = pensionAge(formData);
  const ageDate = pensionAgeDate(formData);
  const allPeriods = formData.employment_periods.filter((p) => p.start && p.end).map((p) => p.id);
  /** Takes the dates of the employment periods and follows them. No ids = detach, and keep the dates */
  const snap = (i: number, ids: string[]) => {
    const span = spanOf(ids, formData.employment_periods);
    if (!span) setOne(i, { snap_ids: undefined, from_age: undefined });
    else setOne(i, periods[i].from_age ? { end: span.end, snap_ids: ids } : { ...span, snap_ids: ids });
  };
  /** The start follows the birthday; an end not entered yet follows the end of the work */
  const setFromAge = (i: number, on: boolean) => {
    const span = spanOf(allPeriods, formData.employment_periods);
    if (!on) setOne(i, { from_age: undefined });
    else setOne(i, { start: ageDate ?? '', from_age: true, ...(periods[i].end || !span ? {} : { end: span.end, snap_ids: allPeriods }) });
  };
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
                  <SnapButton formData={formData} item={{ ...p, id: String(i) }} onSnap={(ids) => snap(i, ids)} />
                </Field>
              </Col>
              {(ageDate || p.from_age) && (
                <Col>
                  <Field label=" ">
                    <Checkbox checked={!!p.from_age} onChange={(e) => setFromAge(i, e.target.checked)}>
                      הפקדות החל מגיל {age}{ageDate ? ` (${displayIso(ageDate)})` : ''}
                    </Checkbox>
                  </Field>
                </Col>
              )}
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
