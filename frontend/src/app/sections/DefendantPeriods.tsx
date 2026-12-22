import { useState } from 'react';
import { Button, Checkbox, Col, Row } from 'antd';
import Field from '../../components/Field';
import { PlusOutlined } from '@ant-design/icons';
import DateInput from '../../components/DateInput';
import { DeleteItemButton } from './listItemControls';
import type { DefendantPeriod, DefendantDetails } from '../../types';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';

/** "Different employers in different periods": date ranges with the defendants of each (user, 15.12.2026). */
export default function DefendantPeriods({
  all, periods, onChange,
}: {
  all: DefendantDetails[];
  periods: DefendantPeriod[];
  onChange: (next: DefendantPeriod[]) => void;
}) {
  const [open, setOpen] = useState(periods.length > 0);
  const shown = open || periods.length > 0;
  const options = all.map((d, i) => ({
    value: i,
    label: `${i + 1}. ${(d.name || '').trim() || 'ללא שם'}`,
  }));
  const setOne = (i: number, patch: Partial<DefendantPeriod>) =>
    onChange(periods.map((p, k) => (k === i ? { ...p, ...patch } : p)));
  const add = () => onChange([...periods, { start: '', end: '', defendants: [] }]);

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
        <HelpLabel text="מעסיקים שונים בתקופות שונות" help={fieldHelp.defendantPeriods} />
      </Checkbox>
      {shown && (
        <>
          {periods.map((p, i) => (
            <Row key={i} gutter={16} className="wrap-row" align="bottom">
              <Col>
                <Field label="מיום">
                  <DateInput value={p.start} onChange={(v) => setOne(i, { start: v })} />
                </Field>
              </Col>
              <Col>
                <Field label="עד יום">
                  <DateInput value={p.end} onChange={(v) => setOne(i, { end: v })} />
                </Field>
              </Col>
              <Col flex="auto">
                <Field label="הנתבעים בתקופה זו">
                  <Checkbox.Group
                    value={p.defendants}
                    options={options}
                    onChange={(v) => setOne(i, { defendants: (v as number[]).slice().sort((a, b) => a - b) })}
                  />
                </Field>
              </Col>
              <Col>
                <Field label=" ">
                  <DeleteItemButton
                    onDelete={() => onChange(periods.filter((_, k) => k !== i))}
                    confirm={!!(p.start || p.end || p.defendants.length)}
                    ariaLabel={`מחיקת תקופה ${i + 1}`}
                  />
                </Field>
              </Col>
            </Row>
          ))}
          <Button icon={<PlusOutlined />} onClick={add}>הוסף תקופה</Button>
        </>
      )}
    </div>
  );
}
