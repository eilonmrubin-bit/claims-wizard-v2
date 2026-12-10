import type { ReactNode } from 'react';
import { Collapse, Space } from 'antd';
import { ClockCircleOutlined } from '@ant-design/icons';
import { formatCurrency } from '../format';

/**
 * Time-barred part of a right's breakdown: a closed, greyed drawer above the claimable rows.
 * Display only: rows are moved here as they are, amounts come from the SSOT.
 */
export const ExpiredDrawer: React.FC<{
  /** Years (or range text) of the time-barred rows */
  range: string;
  /** Sum of the time-barred rows (before limitation), struck through in the header */
  amount?: number;
  /** Extra header item, e.g. a days count tag */
  extra?: ReactNode;
  children: ReactNode;
}> = ({ range, amount, extra, children }) => (
  <Collapse
    className="expired-drawer"
    style={{ marginBottom: 16 }}
    items={[{
      key: 'expired',
      label: (
        <Space wrap>
          <ClockCircleOutlined style={{ color: 'var(--c-danger)' }} />
          <span style={{ color: 'var(--c-text-2)' }}>תקופה שהתיישנה: {range}</span>
          {extra}
          {amount !== undefined && Math.abs(amount) >= 0.005 && (
            <span className="ltr-number" style={{ color: 'var(--c-text-2)', textDecoration: 'line-through' }}>
              {formatCurrency(amount)}
            </span>
          )}
        </Space>
      ),
      children: <div className="expired-drawer-body">{children}</div>,
    }]}
  />
);
