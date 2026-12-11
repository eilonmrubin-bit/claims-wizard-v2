import {
  Card,
  Collapse,
  Tag,
  Space,
} from 'antd';
import {
  ClockCircleOutlined,
  CalendarOutlined,
  SwapOutlined,
} from '@ant-design/icons';
import type { ClaimSummary, OvertimeAlternativeResult, OvertimeResult, ShiftData, WeekData, EffectivePeriodData, PeriodMonthRecord, PartialMonth } from '../types';
import { ClaimTag } from '../ClaimStatus';
import { OvertimeSummaryTab } from './OvertimeSummaryTab';
import { OvertimeDetailedTab } from './OvertimeDetailedTab';
import { OvertimeAlternativesTab } from './OvertimeAlternativesTab';
import { LegalSourceTip } from '../../legal/LegalSourceTip';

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
  alternatives?: OvertimeAlternativeResult[];
  summary?: ClaimSummary;
  /** Full computed SSOT, for the alternatives Excel export */
  ssot?: { input?: object } & object;
  caseId?: string | null;
  /** Start of the general limitation window: earlier periods go into a greyed drawer */
  windowStart?: string;
  partialMonths?: PartialMonth[] | null;
}> = ({ overtime, shifts = [], weeks = [], effectivePeriods = [], periodMonthRecords = [], claimAmount, afterLimitation, alternatives = [], summary, ssot, caseId, windowStart, partialMonths }) => {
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
          windowStart={windowStart}
          partialMonths={partialMonths}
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
    ...(alternatives.length > 0 ? [{
      key: 'alternatives',
      label: (
        <Space>
          <SwapOutlined />
          <span>תחשיבים חלופיים</span>
          <Tag>לא לכתב התביעה</Tag>
        </Space>
      ),
      children: <OvertimeAlternativesTab alternatives={alternatives} summary={summary} ssot={ssot} caseId={caseId} />,
    }] : []),
  ];

  return (
    <Card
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
