/** Entering one answer of the questionnaire, by the kind of the question (questionnaire_format.json) */
import { useState } from 'react';
import { Button, Input, InputNumber, Select } from 'antd';
import type { AnswerInputSpec } from '../../components/questionnaireInbox';

const DAYS = ['ראשון', 'שני', 'שלישי', 'רביעי', 'חמישי', 'שישי', 'שבת'];
type Value = string | number | boolean | number[] | null;

export default function AnswerInput({ spec, label, onEnter }: {
  spec: AnswerInputSpec;
  /** The question, for screen readers */
  label: string;
  onEnter: (value: Value) => Promise<void>;
}) {
  const [value, setValue] = useState<Value>(null);
  const [busy, setBusy] = useState(false);
  const empty = value === null || value === '' || (Array.isArray(value) && !value.length);
  const enter = async () => {
    if (empty || busy) return;
    setBusy(true);
    try { await onEnter(value); } finally { setBusy(false); }
  };
  const common = { 'aria-label': label, className: 'q-answer-field' };

  let field;
  switch (spec.type) {
    case 'number':
      field = <InputNumber {...common} min={0} controls={false} value={value as number | null} onChange={setValue} onPressEnter={enter} />;
      break;
    case 'yesno':
      field = <Select {...common} placeholder="בחירה" value={value as boolean | null} onChange={setValue}
        options={[{ value: true, label: 'כן' }, { value: false, label: 'לא' }]} />;
      break;
    case 'choice':
      field = <Select {...common} placeholder="בחירה" value={value as string | null} onChange={setValue}
        options={spec.options.map((o) => ({ value: o.v, label: o.he }))} />;
      break;
    case 'days':
      field = <Select {...common} mode="multiple" placeholder="בחירת ימים" value={(value as number[] | null) ?? []}
        onChange={(v: number[]) => setValue([...v].sort())} options={DAYS.map((d, i) => ({ value: i, label: d }))} />;
      break;
    default:
      field = <Input {...common} type={spec.type === 'month' || spec.type === 'time' ? spec.type : 'text'}
        value={(value as string | null) ?? ''} onChange={(e) => setValue(e.target.value)} onPressEnter={enter} />;
  }
  return (
    <span className="q-answer">
      {field}
      <Button onClick={enter} disabled={empty} loading={busy}>הזנה לטופס</Button>
    </span>
  );
}
