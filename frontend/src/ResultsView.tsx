/**
 * ResultsView - תצוגת תוצאות אשף התביעות
 *
 * מציג את תוצאות החישוב בצורה מעוצבת ומאורגנת.
 */

import type { VacationUsedDaysValue } from './utils/vacationUsedDays';
import {
  Collapse,
  Typography,
  Alert,
  Button,
} from 'antd';
import {
  DownloadOutlined,
} from '@ant-design/icons';
import type { LodgingInput, EmploymentPeriod, WorkPattern } from './types';
import type { ClaimSummary, OvertimeResult, ShiftData, WeekData, HolidaysResult, SeveranceResult, RecreationResult, VacationResult, PensionResult, TrainingFundResult, TravelResult, MealAllowanceResult, LimitationResults, TotalEmployment, SeniorityTotals, DeductionResult, EffectivePeriodData, PeriodMonthRecord, MonthAggregate } from './results/types';
import { PATTERN_HOLIDAY_NOTE } from './results/format';
import { SummaryCard } from './results/SummaryCard';
import { RightsTable } from './results/RightsTable';
import { SalaryBreakdown } from './results/SalaryBreakdown';
import { JobScopeDisplay } from './results/JobScopeDisplay';
import { OvertimeBreakdown } from './results/overtime/OvertimeBreakdown';
import { HolidaysBreakdown } from './results/rights/HolidaysBreakdown';
import { SeveranceBreakdown } from './results/rights/SeveranceBreakdown';
import { RecreationBreakdown } from './results/rights/RecreationBreakdown';
import { PensionBreakdown } from './results/rights/PensionBreakdown';
import { TrainingFundBreakdown } from './results/rights/TrainingFundBreakdown';
import { VacationBreakdown } from './results/rights/VacationBreakdown';
import { TravelBreakdown } from './results/rights/TravelBreakdown';
import { MealAllowanceBreakdown } from './results/rights/MealAllowanceBreakdown';
import { LimitationTimeline } from './results/LimitationTimeline';
import { EmploymentDetails } from './results/EmploymentDetails';
import { ExcelExportButton } from './results/ExcelExportButton';

const { Title } = Typography;

interface ResultsViewProps {
  ssot: {
    claim_summary?: ClaimSummary;
    rights_results?: {
      overtime?: OvertimeResult;
      holidays?: HolidaysResult;
      severance?: SeveranceResult;
      recreation?: RecreationResult;
      vacation?: VacationResult;
      pension?: PensionResult;
      training_fund?: TrainingFundResult;
      travel?: TravelResult;
      meal_allowance?: MealAllowanceResult;
    };
    limitation_results?: LimitationResults;
    total_employment?: TotalEmployment;
    seniority_totals?: SeniorityTotals;
    deduction_results?: Record<string, DeductionResult>;
    shifts?: ShiftData[];
    weeks?: WeekData[];
    effective_periods?: EffectivePeriodData[];
    pattern_holidays?: { date: string; name: string; effective_period_id: string; pattern_hours: number }[];
    period_month_records?: PeriodMonthRecord[];
    month_aggregates?: MonthAggregate[];
  };
  input?: {
    lodging_input?: LodgingInput | null;
    employment_periods?: EmploymentPeriod[];
    work_patterns?: WorkPattern[];
  };
  vacationUsedDays?: VacationUsedDaysValue;
  onApplyVacationUsedDays?: (next: VacationUsedDaysValue) => void;
  recalculating?: boolean;
}

// ============================================================================
// Main Component
// ============================================================================

