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
import type { ClaimSummary, OvertimeAlternativeResult, OvertimeResult, ShiftData, WeekData, EffectivePeriodData, PeriodMonthRecord } from '../types';
import { formatCurrency } from '../format';
import { OvertimeSummaryTab } from './OvertimeSummaryTab';
import { OvertimeDetailedTab } from './OvertimeDetailedTab';
import { OvertimeAlternativesTab } from './OvertimeAlternativesTab';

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
  alternatives?: OvertimeAlternativeResult[];
  summary?: ClaimSummary;
}> = ({ overtime, shifts = [], weeks = [], effectivePeriods = [], periodMonthRecords = [], alternatives = [], summary }) => {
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
    ...(alternatives.length > 0 ? [{
      key: 'alternatives',
      label: (
        <Space>
          <SwapOutlined />
          <span>תחשיבים חלופיים</span>
          <Tag>לא לכתב התביעה</Tag>
        </Space>
      ),
      children: <OvertimeAlternativesTab alternatives={alternatives} summary={summary} />,
    }] : []),
  ];

  return (
    <Card
      title={
        <Space>
          <ClockCircleOutlined />
          <span>שעות נוספות</span>
          <Tag color="gold" style={{ fontSize: '1em' }}>{formatCurrency(overtime.total_claim)}</Tag>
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
