import {
  Card,
  Row,
  Col,
  Typography,
  Space,
} from 'antd';
import {
  BankOutlined,
} from '@ant-design/icons';
import type { ClaimSummary } from './types';
import { formatCurrency, formatDurationDisplay } from './format';
import { usePreferences } from '../preferences';

const { Text } = Typography;

// ============================================================================
// א. SummaryCard - כרטיס סיכום ראשי
// ============================================================================

export const SummaryCard: React.FC<{ summary: ClaimSummary; limitationNote?: string | null }> = ({ summary, limitationNote }) => {
  const { employment_summary } = summary;
  // Amounts cut off on the way to the claim total (under half an agora = nothing)
  const cut = (from: number, to: number) => (from - to > 0.005 ? from - to : 0);
  const limitationCut = cut(summary.total_before_limitation, summary.total_after_limitation);
  const deductionCut = cut(summary.total_after_limitation, summary.total_after_deductions);
  const allTotals = usePreferences().prefs.show_all_totals;

  return (
    <Card
      title={
        <Space>
          <BankOutlined />
          <span>סיכום תביעה</span>
        </Space>
      }
      className="results-card summary-card"
    >
      {/* Employment info */}
      <Row gutter={[16, 8]} style={{ marginBottom: 24 }}>
        {employment_summary.worker_name && (
          <Col span={6}>
            <Text type="secondary">שם עובד:</Text>
            <div><Text strong>{employment_summary.worker_name}</Text></div>
          </Col>
        )}
        {employment_summary.defendant_name && (
          <Col span={6}>
            <Text type="secondary">שם נתבע:</Text>
            <div><Text strong>{employment_summary.defendant_name}</Text></div>
          </Col>
        )}
        {employment_summary.total_duration_display && (
          <Col span={6}>
            <Text type="secondary">משך העסקה:</Text>
            <div><Text strong>{formatDurationDisplay(employment_summary.total_duration_display)}</Text></div>
          </Col>
        )}
        {employment_summary.filing_date_display && (
          <Col span={6}>
            <Text type="secondary">תאריך הגשה:</Text>
            <div><Text strong>{employment_summary.filing_date_display}</Text></div>
          </Col>
        )}
      </Row>

      {/* Totals: the claim total is the figure; the steps to it are small and muted.
          Without limitation or deductions there is nothing to show but a short note. */}
      <div className="sum-totals">
        <div className="sum-steps">
          {(allTotals || limitationCut > 0 || deductionCut > 0) && (
            <>
              <div className="sum-step">
                <span>לפני התיישנות</span>
                <span className="sum-num">{formatCurrency(summary.total_before_limitation)}</span>
              </div>
              {(allTotals || limitationCut > 0) && (
                <div className="sum-step">
                  <span>התיישנות</span>
                  <span className="sum-num">{formatCurrency(limitationCut ? -limitationCut : 0)}</span>
                </div>
              )}
              {(allTotals || deductionCut > 0) && (
                <div className="sum-step">
                  <span>הפרשות מעסיק</span>
                  <span className="sum-num">{formatCurrency(deductionCut ? -deductionCut : 0)}</span>
                </div>
              )}
            </>
          )}
          {!allTotals && (!limitationCut || !deductionCut) && (
            <ul className="sum-notes">
              {!limitationCut && <li>לא חלה התיישנות{limitationNote ? `: ${limitationNote}` : ''}</li>}
              {!deductionCut && <li>אין הפרשות לקיזוז</li>}
            </ul>
          )}
        </div>
        <div className="sum-final">
          <div className="sum-final-label">סה״כ לתביעה</div>
          <div className="sum-final-num">{formatCurrency(summary.total_after_deductions)}</div>
        </div>
      </div>
    </Card>
  );
};
