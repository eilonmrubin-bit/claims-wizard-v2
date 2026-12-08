import {
  Card,
  Statistic,
  Tag,
  Progress,
  Row,
  Col,
  Tooltip,
  Typography,
  Space,
} from 'antd';
import {
  StopOutlined,
  HourglassOutlined,
} from '@ant-design/icons';
import type { LimitationWindow, PartialMonth, LimitationResults } from './types';
import { formatDate } from './format';

const { Title, Text } = Typography;

// ============================================================================
// ח. LimitationTimeline - התיישנות
// ============================================================================

export const LimitationTimeline: React.FC<{ limitation: LimitationResults }> = ({ limitation }) => {
  const { windows, timeline_data, per_right } = limitation;
  const summary = timeline_data?.summary;

  // Get claimable_duration display from general limitation (or first available)
  const claimableDurationDisplay = per_right?.general?.claimable_duration?.display
    || Object.values(per_right || {})[0]?.claimable_duration?.display
    || '';

  // Per-window claimable percent
  const getWindowPercent = (window: LimitationWindow) => {
    if (!summary?.total_employment_days) return 0;
    const isVacation = window.type_id === 'vacation';
    const claimableDays = isVacation
      ? (summary.claimable_days_vacation ?? summary.claimable_days_general)
      : summary.claimable_days_general;
    return Math.round((claimableDays / summary.total_employment_days) * 100);
  };

  return (
    <Card
      title={
        <Space>
          <StopOutlined />
          <span>התיישנות</span>
        </Space>
      }
      className="results-card"
    >
      {/* Summary stats */}
      {summary && (
        <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
          <Col span={6}>
            <Statistic title="ימי העסקה" value={summary.total_employment_days} />
          </Col>
          <Col span={6}>
            <Statistic
              title="ימים שלא התיישנו"
              value={summary.claimable_days_general}
              valueStyle={{ color: 'var(--c-accent)' }}
            />
          </Col>
          <Col span={6}>
            <Statistic
              title="ימים שהתיישנו"
              value={summary.excluded_days_general}
              valueStyle={{ color: 'var(--c-danger)' }}
            />
          </Col>
          <Col span={6}>
            <Statistic
              title="ימי הקפאה"
              value={summary.total_freeze_days}
              valueStyle={{ color: 'var(--c-warn)' }}
            />
          </Col>
        </Row>
      )}

      {/* Claimable duration display */}
      {claimableDurationDisplay && (
        <div style={{ marginBottom: 16 }}>
          <Text type="secondary">סך התקופה שלא התיישנה: </Text>
          <Text strong style={{ color: 'var(--c-accent)' }}>{claimableDurationDisplay}</Text>
        </div>
      )}

      {/* Windows - only general, vacation is displayed in VacationBreakdown */}
      {windows.filter(w => w.type_id !== 'vacation').map((window, idx) => {
        const pct = getWindowPercent(window);
        return (
        <div key={idx} style={{ marginBottom: 16 }}>
          <Text strong>{window.type_name}</Text>
          <Progress
            percent={pct}
            strokeColor="var(--c-accent)"
            trailColor="rgba(255, 107, 107, 0.3)"
            format={() => `${pct}% לא התיישן`}
          />
          <Row gutter={16} style={{ marginTop: 8 }}>
            <Col span={24}>
              <Text type="secondary">תאריך הגשת תביעה: </Text>
              <span className="ltr-number">{formatDate(timeline_data?.filing_date)}</span>
            </Col>
          </Row>
          <Row gutter={16} style={{ marginTop: 8 }}>
            <Col span={12}>
              <Text type="secondary">חלון בסיסי: </Text>
              <span className="ltr-number">{formatDate(window.base_window_start)}</span>
            </Col>
            {window.base_window_start !== window.effective_window_start && (
              <Col span={12}>
                <Text type="secondary">חלון אפקטיבי: </Text>
                <span className="ltr-number" style={{ color: 'var(--c-accent)' }}>
                  {formatDate(window.effective_window_start)}
                </span>
              </Col>
            )}
          </Row>

          {/* Freeze periods */}
          {window.freeze_periods_applied?.length > 0 && (
            <div style={{ marginTop: 12 }}>
              <Text type="secondary">תקופות הקפאה: </Text>
              {window.freeze_periods_applied.map((freeze, fidx) => (
                <Tag key={fidx} color="gold" style={{ marginTop: 4 }}>
                  {freeze.name}: {formatDate(freeze.start_date)} - {formatDate(freeze.end_date)} ({freeze.days} ימים)
                </Tag>
              ))}
            </div>
          )}
        </div>
      ); })}

      {/* Partial months - months that are partially affected by limitation */}
      {per_right && Object.entries(per_right).some(([, rightData]) => (rightData.partial_months?.length ?? 0) > 0) && (
        <div style={{ marginTop: 24 }}>
          <Title level={5} style={{ color: 'var(--c-warn)', marginBottom: 12 }}>
            <HourglassOutlined style={{ marginLeft: 8 }} />
            חודשים חלקיים
          </Title>
          <Text type="secondary" style={{ display: 'block', marginBottom: 12 }}>
            חודשים שחלקם נכלל בתקופה שהתיישנה
          </Text>
          {Object.entries(per_right).map(([rightId, rightData]) => {
            if (!rightData.partial_months?.length) return null;
            return (
              <div key={rightId} style={{ marginBottom: 16 }}>
                {Object.keys(per_right).length > 1 && (
                  <Text strong style={{ display: 'block', marginBottom: 8 }}>{rightId === 'general' ? 'כללי' : rightId}</Text>
                )}
                {rightData.partial_months.map((pm: PartialMonth, idx: number) => (
                  <Tooltip
                    key={idx}
                    title={
                      <div>
                        <div>סה"כ חודשי (לפני התיישנות): <bdi>{pm.full_amount.toLocaleString()}</bdi> ₪</div>
                        <div>סכום שנכלל בתביעה: <bdi>{pm.claimable_amount.toLocaleString()}</bdi> ₪</div>
                        <div>חלק יחסי: {(pm.fraction * 100).toFixed(0)}%</div>
                      </div>
                    }
                  >
                    <Tag
                      color="orange"
                      style={{ marginBottom: 4, cursor: 'help' }}
                      icon={<HourglassOutlined />}
                    >
                      {pm.month[1]}/{pm.month[0]}: <bdi>{pm.claimable_amount.toLocaleString()}</bdi> ₪ מתוך <bdi>{pm.full_amount.toLocaleString()}</bdi> ₪ ({(pm.fraction * 100).toFixed(0)}%)
                    </Tag>
                  </Tooltip>
                ))}
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
};
