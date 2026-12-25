---
name: meal-allowance
description: |
  Israeli labor law meal/lodging allowance (אש"ל) module for the Claims Wizard (אשף התביעות).
  Also defines the new shared LodgingInput structure that replaces the old cycle-based
  lodging input used in the travel module.
  Use this skill whenever working on אש"ל calculation, lodging period input,
  or the updated travel formula that depends on lodging visits.
  ALWAYS read this skill before touching any אש"ל or lodging-related code.
---

# אש"ל (Meal & Lodging Allowance) — Israeli Labor Law

## CRITICAL WARNINGS

1. **Never invent legal rules.** All rates, thresholds, and rules come from this skill only.
2. **אש"ל is per night, not per day.** The unit of entitlement is a lodging night.
3. **Construction industry only.** Other industries have no אש"ל entitlement (for now).
   Lodging nights are claimed only when §3.2 is met. A renovation worker also has אש"ל per work day: §14.
4. **This skill also redefines LodgingInput.** The old cycle-based LodgingInput in the travel
   skill is replaced by the period-based structure defined here. The travel module must be
   updated to use the new structure.
5. **Limitation: general — 7 years.** Same as most rights.
6. **Do not track lodging days inside the travel module.** The אש"ל module is the sole owner
   of lodging-day accounting.
7. **The unit of visit counting is VisitGroup.** Do not reduce lodging to a single
   nights_per_unit / visits_per_unit pair — multiple visit groups per period are allowed.

---

## 1. Entitlement Rules

- **Who:** Construction workers only (`industry = "construction"`).
- **What:** A daily allowance for each night spent sleeping on site (away from home), at the employer's
  demand (2015 order §47(א), the same words for building and renovation workers): §3.2.
- **Rate:** Per night (not per work day).
- **Waiting period:** None. Entitlement from first night on site.
- **Limitation:** General — 7 years. `right_limitation_mapping.meal_allowance = "general"`.
- **Employer deductions:** Yes — employer may have paid partial or full meal allowance
  in advance. Handled via `deductions_input.meal_allowance`.

---

## 2. Rates

The construction order (2015 §47(א)) entitles a worker who must sleep away from home to
breakfast, lunch, dinner and a night meal, or to their value **per the meal rates of the civil
service (תקשי"ר)**. The תקשי"ר itself (ch. 26, §26.231) names no amounts: "תעריפי קצובת כלכלה,
יעודכנו ויפורסמו מעת לעת על-ידי הממונה על השכר והסכמי עבודה במשרד האוצר". So the nightly rate =
the sum of the 4 meals ("אש"ל ארוחות") in the Wage Commissioner's circulars.
(User decision 21.12.2026, replacing the former 124.20 / 143.50 table: 143.50 matched no circular.)

| Effective date | Breakfast | Lunch | Dinner | Night | Rate per night | Circular |
|---|---|---|---|---|---|---|
| 2013-06-01 | 18.00 | 52.00 | 23.00 | 23.00 | 116.00 ₪ | (previous column of 2017-1-34) |
| 2017-06-01 | 19.30 | 55.70 | 24.60 | 24.60 | 124.20 ₪ | 2017-1-34, 05.07.2017 |
| 2021-07-01 | 20.70 | 59.60 | 26.30 | 26.30 | 132.90 ₪ | 2021-3-13, 13.10.2021 |
| 2022-10-01 | 22.20 | 64.00 | 28.30 | 28.30 | 142.80 ₪ | 2023-1-3, 02.01.2023 |
| 2024-09-01 | 23.80 | 68.60 | 30.30 | 30.30 | 153.00 ₪ | 2024-1-29, 18.09.2024 |

Rates before 1.6.2013 were not located; the CSV applies 116.00 to earlier dates (effective
1948-01-01 row). Every circular lists the previous rate beside the new one, so adjacent
periods are cross-checked. No later update found as of 21.12.2026.

Static data file: `data/meal_allowance/construction.csv`

```csv
effective_date,nightly_amount
1948-01-01,116.00
2017-06-01,124.20
2021-07-01,132.90
2022-10-01,142.80
2024-09-01,153.00
```

Rate lookup: `get_meal_allowance_rate(date) → Decimal`
Use the rate effective at the **first day of the lodging period** within each month.
All rate changes fall on the 1st of a month; if one ever falls mid-month, split that month.

### Yearly update (user, 21.12.2026)
In every update session (legal review, docs/legal-review/CHECKLIST.md): look for a new Wage
Commissioner circular "קצובת אש"ל - עדכון" (sources: hozrimsachar.mof.gov.il, gov.il, payroll
publishers that copy the circulars). A new circular → new CSV row + its copy in
`data/official_sources/` (group תקשי"ר) + a test row in `test_official_meal_rates`.
Rates are updated after a change in the CBS restaurant-meals index (120430).

### Normative sources in the appendix (user, 21.12.2026)
The case's numbered sources (`backend/app/export/normative_sources.py`, group `takshir`,
"הוראות התקשי"ר – אש"ל ולינה") get: the תקשי"ר provisions (26.222, 26.231, 26.233) and only the
circulars whose rates the claimed (not time-barred) אש"ל months used (`meal_docs`). Data:
`data/official_sources/meal_takshir.json` + page copies. With a gross-up they are numbered after
it in the "מקורות לגילום" tab (group 3); without one they get their own tab "מקורות נורמטיביים"
(group 1). The אש"ל sheet's explanation cites their numbers ("ראו מקורות 3א–3ג בלשונית ...").

### Claim wording when the rate changed in the claim period
One rate → "בהתאם לצו ההרחבה זכאי התובע לתשלום אש"ל בסך X ₪ לכל לילה שבו לן, וסה"כ:" + one line.
Several rates → "בהתאם לצו ההרחבה זכאי התובע לתשלום אש"ל לכל לילה שבו לן, לפי שיעורי קצובת
הכלכלה בשירות המדינה בכל תקופה, וסה"כ:" + one line per rate: "MM/YYYY–MM/YYYY: כ-N לילות * X ₪ = Y ₪".

### Construction order 2025 — receipts note (user decision, 11.12.2026)
The 2025 construction extension order (Y.P. 13286, 18.3.2025, in force 1.4.2025) §16 makes אש"ל depend on an actual expense, receipts and a written demand within 6 months. The calculation does NOT change. When any month from 04.2025 has nights:
- Results: an info note under the אש"ל card.
- Claim: a yellow placeholder line after the calculation: "[לבדוק: צו ההרחבה בענף הבנייה משנת 2025 (סעיף 16) מתנה את תשלום האש"ל, מיום 1.4.2025, בהוצאה בפועל, בקבלות ובדרישה בכתב בתוך 6 חודשים]".

---

## 3. LodgingInput Structure

This structure is used by both the אש"ל module and the travel module.

### VisitGroup

A **VisitGroup** describes one recurring visit pattern within a lodging period:
how many nights each visit lasts, and how many such visits occur per week or per month.

```python
@dataclass
class VisitGroup:
    id: str
    nights_per_visit: int              # how many nights each visit in this group lasts (>= 1)
    count: int                         # how many such visits per week or per month (>= 1)
    # nights contributed by this group = nights_per_visit x count
    # travel days contributed by this group = count x 2 (departure + return per visit)
```

### LodgingPeriod

```python
@dataclass
class LodgingPeriod:
    id: str
    start: date                        # inclusive
    end: date                          # inclusive
    snap_to: str | None                # "employment_period" | "work_pattern" | None
    snap_ref_id: str | None            # id of the snapped EP or WP, if any

    pattern_type: str                  # "none" | "weekly" | "monthly"
    # "none"    -> no lodging in this period; visit_groups must be empty
    # "weekly"  -> visit_groups define visits per week
    # "monthly" -> visit_groups define visits per month

    cycle_weeks: int = 1               # relevant only when pattern_type == "weekly"
    # cycle_weeks = 1 (default): standard weekly pattern — formula applied per week.
    # cycle_weeks = N (N > 1): multi-week cycle — formula applied once per block of
    #   N consecutive work weeks; the travel days are then placed on actual dates
    #   (whole days, travel/SKILL.md Step 5b — never split fractionally).
    # Ignored when pattern_type == "monthly".
    # Example: 2-weeks-on/2-weeks-off pattern → cycle_weeks=2, nights=10 per block.

    visit_groups: list[VisitGroup]     # empty if pattern_type == "none"
    # Derived totals (computed, not stored):
    #   total_nights_per_unit = sum(vg.nights_per_visit * vg.count)
    #   total_visits_per_unit = sum(vg.count)
    # Constraint: total_nights_per_unit >= total_visits_per_unit >= 1
```

**Note on cycle_weeks:** When `cycle_weeks > 1`, the nights in `visit_groups` are per
block of `cycle_weeks` **work** weeks (not per calendar week). The travel formula is applied
to the entire block at once (see travel skill). For אש"ל, nights per work week =
`total_nights / cycle_weeks`, multiplied by the number of actual work weeks in the clip.
Home (off) weeks in the work pattern are not work weeks and get no nights.
Example: 2-on/2-off, nights=10 per block → 5 nights per work week → 10 nights per 4
calendar weeks, never 20. (User decision, 09.12.2026.)

### LodgingInput

```python
@dataclass
class LodgingInput:
    periods: list[LodgingPeriod]
    # Empty list = no lodging at all.
    # Periods must not overlap. Gaps between periods = no lodging.
    # Periods do not need to cover the full employment span.
```

**SSOT change:** `lodging_input: LodgingInput | None` in `SSOTInput` uses this structure.

### 3.1 Where the worker slept — `claim_document.lodging_place` (user decision, 12.12.2026)

The answer to "היכן לן העובד" decides how the lodging periods are used. The travel column applies in every
industry (user, 24.12.2026: only trips actually made are due); the אש"ל column in construction only:

| lodging_place | Travel | אש"ל | Lodging periods |
|---|---|---|---|
| `home` (בביתו) — **default** for a client with no lodging periods | every work day | none | kept on the form, NOT used (lodging_input = null in the calculation) |
| `sites` (באתרי הנתבעת) | lodging formula (departure/return days only) | per night | used |
| `employer_apartment` (בדירה שסיפקה הנתבעת) | every work day | per night | used for אש"ל and for how often he went home |
| `own_apartment` (בדירה ששכר) | every work day | none | used only for how often he went home (claim wording) |
| null + lodging periods (saved clients from before 12.12.2026) | lodging formula | per night | used (unchanged behaviour) |

Quarters supplied by the employer inside or next to the workplace, with no daily trip needed: the user picks
`sites`, not `employer_apartment` (help text and guide only, no calculation change; user, 24.12.2026, after the
Nevo check: דויכאת 39935-10-19, צאלח 37497-04-22; report `docs/legal-review/reports/v0.23.0.md`).

User's words: "כל עוד לא לן באתר העבודה - יש לשלם נסיעות"; "בלינה בדירת הנתבעת כן, בשלו לא" (אש"ל).
Implemented in `modules/input_normalization.py` (home) and `pipeline.NO_TRAVEL_REDUCTION_PLACES` /
`pipeline.NO_MEAL_ALLOWANCE_PLACES`; the travel and אש"ל modules themselves are unchanged.

Claim wording: `home` (also no answer and no lodging periods = the form's default) → no lodging
paragraph; instead, before the work pattern (user, 13.12.2026): "התובע לן בביתו ונסע מדי יום מביתו
{לאתרי העבודה של הנתבעת (construction) | למקום העבודה} וחזרה[, בעלות יומית של X ₪], על חשבונו."
(route and daily cost in every industry when travel is claimed, a yellow placeholder when missing: travel/SKILL.md §Daily Cost); the travel
section refers to it ("כמפורט בסעיף N לעיל"). Otherwise the lodging
paragraph says "התובע {הולן באתרי הנתבעת | לן בדירה שסופקה לו על ידי הנתבעת | לן בדירה ששכר על
חשבונו} והיה שב לביתו ..." and the אש"ל section says "לן התובע {באתרי הנתבעת | בדירה שסופקה לו על
ידי הנתבעת} ..." (not stated → "[באתר העבודה / בסמוך לאתר העבודה]"), with the basis of §3.2.

