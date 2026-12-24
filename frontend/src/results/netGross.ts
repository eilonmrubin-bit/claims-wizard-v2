import type { NetToGrossData } from './types';
import type { GrossUpRowData } from './presentationTypes';
import { formatNumber } from './format';

/**
 * The net → gross gross-up for the results (user, 13.12.2026). Display only: the rows and every
 * number come from SSOT layer 8 (backend modules/presentation_gross.py). Same rows and wording as
 * the claim and the Excel sheet (backend export/net_gross.py).
 */

export interface GrossUpRow {
  first: [number, number];
  last: [number, number];
  inputAmount: number;
  inputType: string;
  net: number;
  gross: number;
  ratio: number;
  /** The wage as entered, grossed up */
  grossAmount: number;
  g: NetToGrossData;
}

/** The rows of the claim period, as layer 8 joined them (same rows as the claim and the Excel sheet). */
export function grossUpRows(rows: GrossUpRowData[] | undefined): GrossUpRow[] {
  return (rows ?? []).map((r) => ({
    first: r.first, last: r.last, inputAmount: r.input_amount, inputType: r.input_type,
    net: r.net_month, gross: r.gross_month, ratio: r.ratio, grossAmount: r.gross_amount, g: r.details,
  }));
}

const mm = (m: [number, number]) => `${String(m[1]).padStart(2, '0')}/${m[0]}`;
export const spanText = (r: GrossUpRow) =>
  (r.first[0] === r.last[0] && r.first[1] === r.last[1] ? mm(r.first) : `${mm(r.first)}–${mm(r.last)}`);

const money = (x: number) => formatNumber(x, 2);
const pct = (x: number, d = 2) => `${formatNumber(x * 100, d).replace(/\.?0+$/, '')}%`;
const points = (x: number) => formatNumber(x, 2).replace(/\.?0+$/, '');

/** The calculation from the net to the gross and back (same wording as the claim). */
export function detailLines(r: GrossUpRow): string[] {
  const g = r.g;
  const lines = [
    `שכר נטו חודשי ששולם: ${money(r.net)} ₪.`,
    `שכר ברוטו חודשי שנגזר ממנו (הכנסה חייבת במס): ${money(r.gross)} ₪; הכנסה שנתית לחישוב המס (× 12, תקנה 3(א) ותוספת א'): ${money(g.annual_income)} ₪.`,
    `מס הכנסה לפי מדרגות המס לשנת ${g.tax_year}: ${g.brackets.map((b) => `${money(b.income)} × ${pct(b.rate)} = ${money(b.tax)}`).join('; ')}; סה"כ ${money(g.annual_tax_before_credits)} ₪ לשנה.`,
    `בניכוי נקודות זיכוי: ${points(g.credit_points)} × ${money(g.credit_point_value)} ₪ × 12 = ${money(g.annual_credit_points)} ₪, ובניכוי זיכוי של 35% מחלק העובד בהפרשות לפנסיה: ${money(g.annual_pension_credit)} ₪ לשנה.`,
    `מס הכנסה לחודש: (${money(g.annual_tax_before_credits)} − ${money(g.annual_credit_points)} − ${money(g.annual_pension_credit)}) ÷ 12 = ${money(g.income_tax)} ₪.`,
  ];
  if (g.ni_minor) {
    lines.push('דמי ביטוח לאומי ודמי ביטוח בריאות: אין (טרם מלאו לתובע 18 שנים).');
  } else {
    let ni = `${money(g.ni_reduced_part)} × ${pct(g.ni_reduced_rate, 3)}`;
    if (g.ni_full_part > 0) ni += ` + ${money(g.ni_full_part)} × ${pct(g.ni_full_rate, 3)}`;
    lines.push(`דמי ביטוח לאומי (עד ${money(g.ni_threshold)} ₪ בשיעור מופחת): ${ni} = ${money(g.national_insurance)} ₪.`);
  }
  if (!g.ni_minor && g.residency === 'resident') {
    let h = `${money(g.ni_reduced_part)} × ${pct(g.health_reduced_rate, 3)}`;
    if (g.ni_full_part > 0) h += ` + ${money(g.ni_full_part)} × ${pct(g.health_full_rate, 3)}`;
    lines.push(`דמי ביטוח בריאות: ${h} = ${money(g.health)} ₪.`);
  } else if (!g.ni_minor) {
    lines.push('דמי ביטוח בריאות: אין (התובע אינו תושב ישראל).');
  }
  lines.push(`חלק העובד בהפרשות לפנסיה: ${money(r.gross)} × ${pct(g.employee_pension_rate)} = ${money(g.employee_pension)} ₪.`);
  lines.push(`בדיקה: ${money(r.gross)} (ברוטו) − ${money(g.income_tax)} (מס הכנסה) − ${money(g.national_insurance)} (ביטוח לאומי) − ${money(g.health)} (ביטוח בריאות) − ${money(g.employee_pension)} (חלק העובד בפנסיה) = ${money(g.check_net)} ₪ נטו, השווה לשכר הנטו ששולם.`);
  return lines;
}
