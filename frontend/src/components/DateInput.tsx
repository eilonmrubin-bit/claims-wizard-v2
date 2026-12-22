import React, { useState } from 'react';
import { Input, DatePicker } from 'antd';
import { CalendarOutlined } from '@ant-design/icons';
import dayjs, { Dayjs } from 'dayjs';

interface DateInputProps {
  value?: string; // YYYY-MM-DD (ISO)
  onChange: (value: string) => void;
  placeholder?: string;
  style?: React.CSSProperties;
  /** Set by Field: links the label to the text box */
  id?: string;
  'aria-labelledby'?: string;
  'aria-required'?: boolean;
}

// Holiday and calendar data start in 1948, so earlier dates can't be calculated
const MIN_YEAR = 1948;
const MAX_YEAR = 2100;
const MIN_DATE = dayjs(`${MIN_YEAR}-01-01`);
const MAX_DATE = dayjs(`${MAX_YEAR}-12-31`);

// Convert ISO (YYYY-MM-DD) to display format (DD.MM.YYYY)
const isoToDisplay = (iso: string): string => {
  if (!iso) return '';
  const parts = iso.split('-');
  if (parts.length !== 3) return '';
  return `${parts[2]}.${parts[1]}.${parts[0]}`;
};

const expandYearPart = (year: string): string => {
  if (year.length !== 2) return year;
  const yy = parseInt(year, 10);
  return yy <= 40 ? `20${year}` : `19${year}`;
};

type ParseResult = { iso: string } | { error: string };

// Parse display format (D.M.YYYY or DD.MM.YY etc.) to ISO (YYYY-MM-DD)
const parseDisplay = (display: string): ParseResult => {
  const parts = display.split('.');
  if (parts.length !== 3 || parts.some((p) => p === '')) return { error: 'תאריך לא תקין' };

  const [day, month] = parts;
  const year = expandYearPart(parts[2]);
  if (year.length !== 4) return { error: 'תאריך לא תקין' };

  const d = parseInt(day, 10);
  const m = parseInt(month, 10);
  const y = parseInt(year, 10);

  if (m < 1 || m > 12 || d < 1 || d > 31) return { error: 'תאריך לא תקין' };

  // Check if valid date (handles Feb 30, etc.)
  const date = new Date(y, m - 1, d);
  if (date.getFullYear() !== y || date.getMonth() !== m - 1 || date.getDate() !== d) {
    return { error: 'תאריך לא תקין' };
  }
  if (y < MIN_YEAR || y > MAX_YEAR) return { error: `שנה בין ${MIN_YEAR} ל-${MAX_YEAR}` };

  return { iso: `${year}-${month.padStart(2, '0')}-${day.padStart(2, '0')}` };
};

/**
 * Format typed text as D.M.YYYY. Dots are added automatically after two digits
 * of day or month, and a typed dot (or / or -) ends the part early, so both
 * "01012020" and "1.1.2020" work.
 */
const formatTyped = (input: string): string => {
  const parts: string[] = [''];
  const maxLen = [2, 2, 4];
  for (const ch of input) {
    const i = parts.length - 1;
    if (/\d/.test(ch)) {
      if (parts[i].length >= maxLen[i]) {
        if (parts.length === 3) continue;
        parts.push('');
      }
      parts[parts.length - 1] += ch;
    } else if (/[./-]/.test(ch)) {
      if (parts[i] !== '' && parts.length < 3) parts.push('');
    }
  }
  return parts.join('.');
};

// Expand 2-digit year to 4-digit
const expandYear = (display: string): string => {
  const parts = display.split('.');
  if (parts.length === 3 && parts[2].length === 2) {
    return `${parts[0]}.${parts[1]}.${expandYearPart(parts[2])}`;
  }
  return display;
};

const DateInput: React.FC<DateInputProps> = ({ value, onChange, placeholder, style, ...link }) => {
  const [displayValue, setDisplayValue] = useState(isoToDisplay(value || ''));
  const [error, setError] = useState<string | null>(null);
  const [pickerOpen, setPickerOpen] = useState(false);
  // The value this field itself last sent up: when it comes back as a prop, the
  // text the user typed (even an invalid one) stays on screen.
  const [lastSent, setLastSent] = useState<string | null>(null);
  const [syncedValue, setSyncedValue] = useState(value || '');

  // Update display when the value changes from outside (load, undo, link)
  if ((value || '') !== syncedValue) {
    setSyncedValue(value || '');
    if ((value || '') !== lastSent) {
      setLastSent(null);
      setDisplayValue(isoToDisplay(value || ''));
      setError(null);
    }
  }

  const send = (iso: string) => {
    setLastSent(iso);
    if (iso !== (value || '')) onChange(iso);
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const formatted = formatTyped(e.target.value);
    setDisplayValue(formatted);

    // Validate as user types (only when the year is complete)
    const parts = formatted.split('.');
    if (parts.length === 3 && parts[2].length === 4) {
      const r = parseDisplay(formatted);
      setError('error' in r ? r.error : null);
    } else {
      setError(null); // Don't show error while typing
    }
  };

  const handleBlur = () => {
    if (!displayValue) {
      setError(null);
      send('');
      return;
    }

    // Expand short year and pad single digits on blur
    const expanded = expandYear(displayValue);
    const r = parseDisplay(expanded);
    if ('iso' in r) {
      setDisplayValue(isoToDisplay(r.iso));
      setError(null);
      send(r.iso);
    } else {
      // An invalid date must not leave the previous date in the case data
      setDisplayValue(expanded);
      setError(r.error);
      send('');
    }
  };

  const handlePickerChange = (date: Dayjs | null) => {
    setPickerOpen(false);
    if (date) {
      const iso = date.format('YYYY-MM-DD');
      setDisplayValue(date.format('DD.MM.YYYY'));
      setError(null);
      send(iso);
    }
  };

  const handleCalendarClick = (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setPickerOpen(true);
  };

  return (
    <div className="date-input" style={{ position: 'relative', display: 'inline-block', ...style }}>
      <Input
        id={link.id}
        aria-labelledby={link['aria-labelledby']}
        aria-required={link['aria-required']}
        value={displayValue}
        onChange={handleInputChange}
        onBlur={handleBlur}
        placeholder={placeholder || 'יי.חח.שששש'}
        suffix={
          <CalendarOutlined
            style={{ cursor: 'pointer', color: 'var(--c-text-2)' }}
            onClick={handleCalendarClick}
          />
        }
        status={error ? 'error' : undefined}
        aria-invalid={error ? true : undefined}
        style={{ width: '100%' }}
        maxLength={10}
      />
      {error && <div className="date-input-error" role="alert">{error}</div>}
      {/* Hidden picker over the field; its calendar opens in the page body so
          no card or section clips it. */}
      <DatePicker
        open={pickerOpen}
        onOpenChange={setPickerOpen}
        value={value ? dayjs(value) : null}
        onChange={handlePickerChange}
        format="DD.MM.YYYY"
        minDate={MIN_DATE}
        maxDate={MAX_DATE}
        tabIndex={-1}
        aria-hidden
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          width: '100%',
          height: 32,
          opacity: 0,
          pointerEvents: 'none',
        }}
      />
    </div>
  );
};

export default DateInput;
