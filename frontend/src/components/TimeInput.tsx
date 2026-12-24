/**
 * TimeInput - Simple time input component.
 * Format: HH:MM (auto-inserts colon after 2 digits)
 * Out-of-range times (25:99) are shown as an error, never silently changed
 * Returns HH:mm:ss format
 */

import React, { useState } from 'react';
import { Input, Tooltip } from 'antd';

interface TimeInputProps {
  value?: string;  // HH:mm:ss
  onChange: (value: string) => void;
  placeholder?: string;
  style?: React.CSSProperties;
  'aria-label'?: string;
  size?: 'small' | 'middle' | 'large';
}

const formatTimeInput = (raw: string): string => {
  const digits = raw.replace(/\D/g, '');
  let result = '';
  for (let i = 0; i < digits.length && i < 4; i++) {
    result += digits[i];
    if (i === 1 && i < digits.length - 1) result += ':';
  }
  return result;
};

/** "HH:MM" when the time is real, null when the hour or the minutes are out of range */
const validTime = (display: string): string | null => {
  const m = /^(\d{2}):(\d{2})$/.exec(display);
  if (!m) return null;
  const h = parseInt(m[1], 10);
  const min = parseInt(m[2], 10);
  if (h > 23 || min > 59) return null;
  return display;
};

const displayFromValue = (val: string): string => {
  if (!val) return '';
  return val.substring(0, 5);  // "HH:mm:ss" → "HH:mm"
};

const TimeInput: React.FC<TimeInputProps> = ({ value, onChange, placeholder, style, size, 'aria-label': ariaLabel }) => {
  const [display, setDisplay] = useState(displayFromValue(value || ''));
  const [invalid, setInvalid] = useState(false);
  const [syncedValue, setSyncedValue] = useState(value || '');

  // A new value from outside replaces what is shown
  if ((value || '') !== syncedValue) {
    setSyncedValue(value || '');
    setDisplay(displayFromValue(value || ''));
    setInvalid(false);
  }

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const raw = e.target.value.replace(/[^\d:]/g, '');
    const colonCount = (raw.match(/:/g) || []).length;
    const cleaned = colonCount > 1 ? raw.replace(/:(?=.*:)/, '') : raw;
    const formatted = formatTimeInput(cleaned);
    setDisplay(formatted);
    if (invalid) setInvalid(false);
  };

  const handleBlur = () => {
    if (!display) { setInvalid(false); onChange(''); return; }

    let normalized = display;

    const digits = display.replace(/\D/g, '');
    if (digits.length === 1) {
      normalized = `0${digits}:00`;
    } else if (digits.length === 2) {
      normalized = `${digits}:00`;
    } else if (digits.length === 3) {
      normalized = `0${digits[0]}:${digits[1]}${digits[2]}`;
    }

    const time = validTime(normalized);
    setDisplay(normalized);
    if (!time) {
      // Out of range (e.g. 25:99): show it as an error; the last valid time stays
      setInvalid(true);
      return;
    }
    setInvalid(false);
    if (`${time}:00` !== value) onChange(`${time}:00`);
  };

  return (
    <Tooltip open={invalid} title="שעה לא תקינה (00:00–23:59)" color="var(--c-danger)">
      <Input
        aria-label={ariaLabel}
        value={display}
        onChange={handleChange}
        onBlur={handleBlur}
        placeholder={placeholder || 'שש:דד'}
        status={invalid ? 'error' : undefined}
        aria-invalid={invalid || undefined}
        style={{ width: 80, textAlign: 'center', ...style }}
        size={size}
        maxLength={5}
      />
    </Tooltip>
  );
};

export default TimeInput;
