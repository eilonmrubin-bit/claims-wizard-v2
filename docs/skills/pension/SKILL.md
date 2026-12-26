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
8. **Only the employer share is claimed, also when a net salary was agreed** (user decision 11.12.2026). A net salary becomes gross by the gross-up (net-to-gross SKILL; the employee's pension share is part of the grossed-up wage only when the payslips were fictitious, user 20.12.2026); the employee share is never claimed as a pension component.

9. **Waiting period (general order, user request 16.12.2026).** Under the general pension order a worker who was NOT insured in any pension plan when starting work is entitled only from the end of 6 months of work; a worker who WAS insured is entitled from the first day. Industries whose own order gives pension from the first day override it. See §Waiting Period.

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
| metal, metal_large, wood, wood_large, garages, gardening, halls | always | 6.5% — the general pension order is higher than these orders' employer rate (metal, garages 6%; wood no clause) (user decision 11.12.2026) | Halls §55: 6% employer + 6% severance after 12 months (immediately for a worker already insured) → the general order is higher.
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

## §Waiting Period (תקופת המתנה) — verified 16.12.2026

### Sources (official text)
- **General order, consolidated 2011** (Y.P. 6302, 27.9.2011, p.6940-6941; gov.il `workers-rights_working-conditions_pension_H096.pdf`), §6(ה): the worker is entitled to pension insurance and to the contributions "מיד בתום 6 חודשים מתחילת העבודה (להלן – תקופת המתנה)". A worker who joined "כשהוא מבוטח בביטוח פנסיוני כלשהו" is entitled from the first day of work; the contributions are paid after 3 months of work or at the end of the tax year (the earlier), retroactively to the first day, and the waiting period does not apply to him. §6(ו)-(ז): 9 months until 31.12.2008, 6 months from 1.1.2009. The table of §6(ד) covers BOTH the employer's תגמולים and the employer's פיצויים component, so the waiting period applies to both (severance/SKILL.md §Waiting period).
- **Increase order 2016** (CA 7008/2016, signed 23.6.2016; gov.il `workers-rights_working-conditions_pension_Pension2016.pdf`) changes only the rates (6.5% employer from 1.1.2017) and §4 keeps every other condition of the earlier order. The waiting period is unchanged.
- **Case law (Kol Zchut; confirmed in Nevo AI 20.12.2026):** ע"ע 52022-11-24 טיולי א. ראם (national, 27.10.2025): breaching the duty to ask does not by itself give an uninsured worker the first 6 months. A worker who claims an earlier plan must show it was ACTIVE (insurance cover) at the start (ע"ע 7243-10-15 לנדסברג, 20.8.2018). The order's severance contributions are an independent right, owed also to a worker not entitled to statutory severance (בר"ע 53034-02-19 בן-חיים נ' מלמוד, 27.8.2019; ע"א 5033/18 מקפת נ' לוי, 2.2.2020). Earlier: ע"ע 25181-03-19 (national, 4.3.2021): the employer must ask a new worker whether he already has a pension plan and document the answer; a worker who had an active plan gets contributions from day one even if he did not tell the employer. A worker who never had a plan gets nothing for the first 6 months, also when the employer never arranged a fund at all. Regional rulings: a plan with no deposits for more than ~5 months before the start counts as "not insured"; not settled nationally.

### Rule
```
waiting_end = employment_start + 6 calendar months      // same day of month; e.g. 01.03.2026 → 01.09.2026, 20.11.2025 → 20.05.2026
                                                        // employment_start = first day of work at this employer

if insured_at_start or industry in DAY_ONE_INDUSTRIES:
    eligible_fraction(M) = 1
else:
    eligible_fraction(M) = employed days of M on/after waiting_end ÷ employed days of M   // 0 before, partial in the boundary month, 1 after

pension_M = (base_value + additions) × eligible_fraction(M)
```

