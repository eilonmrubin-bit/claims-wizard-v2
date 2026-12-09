import {
  Card,
  Row,
  Col,
  Typography,
  Space,
} from 'antd';
import {
  UserOutlined,
} from '@ant-design/icons';
import type { TotalEmployment, SeniorityTotals } from './types';
import { formatDate, formatDurationDisplay } from './format';

/** 6 → "6", 6.25 → "6.3" (one decimal only when needed) */
const yearsText = (y?: number | null) => (y == null ? '-' : Number.isInteger(Number(y.toFixed(1))) ? y.toFixed(0) : y.toFixed(1));

const { Title, Text } = Typography;

// ============================================================================
// ו. EmploymentDetails - פרטי העסקה
// ============================================================================

export const EmploymentDetails: React.FC<{
  employment?: TotalEmployment;
  seniority?: SeniorityTotals;
}> = ({ employment, seniority }) => {
  return (
    <Card
      title={
        <Space>
          <UserOutlined />
          <span>פרטי העסקה וותק</span>
        </Space>
      }
      className="results-card"
    >
      <Row gutter={[24, 16]}>
        {/* Employment */}
        {employment && (
          <>
            <Col span={6}>
              <Text type="secondary">יום עבודה ראשון:</Text>
              <div><span className="ltr-number">{formatDate(employment.first_day)}</span></div>
            </Col>
            <Col span={6}>
              <Text type="secondary">יום עבודה אחרון:</Text>
              <div><span className="ltr-number">{formatDate(employment.last_day)}</span></div>
            </Col>
            <Col span={6}>
              <Text type="secondary">משך כולל:</Text>
              <div>{formatDurationDisplay(employment.total_duration?.display) || '-'}</div>
            </Col>
            <Col span={6}>
              <Text type="secondary">משך עבודה בפועל:</Text>
              <div>{formatDurationDisplay(employment.worked_duration?.display) || '-'}</div>
            </Col>
            {employment.gaps_count > 0 && (
              <>
                <Col span={6}>
                  <Text type="secondary">תקופות:</Text>
                  <div>{employment.periods_count}</div>
                </Col>
                <Col span={6}>
                  <Text type="secondary">פערים:</Text>
                  <div>{employment.gaps_count}</div>
                </Col>
                <Col span={6}>
                  <Text type="secondary">משך פערים:</Text>
                  <div>{formatDurationDisplay(employment.gap_duration?.display) || '-'}</div>
                </Col>
              </>
            )}
          </>
        )}

        {/* Seniority */}
        {seniority && (
          <>
            <Col span={24}>
              <Title level={5} style={{ marginTop: 16, color: 'var(--c-text-2)' }}>ותק ענפי</Title>
            </Col>
            <Col span={6}>
              <Text type="secondary">ותק אצל הנתבע:</Text>
              <div>{seniority.at_defendant_months} חודשים ({yearsText(seniority.at_defendant_years)} שנים)</div>
            </Col>
            <Col span={6}>
              <Text type="secondary">ותק ענפי כולל:</Text>
              <div>{seniority.total_industry_months} חודשים ({yearsText(seniority.total_industry_years)} שנים)</div>
            </Col>
            {seniority.prior_seniority_months > 0 && (
              <Col span={6}>
                <Text type="secondary">ותק קודם:</Text>
                <div>{seniority.prior_seniority_months} חודשים</div>
              </Col>
            )}
          </>
        )}
      </Row>
    </Card>
  );
};
