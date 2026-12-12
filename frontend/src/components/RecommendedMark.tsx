/**
 * Recommended field not answered yet (app/recommended.ts): the control shows the default the
 * calculation uses, selected, and is marked as "not confirmed" (class rec-pending). Choosing an
 * option, even the default one, answers the field.
 */
import { Radio } from 'antd';
import type { SSOTInput } from '../types';
import { pendingDefault } from '../app/recommended';

/** Marker after the label while the field is unanswered */
export function RecTag({ field, formData }: { field: string; formData: SSOTInput }) {
  return pendingDefault(field, formData) ? <span className="rec-tag">ברירת מחדל</span> : null;
}

interface RecRadioProps<T> {
  /** The saved answer; undefined = not answered */
  value: T | undefined;
  /** What the calculation uses meanwhile (shown selected) */
  fallback: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
}

/** Button row whose default is shown selected; a click on it confirms it */
export function RecRadio<T extends string | number | boolean>({ value, fallback, options, onChange }: RecRadioProps<T>) {
  const pending = value === undefined;
  return (
    <Radio.Group
      value={pending ? fallback : value}
      onChange={(e) => onChange(e.target.value as T)}
      className={pending ? 'rec-pending' : undefined}
    >
      {options.map((o) => (
        <Radio.Button
          key={String(o.value)}
          value={o.value}
          // A click on the option already shown fires no change: it confirms the default
          onClick={() => { if (pending && o.value === fallback) onChange(o.value); }}
        >
          {o.label}
        </Radio.Button>
      ))}
    </Radio.Group>
  );
}
