/**
 * Entering one answer of the questionnaire, by the kind of the question (questionnaire_format.json).
 * No button (user, 22.12.2026): a choice is entered at once, typed text when the field is left or on Enter.
 */
import { useEffect, useRef, useState } from 'react';
import { Input, InputNumber, Select } from 'antd';
import type { AnswerInputSpec } from '../../components/questionnaireInbox';

const DAYS = ['ראשון', 'שני', 'שלישי', 'רביעי', 'חמישי', 'שישי', 'שבת'];
type Value = string | number | boolean | number[] | null;

// A month picked from the calendar leaves the cursor in the field: entered after a short pause
const MONTH_PAUSE_MS = 1200;

export default function AnswerInput({ spec, label, onEnter }: {
  spec: AnswerInputSpec;
  /** The question, for screen readers */
  label: string;
  onEnter: (value: Value) => void;
}) {
  const [value, setValue] = useState<Value>(null);
  const sent = useRef('');
  const enter = (v: Value) => {
    const empty = v === null || (typeof v === 'string' && !v.trim()) || (Array.isArray(v) && !v.length);
    // The same value is not sent twice (Enter and then leaving the field)
    if (empty || sent.current === JSON.stringify(v)) return;
    sent.current = JSON.stringify(v);
    onEnter(v);
  };
  const latestEnter = useRef(enter);
  useEffect(() => { latestEnter.current = enter; });
  useEffect(() => {
    // While the year is being typed the browser reports 0002, 0020...
    if (spec.type !== 'month' || typeof value !== 'string' || value < '1900') return undefined;
    const t = window.setTimeout(() => latestEnter.current(value), MONTH_PAUSE_MS);
    return () => window.clearTimeout(t);
  }, [spec.type, value]);

  const common = { 'aria-label': label, className: 'q-answer-field' };
  const leave = { onBlur: () => enter(value), onPressEnter: () => enter(value) };
  const pick = (v: Value) => { setValue(v); enter(v); };

  switch (spec.type) {
    case 'number':
      return <InputNumber {...common} {...leave} min={0} controls={false} changeOnWheel={false} value={value as number | null} onChange={setValue} />;
    case 'yesno':
      return <Select {...common} placeholder="בחירה" value={value as boolean | null} onChange={pick}
        options={[{ value: true, label: 'כן' }, { value: false, label: 'לא' }]} />;
    case 'choice':
      return <Select {...common} placeholder="בחירה" value={value as string | null} onChange={pick}
        options={spec.options.map((o) => ({ value: o.v, label: o.he }))} />;
    case 'days':
      return <Select {...common} mode="multiple" placeholder="בחירת ימים" value={(value as number[] | null) ?? []}
        onChange={(v: number[]) => setValue([...v].sort())} onBlur={leave.onBlur}
        options={DAYS.map((d, i) => ({ value: i, label: d }))} />;
    default:
      return <Input {...common} {...leave} type={spec.type === 'month' || spec.type === 'time' ? spec.type : 'text'}
        value={(value as string | null) ?? ''} onChange={(e) => setValue(e.target.value)} />;
  }
}
