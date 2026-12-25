/**
 * The form section where each answer of the questionnaire is entered: a fixed list, same mapping as
 * docs/skills/intake-questionnaire/SKILL.md (user, 22.12.2026: a link from an open item to its section).
 * Answers that have no field of their own are kept in the client's notes ("פרטי לקוח").
 */
const SECTIONS: Record<string, string[]> = {
  case: ['phone', 'work_phone', 'speaks_hebrew', 'employer_owner', 'owner_father', 'employer_proof', 'managers',
    'employer_phone', 'work_place', 'friday_pay_different', 'friday_pay', 'ot_premium_paid', 'ot_premium_details',
    'payment_method', 'home_days', 'lodging_paid', 'slept_with_unpermitted', 'driver', 'permit_cost', 'notes'],
  personal: ['full_name', 'id_number', 'birth_year', 'gender', 'settlement'],
  defendant: ['employer_name', 'employer_id', 'employer_address', 'same_payer', 'payer_details', 'intermediary',
    'intermediary_details'],
  employment: ['start_month', 'end_month', 'still_working', 'long_break', 'long_break_details', 'work_breaks'],
  patterns: ['work_days', 'start_time', 'end_time', 'friday_different', 'friday_start', 'friday_end',
    'friday_break_minutes', 'break_minutes', 'long_days', 'long_days_min', 'long_days_max', 'long_end_from',
    'long_end_to', 'nights', 'nights_per_month', 'hours_changed', 'hours_changed_details',
    'hours_periods'],
  salary: ['salary_type', 'salary_amount', 'long_day_paid', 'salary_changed', 'salary_changes', 'salary_periods'],
  settings: ['industry', 'employer_over_20', 'cleaning_supervisor', 'renovation_work', 'renovation_employer', 'meals_days', 'pension_before', 'holidays_worked', 'end_reason',
    'resign_reason'],
  toggles: ['return_frequency', 'lodging_nights', 'lodging_demand', 'lodging_demand_details', 'employer_transport'],
  deductions: ['end_payment', 'end_payment_amount'],
  claim_document: ['residence', 'job_title', 'home_daily', 'lodging_place', 'travel_cost', 'work_permit', 'payslips',
    'contract', 'notice_given', 'hearing', 'unpaid', 'unpaid_amount', 'permit_deducted', 'permit_deduction_amount',
    'permit_deduction_from', 'permit_deduction_to'],
};

const BY_QUESTION = new Map(Object.entries(SECTIONS).flatMap(([section, ids]) => ids.map((id) => [id, section] as const)));

/** The form section key of a question; null for a question the wizard does not know */
export const questionSection = (question: string | null): string | null =>
  (question && BY_QUESTION.get(question)) || null;
