import {
  Card,
  Collapse,
  Space,
} from 'antd';
import {
  ClockCircleOutlined,
  CalendarOutlined,
} from '@ant-design/icons';
import type { OvertimeResult, ShiftData, WeekData, EffectivePeriodData, PeriodMonthRecord } from '../types';
import { ClaimTag } from '../ClaimStatus';
import { OvertimeSummaryTab } from './OvertimeSummaryTab';
import { OvertimeDetailedTab } from './OvertimeDetailedTab';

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
}> = ({ overtime, shifts = [], weeks = [], effectivePeriods = [], periodMonthRecords = [], claimAmount, afterLimitation }) => {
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
      children: <OvertimeDetailedTab shifts={shifts} weeks={weeks} />,
    },
  ];

  return (
    <Card
      title={
        <Space>
          <ClockCircleOutlined />
          <span>שעות נוספות</span>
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