| Industry | Pension from | Source |
|---|---|---|
| general, wood, wood_large | general rule (6 months; day one if insured at start) | general order §6(ה); wood orders have no pension clause |
| metal_large | day one; first 6 months of an uninsured worker at the general order's employer rate (below) | industry pension order 2006 §12(ה) (CA 7035/2005, Y.P. 5525 p.3105), user 20.12.2026 |
| halls | general rule | halls order §50: 12-month waiting (immediately if insured) → the general order is better |
| construction | day one | construction order 2015 (Y.P. 7134) "מיום תחילת עבודתו", also under 21 |
| cleaning | day one | cleaning order 2014 §9 (Kol Zchut: "מהיום הראשון לעבודתם, גם אם לא היו מבוטחים") |
| agriculture, gardening | day one | agriculture order 2001 §43: a temporary worker (first 6 months) gets 6% "פנסיה יסוד" from the employer; the general order raises it (below) |
| metal | day one | metal order 2004 ch.ו §ב(1): "המעסיק יבטח את עובדיו בקרן פנסיה מקיפה", 6% employer תגמולים + 6% severance, no waiting stated |
| garages | day one | garages order 1995: the garage insures its workers (6% employer + 6% severance), no waiting stated; סע"ש (ת"א) 64938-01-19 טאהא, סע"ש (ת"א) 23548-09-22 טויל, סע"ש (נצ') 60082-12-19 סאפיה. Disputed: סע"ש (ב"ש) 10302-08-24 חמד §98 and ד"מ (ב"ש) 57190-07-25 דזבצ'וק §§7, 9 gave contributions only after 6 months (the second was cited here for day one by mistake, corrected 24.12.2026). No national ruling (Nevo 24.12.2026) |

**Rate in the first 6 months for agriculture, gardening, metal, metal_large and garages (uninsured worker), user decision 24.12.2026 ("לתקן ל-6.5%"):** the duty comes from the industry order, and the general order raises an industry rate that is lower than its own: **6% until 30.6.2016, 6.25% from 1.7.2016, 6.5% from 1.1.2017**. Until 24.12.2026 it was 6% for all dates. Sources: general order 2011 §5(א); increase order 2016 §§3(2), 4; סע"ש (ת"א) 64938-01-19 טאהא §32. Against: סע"ש 10302-08-24 חמד and סע"ש 46904-07-21 דואנגקאן gave 6%. From waiting_end (or from day one when insured at start): the usual rate table (§Pension Rates, 6.5% general). Construction and cleaning: their own rate from day one. Severance contributions stay 6%.

### Input
`right_specific_inputs.pension.insured_at_start: bool` — default **false** (the worker must show he had an active plan). UI: checkbox in the pension right: "היה מבוטח בביטוח פנסיוני כשהתחיל לעבוד". Shown only for industries with a waiting period.

### Claim and results
- Results: months in the waiting period show 0 with the note "תקופת המתנה (6 חודשים ראשונים)".
- Claim wording (general rule, uninsured): the pension claim starts from waiting_end. Insured at start: one sentence that the plaintiff was insured in a pension plan when he started working and is therefore entitled from his first day.

### Several employment periods (user decision 22.12.2026: "אזהרה בלבד")
Counted once, from the first day at the employer; a break never restarts it. One regional ruling restarted it after a real break of more than 6 months (סע"ש (ב"ש) 65703-12-18 זכרוב, 27.2.2023), so where a waiting period applies, `PensionResult.restarts_after_long_break` lists the first day after each such break (`employment_breaks.reset_dates`) and the results show a yellow warning. Never in day-one industries or for a worker insured at start. No change in the calculation, nothing in the claim.

## §Age (גיל) — user decision 17.12.2026, verified in Nevo

The general order covers a worker from **age 21 (a woman from 20)**. That age is only the general order's own scope: an industry order that insures "every worker" with no age condition gives pension before 21 (Nevo 17.12.2026: construction סע"ש ב"ש 68394-12-24; cleaning בר"ע 43036-12-17 פוירמן, סע"ש ת"א 11259-02-19; agriculture from 17, ד"מ חי' 16297-06-22 ג'ומעה; garages סע"ש ב"ש 10302-08-24 חמד §§96–97, a source for the age only). User 17.12.2026: "הענפים המיטיבים – מחודש ראשון וללא הגבלת גיל; ברגיל – 6 חודשי המתנה והגבלת גיל 21".

