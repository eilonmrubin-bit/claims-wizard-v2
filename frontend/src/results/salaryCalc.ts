import type { PeriodMonthRecord } from './types';
import type { SalaryRecordFactsData } from './presentationTypes';
import { formatCurrency, formatNumber } from './format';

/**
 * The salary calculation steps in full sentences (user, 10.12.2026), for the results'
 * "איך חושב השכר" drawer. Display only: every number comes from the SSOT record and its
 * layer 8 figures (presentation.facts.salary_records).
 */

/** Hours: up to two decimals, no trailing zeros ("7.75", "8", "8.4"). */
const hrs = (h: number): string => formatNumber(h, 2).replace(/\.?0+$/, '');

const daysWord = (n: number): string => (n === 1 ? 'יום אחד' : `${n} ימים`);

const UNIT: Record<string, string> = { daily: 'ליום', hourly: 'לשעה', monthly: 'לחודש', per_shift: 'למשמרת' };

/** "(10 ימים × 7.75 שעות + יום אחד × 4.75 שעות) ÷ 11 ימים" */
const averageExplained = (lengths: [number, number][], total: number): string => {
  const parts = lengths.map(([h, c]) => `${daysWord(c)} × ${hrs(h)} שעות`);
  return `(${parts.join(' + ')}) ÷ ${daysWord(total)}`;
};

/** A minor's monthly wage divided by 173 hours (salary_hours_basis "monthly_youth") */
const YOUTH_DAY = 'יום עבודה מלא של עובד שטרם מלאו לו 18 שנה הוא 8 שעות';
const YOUTH_MONTH = 'משרה מלאה של עובד שטרם מלאו לו 18 שנה היא 40 שעות בשבוע, שהן 173 שעות בחודש';

