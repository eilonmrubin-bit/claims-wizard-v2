---
name: industry-bonuses
description: |
  Industry pay components (תוספת ותק ענפית, מענק שנתי, דמי כלכלה, תוספת משפחה, תוספת משמרות) for the Claims
  Wizard (אשף התביעות): metal, garages, agriculture, gardening, halls (family allowance).
  ALWAYS read this skill before touching any of these components.
---

# תוספות לפי צו ענפי

**Approved by the user 11.12.2026** (fixed monthly amounts × job scope; seniority bonus per case law, checked in Nevo AI 11.12.2026). The seniority bonus is built on the generic component docs/skills/seniority-bonus (settings `seniority_bonus_config`).

Decided by the user (11.12.2026): metal and garages per their orders; agriculture/gardening all four
appendix-B components, nominal amounts (no indexation); wood seniority bonus NOT computed (1985
shekels; yellow placeholder in the claim). Sources: official Yalkut HaPirsumim scans in project files
new-industries/sources.

All four are monthly claims: one value per calendar month, general limitation (7 years) per month,
boundary month split by employed days (limitation/SKILL.md). No rounding in intermediate steps.
Each is its own right with a toggle `right_toggles.<id>.enabled` (default true where the industry
has it). The family allowance (and the seniority bonus) is part of the regular wage of overtime, severance and pension (user decision 25.12.2026, seniority-bonus/SKILL.md §In the base of other rights). The annual grant and the meal money enter no base, and nothing enters vacation or holidays.

## Shared inputs

```
seniority_years_completed(M) = whole years at this employer completed by the first day of month M
                               (employer seniority; a break > 6 months resets it, seniority/SKILL.md)
monthly_wage(M)  = Σ pmr.salary_monthly × pmr_weight(M) × job_scope(M)     // as pension
work_days(M)     = actual work days in M (daily records with shifts)
is_monthly(M)    = the month's salary tier is monthly
```

## 1. תוספת ותק — `seniority_bonus`

