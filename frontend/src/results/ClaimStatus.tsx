import { Tag, Tooltip } from 'antd';
import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  HourglassOutlined,
} from '@ant-design/icons';
import type { PartialMonth } from './types';
import { formatCurrency, formatDate, formatNumber } from './format';
import { claimValueStyle } from './limitationStatus';
import type { ClaimStatus } from './limitationStatus';

export const ClaimStatusIcon: React.FC<{ status: ClaimStatus; partialText?: string }> = ({ status, partialText }) => {
  if (status === 'excluded') {
    return <Tooltip title="התיישן: מחוץ לתקופת התביעה"><ClockCircleOutlined style={{ color: 'var(--c-text-2)' }} /></Tooltip>;
  }
  if (status === 'partial') {
    return <Tooltip title={partialText || 'חלק מהתקופה התיישן, ולכן נתבע רק החלק שבתוך תקופת התביעה.'}><HourglassOutlined style={{ color: 'var(--c-warn)' }} /></Tooltip>;
  }
  return <Tooltip title="בתוך תקופת התביעה"><CheckCircleOutlined style={{ color: 'var(--c-accent)' }} /></Tooltip>;
};

/**
 * Amount cell: styled by status. A partly time-barred row shows the claimed part (from the SSOT)
 * with "מתוך" the full amount under it; without a claimed part it shows the full amount.
 */
export const ClaimAmount: React.FC<{ amount: number; status: ClaimStatus; partial?: PartialMonth; claimed?: number | null }> = ({ amount, status, partial, claimed }) => {
  const claimedPart = claimed ?? partial?.claimable_amount;
  if (status === 'partial' && claimedPart != null) {
    return (
      <span style={{ display: 'inline-flex', flexDirection: 'column', alignItems: 'flex-start', lineHeight: 1.3 }}>
        <span className="ltr-number" style={claimValueStyle('claimable')}>{formatCurrency(claimedPart)}</span>
        <span style={{ fontSize: '0.8em', color: 'var(--c-text-2)' }}>
          מתוך <span className="ltr-number">{formatCurrency(amount)}</span>
        </span>
      </span>
    );
  }
  return (
    <span className="ltr-number" style={claimValueStyle(status)}>
      {formatCurrency(amount)}
    </span>
  );
};

/** A row of a breakdown table that the limitation window cuts in the middle */
export interface PartialRow {
  /** e.g. "שנת 2019", "שנת העבודה ה-4 (01.02.2019 – 31.01.2020)" */
  label: string;
  claimed: number;
  full: number;
  /** Share of the employed days inside the window, when the claim is divided by days */
  fraction?: number | null;
  /** What was claimed, when it is not "the part from the window start on" (e.g. dated holidays) */
  claimedWhat?: string;
}

/** One plain sentence per partly time-barred row, under the table. */
export const partialSentence = (row: PartialRow, windowStart: string | undefined, unit: 'year' | 'month' = 'year'): string => {
  const part = unit === 'year' ? 'השנה' : 'החודש';
  const from = windowStart ? `תקופת התביעה מתחילה ב-${formatDate(windowStart)}, ולכן` : 'לכן';
  const pct = row.fraction != null && row.fraction > 0 && row.fraction < 1
    ? ` (${formatNumber(row.fraction * 100, 1)}% מימי ההעסקה ב${part})`
    : '';
  const what = row.claimedWhat ?? `נתבע רק החלק שמתאריך זה ואילך${pct}`;
  return `${row.label}: חלק מ${part} התיישן. ${from} ${what}: ${formatCurrency(row.claimed)} מתוך ${formatCurrency(row.full)}.`;
};

export const PartialNotes: React.FC<{ rows: PartialRow[]; windowStart?: string; unit?: 'year' | 'month' }> = ({ rows, windowStart, unit = 'year' }) => {
  if (rows.length === 0) return null;
  return (
    <div className="partial-notes">
      {rows.map(r => (
        <div key={r.label} className="partial-note">
          <HourglassOutlined style={{ color: 'var(--c-warn)', marginInlineEnd: 6 }} />
          {partialSentence(r, windowStart, unit)}
        </div>
      ))}
    </div>
  );
};

/** Card-header amount: the claimed amount (after limitation and deductions), as in the rights table. */
export const ClaimTag: React.FC<{ amount: number }> = ({ amount }) => (
  <Tag color="gold" style={{ fontSize: '1em' }}>לתביעה {formatCurrency(amount)}</Tag>
);
