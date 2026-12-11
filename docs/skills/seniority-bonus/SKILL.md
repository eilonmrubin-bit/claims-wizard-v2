---
name: seniority-bonus
description: Seniority bonus (תוספת ותק) by an industry's extension order for the Claims Wizard (אשף התביעות). Read before touching seniority-bonus code or adding an industry's bonus.
---

# תוספת ותק לפי צו ההרחבה בענף (Seniority Bonus)

## Source and decisions
- **Cleaning** (user decision 11.12.2026): order 2014 (Y.P. 6759 p.3942) §7: 0.35 ₪ for every work hour from the 2nd year of work, 0.46 ₪ from the 6th year. §7(b): seniority at the employer or at the service recipient → **employer seniority**. Amounts **nominal** (no indexation, like the agriculture appendix-B decision).
- Other industries (metal 0.5% × years cap 30, garages 1% × years cap 30, agriculture/gardening 17.50 ₪ × years cap 13) are drafted in the new-industries thread and need the user's approval before an entry is added.
- The bonus is a separate claimed right. It is NOT added to the base of other rights (pension, severance, vacation…), not even where an order lists it in a base (cleaning §9(b)(1)) — open question for the user.

## Configuration — settings.json `seniority_bonus_config.industries.<industry>`
| key | meaning |
|---|---|
| `unit` | `"hour"` (₪ per work hour) · `"month_fixed"` (₪ per month) · `"percent"` (share of the monthly wage) |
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
- No rounding until display.

## SSOT
`rights_results.seniority_bonus: SeniorityBonusResult {entitled, industry, unit, monthly_breakdown[SeniorityBonusMonthDetail{month, effective_period_id, completed_years, counted_years, rate, base, claim_amount}], grand_total}`.

## Limitation, deductions, toggle
- General limitation, filtered by month (`right_limitation_mapping.seniority_bonus = "general"`).
- Deduction `deductions_input.seniority_bonus` ("תוספת ותק ששולמה").
- Toggle `right_toggles.seniority_bonus.enabled` (default on), shown only for industries with a bonus.

## Outputs
- Results card "תוספת ותק" (monthly table), Excel sheet "תוספת ותק", claim section "תוספת ותק:" (per-hour: hours grouped by rate × rate) and a framework sentence (cleaning §7).

## Edge cases
1. First year (completed 0) → nothing. 2. Break > 6 months → employer seniority restarts (basis employer). 3. Month with no hours (hour unit) → 0. 4. Industry without config → not entitled.