| industry | rule | source |
|---|---|---|
| metal | `monthly_wage × 0.5% × min(years, 30)` on the wage actually paid (no national ruling; regional סע"ש חי' 10590-10-18 דיאב, 30.4.2022; user decision 11.12.2026) | Y.P. 5332, ch. 5 C ("שכר משולב", from the start of work at the employer) |
| garages | per the national ruling ע"ע 11521-02-22 עיסה סדר (27.8.2023): bonus = `1,485 ₪ (grade-1 tariff of ch. 8, 1.9.1993) × 1% × min(years, 30) × job_scope`; claim = `max(0, minimum_wage_monthly × job_scope + bonus − regular monthly wage paid)` (the personal wage is compared with min wage + bonus; only the gap is claimed). Built as `max(0, bonus − max(0, wage − minimum) × job_scope)`: the part below the minimum is already claimed by salary completion, so it is not counted twice (seniority-bonus unit `tariff_gap`). The tariff's later COLA additions are not computed (no indexation mechanism). User decision 11.12.2026 | Y.P. 4364, ch. 8 C |
| agriculture, gardening | `17.50 ₪ × min(years, 13) × job_scope` (year 2 → 17.50 … year 14+ → 227.50), nominal (סע"ש נצ' 33820-09-18 סאמר חליל; סע"ש ב"ש 42974-09-20) | Y.P. 4965, §21 + appendix B |
| wood | not computed; claim gets `[תוספת ותק לפי סעיף 12 לצו]` | user 11.12.2026 |

`years = seniority_years_completed(M)`. Year 1 (years = 0) → 0 everywhere.

## 2. מענק שנתי — `annual_grant` (agriculture, gardening; §36 + appendix B)

- Daily / hourly / per-shift worker: `4.00 ₪ × work_days(M)`.
- Monthly worker: half a monthly salary a year = `monthly_wage(M) ÷ 24` per month.

## 3. דמי כלכלה — `meal_money` (agriculture, gardening; §37 + appendix B)

`4.00 ₪ × work_days(M)`.

Construction has no דמי כלכלה: a renovation worker's אש"ל per work day is a separate right, `daily_meals` (meal-allowance/SKILL.md §14).

## 4. תוספת משפחה — `family_allowance` (agriculture, gardening; §29 + appendix B; reusable)

Input (form, shown only for industries with a config entry):
`right_specific_inputs.family_allowance.spouse_status` = `"not_working"` | `"working"` | null (null = not married / unknown → 0).

Amounts per industry in settings.json:
```
"family_allowance_config": {"industries": {
  "agriculture": {"not_working": {"monthly": 29.00, "daily": 1.16},
                  "working":     {"monthly": 14.50, "daily": 0.58}},
  "gardening":   (same)
}}
```
- Monthly worker, or an industry with no `daily` figure: `monthly × job_scope(M)`.
- Other workers: `daily × work_days(M)`.
- Children / supported-parent additions of the order are not claimed (user approved "for a married worker").

## 5. תוספת משמרות — `shift_supplement` (metal_large only)

Right approved by the user 25.12.2026; the question appears only in metal, more than 20 workers. Rules decided from the
full rulings (case-law-reading/SKILL.md). Order 1979 §5; definitions: order 1973 §§1, 9.

Input: `right_specific_inputs.industry.shift_work` = true (form switch, default off). The order covers production
workers, not office staff, so the claim is made only when the switch is on.

**Kind of a shift** (working hours, without breaks):
1. Night: at least 2 hours inside 22:00–06:00.
2. Otherwise second: more hours inside 14:00–22:00 than inside the day range 06:00–17:00. A day worker who stays
   (07:00–19:00) is not on a second shift.
3. Otherwise no supplement.

**Supplement hours of a shift** (`settings.shift_supplement_config`):

| net hours | second | night |
|---|---|---|
| ≥ 8 | 22.5% × W | 42.5% × W |
| from 7.5 (second) / 6.5 (night) up to 8 | 1:40 h | 2:45 h |
| less | 0 (not claimed) | 0 (not claimed) |

`W = regular hours + 1.25 × the first two overtime hours of the shift + 1.5 × its other overtime hours`. The same in the
weekly rest and on a holiday: there overtime stage 7.5 books the first two with the tier-2 hours, only for the price of
the overtime (200%), so the tiers are taken from the total overtime of the shift and not from the shift's tier fields.
The night rate is on the whole shift, by the wording of the order. An hour in the weekly rest or on a holiday gets no
larger supplement.

`claim = supplement hours × regular hourly wage` (`utils/regular_wage.regular_hourly`: with the seniority bonus and the
family allowance).

**No double claim.** The supplement is part of the regular wage (National: למפל), so overtime on a shift is worth
`wage × (1 + s) × 1.25`. The overtime right claims `wage × 0.25` (or 1.25 when the base was unpaid) as before, and this
right claims `wage × s × 1.25`. Together they are exactly the due amount. The base of overtime therefore must NOT
include the supplement.

Example, 40 ₪ an hour, night 22:00–06:00 (8 h, one of them overtime at night): W = 7 + 1.25 = 8.25; supplement
3.50625 h = 140.25 ₪; overtime premium 10 ₪; with the 320 ₪ paid = 470.25 ₪ = 11.75625 × 40.

Not added to the base of pension, severance, holidays, vacation or sick pay (not approved).
Paid shift supplement: `deductions_input.shift_supplement`. Limitation: general. Carries wage-delay compensation (wage).
Module `modules/shift_supplement.py`; the wage is the legal one, before the alternative calculation.

## Implementation


- Seniority bonus: settings `seniority_bonus_config` entries (seniority-bonus/SKILL.md).
- The other three: one module `app/modules/industry_allowances.py` (`compute_industry_allowance`), settings
  `annual_grant_config` / `meal_money_config` / `family_allowance_config` → `{"industries": {<industry>: {...}}}`
  with `per_work_day`, `monthly_divisor` (grant), `not_working`/`working` amounts (family), and `source` /
  `claim_source` for the results tooltip and the claim.
- Halls (implemented): `family_allowance_config.industries.halls = {"not_working": {"monthly": 30.0}, ...}`; with no `daily`
  figure the monthly amount × job scope is used for every worker.

## Output — `rights_results.<id>`

```
IndustryAllowanceResult { entitled, right_id, industry, source, spouse_status,
  monthly_breakdown: [{month, effective_period_id, basis ("work_days"|"monthly_wage"|"job_scope"|"second_shift"|"night_shift"), base, rate, claim_amount,
    shifts, shift_hours (shift supplement only)}],
  grand_total }
```

## Claim (כתב תביעה)

One section per component after "דמי נסיעות", same layout as the other monthly rights: a sentence citing
the order's section, a calculation line per year (only the non-barred part), last line "בתוספת ריבית
והצמדה כדין". Wording goes to the user for approval before it is built.

## Anti-Patterns

1. Do not index the agriculture amounts (user: nominal).
2. Do not count prior industry seniority — employer seniority only.
3. Do not add the annual grant or the meal money to the base of another right, and do not add any of these components to vacation or holiday pay. The family allowance does enter overtime, severance and pension.
4. Do not compute wood's seniority bonus.
5. Do not add the shift supplement to the wage of the overtime right (it would be claimed twice).
6. Do not treat the evening hours of a day worker as a second shift.