### 3.2 The demand to sleep away from home (user decision, 25.12.2026; all construction workers)

The order gives אש"ל to a worker who "יידרש ללון ... עקב דרישת המעסיק", and the worker has to show the demand.
Input (`claim_document`, construction, shown when he slept on site or in the defendant's apartment):

| Field | Values |
|---|---|
| `lodging_demand` | `"employer"` הנתבעת דרשה \| `"no_way_home"` לא הייתה דרך סבירה לחזור הביתה \| `"own_choice"` העובד בחר \| null = not stated |
| `lodging_demand_details` | free text: who demanded, when and what was said. Goes into the claim and the affidavit |
| `employer_transport` | bool or null: the employer drove him home. null = unknown, never read as "no" |
| `lodging_claim_anyway` | bool, the lawyer's choice |

Decision, in this order (`modules/lodging_demand.py`, result in `meal_allowance.demand_basis`):

1. `own_choice` → not claimed (`not_entitled_reason = "own_choice"`).
2. `employer` → claimed, basis `"employer"`. The circumstances below are not needed.
3. Otherwise three circumstances **together** → claimed, basis `"circumstances"`:
   - `no_transport`: `employer_transport` is false;
   - `late_finish`: more than half of the work days inside the lodging periods ended after 17:00 (17:00 itself is
     not after it; past midnight is). Computed from the shifts;
   - `far_from_home`: `travel_distance_km` ≥ 40.
4. One of them is missing or unknown → claimed only when `lodging_claim_anyway` (basis `"lawyer"`); else not claimed,
   `not_entitled_reason = "demand_not_shown"`, and the results screen lists what is missing.

The three circumstances and "an option for the manager when one is missing" are the user's words. "Most of the work days" and the 40 km
line (the distance from which the order raises the travel allowance) are our reading of them, shown to the user on 25.12.2026.
`no_way_home` does not imply `employer_transport = false`: they are separate facts.

Claim wording: the claim argues only the basis relied on. `employer`: the demand and its details. `circumstances`: the three facts and
the rule in `[case.swaiti]`. `lawyer`: the facts that hold, and a yellow placeholder for the rest. Missing details → yellow placeholder.
Travel never depends on this answer.

---

## 4. UI / Lodging Input UX

The lodging input UI is a **standalone section** in the form, **separate from the travel
section**. It is shown in every industry, because it decides the travel days (user, 24.12.2026). Outside
construction the distance is not shown, and the texts do not mention אש"ל.

### Section header: "לינה ונסיעות"

Contains (top to bottom): "מרחק מהבית לאתר" (travel skill), "היכן לן העובד" (§3.1, same field as
in the claim step). When the answer is "בביתו" the lodging periods are hidden (not deleted).
Then:
- A list of lodging periods (initially empty).
- An "הוסף תקופת לינה" button.

### Per Lodging Period

Each period card contains:

**Row 1 — תאריכים:**
- DatePicker start / end.
- [SNAP] dropdown: snap to any employment period or work pattern (fills the dates and keeps them attached: they follow the source until another date is typed, user 24.12.2026).

**Row 2 — דפוס לינה (Radio):**
- שבועי | חודשי | ללא לינה

**Row 3+ — VisitGroups (shown only when pattern_type is "weekly" or "monthly"):**

Each VisitGroup row:
  [ X  לילות לביקור ] x [ Y  ביקורים ל{שבוע/חודש} ]   [delete]

Below all groups:
  [ + הוסף סוג ביקור ]
  סה"כ: Z לילות, W ביקורים ל{שבוע/חודש}

**Helper formula display** (below the groups):
  ימי נסיעה = ימי עבודה + W - Z
where W = total_visits_per_unit, Z = total_nights_per_unit.

**Delete period** button (top-right of card).

### Example display

```
תקופת לינה 1: 01.01.2019 - 30.06.2021  [SNAP]                    [delete]
  דפוס: * שבועי  o חודשי  o ללא לינה
  [ 4 לילות לביקור ] x [ 1 ביקורים לשבוע ]   [delete]
  [ + הוסף סוג ביקור ]
  סה"כ: 4 לילות, 1 ביקור לשבוע
  ימי נסיעה = ימי עבודה + 1 - 4

תקופת לינה 2: 01.07.2021 - 31.12.2024  [SNAP]                    [delete]
  דפוס: o שבועי  * חודשי  o ללא לינה
  [ 14 לילות לביקור ] x [ 1 ביקורים לחודש ]   [delete]
  [  1 לילה  לביקור ] x [ 6 ביקורים לחודש ]   [delete]
  [ + הוסף סוג ביקור ]
  סה"כ: 20 לילות, 7 ביקורים לחודש
  ימי נסיעה = ימי עבודה + 7 - 20
```

**Validation:**
- Each VisitGroup: nights_per_visit >= 1, count >= 1.
- At least 1 VisitGroup required when pattern_type != "none".
- No overlapping lodging periods.
- Periods within employment span.

---

## 5. אש"ל Calculation

### Derived totals per LodgingPeriod

```python
def total_nights(p: LodgingPeriod) -> int:
    return sum(vg.nights_per_visit * vg.count for vg in p.visit_groups)

def total_visits(p: LodgingPeriod) -> int:
    return sum(vg.count for vg in p.visit_groups)
```

### Step 1 — Enumerate lodging nights per month

For each LodgingPeriod P where pattern_type != "none":

```python
nights_per_unit = total_nights(P)   # per week or per month, depending on pattern_type

# Only days inside the employment (user decision, 24.12.2026): P is cut to the employment periods.
# A break between them has no nights, exactly as if P had been entered in separate parts.
# Employment periods with no day between them are one part.
for each part Q of P inside the employment, for each calendar month M that overlaps with Q:
    month_start = max(Q.start, first_day_of(M))
    month_end   = min(Q.end,   last_day_of(M))
    days_in_clip = (month_end - month_start).days + 1

    if P.pattern_type == "monthly":
        days_in_full_month = last_day_of(M).day
        nights_this_month = nights_per_unit * (days_in_clip / days_in_full_month)

    elif P.pattern_type == "weekly":
        # Only weeks (Sunday-Saturday) with a work day in Q; home weeks of a cyclic pattern are not counted,
        # nor a week whose only work days were holidays he did not work on.
        # A week cut between two months counts in each by its days there, also when its work days
        # are all in the other month, so no part of it is lost (user, 25.12.2026)
        weeks_in_clip = (days of month_start..month_end in weeks with work in Q) / 7
        # nights_per_unit is per block of cycle_weeks work weeks
        nights_this_month = nights_per_unit / P.cycle_weeks * weeks_in_clip
```

### Step 1b — Whole nights (user decision, 09.12.2026)

Nights are counted whole. Within each LodgingPeriod, go through its months in order and
carry the fractions: `counted(M) = floor(sum of nights_this_month up to and including M)`;
the month gets `counted(M) - counted(previous month)`. A night is counted in the month where
it completes, and the period total is rounded down to whole nights.
Example: 4 nights/week, Jan–Jun 2023 → 102.86 fractional → 102 nights (Jan 17, Feb 16, ...).

### Step 2 — Rate lookup

Look up nightly_amount from data/meal_allowance/construction.csv by effective_date <= month_start.

If rate changes within the month (2017-06-01 falls mid-month):
Split the month into two segments at the rate-change date, compute each separately.

### Step 3 — Monthly value

```python
month_meal_value = nights_this_month x nightly_rate
```

### Step 4 — Totals

```python
grand_total_nights  = sum(nights_this_month for all months)
grand_total_value   = sum(month_meal_value for all months)
claim_before_deductions = grand_total_value
```

---

## 6. Updated Travel Formula

**Key formula:** `travel_days = max(2 × total_visits, work_days + total_visits - total_nights)`

Derivation:
- Each visit generates exactly 2 travel days (departure + return), regardless of how many nights.
- Non-visit work days each generate 1 travel day.
- When there are non-lodging work days: travel = 2×v + (work_days - nights - visits) = work_days + visits - nights
- When lodging is dense (work_days <= nights + visits): all work days are inside visits,
  so the minimum is 2 travel days per visit = 2 × visits.
- Combined: max(2 × visits, work_days + visits - nights)

**ANTI-PATTERN:** DO NOT use `max(0, work_days + visits - nights)`. Zero is wrong —
every visit has a departure AND a return, so the floor is 2 × visits, not 0.

### Weekly pattern — compute per work week

```python
for each work week W:
    active = find_active_lodging_period(W.start, W.end, lodging_input)

    if active is None or active.pattern_type == "none":
        travel_days = work_days(W)
    else:
        n = total_nights(active)
        v = total_visits(active)
        travel_days = max(2 * v, work_days(W) + v - n)
```

### Monthly pattern — compute per calendar month

```python
for each calendar month M:
    active = find_active_lodging_period(M, lodging_input)

    # CRITICAL: count work days by calendar date, NOT by week attribution.
    # A work day belongs to month M if its calendar date falls within M,
    # regardless of which week it belongs to in the OT pipeline.
    work_days_M = count of distinct calendar dates d where:
                    d.month == M.month and d.year == M.year
                    and d has at least one work shift

    if active is None or active.pattern_type == "none":
        travel_days_M = work_days_M
    else:
        n = total_nights(active)
        v = total_visits(active)
        travel_days_M = max(2 * v, work_days_M + v - n)
```

**Anti-pattern:** DO NOT count work_days for monthly pattern by summing
`work_days(W)` for weeks whose `start_date` falls in M. This double-counts or
misses days at month boundaries. Always count by calendar date.

**Verification table:**

| work_days | total_visits | total_nights | travel_days         |
|-----------|-------------|--------------|---------------------|
| 5         | 0           | 0            | 5                   |
| 5         | 1           | 4            | max(2, 2) = 2       |
| 4         | 1           | 1            | max(2, 4) = 4       |
| 4         | 2           | 2            | max(4, 4) = 4       |
| 5         | 2           | 4            | max(4, 3) = 4       |
| 23        | 7           | 20           | max(14, 10) = 14    |
| 20        | 7           | 20           | max(14, 7) = 14     |

---

## 7. SSOT Input Changes

No additional changes beyond the LodgingInput structure in §3. The field in SSOTInput:

```python
lodging_input: LodgingInput | None = None
```

---

## 8. SSOT Output Schema

Add to SSOT.rights_results:

```
meal_allowance: {
  entitled: bool
  not_entitled_reason: str | null      # "not_construction" | "no_lodging_input" | "disabled"
                                       # | "own_choice" | "demand_not_shown" (§3.2)
  demand_basis: str | null             # "employer" | "circumstances" | "lawyer" (§3.2)
  no_transport, late_finish, far_from_home: bool | null
  industry: str

  monthly_breakdown: List<{
    month: (int, int)                  # (year, month)
    nights: decimal
    nightly_rate: decimal
    claim_amount: decimal
  }>

  grand_total_nights: decimal
  grand_total_value: decimal
  claim_before_deductions: decimal
}
```

---

## 9. Static Data

File: data/meal_allowance/construction.csv (already created — no changes needed).

settings.json (already updated — no changes needed).

---

## 10. Pipeline Integration

The module itself is unchanged. The pipeline calls `lodging_demand()` first (§3.2) and `compute_daily_meals()` after it (§14).

---

## 11. Anti-Patterns

1. **DO NOT compute אש"ל for non-construction workers.**
2. **DO NOT give אש"ל per work day.** The unit is per night. (The right of §14 is a separate one.)
3. **DO NOT reduce multiple VisitGroups to a single pair before computing.**
   Always sum: total_nights = sum(vg.nights_per_visit x vg.count), total_visits = sum(vg.count).
4. **DO NOT hardcode rates.** Always look up from CSV.
5. **DO NOT apply limitation inside this module.**
6. **DO NOT round nights before the final monthly total.**
7. **DO NOT place the lodging UI inside the travel section.** It is a standalone section.
8. **DO NOT store total_nights / total_visits in the dataclass.** Always compute on the fly.
9. **DO NOT count monthly work_days by week attribution (week.start_date).** For monthly
   lodging pattern, count work days by calendar date. A day belongs to a month if its
   date falls within that month — period. Week attribution is for weekly pattern only.
10. **DO NOT combine monthly lodging pattern with cyclic work pattern.**
   Monthly lodging assumes visits are contained within calendar months.
   For cyclic work patterns, always use weekly lodging — visits align
   naturally with work weeks in the cycle.
11. **DO NOT multiply per-block nights by every week.** With `cycle_weeks = N`, the
   entered nights cover N work weeks: divide by N before multiplying by work weeks.
12. **DO NOT count nights in a break between employment periods.** Clipping to the first start
   and the last end of the employment is not enough.

---

## 12. Edge Cases

1. **Lodging period spans a rate change:** changes fall on the 1st of a month, so months do not split.
2. **Partial month at employment boundary:** Pro-rate using fractional weeks / days, then whole nights per Step 1b.
3. **VisitGroup with count = 0:** Invalid — reject in validation; skip in module.
4. **Lodging period extends beyond employment end:** Clip to employment end.
5. **pattern_type = "none" with non-empty visit_groups:** Ignore visit_groups.
6. **Non-construction industry, lodging_input set:** Return not_entitled, log warning.
7. **right_toggles["meal_allowance"] = false:** Return empty result, grand_total_value = 0.
8. **Multiple VisitGroups:**
   [{nights_per_visit:14, count:1}, {nights_per_visit:1, count:6}]
   -> total_nights=20, total_visits=7
   -> travel_days = work_days + 7 - 20

---

## 13. Test Cases

### Case 1 — Weekly, single visit group, full year 2024

```
employment: 2024-01-01 - 2024-12-31
lodging: weekly, visit_groups: [{nights_per_visit:4, count:1}]
total_nights=4, total_visits=1, rate=142.80 (Jan-Aug), 153.00 (Sep-Dec)

grand_total_nights ~= 208
grand_total_value  ~= 140 x 142.80 + 68 x 153.00
travel_days/week = work_days + 1 - 4
```

### Case 2 — Rate change mid-employment

```
employment: 2017-01-01 - 2017-12-31
lodging: weekly, visit_groups: [{nights_per_visit:4, count:1}]

Jan-May 2017 (~21 weeks): 21 x 4 x 116.00 = 9,744
Jun-Dec 2017 (~31 weeks): 31 x 4 x 124.20 = 15,400.8
Total ~= 25,144.8
```

### Case 3 — Monthly, multiple visit groups

```
employment: 2023-01-01 - 2023-12-31
lodging: monthly, visit_groups: [
  {nights_per_visit:14, count:1},
  {nights_per_visit:1,  count:6},
]
total_nights=20, total_visits=7, rate=142.80

meal_allowance: 12 x 20 x 142.80 = 34,272
travel (work_days=22/month): 22 + 7 - 20 = 9 travel days/month
```

### Case 4 — Travel formula, single group

```
weekly, visit_groups: [{nights_per_visit:4, count:1}]
work_days=5: travel = 5 + 1 - 4 = 2
```

### Case 5 — Travel formula, two groups same size

```
weekly, visit_groups: [{nights_per_visit:2, count:2}]
total_nights=4, total_visits=2
work_days=5: travel = 5 + 2 - 4 = 3
```

---

## 14. אש"ל ליום עבודה — `daily_meals` (renovation worker; user decision, 25.12.2026)

2015 order §65, "תשלום הוצאות אש"ל לעובד שיפוצים". Only when `is_renovation_worker` (construction-tariff §עובד שיפוצים).

- 20 ₪ for every work day, full or partial, also with no lodging. `settings.daily_meals_config.per_work_day`.
- Not for a day on which the employer supplied a meal at his expense: `employer_meal_days` = how many days a week (0-7).
  They are taken off the first work days of each week, Sunday to Saturday. null = not stated: computed as none supplied, and
  the claim has a yellow placeholder.
- §47(ד): a renovation worker required to sleep away gets the higher of §47 and §65, not both. A night is always worth more, so
  the nights claimed in a month are taken off that month's days (never below 0). Nights that are not claimed (§3.2) take nothing off.
- A foreman in renovation gets it too.
- Never call it "דמי כלכלה": the 2015 order abolished that component in construction. Label: אש"ל ליום עבודה.
- Module `modules/daily_meals.py`, output `rights_results.daily_meals` (IndustryAllowanceResult, basis "work_days").
  Limitation: general. Deductions: `deductions_input.daily_meals`.

Tests: `backend/tests/test_renovation_and_lodging_demand.py`.
