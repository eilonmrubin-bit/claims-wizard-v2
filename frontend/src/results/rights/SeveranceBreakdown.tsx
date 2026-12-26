import { useRightScreen } from '../presentationContext';
import type { ScreenYearData } from '../presentationTypes';
import { Card, Collapse, Tag, Space, Alert, Descriptions } from 'antd';
import { ResultTable as Table } from '../ResultTable';
import {
  SafetyOutlined,
} from '@ant-design/icons';
import type { SeveranceMonthlyDetail, OtAdditionMonthlyDetail, SeveranceResult, RecreationResult } from '../types';
import { countText, formatCurrency, formatDate, formatMonth } from '../format';
import { ClaimTag } from '../ClaimStatus';
import { monthClaimStatus } from '../limitationStatus';
import { ExpiredDrawer } from '../limitation/ExpiredDrawer';
import { yearsRange } from '../limitation/expiredRange';
import { LegalSourceTip } from '../../legal/LegalSourceTip';
import { BackgroundLink } from '../../legal/background/BackgroundLink';

// ============================================================================
// ה. SeveranceBreakdown - פירוט פיצויי פיטורין
// ============================================================================

/** Whether section 14 holds, for which periods, and what was deposited against what the order required */
const section14Text = (sv: SeveranceResult): string => {
  const c = sv.section_14_comparison;
  if (!c) return '';
  const paid = `הפרשות בפועל ${formatCurrency(c.actual_deposits)}`;
  const required = `הפרשות לפי צו ההרחבה ${formatCurrency(c.required_in_deposit_periods ?? c.required_contributions_total)}`;
  if (c.status !== 'holds') {
    return `סעיף 14 נופל: ${paid}, ${required}. חסר ${formatCurrency(Math.abs(c.difference))}`;
  }
  const spans = (sv.deposit_periods ?? []).map(p => `${formatDate(p.start)}–${formatDate(p.end)}`).join(', ');
  const early = (sv.on_account ?? 0) >= 0.005
    ? `. ${formatCurrency(sv.on_account ?? 0)} הופקדו לפני גיל ${sv.on_account_age}, לפני שחלה חובת הפקדה, והם מנוכים מהפיצויים`
    : '';
  return (sv.section_14_partial
    ? `סעיף 14 עומד בתקופת ההפקדות (${spans}): ${paid}, ${required} באותה תקופה`
    : `סעיף 14 עומד: ${paid}, ${required}`) + early;
};

