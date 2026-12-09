import {
  Card,
  Statistic,
  Row,
  Col,
  Typography,
  Space,
} from 'antd';
import {
  BankOutlined,
} from '@ant-design/icons';
import type { ClaimSummary } from './types';
import { formatDurationDisplay, moneyFormatter } from './format';

const { Text } = Typography;

// ============================================================================
// א. SummaryCard - כרטיס סיכום ראשי
// ============================================================================

export const SummaryCard: React.FC<{ summary: ClaimSummary }> = ({ summary }) => {
  const { employment_summary } = summary;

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

      {/* Totals */}
      <Row gutter={[24, 16]}>
        <Col span={8}>
          <Statistic
            title="סה״כ לפני התיישנות"
            value={summary.total_before_limitation}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-text-2)' }}
          />
        </Col>
        <Col span={8}>
          <Statistic
            title="סה״כ אחרי התיישנות"
            value={summary.total_after_limitation}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-text)' }}
          />
        </Col>
        <Col span={8}>
          <Statistic
            title="סה״כ לתביעה"
            value={summary.total_after_deductions}
            formatter={moneyFormatter}
            suffix="₪"
            valueStyle={{ color: 'var(--c-accent)', fontSize: '2em', fontWeight: 'bold' }}
          />
        </Col>
      </Row>
    </Card>
  );
};
