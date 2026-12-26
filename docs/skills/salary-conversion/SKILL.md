---
name: salary-conversion
description: |
  Salary conversion and minimum wage enforcement module for the Claims Wizard (אשף התביעות).
  Use this skill whenever working on converting raw salary input to processed salary types,
  minimum wage comparison, or salary completion (השלמת שכר) logic.
  ALWAYS read this skill before touching any salary conversion code.
---

# המרת שכר — Israeli Labor Law

## CRITICAL WARNINGS

1. **All conversions go through hourly.** Hourly is the pivot. Convert input → hourly first, then hourly → other types.
2. **A day = a legal full day: 8 h in a 6-day week, 8.4 h in a 5-day week** (user decision 20.12.2026, "Daily / per-shift wage: hours basis" below), whatever the lengths of the pattern's days and the monthly or weekly hours. A daily wage is divided by it (per-shift: ÷ the shifts of a day); an hourly wage is kept as entered and a day of it = hourly × the full day. A day of a monthly wage = hourly (÷ 182) × the full day too (user decision 24.12.2026; it was the pattern average). Only when no pattern day reaches the full day (part time): the longest pattern day. The user can switch a daily / per-shift tier to the pattern average.
2a. **"Pattern average hours" only when a daily / per-shift tier chose `average`.** Computed from the EffectivePeriod's pattern definition (constant per EP), not from monthly actuals. **A daily or per-shift wage marked global pays for the legal full day only**, on every pattern kind; every minute beyond it was unpaid (user decisions 09.12 + 20.12.2026, see "Global pay" below).
3. **Minimum wage comparison (user decision 08.12.2026, Step 2):** monthly input → monthly minimum × job scope. Hourly, daily and per-shift input → per hour, against the hourly minimum.
4. **Net → Gross is a gross-up per month, never a fixed coefficient** (user decision 13.12.2026, replacing the former ×1.12). The gross is the wage that leaves exactly the net after that month's compulsory deductions. The rules are in net-to-gross/SKILL.md.
5. **Never invent minimum wage values.** Use the historical table. If a date is not covered, ASK.
6. **salary_monthly = hourly × full_time_hours_base (182).** Monthly salary is ALWAYS hourly × 182 (exceptions: a minor's monthly, daily and per-shift wage, below). It does NOT vary by actual hours worked in a given month. The adjustment for actual hours is done via job_scope (היקף משרה), not via salary_monthly.

---

## Conceptual Model

```
┌─────────────────────────────────┐
│  User Input (per tier/period)   │
│  - amount (₪)                   │
│  - type: hourly/daily/monthly/  │
│          per-shift              │
│  - net_or_gross: net | gross    │
│  - period: start_date, end_date│
└──────────────┬──────────────────┘
               │
               ▼
┌─────────────────────────────────┐
│  Step 1: Gross Normalization    │
│  If net → amount × gross-up    │
│  ratio of the month (net-to-   │
│  gross SKILL)                  │
│  If gross → amount as-is       │
└──────────────┬──────────────────┘
               │ gross amount in input type
               ▼
┌─────────────────────────────────┐
│  Step 2: Minimum Wage Check     │
│  Compare gross to minimum wage  │
│  of the SAME type as input      │
│  (per-shift → daily minimum)    │
│  If below → flag + use minimum  │
└──────────────┬──────────────────┘
               │ effective amount (may be minimum)
               ▼
┌─────────────────────────────────┐
│  Step 3: Convert to All Types   │
│  input → hourly (pivot)         │
│  hourly → daily                 │
│  hourly → monthly               │
└──────────────┬──────────────────┘
               │
               ▼
┌─────────────────────────────────┐
│  SSOT Storage                   │
│  Per period per month:          │
│  hourly, daily, monthly,        │
│  minimum_applied flag,          │
│  minimum_gap amount             │
└─────────────────────────────────┘
```

---

## Step 1: Gross Normalization

```
if input.net_or_gross == "net" and personal_details.net_to_gross_method == "fixed_12":
  gross = input.amount × 1.12                    // net-to-gross SKILL §12% קבוע (user, 13.12.2026)
elif input.net_or_gross == "net":
  net_month = monthly_net_basis(input)          // net-to-gross SKILL §Monthly Net
  gross_month = gross_up(net_month, month)       // net-to-gross SKILL §Gross-up
  gross = input.amount × gross_month ÷ net_month
else:
  gross = input.amount
```

---

## Step 2: Minimum Wage Check (החלטת המשתמש, 08.12.2026)

**Monthly salary** is compared to the **monthly** minimum × job scope (`pattern_scope`, job-scope/SKILL.md).

**Hourly, daily and per-shift salary** is converted to an hourly rate with the hours it pays for, and compared to the **hourly** minimum. The minimum is then expressed back in the input's unit:

| Input Type | Comparison | Minimum in the input's unit |
|------------|-----------|-----------------------------|
| שעתי (hourly) | hourly | `hourly_min` |
| יומי (daily) | hourly | `hourly_min × day hours` (the full day, or the pattern average when the tier chose it) |
| לפי משמרת (per-shift) | hourly | `hourly_min × shift hours` (the full day ÷ shifts a day, or the average shift) |
| חודשי (monthly) | monthly | `monthly_min × pattern_scope` |

```
if gross < minimum:
  effective = minimum
  minimum_applied = true
  minimum_gap = minimum - gross    // for salary completion (salary-completion/SKILL.md)
else:
  effective = gross
  minimum_applied = false
  minimum_gap = 0
```

**Construction tariff (11.12.2026):** in construction the minimum is max(national minimum, tariff wage by grade), see construction-tariff/SKILL.md. Monthly: max(monthly_min, tariff) × scope; other types: max(hourly_min, tariff ÷ 182). `minimum_source` records which one applied.

**Cleaning industry minimum (12.12.2026):** in cleaning the minimum is max(national minimum, cleaning industry minimum), only where the industry value is higher (cleaning-minimum-wage/SKILL.md). Monthly: max(monthly_min, industry monthly) × scope; other types: max(hourly_min, industry hourly). `minimum_source` = "cleaning" when it applied.

**Youth minimum (user decision 17.12.2026):** a worker under 18 gets the youth minimum (תקנות שכר מינימום (נוער עובד וחניכים), התשמ"ח-1987, regs 4-6): under 16 = 70%, age 16 = 75%, age 17 = 83% of the monthly minimum. Full time = 40 weekly hours, so the youth hourly minimum = youth monthly ÷ 173, and a monthly wage is compared to youth monthly × min(1, scope × 182 ÷ 173). The birthday is `utils/age.worker_birthday`: `birth_date` when entered, else 1 January of `birth_year` (the worker-favourable reading). The new share applies from the birthday itself ("מלאו לו"); from the 18th birthday the regular minimum. **Month of a birthday that changes the share (24.12.2026):** each part of the month has the minimum of its age, by the calendar days the period covers (Kol Zchut, "תשלום שכר לבני נוער": "ישולם לו שכר באופן יחסי לפי גילו בכל אחד מחלקי החודש"). In each part the higher of the wage paid and its minimum; the parts are averaged by days → `effective_amount`, `minimum_gap`; `minimum_wage_value` is then the wage due for the month, and `minimum_youth_parts` holds the parts. An industry minimum that is higher still wins, and a minor's hour of it is its monthly value ÷ 173 too (user decision 25.12.2026; until then ÷ 182 for an hourly, daily or per-shift wage). `minimum_source` = "youth", `minimum_youth_factor` = the share. Apprentices (חניך, 60%) are not modelled.

**A minor's monthly wage (24.12.2026):** a minor's full time is 40 weekly hours, 173 a month (youth regs 5א, 6; Youth Labour Law §20), so his monthly wage pays for `paid_hours = min(182 × pattern_scope, 173)` hours, whether it is below or above the minimum. Hours beyond 40 a week are overtime (overtime-calculation/SKILL.md) and are not in the wage. `hourly = effective ÷ paid_hours`, so a wage raised to the youth minimum gives exactly the youth hourly minimum. `salary_monthly = effective ÷ pattern_scope`, as for an adult: the base of pension and severance (× job scope) stays the wage itself. `salary_month_hours = salary_monthly ÷ salary_hourly` (182 for every other record), `salary_hours_basis` = "monthly_youth". In the month of the 18th birthday the days before it are divided by 173 and the rest by 182, averaged by days ("monthly_youth_18", `salary_unit_hours` = effective ÷ hourly). Hourly wages are not affected.

**A minor's daily / per-shift wage (approved by the user, 24.12.2026):** a minor's full day is 8 hours in a 5-day week too (Youth Labour Law §20; `ot_config.youth`), so until the 18th birthday `full_day = min(full_day, 8)`: a daily wage ÷ 8 (not 8.4), a per-shift wage ÷ (8 ÷ the shifts of a day), the minimum in the input's unit × the same hours, and a global wage pays for 8 hours a day (every minute beyond them is claimed in full, by the age on the shift's `assigned_day`). `salary_monthly` (base of pension and severance) stays the days' pay itself: `hourly × 182 × 8 ÷ 8.4` (`salary_month_hours` = 173.33), so it does not rise with the hourly wage. `salary_hours_basis` = "full_day_youth" where the week's full day would have been longer. In the month of the 18th birthday the days before it use 8 and the rest 8.4, averaged by days ("full_day_youth_18", `salary_unit_hours` = effective ÷ hourly). `average`: a global wage's paid day is capped at 8 as well; the plain pattern average does not change. A 6-day week, and a pattern whose longest day is under 8 hours, do not change. An hourly wage is kept as entered, and a day of it (vacation, holidays) = hourly × 8 as well (approved by the user, 24.12.2026; it was × 8.4): `salary_hours_basis` = "hourly_full_day_youth", and "hourly_full_day_youth_18" in the month of the 18th birthday (averaged by days).

Why daily and per-shift go per hour: the hourly minimum is compared with the hourly wage the claim is built on. A 12-hour shift paid 300 ₪ in a 5-day week = 300 ÷ 8.4 = 35.71 ₪/h (≥ 34.32, no completion; user decision 20.12.2026). Global: the other 3.6 h are claimed in full at 125%/150%; not global: their premium only. A monthly salary pays for the month at the job scope, so it is compared to the monthly minimum × scope.

---

## Step 3: Conversion to All Types

Hourly↔daily conversion uses the legal full day (above); the **weekly pattern average** only when a daily / per-shift tier chose `average`. The salary conversion module computes this from the EffectivePeriod's pattern definition:

- **pattern_avg_hours_per_day**: For each work day in the pattern, compute gross shift hours minus breaks. Sum weekly hours ÷ number of work days in pattern = constant average. This value is the same for every month in the EP.
- **full_time_hours_base**: 182 hours (from system settings, configurable). Used for hourly↔monthly conversion.

The computation uses the pattern's `per_day` shift templates (falling back to `default_shifts`/`default_breaks`):
```
for each day in pattern_work_days:
    shifts = per_day[day].shifts ?? default_shifts
    breaks = per_day[day].breaks ?? default_breaks
    day_gross = sum(shift.end - shift.start for each shift)
    day_net = day_gross - sum(break.end - break.start for each break)
    total_weekly += day_net
pattern_avg_hours_per_day = total_weekly / len(pattern_work_days)
```

**DO NOT** compute avg hours from monthly actuals. Monthly distribution of weekdays varies — the pattern average is constant and legally correct.

### Global pay (שכר גלובלי) (החלטת המשתמש, 09.12.2026)

Whether the base (100%) of overtime hours is claimed depends on how the worker was paid, so each salary tier has a user checkbox `is_global` (default **off** for daily / per-shift; default **on** for monthly — `null` counts as global, only an explicit `false` turns it off, user decision 10.12.2026: "חודשי זה תמיד גלובלי", kept switchable for the rare case where overtime was paid separately on the payslip):

- **Not global (default):** every hour was paid at base. Conversion as above (daily ÷ the full day, per-shift ÷ the full day's shift, monthly ÷ 182 × scope); overtime claims the premium only.
- **Global:** a fixed amount per day / shift / month that did not grow with overtime. It pays only for the regular hours of the actual work pattern; the overtime hours were never paid and are claimed in full (100% + premium):
  - Monthly: `hourly = monthly ÷ (182 × scope)` (unchanged), `overtime_base_unpaid = true` → every tier 1/2 hour is claimed at 125%/150%/175%/200%.
  - Daily / per-shift (any pattern kind: weekly, cyclic, statistical; user decision 20.12.2026): the pay covers the legal full day, `daily_pay_covers_hours = full day`; every minute of a day beyond it was unpaid → base + premium (overtime stage 8, by the week's own type). The alternatives (Amendment 24 cap, the worker's own lower number) apply as in overtime-calculation §Alternative Calculations.
  - Monthly global stays as it was (user's ÷182 rule): every tier 1/2 hour (beyond the day, beyond 7 h on an eve / night, beyond 42 h a week) is unpaid. User decision 20.12.2026 (card): kept so; not only the minutes beyond 8 / 8.4 a day (182 hours pay for 42 a week, so hours 43–48 of a 6-day week were unpaid).

### Daily / per-shift wage: hours basis (החלטת המשתמש, 20.12.2026, replacing the regular day of 10.12.2026)

User's words (20.12.2026): "את השכר היומי יש לחלק לפי 8 ... או ל-8.4 לעובד בשבוע של 5 ימי עבודה"; "השכר השעתי הלא גלובלי ... יוכפל ב-8 או ב-8.4 (ולא יחולק) והוא הוא יוגדר כשכר השעתי ללא קשר להיקף השעות החודשי/שבועי".

```
full_day = 8.0 if the pattern is a 6-day week else 8.4        // settings ot_config threshold_6day / threshold_5day; a minor: 8 at most
  weekly pattern: len(pattern_work_days) > 5
  cyclic / statistical: the type most of the worked weeks OF THE CYCLE ITSELF have (cycle_six_day_week), > 5 work days =
    6-day; tie → 6-day. Never by the dates: a week of 5 and a week of 6 in turn is a day of 8 h in the whole period (user
    decision 26.12.2026; counting the weeks of each wage period moved the day between 8 and 8.4 inside one client)
day_hours   = min(full_day, longest pattern day)              // the longest day only when no day reaches the full day (part time)
shift_hours = day_hours ÷ the shifts most pattern days have   // on a tie the smallest number
```

Each daily / per-shift tier has a user choice `day_hours_basis` (form label "שעות ליום לחישוב שכר שעתי"):

| `day_hours_basis` | Option label | Daily wage divided by | Per-shift wage divided by |
|---|---|---|---|
| `regular` (default; missing = regular) | יום עבודה מלא | `day_hours` | `shift_hours` |
| `average` | ממוצע הדפוס | `pattern_avg_hours_per_day` (global on a weekly pattern: the paid hours below) | `pattern_avg_hours_per_shift` (same) |

- Hourly input: `hourly = input`, `salary_daily = hourly × day_hours` (holidays, vacation and every day value), whatever the pattern's day lengths.
- `salary_daily = hourly × the day hours used` (= the daily input itself for daily input). The minimum-wage check divides by the same hours.
- `salary_hours_basis` (display): `full_day` / `full_day_youth` / `full_day_youth_18` / `longest_day` / `average` / `average_paid`; hourly `hourly_full_day` / `hourly_longest_day` / `hourly_full_day_youth` / `hourly_full_day_youth_18`. `no_regular_day` is always false now (kept for cases calculated before 20.12.2026).
- Monthly tiers ignore the choice: ÷ 182 × scope, and their day = hourly × `day_hours` (user decision 24.12.2026). Example: 12,745.47 ₪ gross, 6-day week with days of 9, 16 and 12.5 h: 70.03 × 8 = 560.24 ₪ a day (was × 11.92 = 834.52, against 12,745.47 ÷ 26 days = 490). A minor's day is 8 hours at most, as his 173 monthly hours are 40 a week.

Example (user's case, 20.12.2026): Sun 16 h, Mon–Wed 9 h, Thu 16 h, Fri 12.5 h (6-day week, average 11.92 h). Hourly 42.813 → a day 42.813 × 8 = 342.50 (was × 11.92 = 510.19). Daily 510.19 → 510.19 ÷ 8 = 63.774 ₪/h (was ÷ 11.92 = 42.81).
Example (Yasser, 10.12.2026): 5-day weeks of 7.75 h days + a 4.75 h Friday every other week: no day reaches 8.4 → the longest day, 7.75 h (same result as the former regular day).

### Daily / per-shift global wage with `day_hours_basis = average`: paid hours

```
for each pattern work day:
    paid_day = min(day_net_hours, full_day)                 // a shorter day is paid for its own hours
paid_hours_per_day   = Σ paid_day / number of work days
paid_hours_per_shift = Σ paid_day / number of shifts in the week
```

Fixed weekly pattern only; on cyclic / statistical patterns `average` divides by the pattern average. `daily_pay_covers_hours = full_day` either way.

- Weekly global pay (שבועי) is mentioned by the user but there is no weekly salary type yet: open question.

**Monthly input is pay for `pattern_scope` of a full-time month:** `hourly = monthly_input ÷ (182 × pattern_scope)`; the full-time equivalent `salary_monthly = hourly × 182`.

**CRITICAL:** Monthly salary is always `hourly × full_time_hours_base (182)`. It does NOT use actual hours worked in a given month. The adjustment for actual hours is done via job_scope (היקף משרה), not via salary_monthly.

### From Hourly (שעתי):

```
hourly = effective
daily = hourly × day_hours                         // the legal full day 8 / 8.4 (20.12.2026), not the pattern average
monthly = hourly × full_time_hours_base            // 182, NOT actual monthly hours
```

### From Daily (יומי):

```
hourly = effective / day hours                     // by day_hours_basis: the full day 8 / 8.4 (default) / pattern average
daily = effective
monthly = hourly × full_time_hours_base            // 182
```

### From Monthly (חודשי):

```
hourly = effective / full_time_hours_base           // 182 (× pattern_scope), NOT actual monthly hours; a minor: 173 at most
monthly = effective
daily = hourly × day_hours                         // the legal full day 8 / 8.4 (24.12.2026), not the pattern average
```

### From Per-Shift (לפי משמרת):

```
hourly = effective / shift hours                   // by day_hours_basis: the full day ÷ shifts a day (default) / pattern average
daily = hourly × day hours
monthly = hourly × full_time_hours_base            // 182
```

`pattern_avg_hours_per_shift` = total weekly net hours / total shifts per week (a day may have multiple shifts).

**Note:** Per-shift is input-only. The system converts FROM it but never TO it.

---

## Net/gross alternative (נטו כברוטו) — החלטות המשתמש, 12–13.12.2026

Part of the alternative calculation (overtime-calculation/SKILL.md §Alternative Calculations: results side panel, separate page, Excel only, never the claim, no wording about its purpose).

**When:** `SSOT.input.alternative.net_as_gross` is true (the option is enabled only when a salary tier is net).

**Algorithm:** in Step 1 a net amount is taken as gross: `gross_amount = input_amount` (no gross-up, see net-to-gross skill). Everything after it (minimum wage, conversion, every right) follows. `salary_input_net_or_gross` stays "net" (as entered), so the displays say "שכר הנטו נחשב כברוטו, בלי גילום לברוטו".

---

## Per-Month Calculation

Conversions are calculated **per calendar month separately**, because:
- Minimum wage may change mid-period (rate changes on a specific date)

For a tier spanning Jan–Jun, the system produces 6 separate monthly records. However, the hourly rate is **constant** across all months in the same EP (since `pattern_avg_hours_per_day` is derived from the weekly pattern, not monthly actuals). The only thing that can change the hourly rate month-to-month is a minimum wage change.

---

## SSOT Data Structure

```
SalaryData {
  tiers: List<{
    period_start: date
    period_end: date
    input_type: "hourly" | "daily" | "monthly" | "per_shift"
    input_net_or_gross: "net" | "gross"
    input_amount: decimal               // raw user input
    gross_amount: decimal               // after net→gross if applicable

    monthly_records: List<{
      month: (year, month)

      // Pattern-derived hours (constant per EP)
      pattern_avg_hours_per_day: decimal       // from weekly pattern definition
      pattern_avg_hours_per_shift: decimal?    // only if input is per-shift
      daily_pay_covers_hours: decimal?         // daily / per-shift GLOBAL (any pattern): 8.4 or 8; else null
      no_regular_day: boolean                  // always false since 20.12.2026 (older cases: the average was used)

      // Minimum wage check
      minimum_wage_value: decimal        // the minimum for comparison type
      minimum_wage_type: string          // "monthly" for monthly input, otherwise "hourly"
      minimum_applied: boolean
      minimum_gap: decimal               // 0 if not applied

      // Effective salary (after minimum enforcement)
      effective_amount: decimal           // in input type

      // All conversions
      hourly: decimal
      daily: decimal
      monthly: decimal                   // always hourly × 182
    }>
  }>
}
```

---

## Minimum Wage Historical Table

The system must maintain a table of minimum wage values by effective date.
The table must be easy to update when new rates are legislated.

```
data/minimum_wage.csv

effective_date,hourly,daily_5day,daily_6day,monthly
2018-04-01,29.12,244.62,212.00,5300.00
2023-04-01,30.61,257.16,222.87,5571.75
2024-04-01,32.30,271.38,235.20,5880.02
2025-04-01,34.32,288.35,249.90,6247.67
```

**Lookup:** For a given date, find the row with the latest `effective_date` that is ≤ the target date.  Only the `hourly` column is used for the comparison.

**Update:** When minimum wage changes, add a new row. No code changes needed.

---

## Display

### Per tier, show the conversion process:

```
תקופה: 01/2024 - 06/2024
סוג שכר: חודשי (נטו)
שכר מוזן: ₪4,800
שכר ברוטו: לפי הגילום של החודש (ראו net-to-gross)
שכר מינימום חודשי: ₪5,571.75
⚠ שכר נמוך ממינימום — הושלם ל-₪5,571.75
הפרש להשלמה: ₪195.75

שכר שעתי: ₪30.61
שכר יומי: ₪244.90
שכר חודשי: ₪5,571.75
```

### When no minimum applied:

```
תקופה: 07/2024 - 12/2024
סוג שכר: שעתי (ברוטו)
שכר מוזן: ₪45.00

שכר שעתי: ₪45.00
שכר יומי: ₪378.00
שכר חודשי: ₪8,190.00
```

(No minimum row, no flag.)

---

## Edge Cases

1. **Minimum wage changes mid-tier** — the tier is split into monthly records. Each month uses the minimum wage effective for that month's date.

2. **Per-shift input, varying shift lengths** — `pattern_avg_hours_per_shift` is computed from the weekly pattern definition. If different days have different shift lengths, the average captures this.

3. **Net input below minimum even after the gross-up** — the system applies minimum AFTER gross normalization: the grossed-up wage is compared with the minimum, and the minimum is used when it is higher.

4. **Input type changes between tiers** — each tier is independent. Tier 1 can be monthly, tier 2 can be hourly. Conversions are per-tier.

5. **Zero salary** — valid input (e.g., unpaid period). Minimum wage still applies if the worker was employed. Flag and use minimum.

---

## Anti-Patterns (DO NOT DO)

1. **DO NOT** use actual monthly hours for monthly salary calculation. Monthly salary = hourly × full_time_hours_base (182). The adjustment for actual hours is via job_scope.
2. **DO NOT** convert directly between non-hourly types (e.g., daily→monthly without going through hourly). Hourly is always the pivot.
3. **DO NOT** compare daily or per-shift input to the daily minimum. Compare per hour (Step 2).
4. **DO NOT** apply minimum wage before gross normalization. Net→gross first, then minimum check.
5. **DO NOT** hardcode minimum wage values. Use the historical table.
6. **DO NOT** use a single conversion for an entire tier. Calculate per month separately.
7. **DO NOT** hardcode 182 inline. Read full_time_hours_base from system settings (DEFAULT_FULL_TIME_HOURS_BASE).
9. **DO NOT** divide a daily wage by the pattern average, nor multiply an hourly wage by it, unless the tier chose `average`. The default is the legal full day, 8 / 8.4 (user decision 20.12.2026).
8. **DO NOT** compute avg hours from monthly actuals. A daily wage's hourly rate is derived from the **weekly pattern definition**, not from how weekdays happened to distribute in a specific month. The pattern average is constant per EP.
