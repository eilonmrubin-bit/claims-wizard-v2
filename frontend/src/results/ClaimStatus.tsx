import { Tag, Tooltip } from 'antd';
import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  HourglassOutlined,
} from '@ant-design/icons';
import type { PartialMonth } from './types';
import { formatCurrency } from './format';
import { claimValueStyle } from './limitationStatus';
import type { ClaimStatus } from './limitationStatus';

export const ClaimStatusIcon: React.FC<{ status: ClaimStatus; partialText?: string }> = ({ status, partialText }) => {
  if (status === 'excluded') {
    return <Tooltip title="התיישן"><ClockCircleOutlined style={{ color: 'var(--c-danger)' }} /></Tooltip>;
  }
  if (status === 'partial') {
    return <Tooltip title={partialText || 'התיישן בחלקו'}><HourglassOutlined style={{ color: 'var(--c-warn)' }} /></Tooltip>;
  }
  return <Tooltip title="בתוך חלון ההתיישנות"><CheckCircleOutlined style={{ color: 'var(--c-accent)' }} /></Tooltip>;
};

/** Amount cell: full amount, styled by status; partial shows the SSOT claimable part when known. */
export const ClaimAmount: React.FC<{ amount: number; status: ClaimStatus; partial?: PartialMonth }> = ({ amount, status, partial }) => {
  const content = (
    <span className="ltr-number" style={claimValueStyle(status)}>
      {formatCurrency(amount)}
    </span>
  );
  if (status !== 'partial') return content;
  return (
    <Tooltip title={partial ? `לתביעה: ${formatCurrency(partial.claimable_amount)}` : 'התיישן בחלקו'}>
      {content}
    </Tooltip>
  );
};

/** Card-header amount: the claimed amount (after limitation and deductions), as in the rights table. */
export const ClaimTag: React.FC<{ amount: number }> = ({ amount }) => (
  <Tag color="gold" style={{ fontSize: '1em' }}>לתביעה {formatCurrency(amount)}</Tag>
);
