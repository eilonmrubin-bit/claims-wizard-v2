/**
 * An amount in ₪ that always has a value: emptying the field brings the default amount back.
 * While the user edits, an emptied field stays empty (the default is shown in grey), so a new
 * amount can be typed; on leaving the field the default is written in it.
 */
import { useState } from 'react';
import { InputNumber } from 'antd';
import type { InputNumberProps } from 'antd';
import { parseDecimal } from '../app/formValidation';

const thousands = (v: number | string | undefined) => `${v ?? ''}`.replace(/\B(?=(\d{3})+(?!\d))/g, ',');

type AmountInputProps = Omit<InputNumberProps<number>, 'value' | 'onChange' | 'formatter' | 'parser' | 'addonAfter'> & {
  value: number;
  /** null: the field was emptied, the default amount applies */
  onChange: (value: number | null) => void;
  defaultAmount: number;
};

export default function AmountInput({ value, onChange, defaultAmount, onBlur, ...rest }: AmountInputProps) {
  const [emptied, setEmptied] = useState(false);
  return (
    <InputNumber<number>
      {...rest}
      value={emptied ? null : value}
      placeholder={thousands(defaultAmount)}
      formatter={thousands}
      parser={(text) => parseDecimal(text) as number}
      addonAfter="₪"
      onChange={(v) => {
        setEmptied(typeof v !== 'number');
        onChange(typeof v === 'number' ? v : null);
      }}
      onBlur={(e) => { setEmptied(false); onBlur?.(e); }}
    />
  );
}
