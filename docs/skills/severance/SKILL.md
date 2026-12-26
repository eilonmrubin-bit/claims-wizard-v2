---
name: severance
description: |
  Israeli labor law severance pay (פיצויי פיטורין) module for the Claims Wizard (אשף התביעות).
  Use this skill whenever working on severance pay calculation, termination reason handling,
  Section 14 determination, required employer contributions, or industry-specific severance rules.
  ALWAYS read this skill before touching any severance-related code.
---

# פיצויי פיטורין — Israeli Labor Law

## CRITICAL WARNINGS

1. **Never invent legal rules.** This module computes severance based on the rules described here only.
2. **There are THREE computation paths,** determined by termination reason + Section 14 status. The Section 14 status is computed, not input.
3. **Section 14 determination is automatic.** The system compares required contributions vs. actual deposits. If actual ≥ required → Section 14 holds. If actual < required → Section 14 falls.
4. **"Fired/resigned_as_fired" and "resigned" are fundamentally different.** Different base salary reference, different limitation, different logic.
5. **Cleaning industry has additional components** (OT + recreation) that are the same value in ALL paths. Only the base component changes between paths.
6. **Rates vary by industry.** Do not hardcode any rate.

---

## מינוח (החלטת המשתמש, 09.12.2026)

לשפה משותפת מבחינים בין שני מקורות:
- **פיצויים על פי חוק** (Full Severance) — לפי חוק פיצויי פיטורים: שכר אחרון × 8.333% × היקף משרה, לכל חודש. רק מי שפוטר או התפטר בדין מפוטר זכאי להם.
- **הפרשות לפי צו ההרחבה** (Required Contributions) — לפי צו ההרחבה (או ההסכם) הספציפי שחל על העובד בענף שלו, בשיעור שלו (למשל 6% או 8.333%). עובד שהתפטר אינו זכאי לפיצויים על פי חוק, אלא רק להפרשות לפי הצו, בכפוף להתיישנות הכללית.

## New SSOT Input Fields

Add to `SSOT.input`:

```
termination_reason: "fired" | "resigned_as_fired" | "resigned" | "other_stop"
```

Global field (one value per case).

**UI labels:**
- "fired" → "פוטר"
- "resigned_as_fired" → "התפטר בדין מפוטר"
- "resigned" → "התפטר"
- "other_stop" → "הפסקת עבודה אחרת" — העבודה הופסקה בשל אילוצים חיצוניים שאינם תלויים בעובד או במעביד (למשל מלחמה). **דינו כדין "resigned"** לעניין פיצויי הפיטורים: PATH C, הפרשות לפי הצו בלבד (החלטת המשתמש, 15.12.2026). בכתב התביעה: אין הודעה מוקדמת, פיצויים בגין פיטורים שלא כדין או שימוע.

```
right_specific_inputs.severance.deposit_periods: [{ start: date, end: date }]   // optional
```

The periods in which the employer deposited severance contributions, when it did so in part of the employment only (user decision 25.12.2026). Shown in the form under the severance deposit, for "fired" / "resigned_as_fired". Not entered = nothing is known about the periods.

The form also keeps on each period `snap_ids` (the employment periods its dates follow) and `from_age` (the start is the worker's birthday at the order's age: 21, a woman 20, metal 18; in industries without an age condition 21 / 20), user 25.12.2026. Display only: the calculation reads the dates (`frontend/src/app/depositDates.ts`).

**Note:** `deductions_input["severance"]` already exists — this is the actual amount the employer deposited to the severance fund. It is used both for Section 14 comparison AND as the deduction.

---

## Conceptual Model

```
┌─────────────────────────────────────────────────────┐
│ Step 1: Eligibility (12 months)                     │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│ Step 2: Compute TWO values (always, all paths):     │
│                                                     │
│  A. Full Severance (פיצויים על פי חוק)                  │
│     8.333% × last_salary × job_scope × months       │
│     + cleaning additions (OT + recreation)          │
│                                                     │
│  B. Required Contributions (הפרשות לפי צו ההרחבה)          │
│     contribution_rate% × actual_monthly_salary      │
│     × job_scope, per month                          │
│     + cleaning additions (OT + recreation)          │
└──────────────────────┬──────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────┐
│ Step 3: Determine path by termination_reason        │
│                                                     │
│  ┌─────────────────────┐  ┌──────────────────────┐  │
│  │ fired /             │  │ resigned             │  │
│  │ resigned_as_fired   │  │                      │  │
│  └─────────┬───────────┘  └──────────┬───────────┘  │
│            │                         │              │
│            ▼                         ▼              │
│  ┌─────────────────────┐  ┌──────────────────────┐  │
│  │ Compare actual      │  │ PATH C              │  │
│  │ deposits vs.        │  │ claim =             │  │
│  │ required            │  │ required_contrib    │  │
│  │ contributions       │  │ − actual_deposits   │  │
│  └────┬──────────┬─────┘  │ (general limitation)│  │
│       │          │        └──────────────────────┘  │
│       ▼          ▼                                  │
│  ┌─────────┐ ┌──────────┐                           │
│  │ actual  │ │ actual   │                           │
│  │ >= req  │ │ < req    │                           │
│  │         │ │          │                           │
│  │ PATH A  │ │ PATH B   │                           │
│  │ s14     │ │ s14      │                           │
│  │ holds   │ │ falls    │                           │
│  └─────────┘ └──────────┘                           │
└─────────────────────────────────────────────────────┘

PATH A (s14 holds, for the whole employment or for the periods deposited for):
  claim = full_severance − the part the deposits replace, at the last wage (§Section 14 by Deposit Periods)
  deposit goes to worker separately (not deducted)
  No limitation

PATH B (s14 falls):
  claim = full_severance − actual_deposits
  No limitation

PATH C (resigned):
  claim = required_contributions − actual_deposits
  General limitation (7 years)
```