export const SeveranceBreakdown: React.FC<{
  severance: SeveranceResult;
  recreation?: RecreationResult;
  /** Claimed amount (after limitation and deductions) from claim_summary */
  claimAmount?: number;
  /** Start of the general limitation window (contributions path only: resignation) */
  windowStart?: string;
  /** Amount after limitation (SSOT limitation_results.per_right.severance) */
  afterLimitation?: number;
}> = ({ severance, recreation, claimAmount, windowStart, afterLimitation }) => {
  const screen = useRightScreen('severance');
  // Translate path to Hebrew
  const pathLabels: Record<string, string> = {
    contributions: 'הפרשות לפי צו ההרחבה',
    section_14_holds: 'סעיף 14 עומד',
    section_14_falls: 'סעיף 14 נופל',
  };

  // Translate termination reason
  const terminationLabels: Record<string, string> = {
    fired: 'פוטר',
    resigned: 'התפטר',
    resigned_as_fired: 'התפטר בדין מפוטר',
    other_stop: 'הפסקת עבודה אחרת',
  };

  // Translate industry
  const industryLabels: Record<string, string> = {
    general: 'כללי',
    construction: 'בנייה',
    agriculture: 'חקלאות',
    metal: 'מתכת, חשמל ואלקטרוניקה',
    wood: 'עץ (עד 20 עובדים)',
    wood_large: 'עץ (מעל 20 עובדים)',
    metal_large: 'מתכת (מעל 20 עובדים)',
    garages: 'מוסכים',
    gardening: 'גננות ונוי',
    halls: 'אולמות וגני אירועים',
    cleaning: 'ניקיון',
  };

  // Translate salary method
  const salaryMethodLabels: Record<string, string> = {
    last_salary: 'השכר האחרון, לכל תקופת העבודה',
    before_reduction: 'השכר האחרון, ולפני הפחתת שכר השכר ערב ההפחתה',
  };

  // The order's supplements inside the determining wage
  const lastWage = severance.last_salary_info?.pmrs_used?.[0];
  const supplements = [
    lastWage?.seniority_supplement ? `תוספת ותק ${formatCurrency(lastWage.seniority_supplement)}` : '',
    lastWage?.family_supplement ? `תוספת משפחה ${formatCurrency(lastWage.family_supplement)}` : '',
  ].filter(Boolean);

  // Less than a year of work: no severance under the law, the order's contributions only
  const pathLabel = severance.contributions_only
    ? 'הפרשות לפי צו ההרחבה (פחות משנת עבודה)'
    : pathLabels[severance.path] || severance.path;
  const isContributionsPath = severance.path === 'contributions';
  const showOTRow = severance.ot_addition !== null;
  const isRecreationPending = !!(severance.recreation_addition?.recreation_pending);
  const showRecreationRow = severance.recreation_addition !== null;

  // Detail columns for monthly breakdown
  const detailColumns = [
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>חודש</span>,
      key: 'month',
      render: (_: unknown, record: SeveranceMonthlyDetail) => (
        <span style={{ color: 'var(--c-text)' }}>{formatMonth(record.month)}</span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>היקף משרה</span>,
      key: 'scope',
      render: (_: unknown, record: SeveranceMonthlyDetail) => (
        <span style={{ color: 'var(--c-text)' }}>
          {(record.job_scope * 100).toFixed(1)}%
        </span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>שכר קובע</span>,
      key: 'salary',
      render: (_: unknown, record: SeveranceMonthlyDetail) => (
        <span className="ltr-number" style={{ color: 'var(--c-text)' }}>
          {formatCurrency(record.salary_used)}
        </span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>סכום</span>,
      key: 'amount',
      render: (_: unknown, record: SeveranceMonthlyDetail) => (
        <span className="ltr-number" style={{ color: 'var(--c-accent)', fontWeight: 'bold' }}>
          {formatCurrency(record.amount)}
        </span>
      ),
    },
  ];

  // Monthly rows: on resignation the claim is the required contributions (each month's actual
  // salary × contribution rate); otherwise the full severance (last salary × 8.333%).
  const shownSection = isContributionsPath ? severance.required_contributions : severance.full_severance;
  const allMonthlyDetails = shownSection.base_monthly_detail
    .slice()
    .sort((a, b) => a.month[0] !== b.month[0] ? a.month[0] - b.month[0] : a.month[1] - b.month[1]);

  // Only the contributions path is subject to limitation (general); time-barred months go into the drawer
  const limited = isContributionsPath && severance.limitation_type === 'general';
  const isExpired = (d: SeveranceMonthlyDetail) => limited && monthClaimStatus(d.month, windowStart) === 'excluded';
  const expiredDetails = allMonthlyDetails.filter(isExpired);
  const activeDetails = allMonthlyDetails.filter(d => !isExpired(d));

  const yearItems = (details: SeveranceMonthlyDetail[], sums: ScreenYearData[]) => {
    const byYear: Record<number, SeveranceMonthlyDetail[]> = {};
    for (const detail of details) {
      const yr = detail.month[0];
      if (!byYear[yr]) byYear[yr] = [];
      byYear[yr].push(detail);
    }
    return Object.entries(byYear)
      .sort(([a], [b]) => Number(a) - Number(b))
      .map(([yearStr, yearDetails]) => {
        const year = Number(yearStr);
        // the year's sum and average scope: SSOT layer 8 (presentation.screen.severance)
        const sum = sums.find(y => y.year === year);
        const yearTotal = sum?.total ?? 0;
        const avgScope = sum?.averages.scope ?? 0;

        return {
          key: String(year),
          label: (
            <Space>
              <span>{year}</span>
              <Tag>{countText(yearDetails.length, 'חודש אחד', 'חודשים')}</Tag>
              <Tag>היקף ממוצע {(avgScope * 100).toFixed(1)}%</Tag>
              <Tag color="gold">{formatCurrency(yearTotal)}</Tag>
            </Space>
          ),
          children: (
            <Table
              dataSource={yearDetails.map((d, i) => ({ ...d, key: i }))}
              columns={detailColumns}
              pagination={false}
              size="small"
            />
          ),
        };
      });
  };
  const limitationCut = limited && afterLimitation !== undefined
    && Math.abs(afterLimitation - severance.claim_before_deductions) >= 0.005;

  // Summary table columns
  const summaryColumns = [
    {
      title: '',
      dataIndex: 'label',
      key: 'label',
      render: (v: string) => <span style={{ color: 'var(--c-text)' }}>{v}</span>,
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>פיצויים על פי חוק</span>,
      dataIndex: 'full',
      key: 'full',
      render: (v: number | string) => (
        <span className="ltr-number" style={{ color: 'var(--c-text)' }}>
          {typeof v === 'string' ? v : formatCurrency(v)}
        </span>
      ),
    },
    {
      title: <span style={{ color: 'var(--c-text-2)' }}>הפרשות לפי צו ההרחבה</span>,
      dataIndex: 'required',
      key: 'required',
      render: (v: number | string) => (
        <span className="ltr-number" style={{ color: 'var(--c-text)' }}>
          {typeof v === 'string' ? v : formatCurrency(v)}
        </span>
      ),
    },
    ...(isContributionsPath ? [{
      title: <span style={{ color: 'var(--c-text-2)' }}>תביעה</span>,
      dataIndex: 'claim',
      key: 'claim',
      render: (v: number | undefined) => v !== undefined ? (
        <span className="ltr-number" style={{ color: 'var(--c-accent)', fontWeight: 'bold' }}>{formatCurrency(v)}</span>
      ) : <span>—</span>,
    }] : []),
  ];

  const summaryData = [
    {
      key: 'base',
      label: 'בסיס',
      full: severance.full_severance.base_total,
      required: severance.required_contributions.base_total,
      claim: isContributionsPath ? severance.claim_before_deductions : undefined,
    },
    ...(showOTRow ? [{
      key: 'ot',
      label: 'שע"נ (6%)',
      full: severance.full_severance.ot_total,
      required: severance.required_contributions.ot_total,
      claim: undefined,
    }] : []),
    ...(showRecreationRow ? [{
      key: 'recreation',
      label: 'הבראה (8.333%)',
      full: isRecreationPending ? 'ממתין לחישוב' : severance.recreation_addition?.total ?? 0,
      required: isRecreationPending ? 'ממתין לחישוב' : severance.recreation_addition?.total ?? 0,
      claim: undefined,
    }] : []),
    {
      key: 'total',
      label: limitationCut ? 'סה"כ לפני התיישנות' : 'סה"כ',
      full: severance.full_severance.grand_total,
      required: severance.required_contributions.grand_total,
      claim: isContributionsPath ? (limitationCut ? severance.claim_before_deductions : severance.total_claim) : undefined,
    },
    ...(severance.path === 'section_14_holds' && (severance.section_14_covered ?? 0) >= 0.005 ? [{
      key: 'section14',
      label: 'החלק שההפקדות באות במקומו (סעיף 14)',
      full: -(severance.section_14_covered ?? 0),
      required: '',
      claim: undefined,
    }] : []),
    ...(limitationCut ? [{
      key: 'after',
      label: 'אחרי התיישנות',
      full: '',
      required: '',
      claim: afterLimitation,
    }] : []),
  ];

  return (
    <Card
      extra={<BackgroundLink topic="severance" />}
      title={
        <Space>
          <SafetyOutlined />
          <span>פיצויי פיטורין — {pathLabel}</span>
          <LegalSourceTip topic="severance" />
          <ClaimTag amount={claimAmount ?? severance.total_claim} />
        </Space>
      }
      className="results-card"
    >
      {/* Basic details */}
      <Descriptions
        column={5}
        size="small"
        style={{ marginBottom: 16 }}
        labelStyle={{ color: 'var(--c-text-2)' }}
        contentStyle={{ color: 'var(--c-text)' }}
      >
        <Descriptions.Item label="סיבת סיום">
          {terminationLabels[severance.termination_reason] || severance.termination_reason}
        </Descriptions.Item>
        <Descriptions.Item label="ענף">
          {industryLabels[severance.industry] || severance.industry}
        </Descriptions.Item>
        {isContributionsPath ? (
          <>
            <Descriptions.Item label="שיעור הפרשה">
              {(severance.contribution_rate * 100).toFixed(2)}%
            </Descriptions.Item>
            <Descriptions.Item label="שכר קובע">השכר בפועל של כל חודש</Descriptions.Item>
          </>
        ) : (
          <>
            <Descriptions.Item label="שיעור פיצויים">
              {(severance.severance_rate * 100).toFixed(1)}%
            </Descriptions.Item>
            <Descriptions.Item label="שכר קובע">
              <span className="ltr-number">{formatCurrency(severance.last_salary_info.last_salary)}</span>
              {supplements.length > 0 && ` (כולל ${supplements.join(' ו')})`}
            </Descriptions.Item>
            <Descriptions.Item label="שיטת חישוב שכר">
              {salaryMethodLabels[severance.last_salary_info.method] || severance.last_salary_info.method}
            </Descriptions.Item>
          </>
        )}
      </Descriptions>

      {/* Section 14 comparison alert */}
      {severance.section_14_comparison && (
        <Alert
          type={severance.section_14_comparison.status === 'holds' ? 'success' : 'warning'}
          showIcon
          style={{ marginBottom: 16 }}
          message={section14Text(severance)}
        />
      )}

      {/* Yearly details (collapsed by default); time-barred months in the grey drawer */}
      {expiredDetails.length > 0 && (
        <ExpiredDrawer
          range={yearsRange(expiredDetails.map(d => d.month[0]))}
          amount={screen.expired_total}
        >
          <Collapse defaultActiveKey={[]} items={yearItems(expiredDetails, screen.expired_years)} />
        </ExpiredDrawer>
      )}
      <Collapse defaultActiveKey={[]} items={yearItems(activeDetails, screen.active_years)} style={{ marginBottom: 16 }} />

      {/* Summary table */}
      <Table
        dataSource={summaryData}
        columns={summaryColumns}
        pagination={false}
        size="small"
        rowClassName={(record) => record.key === 'total' || record.key === 'after' ? 'summary-total-row' : ''}
        style={{ background: 'rgba(154, 123, 47, 0.05)' }}
      />

      {/* The order's contributions of a continuous employment short of a year (path B, after a break) */}
      {severance.short_period_contributions && (
        <Collapse
          defaultActiveKey={[]}
          style={{ marginTop: 12 }}
          items={[{
            key: 'short',
            label: (
              <Space>
                <span>הפרשות לפי צו ההרחבה לתקופת עבודה של פחות משנה (לפני התיישנות)</span>
                <Tag color="gold">{formatCurrency(severance.short_period_contributions.grand_total)}</Tag>
              </Space>
            ),
            children: (
              <Table
                dataSource={severance.short_period_contributions.base_monthly_detail.map((d, i) => ({ ...d, key: i }))}
                columns={detailColumns}
                pagination={false}
                size="small"
              />
            ),
          }]}
        />
      )}

      {/* OT Addition Collapse (cleaning industry only) */}
      {severance.ot_addition && (
        <Collapse
          defaultActiveKey={[]}
          style={{ marginTop: 12 }}
          items={[{
            key: 'ot',
            label: (
              <Space>
                <span>תוספת שעות נוספות לפיצויים — 6%</span>
                <Tag color="gold">{formatCurrency(severance.ot_addition.total)}</Tag>
              </Space>
            ),
            children: (
              <Table
                dataSource={severance.ot_addition.monthly_detail.map((d, i) => ({ ...d, key: i }))}
                columns={[
                  {
                    title: <span style={{ color: 'var(--c-text-2)' }}>חודש</span>,
                    key: 'month',
                    render: (_: unknown, record: OtAdditionMonthlyDetail) => (
                      <span style={{ color: 'var(--c-text)' }}>{formatMonth(record.month)}</span>
                    ),
                  },
                  {
                    title: <span style={{ color: 'var(--c-text-2)' }}>שע"נ חודשי ברוטו</span>,
                    key: 'full_ot',
                    render: (_: unknown, record: OtAdditionMonthlyDetail) => (
                      <span className="ltr-number" style={{ color: 'var(--c-text)' }}>
                        {formatCurrency(record.full_ot_monthly_pay)}
                      </span>
                    ),
                  },
                  {
                    title: <span style={{ color: 'var(--c-text-2)' }}>היקף משרה</span>,
                    key: 'scope',
                    render: (_: unknown, record: OtAdditionMonthlyDetail) => (
                      <span style={{ color: 'var(--c-text)' }}>{(record.job_scope * 100).toFixed(1)}%</span>
                    ),
                  },
                  {
                    title: <span style={{ color: 'var(--c-text-2)' }}>סכום</span>,
                    key: 'amount',
                    render: (_: unknown, record: OtAdditionMonthlyDetail) => (
                      <span className="ltr-number" style={{ color: 'var(--c-accent)', fontWeight: 'bold' }}>
                        {formatCurrency(record.amount)}
                      </span>
                    ),
                  },
                ]}
                pagination={false}
                size="small"
              />
            ),
          }]}
        />
      )}

      {/* Recreation Addition Collapse (cleaning industry only) */}
      {severance.recreation_addition && (
        <Collapse
          defaultActiveKey={[]}
          style={{ marginTop: 12 }}
          items={[{
            key: 'rec',
            label: (
              <Space>
                <span>תוספת הבראה לפיצויים — 8.333%</span>
                {!severance.recreation_addition.recreation_pending && (
                  <Tag color="gold">{formatCurrency(severance.recreation_addition.total)}</Tag>
                )}
              </Space>
            ),
            children: severance.recreation_addition.recreation_pending ? (
              <Alert
                type="warning"
                showIcon
                message="ההבראה עוד לא חושבה. הסכום יתעדכן מעצמו."
              />
            ) : recreation ? (
              <Table
                dataSource={recreation.years.flatMap((year, yi) =>
                  year.segments.length <= 1
                    ? [{
                        key: `y${yi}`,
                        period: `שנה ${year.year_number} (${formatDate(year.year_start)}–${formatDate(year.year_end)})`,
                        entitled_days: year.entitled_days,
                        day_value: year.segments[0]?.day_value ?? 0,
                        weight: null as string | null,
                        amount: year.entitled_value,
                      }]
                    : year.segments.map((seg, si) => ({
                        key: `y${yi}s${si}`,
                        period: `שנה ${year.year_number} — ${formatDate(seg.segment_start)}–${formatDate(seg.segment_end)}`,
                        entitled_days: year.entitled_days,
                        day_value: seg.day_value,
                        weight: `${(seg.weight * 100).toFixed(1)}%`,
                        amount: seg.segment_value,
                      }))
                )}
                columns={[
                  {
                    title: <span style={{ color: 'var(--c-text-2)' }}>תקופה</span>,
                    dataIndex: 'period',
                    key: 'period',
                    render: (v: string) => <span style={{ color: 'var(--c-text)' }}>{v}</span>,
                  },
                  {
                    title: <span style={{ color: 'var(--c-text-2)' }}>ימים מזכים</span>,
                    dataIndex: 'entitled_days',
                    key: 'days',
                    render: (v: number) => <span style={{ color: 'var(--c-text)' }}>{v.toFixed(2)}</span>,
                  },
                  {
                    title: <span style={{ color: 'var(--c-text-2)' }}>ערך יום</span>,
                    dataIndex: 'day_value',
                    key: 'dv',
                    render: (v: number) => (
                      <span className="ltr-number" style={{ color: 'var(--c-text)' }}>
                        {formatCurrency(v)}
                      </span>
                    ),
                  },
                  {
                    title: <span style={{ color: 'var(--c-text-2)' }}>משקל</span>,
                    dataIndex: 'weight',
                    key: 'wt',
                    render: (v: string | null) => (
                      <span style={{ color: 'var(--c-text-2)' }}>{v ?? '—'}</span>
                    ),
                  },
                  {
                    title: <span style={{ color: 'var(--c-text-2)' }}>סכום</span>,
                    dataIndex: 'amount',
                    key: 'amt',
                    render: (v: number) => (
                      <span className="ltr-number" style={{ color: 'var(--c-accent)', fontWeight: 'bold' }}>
                        {formatCurrency(v)}
                      </span>
                    ),
                  },
                ]}
                pagination={false}
                size="small"
              />
            ) : (
              <Alert type="info" showIcon message="נתוני ההבראה אינם זמינים." />
            ),
          }]}
        />
      )}
    </Card>
  );
};
