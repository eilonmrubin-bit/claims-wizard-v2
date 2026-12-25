import { Alert, Card, Col, Collapse, Row, Space, Statistic } from 'antd';
import { CarOutlined } from '@ant-design/icons';
import type { WorkSite } from '../../types';
import { ResultTable as Table } from '../ResultTable';
import type { LimitationRightResult, LimitationWindow, TravelTimeMonthDetail, TravelTimeResult } from '../types';
import { formatCurrency, formatMonth, formatNumber, moneyFormatter } from '../format';
import { ClaimAmount, ClaimStatusIcon, RightClaimTag } from '../ClaimStatus';
import { findPartialMonth, monthClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { monthsRange } from '../limitation/expiredRange';
import { useRightScreen } from '../presentationContext';
import { LegalSourceTip } from '../../legal/LegalSourceTip';
import { BackgroundLink } from '../../legal/background/BackgroundLink';

// ====== Travel time beyond 50 km each way (renovation worker, construction order 2015 §66) ======

const FORM_PLACE = 'בטופס, בתיבה "לינה ונסיעות"';
const NOT_COUNTED: Record<string, string> = {
  near: 'המרחק אינו עולה על 50 ק״מ, ולכן אין תשלום עבור זמן הנסיעה.',
  missing: `חסר מרחק או זמן נסיעה, ולכן האתר לא חושב. משלימים אותם ${FORM_PLACE}.`,
  no_days: 'אין ימי עבודה פנויים בתקופה של האתר, ולכן הוא לא חושב.',
};

interface Props {
  travelTime: TravelTimeResult;
  sites: WorkSite[];
  limitation?: LimitationRightResult;
  generalWindow?: LimitationWindow;
}

export const TravelTimeBreakdown: React.FC<Props> = ({ travelTime, sites, limitation, generalWindow }) => {
  const screen = useRightScreen('travel_time');
  const windowStart = generalWindow?.effective_window_start;
  const monthStatus = (month: [number, number]) => monthClaimStatus(month, windowStart);
  const siteName = (i: number) => sites[i]?.place || `אתר עבודה ${i + 1}`;
  const problems = travelTime.sites
    .map((s, i) => ({ i, text: NOT_COUNTED[s.status] }))
    .filter((p) => p.text);
  const estimated = travelTime.sites.map((s, i) => ({ s, i })).filter(({ s, i }) => s.status === 'counted' && sites[i]?.estimated);

  const columns = [
    { title: '', key: 'status', width: 32, render: (_: unknown, r: TravelTimeMonthDetail) => <ClaimStatusIcon status={monthStatus(r.month)} /> },
    { title: 'חודש', key: 'month', render: (_: unknown, r: TravelTimeMonthDetail) => formatMonth(r.month) },
    { title: 'אתר', key: 'site', render: (_: unknown, r: TravelTimeMonthDetail) => siteName(r.site) },
    { title: 'נסיעות', key: 'trips', render: (_: unknown, r: TravelTimeMonthDetail) => <span className="ltr-number">{formatNumber(r.trips, 0)}</span> },
    { title: 'שעות מעבר ל-50 ק״מ', key: 'hours', render: (_: unknown, r: TravelTimeMonthDetail) => <span className="ltr-number">{formatNumber(r.hours, 2)}</span> },
    { title: 'שכר לשעה', key: 'rate', render: (_: unknown, r: TravelTimeMonthDetail) => <span className="ltr-number">{formatCurrency(r.rate)}</span> },
    {
      title: 'סכום',
      key: 'amount',
      render: (_: unknown, r: TravelTimeMonthDetail) => (
        <ClaimAmount amount={r.claim_amount} status={monthStatus(r.month)} partial={findPartialMonth(limitation?.partial_months, r.month)} />
      ),
    },
  ];
  const expired = travelTime.monthly_breakdown.filter((m) => monthStatus(m.month) === 'excluded');
  const active = travelTime.monthly_breakdown.filter((m) => monthStatus(m.month) !== 'excluded');
  const table = (rows: TravelTimeMonthDetail[]) => (
    <Table
      dataSource={rows.map((m, i) => ({ ...m, key: i }))}
      columns={columns}
      pagination={false}
      size="small"
      style={{ marginTop: 8 }}
      rowClassName={(r) => (monthStatus(r.month) === 'excluded' ? 'row-excluded' : '')}
    />
  );
  const warnings = [
    ...(travelTime.not_entitled_reason === 'no_sites'
      ? [`לא הוזנו אתרי עבודה, ולכן זמן הנסיעה לא חושב. אם אתר היה במרחק של יותר מ-50 ק״מ, מוסיפים אותו ${FORM_PLACE}.`] : []),
    ...problems.map((p) => `${siteName(p.i)}: ${p.text}`),
    ...estimated.map(({ i }) => `${siteName(i)}: המרחק וזמן הנסיעה הם אומדן. יש לבדוק אותם במפה לפני ההגשה.`),
  ];

  return (
    <Card
      extra={<BackgroundLink topic="travel_time" />}
      title={<Space><span><CarOutlined style={{ marginLeft: 8 }} />זמן נסיעה</span><LegalSourceTip topic="travel_time" />{travelTime.entitled && <RightClaimTag right="travel_time" />}</Space>}
      size="small"
      style={{ borderRadius: 8, boxShadow: '0 2px 8px rgba(0, 0, 0, 0.06)', background: 'var(--c-surface-2)' }}
    >
      {warnings.length > 0 && (
        <Alert type="warning" showIcon style={{ marginBottom: travelTime.entitled ? 16 : 0 }} message={warnings.map((w) => <div key={w}>{w}</div>)} />
      )}
      {travelTime.entitled && (
        <>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col span={12}><Statistic title="שווי לפני התיישנות" value={travelTime.grand_total} formatter={moneyFormatter} suffix="₪" /></Col>
            <Col span={12}>
              <Statistic title="שווי אחרי התיישנות" value={limitation?.claimable_amount ?? travelTime.grand_total} formatter={moneyFormatter} suffix="₪" valueStyle={{ color: 'var(--c-ok)' }} />
            </Col>
          </Row>
          {travelTime.sites.map((s, i) => (s.status === 'counted' ? (
            <div key={i} style={{ fontSize: 14, color: 'var(--c-text-2)', marginBottom: 8 }}>
              {siteName(i)}: {formatNumber(Number(sites[i]?.distance_km ?? 0), 0)} ק״מ ו-{formatNumber(Number(sites[i]?.travel_minutes ?? 0), 0)} דקות לכל כיוון, ומתוכן {formatNumber(Number(s.minutes_beyond ?? 0), 2)} דקות מעבר ל-50 הק״מ הראשונים.
            </div>
          ) : null))}
          <Collapse
            size="small"
            items={[{
              key: 'monthly',
              label: <span style={{ fontWeight: 500 }}>פירוט חודשי</span>,
              children: (
                <>
                  {expired.length > 0 && (
                    <ExpiredDrawer range={monthsRange(expired.map((m) => m.month))} amount={screen.expired_total}>{table(expired)}</ExpiredDrawer>
                  )}
                  {table(active)}
                </>
              ),
            }]}
          />
        </>
      )}
    </Card>
  );
};