export function salaryCalcSteps(r: PeriodMonthRecord, f?: SalaryRecordFactsData): string[] {
  const type = r.salary_input_type;
  const net = r.salary_input_net_or_gross === 'net';
  const unit = UNIT[type] ?? '';
  const steps: string[] = [];
  const unitHours = r.salary_unit_hours ?? 0;
  const dayHours = r.salary_day_hours ?? 0;
  const lengths = r.pattern_day_lengths ?? [];
  const daysTotal = f?.pattern_days ?? 0;
  const MONTHLY_HOURS = f?.full_time_hours ?? 0;
  // hourly × these = the monthly wage: 182, fewer for a minor's monthly wage (SSOT salary_month_hours)
  const monthHours = r.salary_month_hours ?? MONTHLY_HOURS;

  steps.push(`השכר שהוזן: ${formatCurrency(r.salary_input_amount)} ${net ? 'נטו ' : ''}${unit}.`);
  if (net && f?.net_as_gross) {
    // the alternative calculation, net as gross (results side panel)
    steps.push('שכר הנטו נחשב כברוטו, בלי גילום.');
  } else if (net && r.net_to_gross_method === 'fixed_12') {
    // a fixed 12% chosen for the client (user, 13.12.2026)
    steps.push(`שכר נטו בתוספת 12%: ${formatCurrency(r.salary_input_amount)} × 1.12 = ${formatCurrency(r.salary_gross_amount)} ${unit}.`);
  } else if (net) {
    // grossed up by the month's compulsory deductions (user, 13.12.2026): the "גילום נטו לברוטו" card;
    // each number named (user, 20.12.2026): monthly net, monthly gross, then wage × gross ÷ net
    const amt = formatCurrency(r.salary_input_amount);
    const grossM = formatCurrency(r.gross_monthly_basis ?? 0);
    const netM = formatCurrency(r.net_monthly_basis ?? 0);
    const weekly = Number(r.net_to_gross?.weekly_hours ?? 0);
    const units = type === 'hourly' ? `${hrs(weekly)} שעות בשבוע`
      : `${hrs(f?.weekly_units ?? 0)} ${type === 'daily' ? 'ימי עבודה' : 'משמרות'} בשבוע`;
    if (type !== 'monthly') steps.push(`שכר נטו חודשי: ${amt} × ${units} × 52 שבועות ÷ 12 חודשים = ${netM}.`);
    steps.push(`שכר ברוטו חודשי לאחר גילום (ראו "גילום נטו לברוטו"): ${grossM}.`);
    if (type !== 'monthly') steps.push(`שכר ברוטו: ${amt} × ${grossM} ÷ ${netM} = ${formatCurrency(r.salary_gross_amount)} ${unit}.`);
  } else {
    steps.push('השכר הוזן בברוטו, ולכן אין המרה.');
  }

  // The hours the wage is divided by
  if (type === 'daily' || type === 'per_shift') {
    const what = type === 'daily' ? 'ביום' : 'במשמרת';
    const basis = r.salary_hours_basis;
    if (basis === 'regular') {
      const regular = f?.regular_days;
      // A weekly pattern counts its days; a cyclic / statistical one counts every date it was
      // translated into, so it gets a percentage
      const share = !regular || !daysTotal ? ''
        : daysTotal <= 14 ? ` (${regular} מתוך ${daysWord(daysTotal)} בדפוס)`
          : ` (${formatNumber((f?.regular_share ?? 0) * 100, 0)}% מימי הדפוס)`;
      steps.push(`השכר מחולק בשעות יום העבודה הרגיל, כלומר אורך היום שחל ברוב ימי הדפוס${share}: ${hrs(unitHours)} שעות ${what}.`);
    } else if (basis === 'full_day') {
      steps.push(type === 'daily'
        ? `השכר מחולק ביום עבודה מלא (8.4 שעות, ובשבוע של שישה ימים 8 שעות), בלי קשר לאורך הימים בדפוס: ${hrs(unitHours)} שעות ביום.`
        : `השכר מחולק ביום עבודה מלא (8.4 שעות, ובשבוע של שישה ימים 8 שעות) חלקי מספר המשמרות ביום: ${hrs(unitHours)} שעות במשמרת.`);
    } else if (basis === 'full_day_youth') {
      steps.push(type === 'daily'
        ? `${YOUTH_DAY}, ולכן השכר מחולק ב-${hrs(unitHours)} שעות ביום.`
        : `${YOUTH_DAY}. השכר מחולק בו חלקי מספר המשמרות ביום: ${hrs(unitHours)} שעות במשמרת.`);
    } else if (basis === 'full_day_youth_18') {
      steps.push(`${YOUTH_DAY}. בחודש זה מלאו לתובע 18 שנה, ולכן השכר מחולק לפי ימים, ב-${hrs(unitHours)} שעות ${what}.`);
    } else if (basis === 'longest_day') {
      steps.push(`אף יום בדפוס אינו מגיע ליום עבודה מלא, ולכן השכר מחולק באורך היום הארוך ביותר בדפוס: ${hrs(unitHours)} שעות ${what}.`);
    } else {
      const why = basis === 'no_regular_day' // cases calculated before 20.12.2026
        ? 'אין יום עבודה רגיל (אף אורך יום לא חל ברוב ימי הדפוס), ולכן השכר מחולק בממוצע השעות של הדפוס'
        : 'נבחר "ממוצע הדפוס", ולכן השכר מחולק בממוצע השעות של הדפוס';
      const how = lengths.length > 1 && type === 'daily' ? `: ${averageExplained(lengths, daysTotal)} = ${hrs(unitHours)} שעות ביום` : `: ${hrs(unitHours)} שעות ${what}`;
      steps.push(`${why}${how}.`);
    }
  } else if (r.salary_hours_basis === 'monthly_youth') {
    steps.push(`${YOUTH_MONTH}, ולכן השכר מחולק ב-${hrs(unitHours)} שעות.`);
  } else if (r.salary_hours_basis === 'monthly_youth_18') {
    steps.push(`${YOUTH_MONTH}, ומגיל 18 היא ${MONTHLY_HOURS} שעות. בחודש זה מלאו לתובע 18 שנה, ולכן השכר מחולק לפי ימים, ב-${hrs(unitHours)} שעות.`);
  } else if (type === 'monthly') {
    const scope = f?.monthly_scope ?? 1;
    steps.push(scope < 0.9995
      ? `שכר חודשי משלם על ${MONTHLY_HOURS} שעות במשרה מלאה. היקף המשרה לפי הדפוס הוא ${formatNumber(scope * 100, 1)}%, ולכן השכר מחולק ב-${hrs(unitHours)} שעות.`
      : `שכר חודשי משלם על ${MONTHLY_HOURS} שעות במשרה מלאה, ולכן השכר מחולק ב-${MONTHLY_HOURS} שעות.`);
  }

  // A day of a monthly wage: the same full day (user, 24.12.2026)
  const monthlyDay = type === 'monthly' && dayHours > 0;
  const fullDay = monthlyDay ? [8, 8.4].some((h) => Math.abs(dayHours - h) < 1e-6) : r.salary_hours_basis === 'hourly_full_day';
  const basis = r.salary_hours_basis ?? '';
  const turned18 = basis.endsWith('_18');
  if (basis.startsWith('hourly_full_day_youth') || (basis.startsWith('monthly_youth') && (turned18 || dayHours > 8 - 1e-6))) {
    steps.push(turned18
      ? `${YOUTH_DAY}. בחודש זה מלאו לתובע 18 שנה, ולכן שכר יום הוא השכר השעתי כפול שעות היום לפי ימים: ${hrs(dayHours)} שעות.`
      : `${YOUTH_DAY}, ולכן שכר יום הוא השכר השעתי כפול ${hrs(dayHours)} שעות.`);
  } else if (monthlyDay || (type === 'hourly' && (fullDay || r.salary_hours_basis === 'hourly_longest_day'))) {
    steps.push(fullDay
      ? `שכר יום הוא השכר השעתי כפול יום עבודה מלא (8.4 שעות, ובשבוע של שישה ימים 8 שעות), בלי קשר לאורך הימים בדפוס: ${hrs(dayHours)} שעות.`
      : `אף יום בדפוס אינו מגיע ליום עבודה מלא, ולכן שכר יום הוא השכר השעתי כפול היום הארוך ביותר בדפוס: ${hrs(dayHours)} שעות.`);
  }

  // Minimum wage
  if (r.minimum_applied && r.minimum_source === 'tariff') {
    steps.push(`השכר נמוך מהשכר התעריפי בצו ההרחבה בענף הבנייה (דרגה ${r.tariff_grade ?? 1}: ${formatCurrency(r.minimum_wage_value)} ${unit}), ולכן החישוב נעשה לפי השכר התעריפי.`);
  } else if (r.minimum_applied && r.minimum_source === 'cleaning') {
    steps.push(`השכר נמוך משכר המינימום הענפי בענף הניקיון (${formatCurrency(r.minimum_wage_value)} ${unit}), ולכן החישוב נעשה לפיו.`);
  } else if (r.minimum_applied && r.minimum_source === 'youth' && r.minimum_youth_parts?.length) {
    const parts = r.minimum_youth_parts.map((p) =>
      `${p.days === 1 ? 'יום אחד' : `${p.days} ימים`} לפי ${p.factor == null ? 'שכר המינימום הרגיל' : `${Math.round(Number(p.factor) * 100)}% משכר המינימום`} (${formatCurrency(p.minimum)})`);
    steps.push(`בחודש זה חל יום ההולדת של התובע, ולכן שכר המינימום חושב לכל חלק של החודש לפי גילו: ${parts.join(' ו-')}. בכל חלק נלקח הגבוה מבין השכר ששולם לשכר המינימום, והממוצע לפי ימים הוא ${formatCurrency(r.minimum_wage_value)} ${unit}.`);
  } else if (r.minimum_applied && r.minimum_source === 'youth') {
    steps.push(`התובע טרם מלאו לו 18 שנה, ולכן חל עליו שכר המינימום לנער עובד (${Math.round(Number(r.minimum_youth_factor ?? 0) * 100)}% משכר המינימום): ${formatCurrency(r.minimum_wage_value)} ${unit}. השכר נמוך ממנו, ולכן החישוב נעשה לפיו.`);
  } else if (r.minimum_applied) {
    steps.push(`השכר נמוך משכר המינימום (${formatCurrency(r.minimum_wage_value)} ${unit}), ולכן החישוב נעשה לפי שכר המינימום.`);
  } else {
    steps.push('השכר גבוה משכר המינימום, ולכן אין השלמה.');
  }

  // The results
  const base = r.effective_amount;
  if (type === 'hourly') {
    steps.push(`שכר שעתי: ${formatCurrency(r.salary_hourly)}.`);
  } else if (unitHours > 0) {
    steps.push(`שכר שעתי: ${formatCurrency(base)} ÷ ${hrs(unitHours)} שעות = ${formatCurrency(r.salary_hourly)}.`);
  }
  if (dayHours > 0) {
    steps.push(`שכר יומי: ${formatCurrency(r.salary_hourly)} × ${hrs(dayHours)} שעות = ${formatCurrency(r.salary_daily)}.`);
  }
  steps.push(`שכר חודשי למשרה מלאה: ${formatCurrency(r.salary_hourly)} × ${hrs(monthHours)} שעות = ${formatCurrency(r.salary_monthly)}.`);
  return steps;
}
