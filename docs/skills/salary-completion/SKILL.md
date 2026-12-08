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
hours       = total_regular_hours + total_ot_hours             // ALL hours worked in that PMR
month_claim = hourly_gap × hours
```

- `salary_hourly`, `minimum_gap`, `effective_amount` come from salary-conversion (the PMR). Conversion is linear in the amount, so `salary_hourly × gap / effective` = minimum hourly − actual hourly.
- **OT hours are included.** The overtime right claims only the premium (25%/50%/...) on the minimum-based hourly wage; the base 100% of an OT hour belongs here (overtime-calculation/SKILL.md). No double counting.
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
    hours: decimal                   // regular + OT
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

1. Do not claim the gap only on regular hours — the OT base would be lost.
2. Do not add the gap to the overtime claim — it is its own right.
3. No rounding in intermediate steps.