---

## Industry Configuration

```
SEVERANCE_INDUSTRY_CONFIG = {
  "general": {
    "name": "כללי",
    "severance_rate": 0.08333,         // for full severance calc
    "contribution_rate": 0.06,         // required monthly contribution
    "ot_addition": false,
    "recreation_addition": false,
    "min_months": 12
  },
  "construction": {
    "name": "בניין",
    "severance_rate": 0.08333,
    "contribution_rate": 0.08333,
    "ot_addition": false,
    "recreation_addition": false,
    "min_months": 0
  },
  "cleaning": {
    "name": "נקיון",
    "severance_rate": 0.08333,
    "contribution_rate": 0.08333,
    "ot_addition": true,
    "ot_addition_rate": 0.06,
    "recreation_addition": true,
    "recreation_addition_rate": 0.08333,
    "min_months": 0
  },
  "agriculture": {
    "name": "חקלאות",
    "severance_rate": 0.08333,
    "contribution_rate": 0.06,
    "ot_addition": false,
    "recreation_addition": false,
    "min_months": 6
  }
}
```

Store in `settings.json` under `severance_config.industries`.

---

## Eligibility Gate — Minimum Employment Period

Worker must complete the minimum employment period defined for the industry:
- General: 12 months
- Construction: 0 (eligible from day one)
- Cleaning: 0 (eligible from day one)
- Agriculture: 6 months
- Gardening: 6 months (agriculture order); metal, wood, wood_large, garages, halls: like general (12 months, 6% contribution) — their orders add nothing the law does not give (user decision 11.12.2026)

Source: `SSOT.total_employment.worked_duration.months_decimal >= config.min_months`.

Once crossed → retroactive from day one. If not met → `eligible: false`, no calculation, EXCEPT the 12-month gate: below it the order's contributions are claimed (§Waiting Period for Required Contributions, `contributions_only`, user 20.12.2026).
When `min_months = 0`, the gate is always passed.

