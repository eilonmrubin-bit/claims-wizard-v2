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
2. **A daily or per-shift wage is divided by the REGULAR work day by default** (user decision 10.12.2026, "Daily / per-shift wage: hours basis" below): the day length held by a strict majority of the pattern's days, so a short Friday or eve does not raise the hourly wage. The user can switch a tier to the pattern average; without a majority day length the average is used anyway. Other conversions keep **"pattern average hours"**.
2a. **"Pattern average hours" for hourly→daily and monthly→daily.** Computed from the EffectivePeriod's weekly pattern definition (constant per EP), not from monthly actuals. **A daily or per-shift wage marked global pays for a legal full day at most** (8.4 h in a 5-day pattern, 8 h in a 6-day pattern — user decision 09.12.2026, see "Global pay" below).
3. **Minimum wage comparison (user decision 08.12.2026, Step 2):** monthly input → monthly minimum × job scope. Hourly, daily and per-shift input → per hour, against the hourly minimum.
4. **Net → Gross is always ×1.12.** No tax brackets, no exceptions.
5. **Never invent minimum wage values.** Use the historical table. If a date is not covered, ASK.
6. **salary_monthly = hourly × full_time_hours_base (182).** Monthly salary is ALWAYS hourly × 182. It does NOT vary by actual hours worked in a given month. The adjustment for actual hours is done via job_scope (היקף משרה), not via salary_monthly.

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
│  If net → amount × 1.12        │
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
if input.net_or_gross == "net":
  gross = input.amount × 1.12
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
| יומי (daily) | hourly | `hourly_min × paid_hours_per_day` (global, fixed weekly pattern); otherwise `hourly_min × pattern_avg_hours_per_day` |
| לפי משמרת (per-shift) | hourly | `hourly_min × paid_hours_per_shift` (global, fixed weekly pattern); otherwise `hourly_min × pattern_avg_hours_per_shift` |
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

Why daily and per-shift go per hour: the daily minimum is for a full day, and a shorter day must also be checked by its own hours. Not global: a 12-hour shift paid 300 ₪ is 25 ₪/h (below the minimum). Global: the same shift pays for 8.4 h = 35.71 ₪/h, and the other 3.6 h are claimed in full at 125%/150%. A monthly salary pays for the month at the job scope, so it is compared to the monthly minimum × scope.

---

## Step 3: Conversion to All Types

All conversions use **weekly pattern average hours** for hourly↔daily conversion. The salary conversion module computes this from the EffectivePeriod's pattern definition:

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

- **Not global (default):** the pay was computed from a fixed hourly rate, so every hour was paid at base. Conversion as above (daily ÷ pattern average hours, per-shift ÷ average shift hours, monthly ÷ 182 × scope); overtime claims the premium only.
- **Global:** a fixed amount per day / shift / month that did not grow with overtime. It pays only for the regular hours of the actual work pattern; the overtime hours were never paid and are claimed in full (100% + premium):
  - Monthly: `hourly = monthly ÷ (182 × scope)` (unchanged), `overtime_base_unpaid = true` → every tier 1/2 hour is claimed at 125%/150%/175%/200%.
  - Daily / per-shift on a fixed weekly pattern: the paid-hours rule below.

### Daily / per-shift wage: hours basis (החלטת המשתמש, 10.12.2026)

Each salary tier of type daily or per-shift has a user choice `day_hours_basis` (form label "שעות ליום לחישוב שכר שעתי"):

| `day_hours_basis` | Daily wage divided by | Per-shift wage divided by |
|---|---|---|
| `regular` (default; missing = regular) | the regular work day | the regular shift |
| `average` | `pattern_avg_hours_per_day` (or the global paid hours below) | `pattern_avg_hours_per_shift` (or the global paid hours) |

**Regular work day** (user's definition): over the same days the pattern average uses (the weekly definition's work days; for cyclic / statistical patterns, every translated date with shifts), the net length (shifts minus breaks) that **more than half** of the days have.
- No strict majority (a tie, or only a plurality): there is no regular day and the **pattern average** is used (user decision 10.12.2026, replaces the earlier warning); `no_regular_day = true` is written to the period×month record, the results show a note, and the claim describes how the average was reached.
- Regular shift = the regular day ÷ its number of shifts (the most common number among the days of that length; on a tie the smallest).
- Global + fixed weekly pattern: the regular day is capped at the full day (8.4 / 8), as below; `daily_pay_covers_hours` unchanged.
- `salary_daily = hourly × the day hours used` (= the daily input itself for daily input). The minimum-wage check divides by the same hours.
- Hourly and monthly tiers ignore the choice.

Example (Yasser, 10.12.2026): cyclic pattern, week A 5 × 7.75 h, week B 5 × 7.75 h + Friday 4.75 h; 500 ₪ net = 560 gross. Regular day 7.75 (10 of 11 days) → 72.258 ₪/h, monthly 13,150.97. The pattern average (7.48 h) would give 74.89 ₪/h.

### Daily / per-shift global wage: paid hours (with `day_hours_basis = average`)

A global daily wage pays for a legal full day, not for every hour of a long day. For a **fixed weekly pattern**:

```
full_day = 8.0 if len(pattern_work_days) > 5 else 8.4       // settings ot_config threshold_6day / threshold_5day
for each pattern work day:
    paid_day = min(day_net_hours, full_day)                 // a shorter day is paid for its own hours
paid_hours_per_day   = Σ paid_day / number of work days
paid_hours_per_shift = Σ paid_day / number of shifts in the week
```

