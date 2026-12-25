---
name: seniority-bonus
description: Seniority bonus (תוספת ותק) by an industry's extension order for the Claims Wizard (אשף התביעות). Read before touching seniority-bonus code or adding an industry's bonus.
---

# תוספת ותק לפי צו ההרחבה בענף (Seniority Bonus)

## Source and decisions
- **Cleaning** (user decision 11.12.2026): order 2014 (Y.P. 6759 p.3942) §7: 0.35 ₪ for every work hour from the 2nd year of work, 0.46 ₪ from the 6th year. §7(b): seniority at the employer or at the service recipient → **employer seniority**. Amounts **nominal** (no indexation, like the agriculture appendix-B decision).
- **Metal** (order 2004, Y.P. 5332, ch. ה' ג'; user decision 11.12.2026 by case law): 0.5% × completed years at the employer (cap 30) of the wage **actually paid** (`percent`). No national ruling; regional סע"ש (חי') 10590-10-18 דיאב (30.4.2022) applied it this way.
- **Garages** (order 1995, Y.P. 4364; user decision 11.12.2026): per ע"ע 11521-02-22 עיסה סדר (national, 27.8.2023): the bonus is 1% per completed year (from the 2nd year, cap 30) of the order's **tariff** wage (ch. 8, 1.9.1993 table; grade 1 = 1,485 ₪, no indexation mechanism), and the worker is owed it only where the personal wage does not cover (minimum wage + bonus). Unit `tariff_gap`.
- **Agriculture / gardening** (order 2001, Y.P. 4965, appendix B; user decision 11.12.2026): 17.50 ₪ per month for every completed year from the 2nd year, years 2–14 (cap 13 years), nominal, × job scope (סע"ש (נצ') 33820-09-18 סאמר חליל; סע"ש (ב"ש) 42974-09-20).
- The bonus is a separate claimed right. Cleaning: 7.5% pension on it (§9(b)(1), user decision 11.12.2026, pension/SKILL.md). It is part of the regular wage of overtime, severance and pension (§In the base of other rights), and of no other right.

## Configuration — settings.json `seniority_bonus_config.industries.<industry>`
| key | meaning |
|---|---|
| `unit` | `"hour"` (₪ per work hour) · `"month_fixed"` (₪ per month) · `"percent"` (share of the monthly wage) · `"tariff_gap"` (share of a fixed tariff, less the wage's excess over the minimum) |
| `tariff` | tariff_gap only: the full-time monthly tariff the percentage applies to (garages: 1485) |
| `seniority_basis` | `"employer"` (default; since the last reset after a break > 6 months) or `"industry"` |
| `tiers` | `[{"from_year": N, "amount": X}]` — the highest tier whose year of work (1-based) is reached. Counted years = 1. |
| `per_year`, `amount`, `min_completed_years` (default 1), `max_years` | per-year multiplier: amount × min(completed years, max_years), 0 before min_completed_years |
| `by_job_scope` | month_fixed only, default true: × the month's job scope |
| `source`, `claim_source`, `name` | display; `claim_source` is the claim's "בהתאם ל..." text |

The frontend lists the industries with a bonus in `frontend/src/app/seniorityBonus.ts` (keep in sync).

## Calculation — per PMR (period × month)
- Completed years = whole years of the basis seniority at the **start** of the month (`_seniority_at_month_start`).
- `hour`: base = total_regular_hours + total_ot_hours of the PMR (all hours worked, no OT multiplier); claim = base × rate.
- `month_fixed`: base = job_scope (if by_job_scope) × PMR weight; claim = amount × counted × base.
- `percent`: base = salary_monthly × job_scope × PMR weight; claim = base × amount × counted.
- `tariff_gap`: base = tariff × job_scope × PMR weight; bonus = base × amount × counted; offset = max(0, salary_monthly − national minimum monthly wage of the month) × job_scope × PMR weight; claim = max(0, bonus − offset). The gap below the minimum itself is claimed by salary completion, so it is not added here.
- No rounding until display.

## SSOT
`rights_results.seniority_bonus: SeniorityBonusResult {entitled, industry, unit, monthly_breakdown[SeniorityBonusMonthDetail{month, effective_period_id, completed_years, counted_years, rate, base, offset (tariff_gap only), full_month_value, claim_amount}], grand_total}`.

## Limitation, deductions, toggle
- General limitation, filtered by month (`right_limitation_mapping.seniority_bonus = "general"`).
- Deduction `deductions_input.seniority_bonus` ("תוספת ותק ששולמה").
- Toggle `right_toggles.seniority_bonus.enabled` (default on), shown only for industries with a bonus.

## Outputs
- Results card "תוספת ותק" (monthly table), Excel sheet "תוספת ותק", claim section "תוספת ותק:" (per-hour: hours grouped by rate × rate; per-year units: one rule sentence by unit + a line per year "YYYY: X ₪") and a framework sentence per industry.
- Results: legal sources come from docs/legal/LEGAL_TEXT.md (legal-sources/SKILL.md), topic `seniority_bonus`.

## Edge cases
1. First year (completed 0) → nothing. 2. Break > 6 months → employer seniority restarts (basis employer). 3. Month with no hours (hour unit) → 0. 4. Industry without config → not entitled. 5. tariff_gap: personal wage ≥ minimum + bonus → nothing claimed; wage at or below the minimum → full bonus.

## In the base of other rights (user decision 25.12.2026)

The order's seniority bonus and family allowance are wage components, not only separate claims. The **regular wage** of a period-month = `salary_monthly` + `seniority_supplement` + `family_supplement`, the supplements at their full-time monthly value.

| Right | Base | Source |
|---|---|---|
| Overtime | `salary_hourly + supplements ÷ salary_month_hours` | hours of work and rest law §18: the regular wage includes every supplement the employer pays |
| Severance (last wage and the order's contributions) | regular monthly wage; the reduction test (regulation 8) compares the salary alone | severance regulations, reg. 1(a) |
| Pension | regular monthly wage | general pension order §6(ב), "השכר ורכיביו כמשמעם בחוק ובתקנות פיצויי פיטורים"; agriculture 2001 §§2, 43; metal 2004 ch. ה' ג(2); garages 1995 ch. 17; ע"ע 249/09 פיסנקו, para 35 |
| Pension in cleaning | the salary, and the 7.5% on the claimed bonus (order §9(b)(1)); never both | cleaning order 2014 |

- A month of the employment without work (it ended on a Saturday, the 1st) has no claim of its own, but its wage still holds the supplements: it may be the last wage of the severance (`keep_idle_months`).
- Due means due by the order, whether the employer paid it or not, and also when the claim of the bonus itself is switched off.
- `full_month_value` of the bonus: `hour` = rate × 182; `month_fixed` = amount × counted; `percent` = salary × amount × counted; `tariff_gap` = max(0, tariff × amount × counted − (salary − minimum wage)). A wage that already covers the garages bonus adds nothing.
- Family allowance: the monthly amount; for a daily worker, the daily amount × 182 ÷ 8.4 days.
- Vacation, holidays, training fund and prior notice: unchanged. No decision was made on them, do not add the supplements there.
- The pipeline computes the bonus and the supplements before overtime is priced (stage 8). Code: `modules/wage_supplements.py`, `utils/regular_wage.py`. Wording: `export/wage_supplements.py` (one framework sentence; the parts of the determining wage in the severance section; the monthly values in the Excel explanations).