### Section 3 presumption: fired after 11 months (user decision 17.12.2026, verified in Nevo)
Severance Pay Law §3: dismissal shortly before completing a year raises a rebuttable presumption that it was meant to avoid severance; the case law sets no fixed window (ע"ע 122/03 וקסמן 7.1.2007; ע"ע 420/06 קוגן 6.5.2007, 9 months 3 weeks; עע"מ 9241/09 שלג לבן 8.7.2010). Rule: `termination_reason == fired` and months ≥ **11** (and the industry minimum is 12) → the gate is passed and severance is calculated in full for the months worked; `SeveranceData.section_3_presumption = True`. With employer resets, only the last continuous employment can use it. Resigned as fired / resigned / other stop: no presumption.

Notice is NOT extended: the notice period not given does not lengthen employment for any right (וקסמן, majority; user 17.12.2026). Prior notice for less than a year = the statutory days for the months actually worked (claim export).

The case law goes only into the Excel appendix's collapsed explanation rows, never into the claim.

---

## Waiting Period for Required Contributions (verified 16.12.2026)

The general pension order's waiting period (pension/SKILL.md §Waiting Period, order 2011 §6(ה)) covers the employer's **פיצויים component** too: the §6(ד) table that sets the 6% severance contribution is paid only from `waiting_end`, unless the worker was insured at start (`right_specific_inputs.pension.insured_at_start`) or the industry gives pension from day one (construction, cleaning, agriculture, gardening, metal, garages).

- **Required contributions (B)**: each month × the pension `eligible_fraction(M)` (same value, same month). Months in the waiting period require 0.
- **Full severance (A)** is NOT affected: the law counts the whole employment, and order §7 keeps the worker's right to severance for "תקופות... אשר בגינם לא בוצעו הפרשות". So PATH A claims the waiting months through `full − required`, PATH B through `full − actual`.
- **PATH C (resigned / other_stop)**: claim = required contributions after the waiting period − actual deposits.
- **Less than the minimum year (user decision 20.12.2026).** The 12-month gate is about statutory severance only (Severance Pay Law §1). When `min_months = 12` and the employment does not reach it (and the §3 presumption does not apply), the worker still gets the order's severance contributions, whatever the termination reason: `contributions_only = true`, PATH C (claim = required contributions − actual deposits, general limitation). If the required contributions are 0 (the whole employment is inside the waiting period) → `eligible: false` as before. Industries with another minimum (agriculture, gardening: 6 months) keep their gate. Results label: "הפרשות לפי צו ההרחבה (פחות משנת עבודה)"; in the claim the component is "הפרשות לפיצויים" and neither §1 nor §11(א) of the law is cited.

---

## Break Longer Than 6 Months (החלטת המשתמש, 10.12.2026)
A break of more than 6 months between employment periods resets seniority at this employer (seniority/SKILL.md §Break Between Employment Periods). Each continuous employment is then a severance period of its own, and all of them are claimed together in the same claim:
- **Minimum period** (`min_months`) is checked per continuous employment (its employed days ÷ 30). A period that does not reach it gets no statutory severance.
- **A short period among longer ones (user decision 24.12.2026; replaces "left out entirely"):** where `min_months = 12`, the pension order's severance contributions are still claimed for it, by the rule of 20.12.2026 for a single short employment (§Eligibility). On resignation / other stop the short period simply joins the required contributions. When statutory severance is claimed (paths A, B) they are added to the claim as `short_period_contributions`: required contributions of the short periods only (own salaries; the waiting period is counted once, from the first day at the employer, pension/SKILL.md §Several employment periods), general limitation month by month, no הלנה (contributions are not פיצויי פיטורים), and no "§1 of the law" in their sentence. The pleading "in the alternative" (contributions for the whole employment) includes them too. Sources: Severance Pay Law §2(9); pension order 2011 §§6(ה), 7; ע"ע 3393-02-17 גב.
- The salary of severance (last salary and the contributions' monthly salary) includes the order's seniority bonus and family allowance (reg. 1(a); user decision 25.12.2026, seniority-bonus/SKILL.md §In the base of other rights). The reduction test compares `salary_monthly` alone. `pmrs_used` keeps the two parts.
- **Last salary** is determined per continuous employment, from its own months. Each month's `salary_used` is the last salary of its period; `last_salary_info` shows the latest period.
- Required contributions, cleaning additions, Section 14 comparison and the path are computed over all the periods that are claimed, as before.
- A break of up to 6 months does not split: one period, one last salary.

## Sub-Computations (Always Computed)

These two values are always computed, regardless of path. The path determines how they are used.

### A. Full Severance (פיצויים על פי חוק)

#### Last Salary Determination

**User decision 25.12.2026 (replaces the average of the last 12 months, used until 0.23.0 whenever the wage changed in the last year):** the determining wage is the worker's **last wage, for the whole employment**.

**Sources:** תקנות פיצויי פיטורים (חישוב הפיצויים והתפטרות שרואים אותה כפיטורים), התשכ"ד-1964, regs 2, 4(1) (שכרו האחרון של העובד), 7 (part time), 8 (reduction) and 9 (piecework); read in full, 25.12.2026. ע"ע (ארצי) 42463-09-11 גולן נ' נגריית שירן (18.3.2013): the wage rose from 10,000 ₪ to 22,022 ₪ in the last months, and the last wage was applied to the whole employment.

**Rule:**
1. **Last wage** = `salary_monthly` of the last PMR of the continuous employment (by month, then by the start of its effective period). A raise in the last months, in the middle of a month or in a partial last month counts in full: `salary_monthly` is a full-time monthly value, so a partial month does not lower it.
2. **Rise** (also of the minimum wage or of an industry minimum): the last wage applies to every month, also before the rise.
3. **Reduction (reg 8):** when the wage was reduced and the last wage is lower as a result, the months **before** the reduction use the wage on its eve; the months after it use the last wage. A reduction that a later rise made up for (last wage ≥ the wage before it) changes nothing.
4. **What counts as a reduction:** the full-time monthly value fell (to the agora) **and** the wage as entered fell: a lower amount of the same type (hourly / daily / per shift / monthly) and net/gross, or a different type or net/gross. So these are NOT reductions: another gross-up of the same net wage (tax brackets by year), another pattern with the same daily wage, and a monthly wage reduced only in proportion to the job scope (reg 7: the part-time months are handled by `job_scope`).
5. **Average of 12 months: only for piecework / commission (reg 9).** The app has no such salary type, so no average is ever computed.

**Not detected (needs the user's judgement):** a temporary change of wage (reg 6) and a temporary reduction by collective agreement (§13א) are ignored by law. The app cannot know that a change is temporary: the user enters the regular wage for those months.

```
function determine_last_salary(period_month_records):      // one continuous employment
  pmrs = those with salary_monthly > 0, sorted by (month, start of effective period)
  ref = pmrs[-1]
  used = [ref]
  for pmr in reversed(pmrs):
    if is_reduction(from=pmr, to=ref):                      // rule 4
      ref = pmr; used.append(ref)
    salary_used[pmr] = ref.salary_monthly
  return { last_salary: pmrs[-1].salary_monthly,
           method: "last_salary" if len(used) == 1 else "before_reduction",
           pmrs_used: used }                                // the last wage, then the eve of each reduction going back
```

#### Base Component

Per calendar month of employment:

```
month_full_base = salary_used × severance_rate × month_job_scope
```

- `salary_used` = the last wage; before a reduction, the wage on its eve (from above)
- `severance_rate` = always 0.08333
- `month_job_scope` = `SSOT.month_aggregates[month].job_scope`
- No `partial_fraction` — job_scope already reflects partial months naturally (fewer hours worked = lower scope).

#### Cleaning OT Addition

Per calendar month (cleaning industry only):

```
month_full_ot = full_ot_monthly_pay × 0.06 × month_job_scope
```

- `full_ot_monthly_pay` = sum of `hours × rate_multiplier × hourly_wage` for all `pricing_breakdown` parts where `tier > 0` **or `in_rest`** (work on the rest day, order 2014 §9(b)(2) "בעד עבודה בשעות נוספות או ביום המנוחה", user decision 11.12.2026), across all shifts in this month. FULL pay (125%/150%/175%/200%), NOT differential. Helper: `app/utils/ot_pay.py` (shared with the pension addition).
- No `partial_fraction` — OT pay already reflects actual shifts.
- Counted **once per calendar month**. When the code iterates PMRs (a month split by a mid-month change), multiply by `pmr_weight` so the month's OT pay is not added once per PMR. Same for the recreation addition below.

#### Cleaning Recreation Addition

Per calendar month (cleaning industry only):

```
month_full_recreation = (annual_recreation_value / 12) × 0.08333 × month_job_scope
```

- `annual_recreation_value` = `base_days × day_value` of the recreation employment year that contains the month. A month after the last whole month of recreation (the final days of employment, or an employment shorter than a month) takes the latest earlier annual value, or else year 1 at that month's day value (user decision 10.12.2026) (full-time, full-year value: NOT `entitled_value`, which is already reduced by scope and partial year; job scope is applied here once). Helper: `pipeline._recreation_annual_by_month`.
- Until recreation module exists: `recreation_pending = true`, amount = 0.
- No `partial_fraction` — job_scope already reflects partial months.

#### Total Full Severance

```
full_severance = sum(month_full_base) + sum(month_full_ot) + sum(month_full_recreation)
```

---

### B. Required Contributions (הפרשות לפי צו ההרחבה)

#### Base Component

Per calendar month of employment:

```
month_required_base = salary_monthly × contribution_rate × month_job_scope × pmr_weight
// pmr_weight = PMR hours ÷ month hours (1 for a single PMR). job_scope is per month; a month with
// several PMRs (mid-month change) must not be counted once per PMR. Helper: app/utils/pmr_weights.py
```

- `salary_monthly` = from `period_month_records[month].salary_monthly` — **actual** salary of that specific month (NOT last salary)
- `contribution_rate` = from industry config (6% or 8.333%)
- No `partial_fraction` — job_scope already reflects partial months naturally.

#### Cleaning OT Addition

**Same value** as in full severance:

```
month_required_ot = full_ot_monthly_pay × 0.06 × month_job_scope
```

#### Cleaning Recreation Addition

**Same value** as in full severance:

```
month_required_recreation = (annual_recreation_value / 12) × 0.08333 × month_job_scope
```

#### Total Required Contributions

```
required_contributions = sum(month_required_base) + sum(month_required_ot) + sum(month_required_recreation)
```

---

## Path Determination and Claim Calculation

### Input

```
actual_deposits = SSOT.input.deductions_input["severance"]  // user-entered total
```

### Logic

```
function determine_path_and_claim(termination_reason, full_severance, required_contributions, actual_deposits):

  if termination_reason in ("resigned", "other_stop"):
    // PATH C — Required contributions shortfall
    return {
      path: "contributions",
      section_14_status: null,
      claim_amount: required_contributions,  // gross (deductions module subtracts actual_deposits)
      limitation_type: "general"
    }

  // fired or resigned_as_fired
  if actual_deposits >= required_contributions
     or (deposit_periods entered and actual_deposits >= the required contributions of those periods > 0):
    // PATH A — Section 14 holds
    return {
      path: "section_14_holds",
      section_14_status: "holds",
      claim_amount: full_severance - section_14_covered,   // §Section 14 by Deposit Periods
      limitation_type: "none"
      // actual_deposits belong to worker separately — NOT deducted
    }
  else:
    // PATH B — Section 14 falls
    return {
      path: "section_14_falls",
      section_14_status: "falls",
      claim_amount: full_severance,  // gross (deductions module subtracts actual_deposits)
      limitation_type: "none"
    }
```

### Implications Per Path

**PATH A (Section 14 holds):**
- Claim = full_severance − what the deposits replace (the "top-up"), by the last wage; months not deposited for in full
- General/agriculture: 2.333% gap (28%) → positive claim, never negative
- Construction/cleaning: 0% gap → claim = 0
- Fund money belongs to worker separately — NOT deducted from claim
- `deduction_override = 0`
- No limitation

**PATH B (Section 14 falls):**
- Claim = full_severance (full amount)
- Actual deposits deducted by deductions module (counted as "on account")
- `deduction_override = null` (normal deduction)
- No limitation

**PATH C (Resigned):**
- Claim = required_contributions (what should be in the fund)
- Actual deposits deducted by deductions module
- `deduction_override = null` (normal deduction)
- General limitation (7 years)

### Section 14 by Deposit Periods (user decision 25.12.2026)

A deposit replaces severance only for the period, the wage and the rate that were deposited. Read in full in Nevo: ע"ע (ארצי) 35757-07-19 אלייב (16.1.2020), para 6; ע"ע (ארצי) 2736-01-24 אללוף קיסיל (16.2.2025), para 5 (8.33% replaces all, 6% replaces 72%); ע"ע (ארצי) 47880-03-19 שטראוס (13.1.2020), para 4(ג) (undeposited periods by the last wage, deposited periods the top-up to 8.33% besides the fund). Construction: order 2015 §§31–34.

1. **When it holds.** (a) `actual_deposits ≥` the required contributions of the whole employment → every month is deposited for, whatever periods were entered. (b) Otherwise, `deposit_periods` were entered, the contributions required in them are more than 0, and `actual_deposits ≥` them → only those periods. (c) Otherwise it falls (PATH B): the deposits are credited to the full severance, as before.
2. **Month deposited for** (`deposited_share` = the part of the month's employed days inside the periods):
   `section_14_covered = month_required_base × (salary_used ÷ the month's own salary) × deposited_share`,
   i.e. the required contribution carried to the determining wage: 6% ÷ 8.333% = 72% of the month's severance; all of it in construction and cleaning. A month in the waiting period requires nothing, so nothing is covered; under the wage ceiling the covered part is smaller.
3. `claim = full_severance − Σ section_14_covered − the cleaning additions × deposited_share`. The money in the fund is the worker's and is not deducted (`deduction_override = 0`), except rule 3a.
   **Deposits above the order's rate (25.12.2026):** the order's rate is 6%, and an employer that deposited up to 8.33% has paid the top-up too, or part of it. `section_14_excess = min(actual_deposits − the required contributions of the months deposited for, those months' top-up)` is added to `section_14_covered`, spread over the same months by their top-up. It never reduces months not deposited for. Source: pension order 2011 §9(א), 9(ד) (the top-up money is instead of the severance when the employer gave notice, otherwise on account of it); אלייב, para 6ד(2); אללוף קיסיל, para 5. The careful side for the worker: without proof of the notice, a wage that rose still leaves a difference. Employers whose notice is proven owe nothing for those months.
3a. **Deposits before the order's minimum age** (user decision 25.12.2026, card "כן, להוריד את מה שהופקד"): before 21 (a woman 20, metal 18) nothing is required, so section 14 covers nothing of those months and their severance is claimed in full. What was deposited in them is credited on account of it: `on_account = min(actual_deposits − the required contributions, the severance of the part of the employment before the age)`, inside the deposit periods when only they hold. `deduction_override = on_account`. No ruling decides this for a voluntary deposit before the age: the principle (a deposit replaces only what the order covers, and otherwise is on account) is ע"ע (ארצי) 35757-07-19 אלייב, para 6, and its use on deposits outside section 14 is regional (סע"ש (ת"א) 4306-12-18 לוין, paras 28-30). Not in construction, cleaning, agriculture, gardening and garages, whose orders have no age. Example: 6,000 ₪, a year before 21 and a year after, 6% deposited all along (8,640 ₪): 12,000 − 4,320 − 4,320 = 3,360 ₪.
3b. **The surplus is counted once** (25.12.2026): `surplus = actual_deposits − the required contributions`. First `on_account = min(surplus, the severance before the age)`, then `section_14_excess = min(surplus − on_account, the top-up of the other months)`. Deposits of 8.33% all along leave no difference in either part.
3c. **Deposit periods that hold every month with a duty** (e.g. "from age 21"): they are used as entered also when the deposits reach all the required contributions, so the months outside them are claimed in full and nothing is described as deposited in them.
3d. **The month in which the duty starts** (a birthday or the end of the waiting period inside a month): its required contribution is already only for the days from that day on, so the part deposited for is measured on those days, not on all the days of the month (`DepositPeriods.duty_share`). The severance of the month itself goes by all its employed days (`deposited_share`).
4. **Replaces** `max(0, full − required)` with each month's contribution at its own wage (used until 0.23.0): a wage that rose after the deposits does not enlarge the top-up beyond 28% of the last wage, and one that fell does not cancel it.
5. **Short employment after a long break** (`short_period_contributions`): only its months not deposited for.
6. PATH C is not affected: contributions less deposits.
7. Data: `section_14_covered` (with `section_14_excess` in it), `section_14_partial`, `deposit_periods` on SeveranceData; `deposited_share` and `section_14_covered` per month of `full_severance`; `required_in_deposit_periods` in the comparison.
8. Claim and Excel: the full severance, then one line that takes off what the deposits replace, with the periods and the share ("72%") when it is the same in all of them (`app/export/section_14.py`).

Example: 6,000 ₪ for two years with deposits, then 8,000 ₪ for two years without → 28% × 8,000 × 2 + 8,000 × 2 = 20,480 ₪. Deposited all four years → 28% × 8,000 × 4 = 8,960 ₪.

### Deductions Module Integration

The severance module communicates via `deduction_override`:

```
if path == "section_14_holds":
  deduction_override = 0      // deductions module must NOT subtract actual_deposits
else:
  deduction_override = null   // deductions module subtracts actual_deposits normally
```

---

## SSOT Data Structure

### rights_results.severance

```
SeveranceData {
  // ═══ Eligibility ═══
  eligible: boolean
  ineligible_reason: string?
  section_3_presumption: boolean          // fired after 11+ months
  contributions_only: boolean             // under the 12-month gate: the order's contributions only (20.12.2026)

  // ═══ Path & Status ═══
  termination_reason: "fired" | "resigned_as_fired" | "resigned" | "other_stop"
  industry: string
  path: "section_14_holds" | "section_14_falls" | "contributions"
  section_14_status: "holds" | "falls" | null
  limitation_type: "none" | "general"

  // ═══ Rates ═══
  severance_rate: decimal               // 0.08333
  contribution_rate: decimal            // industry-dependent
  ot_addition_rate: decimal?            // 0.06 (cleaning only)
  recreation_addition_rate: decimal?    // 0.08333 (cleaning only)

  // ═══ Last Salary ═══
  last_salary_info: {
    last_salary: decimal
    method: "last_salary" | "before_reduction"   // before_reduction: some months use the wage on the eve of a reduction
    wage_rose: boolean                            // some month was paid less than its determining wage
    pmrs_used: List<{                             // [0] = the last wage; then going back: the eve of each reduction, and the wages of each earlier employment (break > 6 months)
      month: (integer, integer)
      salary_alone, seniority_supplement, family_supplement   // the parts of salary_monthly
      salary_monthly: decimal
      effective_period_id: string
      period_end: date                            // the last day of that wage's effective period
      before_reduction: boolean                   // the wage on the eve of a reduction
    }>
  }

  // ═══ Full Severance ═══
  full_severance: {
    base_total: decimal
    ot_total: decimal                   // 0 if not cleaning
    recreation_total: decimal           // 0 if not cleaning or pending
    recreation_pending: boolean
    grand_total: decimal

    base_monthly_detail: List<{
      month: (integer, integer)
      effective_period_id: string
      calendar_days_employed: integer   // display only — not used in calculation
      total_calendar_days: integer      // display only — not used in calculation
      partial_fraction: decimal         // display only — not used in calculation (job_scope absorbs this)
      job_scope: decimal
      salary_used: decimal              // the last wage; before a reduction, the wage on its eve
      amount: decimal
      deposited_share: decimal          // section 14 holds: the part of the month deposited for
      section_14_covered: decimal       // and the sum the deposit replaces
    }>

    period_summaries: List<{
      effective_period_id: string
      start: date
      end: date
      months_count: integer             // count of calendar months in this period (including partial months)
      avg_job_scope: decimal
      subtotal: decimal
    }>
  }

  // ═══ Required Contributions ═══
  short_period_contributions: same structure as required_contributions | null   // §Break, 24.12.2026
  required_contributions: {
    base_total: decimal
    ot_total: decimal                   // same as full_severance.ot_total
    recreation_total: decimal           // same as full_severance.recreation_total
    grand_total: decimal

    base_monthly_detail: List<{
      month: (integer, integer)
      effective_period_id: string
      calendar_days_employed: integer   // display only — not used in calculation
      total_calendar_days: integer      // display only — not used in calculation
      partial_fraction: decimal         // display only — not used in calculation (job_scope absorbs this)
      job_scope: decimal
      salary_used: decimal              // actual salary_monthly of this month
      amount: decimal
    }>

    period_summaries: List<{
      effective_period_id: string
      start: date
      end: date
      months_count: integer             // count of calendar months in this period (including partial months)
      avg_job_scope: decimal
      avg_salary_monthly: decimal
      subtotal: decimal
    }>
  }

  // ═══ Cleaning Additions (shared) ═══
  ot_addition: {
    rate: decimal
    total: decimal
    monthly_detail: List<{
      month: (integer, integer)
      effective_period_id: string
      full_ot_monthly_pay: decimal
      job_scope: decimal
      amount: decimal
    }>
  }?

  recreation_addition: {
    rate: decimal
    total: decimal
    recreation_pending: boolean
    monthly_detail: List<{
      month: (integer, integer)
      annual_recreation_value: decimal
      monthly_value: decimal
      partial_fraction: decimal
      amount: decimal
    }>
  }?

  // ═══ Section 14 Comparison ═══
  section_14_comparison: {
    actual_deposits: decimal
    required_contributions_total: decimal
    required_in_deposit_periods: decimal?   // section 14 holds for part of the employment only
    difference: decimal                 // actual − required (of the deposit periods when they decide)
    status: "holds" | "falls" | null
  }?
  section_14_covered: decimal           // path A: what the deposits replace
  section_14_excess: decimal            // the part of it from deposits above the order's rate
  section_14_partial: boolean           // path A for part of the employment only
  deposit_periods: List<{ start, end }> // then: the periods entered

  // ═══ Final Claim ═══
  claim_before_deductions: decimal
  deduction_override: decimal?          // 0 for path A, null for B/C
  total_claim: decimal

  // ═══ Monthly Breakdown (for limitation module) ═══
  monthly_breakdown: List<{
    month: (integer, integer)
    claim_amount: decimal
  }>
}
```

---

## Pipeline Integration

### Position in Pipeline

Phase 2, parallel to other rights.

### Inputs from SSOT

```
Reads:
  SSOT.input.termination_reason
  SSOT.input.industry
  SSOT.input.deductions_input["severance"]
  SSOT.effective_periods
  SSOT.period_month_records
  SSOT.month_aggregates
  SSOT.total_employment
  SSOT.shifts[].pricing_breakdown        // cleaning OT
  SSOT.rights_results.recreation         // cleaning recreation (future)
  settings.severance_config
```

### Output

```
Writes:
  SSOT.rights_results.severance
```

### Limitation

- Paths A/B: `"none"`
- Path C: `"general"`
- `right_limitation_mapping.severance = "dynamic"`

---

## settings.json Addition

```json
{
  "severance_config": {
    "industries": {
      "general": {
        "name": "כללי",
        "severance_rate": 0.08333,
        "contribution_rate": 0.06,
        "ot_addition": false,
        "recreation_addition": false,
        "min_months": 12
      },
      "construction": {
        "name": "בניין",
        "severance_rate": 0.08333,
        "contribution_rate": 0.08333,
        "ot_addition": false,
        "recreation_addition": false,
        "min_months": 0
      },
      "cleaning": {
        "name": "נקיון",
        "severance_rate": 0.08333,
        "contribution_rate": 0.08333,
        "ot_addition": true,
        "ot_addition_rate": 0.06,
        "recreation_addition": true,
        "recreation_addition_rate": 0.08333,
        "min_months": 0
      },
      "agriculture": {
        "name": "חקלאות",
        "severance_rate": 0.08333,
        "contribution_rate": 0.06,
        "ot_addition": false,
        "recreation_addition": false,
        "min_months": 6
      }
    }
  }
}
```

Update `right_limitation_mapping`:
```json
"severance": "dynamic"
```

---

## Computation Pseudocode — Full Flow

```
function compute_severance(ssot, settings):

  industry = ssot.input.industry
  termination = ssot.input.termination_reason
  config = settings.severance_config.industries[industry]
  actual_deposits = ssot.input.deductions_input.get("severance", 0)

  // ═══ Eligibility ═══
  if ssot.total_employment.worked_duration.months_decimal < config.min_months:
    return SeveranceData(eligible=false, ineligible_reason="לא השלים את תקופת העבודה המינימלית")

  work_months = get_work_months(ssot)

  // ═══ Always compute both ═══

  // A. Full severance
  last_salary_info = determine_last_salary(ssot.period_month_records)
  last_salary = last_salary_info.last_salary

  full_base_monthly = []
  for wm in work_months:
    job_scope = ssot.month_aggregates[wm.month].job_scope
    salary_used = last_salary_info.salary_used[wm]          // last_salary, or the wage on the eve of a reduction
    amount = salary_used × config.severance_rate × job_scope × pmr_weight
    full_base_monthly.append({ ..., salary_used, amount })
  full_base_total = sum(amounts)

  // B. Required contributions
  req_base_monthly = []
  for wm in work_months:
    pmr = ssot.period_month_records[wm.ep_id, wm.month]
    job_scope = ssot.month_aggregates[wm.month].job_scope
    amount = pmr.salary_monthly × config.contribution_rate × job_scope × pmr_weight
    req_base_monthly.append({ ..., salary_used: pmr.salary_monthly, amount })
  req_base_total = sum(amounts)

  // Cleaning additions (shared, same value in both)
  ot_total = 0
  ot_addition = null
  if config.ot_addition:
    ot_addition = compute_ot_addition(ssot, work_months, config.ot_addition_rate)
    ot_total = ot_addition.total

  recreation_total = 0
  recreation_addition = null
  if config.recreation_addition:
    recreation_addition = compute_recreation_addition(ssot, work_months, config.recreation_addition_rate)
    recreation_total = recreation_addition.total

  full_severance_total = full_base_total + ot_total + recreation_total
  required_contributions_total = req_base_total + ot_total + recreation_total

  // ═══ Path determination ═══
  if termination in ("resigned", "other_stop"):
    path = "contributions"
    section_14_status = null
    claim = required_contributions_total
    limitation_type = "general"
    deduction_override = null
    breakdown_source = req_base_monthly

  elif actual_deposits >= required_contributions_total or deposited_in_full_in_the_entered_periods:
    path = "section_14_holds"
    section_14_status = "holds"
    claim = full_severance_total - section_14_covered   // also when deposit_periods hold, §Section 14 by Deposit Periods
    limitation_type = "none"
    deduction_override = 0
    // breakdown = difference per month (for display; limitation irrelevant)
    breakdown_source = full_base_monthly - section_14_covered of the month

  else:
    path = "section_14_falls"
    section_14_status = "falls"
    claim = full_severance_total
    limitation_type = "none"
    deduction_override = null
    breakdown_source = full_base_monthly

  monthly_breakdown = build_monthly_breakdown(breakdown_source, ot_addition, recreation_addition)
  // Paths B/C: each month's claim_amount = base + that month's OT addition + recreation addition,
  // so general limitation (path C) keeps the additions of months inside the window.
  // Path A: the additions cancel out in the months deposited for (same in full and required).

  return SeveranceData(...)
```

### Helper: get_work_months

```
function get_work_months(ssot):
  result = []
  for ep in ssot.effective_periods:
    for month in each calendar month overlapping with ep:
      month_start = max(ep.start, first_day_of(month))
      month_end = min(ep.end, last_day_of(month))
      calendar_days = (month_end - month_start).days + 1
      total_days = days_in_month(month)
      result.append({
        month: month,
        ep_id: ep.id,
        calendar_days_employed: calendar_days,
        total_calendar_days: total_days,
        partial_fraction: calendar_days / total_days
      })
  return result
```

### Helper: compute_ot_addition

```
function compute_ot_addition(ssot, work_months, rate):
  monthly_detail = []
  for wm in work_months:
    job_scope = ssot.month_aggregates[wm.month].job_scope
    month_shifts = ssot.shifts.filter(s => s.date in wm)
    full_ot_pay = sum(
      part.hours × part.rate_multiplier × part.hourly_wage
      for shift in month_shifts
      for part in shift.pricing_breakdown
      if part.tier > 0 or part.in_rest
    )
    amount = full_ot_pay × rate × job_scope
    monthly_detail.append({ month: wm.month, full_ot_monthly_pay: full_ot_pay, job_scope, amount })
  return { rate, total: sum(amounts), monthly_detail }
```

---

## Edge Cases

1. **Employment shorter than minimum period.** Not eligible. Return early (12-month gate: contributions only, see §Waiting Period for Required Contributions). Note: construction and cleaning have min_months=0, so this only applies to general (12) and agriculture (6).

2. **Wage changed.** The last wage for the whole employment; after a reduction, §Last Salary Determination rule 3. Never an average.

3. **Multiple PMRs in same month.** The last PMR gives the last wage; the two parts of the month are never averaged.

4. **Gap in employment.** Gap months excluded. `get_work_months` only includes months with effective_period coverage.

5. **Partial first/last month.** Job scope naturally reflects partial months (fewer hours = lower scope). No separate `partial_fraction` multiplication needed.

6. **Job scope capped at 1.0.** From job_scope module.

7. **Construction/cleaning — Section 14 holds → claim ≈ 0.** Because `severance_rate ≈ contribution_rate`. Tiny rounding differences possible.

8. **General/agriculture — Section 14 holds → claim ≈ 2.333%.** The gap between 8.333% and 6%.

9. **Resigned_as_fired.** Identical to fired — Path A or B.

10. **Section 14 comparison includes cleaning additions.** OT/recreation are part of required contributions.

11. **Actual deposits > required contributions.** Section 14 holds. Overpayment stays in fund.

12. **Resigned with zero deposits.** claim = full required_contributions. General limitation.

13. **Recreation module not yet built.** `recreation_pending = true`, amounts = 0. Severance recalculates when module is built.

14. **Path A deduction override.** Deductions module MUST respect `deduction_override = 0` and NOT subtract deposits.

---

## Anti-Patterns (DO NOT DO)

1. **DO NOT** hardcode any rate. Everything from industry config.
2. **DO NOT** use `claim_multiplier` for cleaning OT. Use `rate_multiplier` — FULL OT pay.
3. **DO NOT** deduct actual deposits in Path A. Fund belongs to worker separately.
4. **DO NOT** apply limitation to Paths A/B (fired/resigned_as_fired).
5. **DO NOT** use last_salary in required contributions calc. Each month uses its own salary_monthly.
6. **DO NOT** average the wage over months, whatever changed in it (user decision 25.12.2026).
7. **DO NOT** treat a lower gross of the same net wage, or a new pattern with the same wage, as a reduction.
6. **DO NOT** apply partial_fraction to OT addition. OT already reflects actual shifts.
7. **DO NOT** skip Section 14 comparison. It determines the path.
8. **DO NOT** treat Section 14 as user input. It is computed from the deposits, and from the periods they were made in when these were entered.
9. **DO NOT** forget cleaning additions are identical in both full_severance and required_contributions.
10. **DO NOT** compute severance without termination_reason. Required input. The form shows it filled in advance with "fired" (new client, questionnaire without an answer) and it can be changed but not emptied (user, 22.12.2026). Exception: a questionnaire client who **still works** at the defendant opens with an empty reason, and the lawyer chooses it before the calculation (user, 25.12.2026).

---

## Test Fixtures

### Fixture 1: General, fired, Section 14 holds

```
Input:
  termination_reason: "fired"
  industry: "general"
  employment: 2022-01-01 to 2023-12-31 (24 months)
  salary_monthly: 10,000 (constant)
  job_scope: 1.0
  actual_deposits: 15,000

Expected:
  full_severance = 10,000 × 0.08333 × 24 = 19,999.20
  required_contributions = 10,000 × 0.06 × 24 = 14,400.00
  actual (15,000) >= required (14,400) → PATH A (s14 holds)
  claim = 19,999.20 − 14,400.00 = 5,599.20
  deduction = 0 (fund → worker)
  limitation: none
```

### Fixture 2: General, fired, Section 14 falls

```
Input:
  termination_reason: "fired"
  industry: "general"
  employment: 2022-01-01 to 2023-12-31 (24 months)
  salary_monthly: 10,000 (constant)
  job_scope: 1.0
  actual_deposits: 8,000

Expected:
  full_severance = 19,999.20
  required_contributions = 14,400.00
  actual (8,000) < required (14,400) → PATH B (s14 falls)
  claim = 19,999.20
  deduction = 8,000
  net = 11,999.20
  limitation: none
```

### Fixture 3: General, resigned

```
Input:
  termination_reason: "resigned"
  industry: "general"
  employment: 2022-01-01 to 2023-12-31 (24 months)
  salary_monthly: 10,000 (constant)
  job_scope: 1.0
  actual_deposits: 8,000

Expected:
  required_contributions = 10,000 × 0.06 × 24 = 14,400.00
  claim = 14,400.00
  deduction = 8,000
  net = 6,400.00
  limitation: general
```

### Fixture 4: Construction, fired, Section 14 holds

```
Input:
  termination_reason: "fired"
  industry: "construction"
  employment: 2022-01-01 to 2023-12-31 (24 months)
  salary_monthly: 10,000
  job_scope: 1.0
  actual_deposits: 20,000

Expected:
  full_severance = 10,000 × 0.08333 × 24 = 19,999.20
  required_contributions = 10,000 × 0.08333 × 24 = 19,999.20
  actual (20,000) >= required (19,999.20) → PATH A (s14 holds)
  claim = 19,999.20 − 19,999.20 = 0
  No claim — fund covers everything
```

### Fixture 5: Cleaning, fired, with OT, Section 14 falls

```
Input:
  termination_reason: "fired"
  industry: "cleaning"
  employment: 2023-01-01 to 2023-12-31 (12 months)
  salary_monthly: 6,000
  job_scope: 1.0
  OT per month: full_ot_monthly_pay = 1,137.50
  actual_deposits: 5,000

Expected:
  full_base = 6,000 × 0.08333 × 12 = 5,999.76
  ot_addition = 1,137.50 × 0.06 × 12 = 819.00
  recreation = 0 (pending)
  full_severance = 6,818.76

  req_base = 6,000 × 0.08333 × 12 = 5,999.76
  required_contributions = 5,999.76 + 819.00 = 6,818.76

  actual (5,000) < required (6,818.76) → PATH B (s14 falls)
  claim = 6,818.76
  deduction = 5,000
  net = 1,818.76
```

### Fixture 6: Wage rose in the last year

```
Input:
  termination_reason: "fired"
  industry: "general"
  employment: 2022-01-01 to 2024-06-30 (30 months)
  salary: 8,000 (months 1–24), 10,000 (months 25–30)
  job_scope: 1.0
  actual_deposits: 20,000

Expected:
  last_salary = 10,000, method: "last_salary"
  full_severance = 10,000 × 0.08333 × 30 = 24,999.00
  required = (8,000 × 0.06 × 24) + (10,000 × 0.06 × 6) = 11,520 + 3,600 = 15,120
  actual (20,000) >= required (15,120) → PATH A
  section_14_covered = 10,000 × 0.06 × 30 = 18,000, and the top-up = 6,999.00
  section_14_excess = min(20,000 − 15,120, 6,999.00) = 4,880
  claim = 24,999.00 − 18,000 − 4,880 = 2,119.00
```

### Fixture 6b: Wage reduced (reg 8)

```
Input: as Fixture 6, but salary: 10,000 (months 1–24), 8,000 (months 25–30), actual_deposits: 0

Expected:
  last_salary = 8,000, method: "before_reduction"
  months 1–24: salary_used = 10,000; months 25–30: 8,000
  full_severance = (24 × 10,000 + 6 × 8,000) × 0.08333 = 23,999.04
  months 25–30 at 8,000 and then 10,500 for a last month: no reduction left, 10,500 for all months
```

### Fixture 7: Less than a year — contributions only (user decision 20.12.2026)

```
Input:
  termination_reason: "fired"
  industry: "general"
  employment: 2024-01-01 to 2024-10-31 (10 months), 10,000/month, not insured at start
  actual_deposits: 0

Expected:
  eligible: true, contributions_only: true, path: "contributions", limitation: general
  claim = Jul–Oct × 10,000 × 6% = 2,400
  insured at start: 10 × 600 = 6,000
  employment 2024-01-01 to 2024-05-31, not insured: eligible: false (all inside the waiting period)
```

### Fixture 9: Rise in a partial last month

```
Input:
  termination_reason: "fired"
  industry: "general"
  employment: 2023-06-15 to 2024-06-14
  salary: 8,000 until 2024-05-31, 9,000 from 2024-06-01
  job_scope: 1.0

Expected:
  last_salary = 9,000 (the partial last month counts), method: "last_salary"
```

### Fixture 11: All months partial

```
Input:
  termination_reason: "fired"
  industry: "construction"
  employment: 2024-01-01 to 2024-03-31 (3 months)
  salary_monthly: 10,000
  job_scope: 1.0
  actual_deposits: 2,500

Expected:
  eligible: true (min_months = 0)
  full_severance = 10,000 × 0.08333 × 3 = 2,499.90
  required_contributions = 10,000 × 0.08333 × 3 = 2,499.90
  actual (2,500) >= required (2,499.90) → PATH A
  claim = 0
```