- Daily: `hourly = daily ÷ paid_hours_per_day`. Per-shift: `hourly = shift pay ÷ paid_hours_per_shift`, i.e. all the day's shift pay ÷ the day's paid hours (2 shifts of 200 ₪ in a 10-hour day = 400 ÷ 8.4).
- `salary_daily = hourly × paid_hours_per_day` (the day's pay itself, not the pay for its overtime hours).
- `daily_pay_covers_hours = full_day` is written to the period×month record. Overtime pricing claims the day's hours beyond it at the full rate (overtime-calculation/SKILL.md, stage 8).
- Cyclic and statistical patterns: unchanged (day pay ÷ pattern average hours, `daily_pay_covers_hours = null`).
- Weekly global pay (שבועי) is mentioned by the user but there is no weekly salary type yet: open question.

**Monthly input is pay for `pattern_scope` of a full-time month:** `hourly = monthly_input ÷ (182 × pattern_scope)`; the full-time equivalent `salary_monthly = hourly × 182`.

**CRITICAL:** Monthly salary is always `hourly × full_time_hours_base (182)`. It does NOT use actual hours worked in a given month. The adjustment for actual hours is done via job_scope (היקף משרה), not via salary_monthly.

### From Hourly (שעתי):

```
hourly = effective
daily = hourly × pattern_avg_hours_per_day
monthly = hourly × full_time_hours_base            // 182, NOT actual monthly hours
```

### From Daily (יומי):

```
hourly = effective / day hours                     // by day_hours_basis: regular day (default) / pattern average (global: paid hours)
daily = effective
monthly = hourly × full_time_hours_base            // 182
```

### From Monthly (חודשי):

```
hourly = effective / full_time_hours_base           // 182, NOT actual monthly hours
monthly = effective
daily = hourly × pattern_avg_hours_per_day
```

### From Per-Shift (לפי משמרת):

```
hourly = effective / shift hours                   // by day_hours_basis: regular shift (default) / pattern average (global: paid hours)
daily = hourly × paid_hours_per_day                // otherwise pattern_avg_hours_per_day
monthly = hourly × full_time_hours_base            // 182
```

`pattern_avg_hours_per_shift` = total weekly net hours / total shifts per week (a day may have multiple shifts).

**Note:** Per-shift is input-only. The system converts FROM it but never TO it.

---

## Net/gross alternative (תחשיב חלופי נטו כברוטו) — החלטת המשתמש, 12.12.2026

**Purpose:** an extra figure beside the claim (no user-facing text says "negotiation": overtime-calculation/SKILL.md wording rule). The claim stays as above (net × 1.12 = gross). Never added to the claim summary, the Word claim or the court appendix.

**When:** automatically, whenever at least one salary tier has `net_or_gross = "net"`. With no net tier: `SSOT.net_as_gross_alternative = null` (the results say "לא רלוונטי: כל השכר הוזן כברוטו").

**Algorithm (pipeline.py, after the claim summary):**
```
alt_input = copy of SSOT.input
for tier in alt_input.salary_tiers: tier.net_or_gross = "gross"   // the same amount, no +12%
alt_input.overtime_alternatives = []
alt = run_full_pipeline(alt_input, same calculation date)       // everything recomputed: min wage, OT, every right, limitation, deductions
per right: legal = claim_summary.after_deductions, alternative = alt.claim_summary.after_deductions
```
Rights with 0 in both are left out; a right that exists only in the alternative (e.g. salary completion when the amount taken as gross falls below the minimum wage) is listed after the others.

**Output:** `SSOT.net_as_gross_alternative` (ssot/SKILL.md, layer 7).

**Display:** results → section "תחשיבים חלופיים" (after the rights, no warning or tag): first "נטו כברוטו" (per right: in the claim, net as gross, difference; total row), then the overtime alternatives. Excel "תחשיב חלופי": first sheet "נטו כברוטו" (net tiers, then per right with difference formulas), then the overtime sheets.

**In the claim (user, 13.12.2026: "עיקר + לחילופין"):** only when `claim_document.net_as_gross_alternative` is marked (form, alternatives section, shown only with a net tier). The main claim stays net + 12% everywhere. The Word claim adds (claim_docx.net_alternative):
1. After the salary values that follow the net-to-gross sentence: "לחילופין, ככל שייקבע כי השכר ששולם לתובע הינו שכר ברוטו, יבסס התובע את תביעתו על שכר זה כפי שהוא, ללא תוספת 12%, וסכומי התביעה יעמדו על הסכומים המפורטים לחילופין בפרק הסעדים הכספיים להלן."
2. After the remedies total: "לחילופין, ככל שייקבע כי השכר ששולם לתובע הינו שכר ברוטו, סך חובותיה של הנתבעת לתובע הנם כדלקמן:" + the same list with each calculated right's alternative amount; manual items unchanged, except a prior notice derived from the salary (not typed), which is scaled by `last_monthly_salary` / the claim's last monthly salary; then its own "ובסה"כ".
The Excel appendix does not change.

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
      daily_pay_covers_hours: decimal?         // daily / per-shift on a fixed weekly pattern: 8.4 or 8
      no_regular_day: boolean                  // basis "regular" without a strict-majority day length: the average was used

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
שכר ברוטו: ₪5,376 (×1.12)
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

3. **Net input below minimum even after ×1.12** — the system applies minimum AFTER gross normalization. So: net ₪4,800 → gross ₪5,376 → still below ₪5,571.75 → use ₪5,571.75.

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
9. **DO NOT** divide a daily wage by the pattern average unless the tier chose `average`. The default is the regular work day (a short Friday must not raise the hourly wage).
8. **DO NOT** compute avg hours from monthly actuals. A daily wage's hourly rate is derived from the **weekly pattern definition**, not from how weekdays happened to distribute in a specific month. The pattern average is constant per EP.
