/**
 * ResultsView - תצוגת תוצאות אשף התביעות
 *
 * מציג את תוצאות החישוב בצורה מעוצבת ומאורגנת.
 */

import { Fragment, type ReactNode } from 'react';
import { readUsedDays } from './utils/vacationUsedDays';
import type { VacationUsedDaysValue } from './utils/vacationUsedDays';
import {
  Typography,
  Alert,
  Button,
  FloatButton,
} from 'antd';
import {
  DownloadOutlined,
  ArrowUpOutlined,
} from '@ant-design/icons';
import type { AlternativeOptions, SSOTInput, WorkSite } from './types';
import { AlternativeHeader } from './results/AlternativeHeader';
import type { ClaimSummary, OvertimeResult, ShiftData, WeekData, HolidaysResult, SeveranceResult, RecreationResult, VacationResult, PensionResult, TrainingFundResult, TravelResult, TravelTimeResult, MealAllowanceResult, SeniorityBonusResult, IndustryAllowanceResult, LimitationResults, TotalEmployment, SeniorityTotals, DeductionResult, EffectivePeriodData, PeriodMonthRecord, MonthAggregate } from './results/types';
import { SummaryCard } from './results/SummaryCard';
import { RightsTable } from './results/RightsTable';
import { SalaryBreakdown } from './results/SalaryBreakdown';
import { NetGrossCard } from './results/NetGrossCard';
import type { PresentationData } from './results/presentationTypes';
import { ClaimAmountsContext, PresentationContext } from './results/presentationContext';
import { JobScopeDisplay } from './results/JobScopeDisplay';
import { MonthlyHoursCard } from './results/MonthlyHoursCard';
import { OvertimeBreakdown } from './results/overtime/OvertimeBreakdown';
import { HolidaysBreakdown } from './results/rights/HolidaysBreakdown';
import { SeveranceBreakdown } from './results/rights/SeveranceBreakdown';
import { RecreationBreakdown } from './results/rights/RecreationBreakdown';
import { PensionBreakdown } from './results/rights/PensionBreakdown';
import { TrainingFundBreakdown } from './results/rights/TrainingFundBreakdown';
import { VacationBreakdown } from './results/rights/VacationBreakdown';
import { TravelBreakdown } from './results/rights/TravelBreakdown';
import { MealAllowanceBreakdown } from './results/rights/MealAllowanceBreakdown';
import { SeniorityBonusBreakdown } from './results/rights/SeniorityBonusBreakdown';
import { TravelTimeBreakdown } from './results/rights/TravelTimeBreakdown';
import { IndustryAllowanceBreakdown } from './results/rights/IndustryAllowanceBreakdown';
import { ALLOWANCE_TITLES } from './results/allowanceTitles';
import { sortByRightsOrder } from './results/rightsOrder';
import { LimitationTimeline, LimitationNoteCard } from './results/LimitationTimeline';
import { limitationReason, plainReason } from './results/whyNot';
import { usePreferences } from './preferences';
import { EmploymentDetails } from './results/EmploymentDetails';
import { DETAILED_EXCEL, ExcelExportButton } from './results/ExcelExportButton';
import { AffidavitExportButton } from './results/AffidavitExportButton';
import { ClaimExportButton } from './results/ClaimExportButton';
import { ResultNotices } from './results/ResultNotices';
import type { ClaimInput } from './results/claimWarnings';
import { SectionLabel } from './results/SectionLabel';
import { LegalIndustryContext } from './legal/legalHelp';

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
      seniority_bonus?: SeniorityBonusResult;
      annual_grant?: IndustryAllowanceResult;
      daily_meals?: IndustryAllowanceResult;
      travel_time?: TravelTimeResult;
      shift_supplement?: IndustryAllowanceResult;
      meal_money?: IndustryAllowanceResult;
      family_allowance?: IndustryAllowanceResult;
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
    input_normalizations?: { rule: string; entered?: unknown; used?: unknown }[];
    presentation?: PresentationData;
    input?: {
      case_metadata?: { case_name?: string };
      personal_details?: { marital_status?: string | null };
      industry?: string;
      work_sites?: WorkSite[];
      termination_reason?: string | null;
      right_toggles?: Record<string, Record<string, boolean>>;
      right_specific_inputs?: Record<string, Record<string, unknown>>;
    };
  };
  /** The case as it is in the form (saved in the full export, so the file can be loaded back) */
  input?: SSOTInput;
  /** The open client: its earlier export files are replaced by new ones */
  caseId?: string | null;
  vacationUsedDays?: VacationUsedDaysValue;
  onApplyVacationUsedDays?: (next: VacationUsedDaysValue) => void;
  recalculating?: boolean;
  /** The alternative calculation (results side panel): its own title and header, Excel only */
  alternative?: { options: AlternativeOptions; regularTotal: number; onBack: () => void };
}

