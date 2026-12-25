---
name: salary-completion
description: |
  Salary completion (השלמת שכר מינימום) right for the Claims Wizard (אשף התביעות).
  Use this skill whenever working on the minimum-wage gap claim.
  ALWAYS read this skill before touching any salary-completion code.
---

# השלמת שכר מינימום

Decided by the user (08.12.2026). A separate right from overtime.

## Rule

For every PMR (effective period × month) where the minimum wage was applied (`minimum_applied = true`):

```
hourly_gap  = salary_hourly × minimum_gap / effective_amount   // the gap converted to hourly,
                                                                // with the same conversion as the salary
unpaid_hours = Σ row.hours of the PMR's stage-8 pricing rows where row.unpaid_base  // global pay only, else 0
holiday_hours = Σ min(pattern_hours, legal full day) of the PMR's pattern_holidays   // monthly wage only, else 0
hours       = total_regular_hours + total_ot_hours − unpaid_hours + holiday_hours   // the hours the wage paid for
month_claim = hourly_gap × hours
```

- `salary_hourly`, `minimum_gap`, `effective_amount` come from salary-conversion (the PMR). Conversion is linear in the amount, so `salary_hourly × gap / effective` = minimum hourly − actual hourly.
- **OT hours whose base was paid are included** (not global pay; global daily / per-shift: the OT hours inside the full day). There the overtime right claims only the premium (25%/50%/...) on the minimum-based hourly wage; the gap on the base 100% belongs here.
- **OT hours claimed in full are not included** (correction 24.12.2026). Global pay below the minimum: overtime stage 8 already claims those hours (`unpaid_base`: monthly = every tier 1/2 hour; daily / per-shift = every minute beyond the full day) at 100% + the premium on the minimum-based hourly wage, so the gap is inside that claim. Until this correction it was claimed twice. Example: monthly 3,000 ₪, 5 days × 10 h, June 2023: hourly 30.61 (minimum), paid 16.48, gap 14.13. An OT hour at 125% = 38.27 in overtime; adding 14.13 here would claim 52.40.
- **Every hour is in exactly one place:** `hours + unpaid_hours` = the hours worked in the PMR.
- `unpaid_hours` are left out also when the overtime claim is switched off: the wage never paid for them.
- Alternative calculation with the premium only (`claim_scope = "premium_only"`): the base is treated as paid, no hour is claimed in full, so all hours count (`base_treated_as_paid`). The hours cap and the hourly basis do not change this right.
- **Holidays inside a monthly wage** (user decision 25.12.2026, card "כן, גם על החג והחופשה"): a monthly wage is completed up to the full monthly minimum, so the hours of a holiday that the wage paid for count too (`paid_holiday_hours`). Minimum Wage Law §2(ג): an absence reduces the minimum, but not one that is paid for by law, contract or order. This is an inference, not a national holding. The hours of the day = the pattern's hours, up to a legal full day (8 / 8.4; under 18: 8). Not when the employer deducted absences from the wage (`absence_deduction`), and not for an hourly / daily / per-shift wage (its holidays are claimed as holiday pay). Paid vacation days: the calculation has no input of days taken, and the pattern counts them as worked, so they are already completed. Example: 5,000 ₪ against 5,880.02, one holiday of 8 hours: 880.02 instead of 841.34.
- No job-scope multiplication: actual hours already reflect the scope.
- PMR without minimum applied → 0.

## Output — `rights_results.salary_completion`

```
salary_completion: {
  entitled: boolean                  // some month had a gap
  monthly_breakdown: List<{
    month: (year, month)
    effective_period_id: string
    minimum_gap: decimal             // in the salary input unit
    hourly_gap: decimal
    hours: decimal                   // regular + OT − unpaid_hours + holiday_hours
    unpaid_hours: decimal            // global pay: hours claimed in full in overtime (display: the Excel explanation)
    holiday_hours: decimal           // holidays inside a monthly wage (user, 25.12.2026)
    claim_amount: decimal
  }>
  grand_total: decimal
}
```

## Limitation

General (7 years), per month. A boundary month is split proportionally (limitation/SKILL.md §Filtering Results).

## Toggle

`right_toggles.salary_completion.enabled` (default true).

## Anti-Patterns

1. Do not claim the gap only on regular hours — where the OT base was paid (not global), its gap would be lost.
1a. Do not claim the gap on an hour that overtime claims in full (`unpaid_base`) — it would be claimed twice.
2. Do not add the gap to the overtime claim — it is its own right.
3. No rounding in intermediate steps.