const ResultsView: React.FC<ResultsViewProps> = ({ ssot, input: _input, vacationUsedDays, onApplyVacationUsedDays, recalculating }) => {
  const {
    claim_summary,
    rights_results,
    limitation_results,
    total_employment,
    seniority_totals,
    deduction_results,
    shifts,
    weeks,
    effective_periods,
    period_month_records,
    month_aggregates,
    pattern_holidays,
  } = ssot;

  // Extract limitation windows for passing to components
  const generalWindow = limitation_results?.windows?.find(w => w.type_id === 'general');
  const filingDate = limitation_results?.timeline_data?.filing_date;

  return (
    <div className="results-view">
      <Title level={2} style={{ color: 'var(--c-warn)', textAlign: 'center', marginBottom: 24 }}>
        תוצאות החישוב
      </Title>

      {/* א. Summary Card */}
      {claim_summary && <div style={{ marginBottom: 24 }}><SummaryCard summary={claim_summary} /></div>}

      {pattern_holidays && pattern_holidays.length > 0 && (
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 24 }}
          message={`${pattern_holidays.length} ימי חג חלו בימי עבודה לפי הדפוס ולא נספרו כימי עבודה`}
          description={PATTERN_HOLIDAY_NOTE + ' הפירוט בכרטיס דמי החגים.'}
        />
      )}

      {/* ב. Rights Table */}
      {claim_summary?.per_right && claim_summary.per_right.length > 0 && (
        <div style={{ marginBottom: 24 }}><RightsTable rights={claim_summary.per_right} deductionResults={deduction_results} /></div>
      )}

      {/* ב1. Excel appendix export */}
      {claim_summary && (
        <div style={{ marginBottom: 24 }}>
          <ExcelExportButton
            ssot={ssot}
            workerName={claim_summary.employment_summary?.worker_name}
            defendantName={claim_summary.employment_summary?.defendant_name}
          />
        </div>
      )}

      {/* ב2. Limitation Timeline */}
      {limitation_results && limitation_results.windows?.length > 0 && (
        <div style={{ marginBottom: 24 }}>
          <LimitationTimeline limitation={limitation_results} rights={claim_summary?.per_right} />
        </div>
      )}

      {/* ג. Salary Breakdown */}
      {(effective_periods?.length || period_month_records?.length) && (
        <div style={{ marginBottom: 24 }}>
          <SalaryBreakdown
            effectivePeriods={effective_periods}
            periodMonthRecords={period_month_records}
          />
        </div>
      )}

      {/* ג2. Job Scope Display */}
      {month_aggregates && month_aggregates.length > 0 && (
        <div style={{ marginBottom: 24 }}>
          <JobScopeDisplay monthAggregates={month_aggregates} />
        </div>
      )}

      {/* ד. Overtime Breakdown */}
      {rights_results?.overtime && (
        <div style={{ marginBottom: 24 }}>
          <OvertimeBreakdown
            overtime={rights_results.overtime}
            shifts={shifts}
            weeks={weeks}
            effectivePeriods={effective_periods}
            periodMonthRecords={period_month_records}
          />
        </div>
      )}

      {/* ה. Holidays Breakdown */}
      {rights_results?.holidays && (
        <div style={{ marginBottom: 24 }}>
          <HolidaysBreakdown
            holidays={rights_results.holidays}
            limitation={limitation_results?.per_right?.holidays}
            generalWindow={generalWindow}
            filingDate={filingDate}
          />
        </div>
      )}

      {/* ו. Severance Breakdown */}
      {rights_results?.severance?.eligible && (
        <div style={{ marginBottom: 24 }}>
          <SeveranceBreakdown
            severance={rights_results.severance}
            recreation={rights_results.recreation}
          />
        </div>
      )}

      {/* ז. Recreation Breakdown */}
      {rights_results?.recreation && (
        <div style={{ marginBottom: 24 }}>
          <RecreationBreakdown
            recreation={rights_results.recreation}
            limitation={limitation_results?.per_right?.recreation}
            generalWindow={generalWindow}
            filingDate={filingDate}
          />
        </div>
      )}

      {/* ז2. Pension Breakdown */}
      {rights_results?.pension && rights_results.pension.entitled && (
        <div style={{ marginBottom: 24 }}>
          <PensionBreakdown
            pension={rights_results.pension}
            limitation={limitation_results?.per_right?.pension}
            generalWindow={generalWindow}
            filingDate={filingDate}
          />
        </div>
      )}

      {/* ז3. Training Fund Breakdown */}
      {rights_results?.training_fund && (
        <div style={{ marginBottom: 24 }}>
          <TrainingFundBreakdown
            trainingFund={rights_results.training_fund}
            limitation={limitation_results?.per_right?.training_fund}
            generalWindow={generalWindow}
            filingDate={filingDate}
          />
        </div>
      )}

      {/* ז4. Travel Breakdown */}
      {rights_results?.travel && rights_results.travel.grand_total_value > 0 && (
        <div style={{ marginBottom: 24 }}>
          <TravelBreakdown
            travel={rights_results.travel}
            limitation={limitation_results?.per_right?.travel}
            generalWindow={generalWindow}
          />
        </div>
      )}

      {/* ז5. Meal Allowance Breakdown */}
      {rights_results?.meal_allowance?.entitled && (
        <div style={{ marginBottom: 24 }}>
          <MealAllowanceBreakdown
            mealAllowance={rights_results.meal_allowance}
            limitation={limitation_results?.per_right?.meal_allowance}
            generalWindow={generalWindow}
          />
        </div>
      )}

      {/* ח. Vacation Breakdown */}
      {rights_results?.vacation && (
        <div style={{ marginBottom: 24 }}>
          <VacationBreakdown
            vacation={rights_results.vacation}
            limitation={limitation_results?.per_right?.vacation}
            vacationWindow={limitation_results?.windows?.find(w => w.type_id === 'vacation')}
            filingDate={limitation_results?.timeline_data?.filing_date}
            usedDays={vacationUsedDays}
            onApplyUsedDays={onApplyVacationUsedDays}
            recalculating={recalculating}
          />
        </div>
      )}

      {/* ח. Employment Details */}
      {(total_employment || seniority_totals) && (
        <div style={{ marginBottom: 24 }}><EmploymentDetails employment={total_employment} seniority={seniority_totals} /></div>
      )}

      {/* ט. Raw JSON for debugging */}
      <Collapse
        items={[
          {
            key: 'debug',
            label: 'נתונים גולמיים (למפתחים)',
            children: (
              <div className="json-display">
                <pre>{JSON.stringify(ssot, null, 2)}</pre>
              </div>
            ),
          },
        ]}
        defaultActiveKey={[]}
        style={{ marginTop: 24 }}
      />

      {/* Export buttons */}
      <div style={{ display: 'flex', gap: 8, marginTop: 16 }}>
        <Button
          size="small"
          icon={<DownloadOutlined />}
          onClick={() => {
            const summary = {
              claim_summary: ssot.claim_summary,
              rights_results: ssot.rights_results,
              limitation_results: ssot.limitation_results,
              deduction_results: ssot.deduction_results,
              total_employment: ssot.total_employment,
              seniority_totals: ssot.seniority_totals,
              effective_periods: ssot.effective_periods,
            };
            const blob = new Blob([JSON.stringify(summary, null, 2)], { type: 'application/json' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'claims-wizard-results.json';
            a.click();
            URL.revokeObjectURL(url);
          }}
        >
          ייצוא תוצאות
        </Button>
        <Button
          size="small"
          icon={<DownloadOutlined />}
          onClick={() => {
            const blob = new Blob([JSON.stringify(ssot, null, 2)], { type: 'application/json' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'claims-wizard-ssot-full.json';
            a.click();
            URL.revokeObjectURL(url);
          }}
        >
          ייצוא כל נתוני החישוב
        </Button>
      </div>
    </div>
  );
};

export default ResultsView;
