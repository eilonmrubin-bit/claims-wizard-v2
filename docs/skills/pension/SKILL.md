---
name: pension
description: |
  Israeli labor law pension contributions (פנסיה) module for the Claims Wizard (אשף התביעות).
  Use this skill whenever working on pension calculation, industry-specific pension rates,
  or monthly pension value computation.
  ALWAYS read this skill before touching any pension-related code.
---

# פנסיה — Israeli Labor Law

## CRITICAL WARNINGS

1. **Never invent legal rules.** This module computes pension based only on the rules described here.
2. **Calculation is per calendar month.** Each month is computed independently.
3. **Salary basis is `salary_monthly` from `period_month_records`.** NOT from salary tiers directly. The salary_monthly already reflects gross effective salary after minimum wage enforcement.
4. **Job scope from `month_aggregates`.** Apply per-month job scope exactly as stored.
5. **Construction rate changes on 2018-01-01 and 2018-07-01.** Before 2018: 6.0%. January–June 2018: 6.5% (the general minimum, which binds construction too). From July 2018 (inclusive): 7.1%. Source of the start date: the 2018 construction extension order (CA 7019/2018), Y.P. 7834 p.8681, published 11.6.2018, "תחילתו ב-1 בחודש שלאחר מועד פרסומו" = 1.7.2018 (user decision 11.12.2026, replacing the earlier 01.06.2018 taken from Kol Zchut). Source: [Kol Zchut, ביטוח פנסיוני לעובדי בניין ושיפוצים](https://www.kolzchut.org.il/he/%D7%91%D7%99%D7%98%D7%95%D7%97_%D7%A4%D7%A0%D7%A1%D7%99%D7%95%D7%A0%D7%99_%D7%9C%D7%A2%D7%95%D7%91%D7%93%D7%99_%D7%91%D7%A0%D7%99%D7%99%D7%9F_%D7%95%D7%A9%D7%99%D7%A4%D7%95%D7%A6%D7%99%D7%9D) (7.1% from 01.06.2018, 6.5% 01.01–31.05.2018), cited the office's claims for 01.06.2018; superseded by the order text above. Earlier general-minimum steps (6.25% from 07.2016) are not modelled: no open case reaches back before 2018.
6. **Partial months are handled automatically.** `salary_monthly` and `job_scope` already reflect partial months. No extra proration needed.
7. **Deduction is a single total amount.** No per-month breakdown.
8. **Only the employer share is claimed, also when a net salary was agreed** (user decision 11.12.2026). A net salary becomes gross by the gross-up (net-to-gross SKILL; the employee's pension share is part of the grossed-up wage, user 13.12.2026); the employee share is never claimed as a pension component.

---

## Conceptual Model

```
For each calendar month M covered by employment:

  salary_monthly_M = Σ (pmr.salary_monthly × pmr_weight) over the period_month_records of month M
                     // pmr_weight = PMR hours ÷ month hours (1 when the month has a single PMR)
  job_scope_M      = month_aggregates[M].job_scope
  rate_M           = pension_rate(industry, M)

  pension_M = salary_monthly_M × rate_M × job_scope_M

grand_total = Σ pension_M
```

---

## §Pension Rates by Industry

| Industry     | Effective From    | Rate  |
|--------------|-------------------|-------|
| general      | always            | 6.5%  |
| agriculture  | always            | 6.5%  |
| metal, wood, wood_large, garages, gardening, halls | always | 6.5% — the general pension order is higher than these orders' employer rate (metal, garages 6%; wood no clause) (user decision 11.12.2026) | Halls §55: 6% employer + 6% severance after 12 months (immediately for a worker already insured) → the general order is higher.
| cleaning     | always            | 7.5%  |
| construction | before 2018-01-01 | 6.0%  |
| construction | 2018-01-01 – 2018-06-30 | 6.5%  |
| construction | from 2018-07-01   | 7.1%  |

**Lookup rule:** For month M, use the rate with the latest `effective_date ≤ month_start`.

```python
PENSION_RATES: dict[str, list[tuple[date, Decimal]]] = {
    "general":      [(date(1900,1,1), Decimal("0.065"))],
    "agriculture":  [(date(1900,1,1), Decimal("0.065"))],
    "cleaning":     [(date(1900,1,1), Decimal("0.075"))],
    "construction": [
        (date(1900,1,1), Decimal("0.060")),
        (date(2018,1,1), Decimal("0.065")),
        (date(2018,7,1), Decimal("0.071")),
    ],
}
```

---

## §Salary Basis

Use `salary_monthly` from `period_month_records`:

```
salary_monthly = hourly × full_time_hours_base (182)
```

This is **NOT** adjusted for actual hours worked — that is handled via `job_scope`.

When multiple effective periods overlap a single calendar month (salary change mid-month), weight each PMR's `salary_monthly` by its share of the month's regular hours and add. Each PMR's `salary_monthly` is a FULL-TIME monthly salary (hourly × 182), not a slice — plain summing counts the month twice (decided by the user, 08.12.2026). Shared helper: `app/utils/pmr_weights.py`.

### Cleaning additions — order 2014 §9(b) (user decision, 11.12.2026)

Source: cleaning extension order 2014 (Y.P. 6759 p.3942) §9(b), periods from 1.7.2015. Besides the salary, the employer contributes to the pension fund:

| Base (per calendar month) | Rate (תגמולים) | SSOT field |
|---|---|---|
| Recreation: full-time annual recreation value ÷ 12 × job_scope (same base as the severance and training-fund recreation additions, `_recreation_annual_by_month`) | 7.5% | `recreation_base` → `recreation_addition` |
| Full pay for overtime AND rest-day work: Σ hours × rate_multiplier × hourly_wage over pricing parts with `tier > 0` or `in_rest`, × job_scope (same formula as the severance OT addition, helper `app/utils/ot_pay.py`) | 7.5% | `ot_base` → `ot_addition` |
| Travel allowance due for the month (`travel.monthly_breakdown[].claim_amount`) | 5% | `travel_base` → `travel_addition` |
| Seniority bonus due for the month (`seniority_bonus.monthly_breakdown[].claim_amount`, §9(b)(1) lists תוספת ותק; user decision 11.12.2026) | 7.5% | `seniority_bonus_base` → `seniority_bonus_addition` |

`month_value = base_value + recreation_addition + ot_addition + travel_addition + seniority_bonus_addition` (limitation and deductions work on month_value as before). Pension therefore runs AFTER travel in the pipeline. The 7% rate for periods up to 30.6.2015 is not modelled (no open case reaches back before 2018). Employee shares are never claimed. Other industries: the additions are 0.

---

## §Job Scope

From `month_aggregates[month].job_scope`. Decimal fraction (e.g., 0.85 = 85% scope).

---

## §Limitation

Pension uses **`limitation_type_id = "general"`** (7-year window).

Filter: a month is claimable if `effective_window_start ≤ month_start ≤ filing_date`.

---

## §Deduction

`deductions_input["pension"]` — single total amount representing employer contributions already paid.

---

## §SSOT Schema

```python
@dataclass
class PensionMonthData:
    month: tuple[int, int] = (0, 0)
    month_start: date | None = None
    salary_monthly: Decimal = Decimal("0")
    job_scope: Decimal = Decimal("0")
    pension_rate: Decimal = Decimal("0")
    base_value: Decimal = Decimal("0")       # salary_monthly × rate × job_scope
    recreation_base / recreation_addition    # cleaning only (§Cleaning additions)
    ot_base / ot_addition
    travel_base / travel_addition
    month_value: Decimal = Decimal("0")      # base_value + the additions

@dataclass
class PensionResult:
    entitled: bool = True
    industry: str = ""
    months: list[PensionMonthData] = field(default_factory=list)
    grand_total_value: Decimal = Decimal("0")
```

---

## §Pipeline Integration

- **Phase 2** — after `compute_travel()` (cleaning travel addition)
- **Phase 3** — limitation: filter months by `effective_window_start ≤ month_start ≤ filing_date`
- **Phase 3** — deduction: `deductions_input.get("pension", 0)`
- **settings.json** — `right_limitation_mapping["pension"] = "general"` (already present)

---

## §Frontend

- Toggle in "זכויות נתבעות" — default ON
- Deduction field: "הפרשות פנסיה ששולמו"
- `PensionBreakdown` component:
  - Header: grand_total_value, claimable_amount, industry, rate
  - Table grouped by year with collapse
  - Columns: חודש | שיעור | שכר חודשי | היקף משרה | שווי
  - Limitation panel (same pattern as recreation)

---

## §Test Cases

### Case 1 — General, 3 years, 10,000₪/month gross, full time
- 36 months × (10,000 × 0.065 × 1.0) = **23,400₪**

### Case 2 — Construction, 2015-01-01 to 2024-12-31, 45₪/h
- Jan 2015 – Dec 2017 (36 months): 8,190 × 0.060 × 1.0 = 491.40₪ × 36 = **17,690.40₪**
- Jan 2018 – Jun 2018 (6 months): 8,190 × 0.065 × 1.0 = 532.35₪ × 6 = **3,194.10₪**
- Jul 2018 – Dec 2024 (78 months): 8,190 × 0.071 × 1.0 = 581.49₪ × 78 = **45,356.22₪**
- Grand total = **66,240.72₪**

### Case 3 — Toggle disabled → entitled=False, grand_total=0

### Case 4 — Cleaning, job_scope=0.5, salary_monthly=6,000₪
- 6,000 × 0.075 × 0.5 = **225₪**

---

## §Anti-Patterns (DO NOT DO)

1. **DO NOT** compute from hourly × hours worked. Use `salary_monthly` from PMR.
2. **DO NOT** apply single rate for all construction months. Rate is per month.
3. **DO NOT** prorate partial months manually. PMR handles this.
4. **DO NOT** hardcode rates inline without the PENSION_RATES table.
5. **DO NOT** add the employee share for an agreed net salary (decided 11.12.2026; the former draft PR 33 was closed).