// ============================================================================
// Main Component
// ============================================================================

const ResultsView: React.FC<ResultsViewProps> = ({ ssot, input, caseId, vacationUsedDays, onApplyVacationUsedDays, recalculating, alternative }) => {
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
  } = ssot;

  // Extract limitation windows for passing to components
  const generalWindow = limitation_results?.windows?.find(w => w.type_id === 'general');

  // Claimed amount per right (after limitation and deductions), as in the rights table
  const claimAmounts = Object.fromEntries((claim_summary?.per_right ?? []).map(r => [r.right_id, r.after_deductions]));
  const claimFor = (rightId: string): number | undefined => claimAmounts[rightId];

  // Export file names carry the case name (sanitized for file systems)
  const caseName = ssot.input?.case_metadata?.case_name?.trim() || '';
  const safeCaseName = [...caseName].filter(c => c >= ' ').join('').replace(/[\\/:*?"<>|]+/g, '_').replace(/\s+/g, ' ').slice(0, 80).trim();
  const exportName = (suffix: string) => (safeCaseName ? `${safeCaseName} - ${suffix}.json` : `${suffix}.json`);
  const downloadJson = (data: unknown, fileName: string) => {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = fileName;
    a.click();
    URL.revokeObjectURL(url);
  };
  const filingDate = limitation_results?.timeline_data?.filing_date;
  // A right switched off in the form is not claimed: its card is not shown
  const { prefs } = usePreferences();
  const isOff = (rightId: string) => ssot.input?.right_toggles?.[rightId]?.enabled === false;
  // Severance is claimed but not calculated: no termination reason in the case input
  const severanceMissingReason = !!ssot.input && !ssot.input.termination_reason
    && !isOff('severance') && !rights_results?.severance;

  // Nothing cut by limitation: the limitation card is left out (unless switched on), the summary says why
  const limitationExcluded = (claim_summary?.per_right ?? []).reduce((sum, r) => sum + (r.limitation_excluded || 0), 0);
  const limitationNote = limitationReason(limitation_results, limitationExcluded);
  const showLimitationCard = !limitationNote || prefs.show_unaffected_limitation;
  // Rights claimed in the form but not due: no section, a reason under the rights table
  const notDue: { name: string; reason: string }[] = [];
  const sev = rights_results?.severance;
  if (sev && !sev.eligible && sev.ineligible_reason && !isOff('severance') && !severanceMissingReason) {
    notDue.push({ name: 'פיצויי פיטורים', reason: plainReason(sev.ineligible_reason) });
  }
  const rec = rights_results?.recreation;
  if (rec && !rec.entitled && rec.not_entitled_reason && rec.not_entitled_reason !== 'disabled' && !isOff('recreation')) {
    notDue.push({ name: 'דמי הבראה', reason: plainReason(rec.not_entitled_reason) });
  }
  const tf = rights_results?.training_fund;
  if (tf && !tf.eligible && tf.ineligible_reason && !isOff('training_fund')) {
    notDue.push({ name: 'קרן השתלמות', reason: plainReason(tf.ineligible_reason) });
  }

  // One entry per right section; rendered in the claim order (results/rightsOrder.ts)
  const rightSections: Record<string, ReactNode> = {
    // ד. Overtime Breakdown
    overtime: (rights_results?.overtime && (
        <div id="right-overtime" data-nav-label="שעות נוספות" className="right-section" style={{ marginBottom: 24 }}>
          <OvertimeBreakdown
            overtime={rights_results.overtime}
            shifts={shifts}
            weeks={weeks}
            effectivePeriods={effective_periods}
            periodMonthRecords={period_month_records}
            claimAmount={claimFor('overtime')}
            afterLimitation={limitation_results?.per_right?.overtime?.claimable_amount}
            windowStart={generalWindow?.claim_start}
            partialMonths={limitation_results?.per_right?.overtime?.partial_months}
          />
        </div>
      )),
    // ה. Holidays Breakdown
    holidays: (rights_results?.holidays && (
        <div id="right-holidays" data-nav-label="דמי חגים" className="right-section" style={{ marginBottom: 24 }}>
          <HolidaysBreakdown
            holidays={rights_results.holidays}
            limitation={limitation_results?.per_right?.holidays}
            generalWindow={generalWindow}
            filingDate={filingDate}
            claimAmount={claimFor('holidays')}
          />
        </div>
      )),
    // ו. Severance Breakdown
    severance: (rights_results?.severance?.eligible && (
        <div id="right-severance" data-nav-label="פיצויי פיטורין" className="right-section" style={{ marginBottom: 24 }}>
          <SeveranceBreakdown
            severance={rights_results.severance}
            recreation={rights_results.recreation}
            claimAmount={claimFor('severance')}
            windowStart={generalWindow?.claim_start}
            afterLimitation={limitation_results?.per_right?.severance?.claimable_amount}
          />
        </div>
      )),
    // ז. Recreation Breakdown
    recreation: (rights_results?.recreation && !isOff('recreation') && (
        <div id="right-recreation" data-nav-label="דמי הבראה" className="right-section" style={{ marginBottom: 24 }}>
          <RecreationBreakdown
            recreation={rights_results.recreation}
            limitation={limitation_results?.per_right?.recreation}
            generalWindow={generalWindow}
            filingDate={filingDate}
          />
        </div>
      )),
    // ז2. Pension Breakdown
    pension: (rights_results?.pension && rights_results.pension.entitled && (
        <div id="right-pension" data-nav-label="פנסיה" className="right-section" style={{ marginBottom: 24 }}>
          <PensionBreakdown
            pension={rights_results.pension}
            limitation={limitation_results?.per_right?.pension}
            generalWindow={generalWindow}
            filingDate={filingDate}
          />
        </div>
      )),
    // ז3. Training Fund Breakdown
    training_fund: (rights_results?.training_fund && !isOff('training_fund') && (
        <div id="right-training_fund" data-nav-label="קרן השתלמות" className="right-section" style={{ marginBottom: 24 }}>
          <TrainingFundBreakdown
            trainingFund={rights_results.training_fund}
            limitation={limitation_results?.per_right?.training_fund}
            generalWindow={generalWindow}
            filingDate={filingDate}
          />
        </div>
      )),
    // ז4. Travel Breakdown
    travel: (rights_results?.travel && rights_results.travel.grand_total_value > 0 && (
        <div id="right-travel" data-nav-label="דמי נסיעות" className="right-section" style={{ marginBottom: 24 }}>
          <TravelBreakdown
            travel={rights_results.travel}
            limitation={limitation_results?.per_right?.travel}
            generalWindow={generalWindow}
          />
        </div>
      )),
    // ז5. Meal Allowance Breakdown
    meal_allowance: (rights_results?.meal_allowance && (rights_results.meal_allowance.entitled
      || rights_results.meal_allowance.not_entitled_reason === 'demand_not_shown') && (
        <div id="right-meal_allowance" data-nav-label="אש״ל" className="right-section" style={{ marginBottom: 24 }}>
          <MealAllowanceBreakdown
            mealAllowance={rights_results.meal_allowance}
            limitation={limitation_results?.per_right?.meal_allowance}
            generalWindow={generalWindow}
          />
        </div>
      )),
    daily_meals: (() => { const a = rights_results?.daily_meals; return a?.entitled ? (
      <div id="right-daily_meals" data-nav-label={ALLOWANCE_TITLES.daily_meals} className="right-section" style={{ marginBottom: 24 }}>
        <IndustryAllowanceBreakdown allowance={a} limitation={limitation_results?.per_right?.daily_meals} generalWindow={generalWindow} />
      </div>) : null; })(),
    // Renovation worker: also shown when a detail is missing, to say what to complete
    travel_time: ((rights_results?.travel_time?.entitled || rights_results?.travel_time?.not_entitled_reason) && (
      <div id="right-travel_time" data-nav-label="זמן נסיעה" className="right-section" style={{ marginBottom: 24 }}>
        <TravelTimeBreakdown travelTime={rights_results.travel_time} sites={ssot.input?.work_sites ?? []} limitation={limitation_results?.per_right?.travel_time} generalWindow={generalWindow} />
      </div>
    )),
    shift_supplement: (() => { const a = rights_results?.shift_supplement; return a?.entitled ? (
      <div id="right-shift_supplement" data-nav-label={ALLOWANCE_TITLES.shift_supplement} className="right-section" style={{ marginBottom: 24 }}>
        <IndustryAllowanceBreakdown allowance={a} limitation={limitation_results?.per_right?.shift_supplement} generalWindow={generalWindow} />
      </div>) : null; })(),
    // ז6. Seniority bonus by the industry order
    seniority_bonus: (rights_results?.seniority_bonus?.entitled && (
        <div id="right-seniority_bonus" data-nav-label="תוספת ותק" className="right-section" style={{ marginBottom: 24 }}>
          <SeniorityBonusBreakdown
            seniorityBonus={rights_results.seniority_bonus}
            limitation={limitation_results?.per_right?.seniority_bonus}
            generalWindow={generalWindow}
          />
        </div>
      )),
    annual_grant: (() => { const a = rights_results?.annual_grant; return a?.entitled ? (
      <div id="right-annual_grant" data-nav-label={ALLOWANCE_TITLES.annual_grant} className="right-section" style={{ marginBottom: 24 }}>
        <IndustryAllowanceBreakdown allowance={a} limitation={limitation_results?.per_right?.annual_grant} generalWindow={generalWindow} />
      </div>) : null; })(),
    meal_money: (() => { const a = rights_results?.meal_money; return a?.entitled ? (
      <div id="right-meal_money" data-nav-label={ALLOWANCE_TITLES.meal_money} className="right-section" style={{ marginBottom: 24 }}>
        <IndustryAllowanceBreakdown allowance={a} limitation={limitation_results?.per_right?.meal_money} generalWindow={generalWindow} />
      </div>) : null; })(),
    family_allowance: (() => { const a = rights_results?.family_allowance; return a?.entitled ? (
      <div id="right-family_allowance" data-nav-label={ALLOWANCE_TITLES.family_allowance} className="right-section" style={{ marginBottom: 24 }}>
        <IndustryAllowanceBreakdown allowance={a} limitation={limitation_results?.per_right?.family_allowance} generalWindow={generalWindow} />
      </div>) : null; })(),
    // ח. Vacation Breakdown
    vacation: (rights_results?.vacation && !isOff('vacation') && (
        <div id="right-vacation" data-nav-label="חופשה" className="right-section" style={{ marginBottom: 24 }}>
          <VacationBreakdown
            vacation={rights_results.vacation}
            limitation={limitation_results?.per_right?.vacation}
            vacationWindow={limitation_results?.windows?.find(w => w.type_id === 'vacation')}
            employmentEnd={total_employment?.last_day}
            usedDays={vacationUsedDays}
            appliedUsedDays={ssot.input ? readUsedDays(ssot.input.right_specific_inputs) : undefined}
            onApplyUsedDays={onApplyVacationUsedDays}
            recalculating={recalculating}
          />
        </div>
      )),
  };

  return (
    <LegalIndustryContext.Provider value={(alternative ? ssot.input?.industry : input?.industry) ?? ssot.input?.industry}>
    <PresentationContext.Provider value={ssot.presentation}>
    <ClaimAmountsContext.Provider value={claimAmounts}>
    <div className="results-view">
      <SectionLabel />
      <FloatButton.BackTop
        className="back-top"
        aria-label="חזרה למעלה"
        icon={<ArrowUpOutlined />}
        tooltip={{ title: 'חזרה למעלה', placement: 'left' }}
        style={{ right: 24, left: 'auto', insetInlineEnd: 'auto' }}
        visibilityHeight={400}
      />
      <Title level={2} style={{ color: 'var(--c-text)', textAlign: 'center', marginBottom: 24 }}>
        {alternative ? 'תחשיב חלופי' : 'תוצאות החישוב'}
      </Title>
      {alternative && claim_summary && (
        <AlternativeHeader
          options={alternative.options}
          regularTotal={alternative.regularTotal}
          total={claim_summary.total_after_deductions}
          onBack={alternative.onBack}
        />
      )}

      {/* א. Summary Card */}
      {claim_summary && <div data-nav-label="סיכום תביעה" style={{ marginBottom: 24 }}><SummaryCard summary={claim_summary} /></div>}

      {/* א1. Exports (directly under the summary card, user 12.12.2026): statement of claim (Word) + calculation appendix (Excel) + detailed file for affidavits */}
      {claim_summary && alternative && (
        <div className="export-buttons" style={{ marginBottom: 24 }}>
          <ExcelExportButton
            ssot={ssot}
            input={input}
            caseId={caseId}
            workerName={claim_summary.employment_summary?.worker_name}
            defendantName={claim_summary.employment_summary?.defendant_name}
            endpoint="/export/excel/alternatives"
            label="תחשיב חלופי לאקסל"
            filePrefix="תחשיב חלופי"
          />
        </div>
      )}
      {claim_summary && !alternative && (
        <div className="export-buttons" style={{ marginBottom: 24 }}>
          <ClaimExportButton
            ssot={ssot}
            input={input}
            caseId={caseId}
            workerName={claim_summary.employment_summary?.worker_name}
            defendantName={claim_summary.employment_summary?.defendant_name}
          />
          <AffidavitExportButton
            ssot={ssot}
            input={input}
            caseId={caseId}
            workerName={claim_summary.employment_summary?.worker_name}
            defendantName={claim_summary.employment_summary?.defendant_name}
          />
          <ExcelExportButton
            ssot={ssot}
            input={input}
            caseId={caseId}
            workerName={claim_summary.employment_summary?.worker_name}
            defendantName={claim_summary.employment_summary?.defendant_name}
          />
          <ExcelExportButton
            {...DETAILED_EXCEL}
            ssot={ssot}
            input={input}
            caseId={caseId}
            workerName={claim_summary.employment_summary?.worker_name}
            defendantName={claim_summary.employment_summary?.defendant_name}
          />
        </div>
      )}

      {/* ב. Rights Table */}
      {claim_summary?.per_right && claim_summary.per_right.length > 0 && (
        <div data-nav-label="פירוט זכויות" style={{ marginBottom: 24 }}><RightsTable rights={claim_summary.per_right} deductionResults={deduction_results} notDue={notDue} /></div>
      )}

      <ResultNotices
        input={ssot.input as ClaimInput | undefined}
        normalizations={ssot.input_normalizations}
        filingDate={filingDate}
        severanceClaimed={(claimFor('severance') ?? 0) > 0}
      />

      {severanceMissingReason && (
        <Alert
          type="warning"
          showIcon
          style={{ marginBottom: 24 }}
          message="לא נבחרה סיבת סיום העסקה, ולכן פיצויי הפיטורין לא חושבו."
        />
      )}

      {/* ב2. Limitation Timeline */}
      {/* Nothing cut: a slim limitation card with the reason only */}
      {!showLimitationCard && limitationNote && (
        <div data-nav-label="התיישנות" style={{ marginBottom: 24 }}><LimitationNoteCard reason={limitationNote} limitation={limitation_results} rights={claim_summary?.per_right} /></div>
      )}
      {showLimitationCard && limitation_results && limitation_results.windows?.length > 0 && (
        <div data-nav-label="התיישנות" style={{ marginBottom: 24 }}>
          <LimitationTimeline limitation={limitation_results} rights={claim_summary?.per_right} />
        </div>
      )}

      {/* ג. Salary Breakdown */}
      {(effective_periods?.length || period_month_records?.length) && (
        <div data-nav-label="פירוט שכר" style={{ marginBottom: 24 }}>
          <SalaryBreakdown
            effectivePeriods={effective_periods}
            periodMonthRecords={period_month_records}
            windowStart={generalWindow?.claim_start}
          />
        </div>
      )}

      {/* ג1. Net → gross gross-up (net wage only, user 13.12.2026) */}
      {period_month_records?.some(r => r.net_to_gross) && (
        <div data-nav-label="גילום נטו לברוטו" style={{ marginBottom: 24 }}>
          <NetGrossCard
            grossUp={ssot.presentation?.gross_up}
            personal={ssot.input?.personal_details}
          />
        </div>
      )}

      {/* ג2. Job Scope Display */}
      {month_aggregates && month_aggregates.length > 0 && (
        <div data-nav-label="היקף משרה" style={{ marginBottom: 24 }}>
          <JobScopeDisplay monthAggregates={month_aggregates} windowStart={generalWindow?.claim_start}
            average={ssot.presentation?.facts?.job_scope_average} />
        </div>
      )}

      {/* ממוצע שעות חודשי: the averages the claim states (user, 16.12.2026) */}
      {(claim_summary?.monthly_hours?.months?.length ?? 0) > 0 && (
        <div data-nav-label="ממוצע שעות חודשי" style={{ marginBottom: 24 }}>
          <MonthlyHoursCard monthlyHours={claim_summary?.monthly_hours} />
        </div>
      )}

      {/* Right sections in the claim order (user, 12.12.2026) */}
      {sortByRightsOrder(Object.keys(rightSections), id => id).map(id => (
        <Fragment key={id}>{rightSections[id]}</Fragment>
      ))}
      {/* ח. Employment Details */}
      {(total_employment || seniority_totals) && (
        <div data-nav-label="פרטי העסקה וותק" style={{ marginBottom: 24 }}><EmploymentDetails employment={total_employment} seniority={seniority_totals} /></div>
      )}

      {/* JSON export buttons: developer tools, shown only when switched on in Settings */}
      {prefs.show_dev_tools && <div style={{ display: 'flex', gap: 8, marginTop: 16 }}>
        <Button
          size="small"
          icon={<DownloadOutlined />}
          onClick={() => downloadJson({
            claim_summary: ssot.claim_summary,
            rights_results: ssot.rights_results,
            limitation_results: ssot.limitation_results,
            deduction_results: ssot.deduction_results,
            total_employment: ssot.total_employment,
            seniority_totals: ssot.seniority_totals,
            effective_periods: ssot.effective_periods,
          }, exportName('תוצאות'))}
        >
          ייצוא תוצאות (למפתחים)
        </Button>
        <Button
          size="small"
          icon={<DownloadOutlined />}
          onClick={() => downloadJson(input ? { ...ssot, case_input: input } : ssot, exportName('כל נתוני החישוב'))}
        >
          ייצא את כל נתוני החישוב (למפתחים)
        </Button>
      </div>}
    </div>
    </ClaimAmountsContext.Provider>
    </PresentationContext.Provider>
    </LegalIndustryContext.Provider>
  );
};

export default ResultsView;
