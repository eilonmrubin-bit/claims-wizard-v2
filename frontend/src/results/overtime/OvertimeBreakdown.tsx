import {
  Card,
  Collapse,
  Space,
} from 'antd';
import {
  ClockCircleOutlined,
  CalendarOutlined,
} from '@ant-design/icons';
import type { OvertimeResult, ShiftData, WeekData, EffectivePeriodData, PeriodMonthRecord, PartialMonth } from '../types';
import { ClaimTag } from '../ClaimStatus';
import { OvertimeSummaryTab } from './OvertimeSummaryTab';
import { OvertimeDetailedTab } from './OvertimeDetailedTab';
import { LegalSourceTip } from '../../legal/LegalSourceTip';
import { BackgroundLink } from '../../legal/background/BackgroundLink';

// ============================================================================
// ד. OvertimeBreakdown - פירוט שעות נוספות (משופר)
// ============================================================================

// Main OvertimeBreakdown component
export const OvertimeBreakdown: React.FC<{
  overtime: OvertimeResult;
  shifts?: ShiftData[];
  weeks?: WeekData[];
  effectivePeriods?: EffectivePeriodData[];
  periodMonthRecords?: PeriodMonthRecord[];
  /** Claimed amount (after limitation and deductions) from claim_summary */
  claimAmount?: number;
  /** Amount after limitation from limitation_results */
  afterLimitation?: number;
  /** Start of the general limitation window: earlier periods go into a greyed drawer */
  windowStart?: string;
  partialMonths?: PartialMonth[] | null;
}> = ({ overtime, shifts = [], weeks = [], effectivePeriods = [], periodMonthRecords = [], claimAmount, afterLimitation, windowStart, partialMonths: _partialMonths }) => {
  const tabItems = [
    {
      key: 'summary',
      label: (
        <Space>
          <ClockCircleOutlined />
          <span>סיכום כללי</span>
        </Space>
      ),
      children: (
        <OvertimeSummaryTab
          shifts={shifts}
          totalClaim={overtime.total_claim}
          afterLimitation={afterLimitation}
          effectivePeriods={effectivePeriods}
          periodMonthRecords={periodMonthRecords}
        />
      ),
    },
    {
      key: 'detailed',
      label: (
        <Space>
          <CalendarOutlined />
          <span>פירוט מלא</span>
        </Space>
      ),
      children: <OvertimeDetailedTab shifts={shifts} weeks={weeks} windowStart={windowStart} />,
    },
  ];

  return (
    <Card
      extra={<BackgroundLink topic="overtime" />}
      title={
        <Space>
          <ClockCircleOutlined />
          <span>שעות נוספות</span>
          <LegalSourceTip topic="overtime" />
          <ClaimTag amount={claimAmount ?? afterLimitation ?? overtime.total_claim} />
        </Space>
      }
      className="results-card"
    >
      <Collapse
        items={tabItems}
        defaultActiveKey={['summary']}
        style={{ background: 'transparent' }}
      />
    </Card>
  );
};