| Industry | Minimum age |
|---|---|
| general, halls, wood, wood_large | 21 men / 20 women (halls §50 states it explicitly) |
| metal_large (metal >20 workers) | 18 (industry pension order 2006 §4) |
| metal | 18 (the order's definition of "עובד") |
| construction, cleaning, agriculture, gardening, garages | none |

The birthday is the full birth date when it was entered (user decision 25.12.2026), and 1 January of the birth year when only the year is known (`worker_birthday`, `date_of_age` in utils/age.py). A birthday inside a month: by the days from it on; gender from `claim_document.plaintiff_gender`. The birth year is required: without it nothing is calculated (PIPELINE.md §נתוני חובה, user 22.12.2026).

```
eligible_from = max(waiting_end, age_from)    // either may be absent
eligible_fraction(M) = employed days of M on/after eligible_from ÷ employed days of M
first_months_share(M) = employed days of M before first_months_end (the industries above, uninsured) ÷ employed days of M
first_rate(M) = 6% / 6.25% / 6.5% by the month (above)
base_value = salary × job_scope × (rate × (eligible_fraction − first_months_share) + first_rate × first_months_share)
```

Code: `backend/app/utils/pension_eligibility.py` (computed once in the pipeline, passed to severance and pension). Results: `PensionResult.insured_at_start / waiting_end / age_from / first_months_end`, `PensionMonthData.eligible_fraction / first_months_share`.

### Legal explanations
The claim does not cite case law (user, 17.12.2026). The principle and the rulings are kept in `docs/legal/LEGAL_TEXT.md`, "הערות פנימיות", and are in no file served to the court: the collapsed rows in the Excel were removed (user, 22.12.2026).

---

## §Wage Ceiling (תקרת שכר) — user decision 17.12.2026

The general pension order insures the wage up to the average wage in the economy (National Insurance Law §2, "קצבאות" column, published by the NII every 1 January; data/average_wage.csv, 2006–2026). It applies only in the industries governed by the general order (general, halls, wood, wood_large). Industry orders that insure from the first day (construction, cleaning, agriculture, gardening, metal, garages) have no ceiling. Metal >20 workers (`metal_large`, industry pension order 2006 §2(ט)): twice the average wage.

```
insured = salary_monthly × job_scope
ceiling = average_wage(month) × (calendar days employed in the month ÷ days of the month)
if general-order industry and insured > ceiling: insured = ceiling
base_value = insured × rate (× eligibility shares)
```

The same cap applies to the employer's severance contributions under the order (severance required contributions), and there too to the month as a whole: in a month with two wages both are summed before the comparison (user decision 25.12.2026). `PensionMonthData.wage_ceiling` (and `SeveranceMonthlyDetail.wage_ceiling`) = the average wage when it capped the month (None otherwise); `wage_ceiling_share` / `wage_ceiling_days` = the employed part of the month and its days.

**A month employed in part** (user decision 24.12.2026, card "כן, תקרה יחסית"): the ceiling is the same part of the average wage. Before, the pay of part of a month was compared with a whole month's ceiling and could stay uncapped. The part is by calendar days inside the employment periods (a break counts nowhere), never by limitation or by the entitled share, which multiply the result.

Excel/claim show the capped wage at full scope; a month in part, at its part. The user asked for the detail: the claim and affidavit line ends "(השכר הממוצע במשק, תקרת ההפרשה לפי צו ההרחבה; בחודש עבודה חלקי התקרה יחסית: חודש 10.2023 – 7 ימים מתוך 31)", and the Excel gives that month its own row and an explanation line.

## §Salary Basis

Use `salary_monthly` from `period_month_records`:

```
salary_monthly = hourly × full_time_hours_base (182)
```

Plus the order's seniority bonus and family allowance of the month, at their full-time value, in every industry except cleaning (user decision 25.12.2026, seniority-bonus/SKILL.md §In the base of other rights).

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

`month_value = base_value + recreation_addition + ot_addition + travel_addition + seniority_bonus_addition` (limitation and deductions work on month_value as before). Pension therefore runs AFTER travel in the pipeline. The four amounts are what is **due**, whether or not the right is claimed: switching one off in `right_toggles` does not change the pension. The 7% rate for periods up to 30.6.2015 is not modelled (no open case reaches back before 2018). Employee shares are never claimed. Other industries: the additions are 0.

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
    eligible_fraction: Decimal = Decimal("1") # §Waiting Period: 0 in the waiting period, partial in its last month
    month_value: Decimal = Decimal("0")      # (base_value + the additions) × eligible_fraction

@dataclass
class PensionResult:
    entitled: bool = True
    industry: str = ""
    insured_at_start: bool = False           # §Waiting Period input
    waiting_end: date | None = None          # None = no waiting period (day-one industry or insured at start)
    restarts_after_long_break: list[date] = field(default_factory=list)  # warning only (§Several employment periods)
    months: list[PensionMonthData] = field(default_factory=list)
    grand_total_value: Decimal = Decimal("0")
```

---

## §Pipeline Integration

- **Phase 2** — after `compute_travel()` (cleaning travel addition)
- **Phase 3** — limitation: months from the general window's `claim_start` (the boundary month whole) to the filing date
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

### Case 5 — Waiting period, general, not insured at start
- Start 01.03.2024, end 28.02.2025, 10,000₪/month, full time. waiting_end = 01.09.2024.
- Mar–Aug 2024: 0. Sep 2024 – Feb 2025 (6 months): 650 × 6 = **3,900₪**.

### Case 6 — Same, insured at start
- All 12 months: 650 × 12 = **7,800₪**.

### Case 7 — Waiting ends mid-month
- Start 20.11.2023, general, not insured: waiting_end = 20.05.2024. May 2024 eligible_fraction = 12 ÷ 31.

### Case 8 — Metal, not insured, 10,000₪
- Start in 2017 or later: 650₪ every month, from the first one. Start in 1.2016: months 1–6 600₪ each; start in 7.2016: months 1–6 625₪ each.

---

## §Anti-Patterns (DO NOT DO)

1. **DO NOT** compute from hourly × hours worked. Use `salary_monthly` from PMR.
2. **DO NOT** apply single rate for all construction months. Rate is per month.
3. **DO NOT** prorate partial months manually. PMR handles this.
4. **DO NOT** hardcode rates inline without the PENSION_RATES table.
5. **DO NOT** claim pension for the first 6 months of an uninsured worker in a general-rule industry (general, wood, wood_large, halls). **DO NOT** apply the waiting period to construction, cleaning, agriculture, gardening, metal or garages.
6. **DO NOT** add the employee share for an agreed net salary (decided 11.12.2026; the former draft PR 33 was closed).
