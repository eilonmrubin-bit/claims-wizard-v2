---
name: travel
description: |
  Israeli labor law travel allowance (דמי נסיעות) module for the Claims Wizard (אשף התביעות).
  Use this skill whenever working on travel allowance calculation, industry-specific rates,
  distance-based tiers (construction), or lodging pattern computation.
  ALWAYS read this skill before touching any travel-related code.
  For LodgingInput structure and VisitGroup definition, see meal-allowance/SKILL.md §3.
---

# דמי נסיעות — Israeli Labor Law

## CRITICAL WARNINGS

1. **Never invent legal rules.** All rates, thresholds, and rules come from this skill only.
2. **The unit of travel entitlement is the work day, not the shift.** Multiple shifts on the same calendar day = 1 travel day.
3. **Only trips actually made are due, in every industry (user, 24.12.2026). Lodging workers get travel only for departure/return days.** Intermediate lodging days are NOT travel days — they are אש"ל days. This applies only when the worker slept at the work site (`claim_document.lodging_place` = "sites", or not stated on a saved client). At home or in an apartment every work day is a travel day (user, 12.12.2026) — see meal-allowance/SKILL.md §3.1.
4. **Construction uses the general rate; only the far tier differs.** Construction <40 km = general rate (22.6 ₪). Construction ≥40 km (no employer transport) = up to 1.5 × general (33.9 ₪). Source: https://www.kolzchut.org.il/he/החזר_הוצאות_נסיעה_לעובדי_בניין_ושיפוצים (26.4 ₪ was the general rate 01.2014–01.2016, not a construction rate).
5. **Do not compute אש"ל here.** אש"ל is a fully separate right.
6. **Rates are time-varying.** Always look up travel_allowance.csv by effective date, never hardcode.
7. **LodgingInput uses VisitGroups.** The old cycle/full_lodging/daily_return structure is gone. See meal-allowance/SKILL.md §3.
8. **The travel formula floor is 2 × visits, NOT 0.** Every visit has departure + return = minimum 2 travel days.
9. **A travel day is a whole day on an actual date.** Never split travel days fractionally between
   weeks or months. Each travel day belongs to the calendar month of its date and is priced at
   the rate on that date (Step 5b). (User decision 09.12.2026.) The one exception: the last night
   shift of an effective period, assigned to the day after it, keeps its travel day but is counted
   in the shift's own month (`assigned_month`, overtime-calculation/SKILL.md Stage 2).
10. **The daily cap is not an automatic amount.** The plaintiff proves the route and what it cost; the value is the lower of the cost and the cap (§Daily Cost, user decision 22.12.2026).

---

## Conceptual Model

```
For each block B of cycle_weeks work weeks (weekly lodging pattern; cycle_weeks=1 → a week):
  work_days(B) = distinct calendar dates with ≥1 shift in B
  travel_days(B) = max(2 × visits, work_days(B) + visits - nights)   ← whole number
  the travel_days(B) are placed on actual dates of B (Step 5b)
  travel_value(B) = Σ over travel dates d: daily_rate(d)

For each calendar month M (monthly lodging pattern):
  work_days(M) = distinct calendar dates in M with ≥1 shift  ← by date, not week attribution
  travel_days(M) = max(2 × visits, work_days(M) + visits - nights)
  travel_value(M) = travel_days(M) × daily_rate(M.start)

grand_total_travel_days = Σ travel_days   (int)
grand_total_value       = Σ travel_value
```

---

## Step 1 — Determine Daily Rate

Look up travel_allowance/{industry}.csv by effective_date <= period_start_date.

### Industry Rates

| Industry     | Distance condition       | Daily rate         |
|--------------|--------------------------|--------------------|
| general      | (none)                   | from CSV — 22.6 ₪  |
| construction | < 40 km home to site     | same as general — 22.6 ₪ |
| construction | ≥ 40 km home to site     | 33.9 ₪ (1.5 × 22.6) |
| cleaning     | (none)                   | same as general    |
| agriculture  | (none)                   | actual fare if entered, else general (§Actual Fare) |
| gardening, wood | (none)                | actual fare if entered, else general (§Actual Fare) |
| metal, garages, wood_large | (none)     | same as general    |
| halls        | (none)                   | same as general; a split work day ×2 (§Split Day) |

Construction base = general rate. Distance only determines if the 33.9 ₪ far tier applies.

The far tier exists only from 01.02.2016 (first row of construction_far.csv). Before that date a construction worker gets the general rate whatever the distance (user decision 10.12.2026).

General rate history (general.csv; construction_base.csv mirrors it):

| From | ₪/day |
|------|-------|
| 2004-07-01 | 21.14 |
| 2008-01-01 | 21.56 |
| 2011-01-01 | 24.40 |
| 2012-01-01 | 25.20 |
| 2014-01-01 | 26.40 |
| 2016-02-01 | 22.60 |

Sources: extension orders 2004, 2008 (gov.il), 2016 (malam). 2009–2010 values unverified (file carries 21.56); outside any current limitation window.

Rate source:
- general/cleaning/agriculture: data/travel_allowance/general.csv

### §Daily Cost (user decision 22.12.2026: "להוסיף עלות")

The order refunds the actual cost up to the daily cap; the plaintiff proves he needed transport and what it cost, and days × cap without cost data is dismissed (בר"ע (ארצי) 65578-06-25 דונייב, 25.9.2025; ע"ע (ארצי) 21590-04-20 עראקי נ' בחארי, 6.12.2020). Code: `modules/travel_cost.py`.

- Inputs, all industries: `travel_daily_fare` (₪ per work day, home to work and back) and `travel_route` (the legs and the cost of each, free text). For a worker who slept at the work sites: `claim_document.home_travel_cost` (home and back).
- rate(d) = min(cost, cap(d)). No cost: cap(d). Wood ≤20 / agriculture / gardening: §Actual Fare instead (max, unchanged).
- Slept on site (§3.1 of meal-allowance: "sites" or not stated, with lodging periods): a departure / return day is one way, cost = home_travel_cost ÷ 2; a day travelled from home is both ways, cost = travel_daily_fare, else home_travel_cost. With only travel_daily_fare: the one way is its half. `monthly_breakdown.trip_rate` / `commute_rate` = what each kind of day was worth in the month (null = no such days).
- The claim when the two rates differ: "בסך A ₪ ליום יציאה לביתו או חזרה לאתר, ו-B ₪ ליום שבו נסע מביתו לעבודה וחזר", and each period's line "N ימי נסיעה * A ₪ + M ימים שנסע מביתו * B ₪ = ...". A month cut by the filing date (the boundary month of the limitation is whole) is claimed at its average, on a line of its own without a product. Excel shows the month's rate as "משתנה".
- `TravelData.missing_details`: list of "lodging_periods" | "route" | "daily_cost" | "home_cost", what the calculation needed and did not get → yellow warning in the results. "lodging_periods" = "היכן לן העובד" is "באתרי הנתבעת" and no lodging periods were entered, so every work day was counted (also a red line in the form). `TravelData.cost_below_cap`: some day was priced by the cost → the Excel method line says so.
- Halls split day: the cost is of one trip home and back; the day is doubled (§Split Day).
- Claim and affidavit (only when travel is claimed): the slept-at-home sentence carries ", בעלות יומית של X ₪" and then "מסלול הנסיעה: ...". A missing value is a yellow placeholder. In an apartment: "התובע נסע מדי יום ממקום לינתו לעבודה וחזרה, בעלות יומית של X ₪, על חשבונו." The route's own figures are the lawyer's words and are not checked.

### §Actual Fare (user decision 11.12.2026)

Wood ≤20 workers (§16: up to 4 trips a day at public-transport prices) and agriculture / gardening (agriculture order §39: full refund at public-transport tariffs) refund the actual fare, not a daily cap. Input `travel_daily_fare` (₪ per work day, all trips of the day), shown in the form in every industry (§Daily Cost). In these industries, when entered (> 0) it replaces the daily rate for every travel day, but never below the general rate of that date (user, 13.12.2026: "אם שהוזן/הענפי נמוך מהשווי הכללי הגבוה לוקח"): rate(d) = max(fare, general(d)); when empty, the general rate. `actual_fare` = the fare is the rate of at least one travel day. In the claim (user, 13.12.2026: mention only what is actually used): fare used on all days → the industry section; on part of the days → industry section + the plaintiff's daily cost + the general extension order on employer participation in travel expenses also applies, so the higher of the two; never used → only "בהתאם לצו ההרחבה הכללי במשק בדבר השתתפות המעביד בהוצאות נסיעה לעבודה ...", and the daily cost is not mentioned anywhere (also not in the slept-at-home sentence). `TravelData.actual_fare = true` when used. Claim travel section with an actual fare (user, 13.12.2026): "בהתאם לסעיף 16 לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה במחירי התחבורה הציבורית, עד ארבע נסיעות ביום, בסך X ₪ ליום עבודה" (wood); agriculture/gardening "בהתאם לסעיף 39 לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה מלאות לפי תעריף התחבורה הציבורית, בסך X ₪ ליום עבודה". Slept on site in these industries: rate of a departure / return day = max(one-way cost, general). The claim cites the industry section when the plaintiff's cost is the rate of all the claimed days; when only of some, the two-orders sentence says "ובחלק מימי הנסיעה הסכום הקבוע בו גבוה מעלות הנסיעה באותם ימים". Sources (user decisions 11.12.2026, official Yalkut HaPirsumim scans in project files new-industries/sources): metal 2004 Y.P. 5332 p.86 (CA 7032/2003); wood 1985 Y.P. 3292 p.1201 (≤20 workers CA 7137/85 = `wood`, default; >20 workers CA 7153/85 = `wood_large`); garages 1995 Y.P. 4364 p.1005 (CA 7064/93); agriculture 2001 Y.P. 4965 p.1759 (CA 7018/99, 7012/2000), whose scope includes "גננות נוי ומשתלות" = `gardening`.
- construction <40km: data/travel_allowance/construction_base.csv
- construction ≥40km: data/travel_allowance/construction_far.csv

---

## Step 2 — SSOT Input Fields

```
travel_daily_fare: decimal | null   // §Daily Cost
travel_route: string                // §Daily Cost

travel_distance_km: decimal | null
  // Construction only. <40 → base rate, ≥40 → far rate.

lodging_input: LodgingInput | null
  // See meal-allowance/SKILL.md §3 for full LodgingInput / LodgingPeriod / VisitGroup schema.
  // null = no lodging, all work days are travel days.

LodgingPeriod.cycle_weeks: int = 1
  // Relevant only when pattern_type == "weekly".
  // cycle_weeks = 1 (default): formula applied per week (standard behavior).
  // cycle_weeks = N (N > 1): formula applied once per block of N consecutive work weeks.
  //   Travel days are then placed on actual dates of the block (Step 5b) — never split fractionally.
  // Example: 2-weeks-on/2-weeks-off → cycle_weeks=2, nights_per_visit=10.
```

UI rules:
- travel_distance_km is shown only when industry = "construction". lodging_input is shown and used in every industry (user, 24.12.2026).
- Nights of a monthly visit: construction up to ⌊work days a week × 4.33⌋ − visits; other industries, where the nights only decide the travel days, up to the most work days a month can have (5 a week = 23, 6 = 27) − visits. So "home once a month" = 22 (26) nights = 2 travel days in every month.
- "עלות נסיעה יומית" and "מסלול הנסיעה": under "דמי נסיעות" in every industry; in construction inside the "לינה ונסיעות" box.
- Radio for distance: "מתחת 40 ק"מ" (stores 0) / "40 ק"מ ומעלה" (stores 40).
- The distance radio sits in the always-visible "לינה ונסיעות" box (with "היכן לן העובד"),
  not inside the collapsed travel panel (user, 12.12.2026: it must be easy to find).

---

## Step 3 — Work Days

Source: top-level SSOT.shifts (or SSOT.daily_records).

```python
# For weekly pattern: per week W
work_days(W) = len({ shift.assigned_day
                     for shift in all_shifts
                     if shift.assigned_day >= W.start and shift.assigned_day <= W.end })

# For monthly pattern: per month M — MUST use calendar dates, not week attribution
work_days(M) = len({ shift.assigned_day
                     for shift in all_shifts
                     if shift.assigned_month == (M.year, M.month) })
```

---

## Step 4 — Derived Lodging Totals

For the active LodgingPeriod P covering the current week/month:

```python
def total_nights(p: LodgingPeriod) -> int:
    return sum(vg.nights_per_visit * vg.count for vg in p.visit_groups)

def total_visits(p: LodgingPeriod) -> int:
    return sum(vg.count for vg in p.visit_groups)
```

---

## Step 5 — Travel Days (Block-Based)

```python
def compute_block_travel_days(block_work_days: int, lodging_period: LodgingPeriod | None) -> int:
    """Compute travel days for a block (one or more weeks).

    When cycle_weeks=1, block = single week.
    When cycle_weeks=N, block = N consecutive work weeks.
    """
    if lodging_period is None or lodging_period.pattern_type == "none":
        return block_work_days

    # BUG FIX: Single work day = departure OR return only, not both.
    # This handles employment start/end edge case.
    if block_work_days == 1:
        return 1

    n = total_nights(lodging_period)
    v = total_visits(lodging_period)

    # Floor: every visit has departure + return = 2 travel days minimum
    return max(2 * v, block_work_days + v - n)
```

### Block-based computation (cycle_weeks > 1)

When `cycle_weeks > 1`, group consecutive work weeks into blocks:

```python
for each lodging period:
    cycle_weeks = period.cycle_weeks  # 1 or N
    work_weeks_in_period = [...]

    for block_start in range(0, len(work_weeks_in_period), cycle_weeks):
        block = work_weeks_in_period[block_start : block_start + cycle_weeks]
        block_work_days = sum(work_days(w) for w in block)
        block_travel_days = compute_block_travel_days(block_work_days, period)

        # Place whole travel days on actual dates (Step 5b)
        day_travel = assign_block_travel_days(block_dates, period)
```

A break in the employment ends the block, also in the middle of a week (user decision 25.12.2026, "להתחיל מחזור
חדש"): the worker went home for the break, so the work dates before it are a block of their own (Edge Case 7), and
after it a new cycle starts from its first week. The same rule as in monthly lodging (Step 5b). Code: `layout_weekly_blocks`.

A work week of the period = a week with a work date inside it. A week that the lodging touches on a free day only does not open the cycle.
The day after the employment, on which its last night shift is counted, has the lodging of the day before it, weekly and monthly alike.

### Step 5b — Placing travel days on dates (no fractions)

Code: `app/modules/travel_layout.py`.

User decision 09.12.2026: a travel day is always a whole day on an actual
date. It is never split between weeks or between calendar months.

Monthly lodging that ends or starts in the middle of a week: the week's days in a month without that
lodging are ordinary commute days, each on its own date.

**Monthly lodging in a part of a month (user decision 24.12.2026, "רק נסיעות שנעשו"):** when the lodging period
or the employment covers only a part of a calendar month, the month's formula is not used. The period's work dates of that month are laid out like a weekly block
(visits in order from the first date): only the departures and returns that fall inside them are travel
days, and dates after the last visit are commutes. Every other work date of the month is one ordinary
commute day. No 2 × visits floor, and no visits that the period did not reach.
A break in the employment inside the month (user decision 25.12.2026, "לספור את שתי הנסיעות"): the worker went home
for the break and came back after it, so the work dates before the break and after it are laid out separately, each
from its own first date. A break = a day outside the employment before the later of two work dates; the day after a period, on which its last
night shift is counted, belongs to the part before the break. The result is the same whether
the lodging was entered in one piece across the break or in two parts. A month that both cover wholly keeps the formula. Code: `split_monthly_lodging` in `modules/travel.py`.

**Weekly lodging in a part of a week (user decision 25.12.2026):** when the lodging period covers only some of the block's
work dates, the block's formula is not used. The dates inside the period are laid out as below, and only the departures and
returns that fall inside them are travel days. Dates after the last visit and dates outside the period are ordinary commute days.
A date that belongs to another weekly lodging period is laid out with that period. Example: lodging 07.01–14.01.2024, five work
days a week: the week of Sunday 14.01 has 5 travel days (one of the lodging, four commutes), not 2. A week shared with monthly lodging is covered in part too. Code: `layout_cut_block`.

```python
def assign_block_travel_days(block_dates, period) -> dict[date, int]:
    # block_dates: the block's distinct work dates, chronological
    # No lodging / pattern "none": every work date = 1 travel day.
    # Weekly lodging:
    #   Expand visit_groups in their listed order (each group `count` times).
    #   Place visits consecutively from the block's first work date:
    #     a visit of n nights spans n + 1 work dates; its first date (departure) and its
    #     last date (return) are travel days. If the block ends before the return, the
    #     block's last work date is the return date.
    #   Every work date after the last visit = 1 travel day.
    # The block total MUST equal compute_block_travel_days(len(block_dates), period).
    #   When all visits fit, the layout gives exactly the formula
    #   (2v + work_days − nights − v). When they do not fit (dense input), the layout gives
    #   fewer: then the formula's total is placed on the dates in the order
    #   first, last, second, second-to-last, …; if the total exceeds the number of work
    #   dates, the order repeats (a date may carry 2 travel days).
```

Then for each travel date d (weekly lodging and no lodging):
- the week of d gets the day (weekly_detail.travel_days = Σ days on its dates);
- the calendar month of d gets the day (monthly_breakdown.travel_days, int);
- value = Σ daily_rate(d) over travel dates (rate by the travel date itself).

Monthly lodging over a whole month: counted per calendar month by calendar date (Step 3).

Example: Sun 29.01–Thu 02.02, 1 visit × 4 nights → departure Sun 29.01 (January),
return Thu 02.02 (February) → 1 day January + 1 day February (not 1.2 / 0.8).

### Formula derivation

Each visit: worker departs (1 travel day), spends N nights, returns (1 travel day) = 2 travel days.
Non-visit work days: 1 travel day each.
Total non-visit work days = work_days - nights - visits (can be negative when lodging is dense).
Net = 2×visits + max(0, work_days - nights - visits) = max(2×visits, work_days + visits - nights).

**Exception:** A single work day (e.g., at employment boundaries) represents only departure
OR return, not both → returns 1, not the floor of 2×visits. The same in a week, in a block of weeks and in a calendar month
(a worker of one day a week, in a month whose other work days are holidays).

### Verification table

| block_work_days | visits | nights | travel_days              |
|-----------------|--------|--------|--------------------------|
| 5               | 0      | 0      | 5                        |
| 5               | 1      | 4      | max(2, 2) = 2            |
| 4               | 1      | 1      | max(2, 4) = 4            |
| 4               | 2      | 2      | max(4, 4) = 4            |
| 5               | 2      | 4      | max(4, 3) = 4            |
| 23              | 7      | 20     | max(14, 10) = 14         |
| 20              | 7      | 20     | max(14, 7) = 14          |
| 10              | 1      | 10     | max(2, 1) = 2 (2 weeks)  |
| 1               | 1      | 4      | 1 (BUG FIX)              |

---

## Step 6 — Travel Value

```python
# weekly lodging / no lodging: rate by each travel date
travel_value = Σ get_travel_rate(industry, travel_distance_km, d) for each travel date d
# monthly lodging, whole month: travel_days(M) × rate on the 1st of M; a part of a month: by each date
```
weekly_detail.daily_rate is for display: the rate on the week's start date.

---

## Step 7 — Monthly Aggregation

For weekly pattern / no lodging: each travel day goes to the calendar month of its date (Step 5b).
For monthly pattern: compute directly at month level (Step 5 runs per month).
Travel days per month are always an int.

```python
for each calendar month M:
    month_travel_days = Σ travel_days for the period/weeks in M
    month_value       = Σ travel_value for the period/weeks in M
```

---

## Step 8 — Totals

```python
grand_total_travel_days = Σ month_travel_days
grand_total_value       = Σ month_value
claim_before_deductions = grand_total_value
```

No waiting period. Limitation: general — 7 years.

---

## SSOT Output Schema

```
travel: {
  industry: string
  daily_rate: decimal
  distance_km: decimal | null
  distance_tier: "standard" | "far" | null
  has_lodging: bool
  missing_details: List<string>   // §Daily Cost
  cost_below_cap: bool            // §Daily Cost
  cost_day: decimal | null        // the plaintiff's cost of a day travelled from home
  cost_one_way: decimal | null    // ... and of a departure / return day. The claim quotes them, never computes them
  lodging_periods_count: int

  weekly_detail: List<{
    week_start: date
    week_end: date
    effective_period_id: string
    work_days: int
    week_pattern: "no_lodging" | "lodging"
    travel_days: int
    daily_rate: decimal
    week_travel_value: decimal
  }>

  monthly_breakdown: List<{
    month: (int, int)
    travel_days: int
    commute_days: int    // of travel_days: daily trips from home (work days outside lodging
                         // visits; all travel days when there is no lodging). The rest are the
                         // departure / return days of visits. Claim wording only (§Claim Wording).
    trip_rate: decimal | null      // §Daily Cost
    commute_rate: decimal | null   // §Daily Cost
    claim_amount: decimal
  }>

  grand_total_travel_days: int        // whole days (Step 5b)
  grand_total_value: decimal
  claim_before_deductions: decimal
}
```

---

## §Claim Wording (user decisions 16.12.2026)

The claim's travel cause explains how the days were counted (export/claim_travel.py). Claim
months are grouped into segments: consecutive months with the same pattern (daily = every travel
day is a commute; or one lodging period) and the same rate.

- The layout and the sentences (user, 24.12.2026): claim-export SKILL. A commute segment and a lodging
  segment are separate items, each with its own calculation line, and never "בממוצע".
- Days a week only when every work pattern is a plain week with the same number of days. Same days in
  every full month → "(24 ימים בכל חודש)". No "בניכוי ימי חג" (user: sounds like slop).
- One of a thing is written in the singular: "חודש אחד", "יציאה אחת", "יום אחד", never "1 חודשים".
- A segment whose days are all lodging trips carries the lodging period's own dates.
- The trips home in the facts: one phrase when the frequency is the same in the whole claim period,
  otherwise one per lodging period, with its dates.
- No appendix reference inside the cause: only the total line has one.
- Halls split days (×2) keep the plain "N ימים * rate" lines.

---

## §Travel Time — `travel_time` (renovation worker; user decision, 25.12.2026)

Construction order 2015 §66: besides the travel expenses, a renovation worker is paid for the time of the trip from his
home, or from where the employer picked him up, to the work place, when the distance is more than 50 km each way. "זמן
הנסיעה העולה על האמור לעיל" counts as part of his work hours.

- Only when `is_renovation_worker` in construction (construction-tariff §עובד שיפוצים), and the right is switched on.
- **Only the time beyond 50 km each way.** One-way minutes beyond = `travel_minutes × (distance_km − 50) ÷ distance_km`.
  Up to 50 km = nothing. 50 is `settings.travel_time_config.construction.free_km`.
- Amount of a month and site = `trips × minutes beyond ÷ 60 × salary_hourly` of the PMR. The regular hourly wage: the time
  is not priced as overtime, and it does not enter the overtime, job scope or pension.
- Also when the employer drove the worker: §66 names the pick-up place, and does not depend on the travel expenses.
- **Trips:** 2 on a day of travel from home and back, 1 on a day of leaving for the lodging or returning from it, 0 on a
  day he slept at the site. They are the travel module's dates (Step 5b), not a second formula.
- **Sites** (`input.work_sites`): place, start, end, days a week or a month, origin (home / employer_apartment / own_apartment / pickup), distance, minutes,
  `estimated`. Sites with a number of days take the first free work days of each week (Sunday to Saturday) or calendar
  month, in the form's order. A site with no number of days takes every work day left. A day belongs to one site.
- **From an apartment** (supplied by the defendant, or rented by the worker; user decision, 25.12.2026): the 50 km are measured from where he really
  travelled that day. The days he came from home at the start of the week, or returned to it, are a separate row of the
  same place, from home. The origin changes only the measuring point and the wording of the claim, not the formula.
- A site without distance or time is not claimed (`status` "missing") and the results say what to complete. Nothing is
  assumed: the worker must prove the sites, the distance and the number of days (rulings: LEGAL_TEXT, topic `travel_time`).
- `estimated` = filled by "אומדן מרחק" (static-data §localities) and not yet checked: yellow placeholders in the claim, a
  warning in the results, "אומדן, לא נבדק" in the Excel. Editing the distance or the time, or unticking, clears it.
- Limitation: general, month by month. Deductions: `deductions_input.travel_time`. Not a component of the wage-delay
  compensation.
- Module `modules/travel_time.py`, output `rights_results.travel_time` (TravelTimeResult, ssot).

---

## Pipeline Integration

Phase 2, parallel to other rights.

```python
def compute_travel(
    industry: str,
    travel_distance_km: Decimal | None,
    lodging_input: LodgingInput | None,
    all_shifts: list[Shift],
    weeks: list[Week],
    get_travel_rate: Callable[[str, Decimal | None, date], Decimal],
    right_enabled: bool,
) -> TravelResult:
    ...
```

---

## Anti-Patterns

1. **DO NOT use 26.4 / 39.6 for construction.** Construction base = general rate (22.6); far tier = 33.9.
2. **DO NOT give travel for lodging days.** Only departure and return days.
3. **DO NOT use max(0, ...) as the formula floor.** Use max(2 × visits, ...) — except for
   single work day which returns 1.
4. **DO NOT hardcode rates.** Always look up from CSV.
5. **DO NOT compute אש"ל here.**
6. **DO NOT count monthly work_days by week attribution.** Use calendar dates.
7. **DO NOT apply limitation here.** The limitation module handles it.
8. **DO NOT use old cycle/full_lodging/daily_return structure.** Use VisitGroups.
9. **DO NOT use monthly lodging pattern_type with cyclic work patterns.**
   Cross-month visits cause double-counting. Cyclic work patterns must
   use weekly lodging only — enforced by frontend validation.
10. **DO NOT apply the lodging formula per week when `cycle_weeks > 1`.**
    Group work weeks into blocks of `cycle_weeks` first, then apply the formula
    to the entire block. Place the block's travel days on actual dates (Step 5b).
11. **DO NOT split travel days fractionally between weeks or months.** A travel day is a
    whole day on an actual date; it belongs to the week and calendar month of that date and
    is priced at the rate on that date. No "work-day fraction" / "shift fraction"
    distribution (user decision 09.12.2026).

12. **DO NOT claim days × cap silently.** Without a cost the cap is used only together with the warning and the yellow placeholders (§Daily Cost).

---

## Edge Cases

1. **No lodging:** travel_days = work_days for all weeks.
2. **Dense lodging (visits × nights > work_days):** formula gives negative intermediate value — floor kicks in: travel_days = 2 × visits.
3. **Single work day in a lodging week/block:** work_days=1 → travel_days=1.
   (BUG FIX: Single day = departure OR return only, not both.)
4. **Rate change mid-employment:** weekly lodging / no lodging — each travel day uses the rate
   on its own date (a rate change inside a week splits the week's value by date);
   monthly lodging — rate on the 1st of the month.
5. **Non-construction with lodging_input set:** same formula as construction (user, 24.12.2026; before that it was ignored). Only אש"ל and the far tier are construction only.
6. **right_toggles["travel"] = false:** return empty result, grand_total_value = 0.
7. **Partial block at end of period:** When employment ends mid-cycle (cycle_weeks=2 but only
   1 week remains), process that single week as its own block. Formula still applies normally.
8. **Monthly lodging that starts or ends mid-month:** only the trips made (Step 5b). Example: construction, 5 nights × 4 a month, lodging
   6.3–19.3: two departures and two returns = 4 travel days, and the other work days of March are commutes.

---

9. **A break in the middle of a month of monthly lodging:** the trip home for the break and the trip back are both
   counted (Step 5b). Example: 15 nights × 1 a month, off 8.3–19.3: 1.3–7.3 is one visit and 20.3–31.3 another = 4 travel days in March.

---

## Test Cases

### Case 1 — General, no lodging

```
industry: general, employment: 2024-01-01–2024-03-31, 5 days/week
travel_days/week = 5, grand_total ≈ 65 × 22.6 = 1,469 ₪
```

### Case 2 — Construction <40km, no lodging

```
industry: construction, distance: 15km, 5 days/week, January 2024
~4 weeks × 5 × 22.6 = 452 ₪
```

### Case 3 — Construction, monthly lodging, dense pattern

```
industry: construction, distance: 25km
lodging: monthly, visit_groups: [{nights:14, count:1}, {nights:1, count:6}]
total_nights=20, total_visits=7

January 2023 (23 work days): max(14, 23+7-20) = max(14, 10) = 14 travel days
February 2023 (20 work days): max(14, 20+7-20) = max(14, 7) = 14 travel days
```

### Case 4 — Formula: sparse lodging (old formula still correct)

```
weekly, visit_groups: [{nights:4, count:1}]
work_days=5: max(2, 5+1-4) = max(2, 2) = 2
```

### Case 5 — Formula: daily return visitors

```
weekly, visit_groups: [{nights:1, count:2}]
total_nights=2, total_visits=2
work_days=5: max(4, 5+2-2) = max(4, 5) = 5
```

### Case 6 — Single work day (BUG FIX)

```
weekly, visit_groups: [{nights:4, count:1}], cycle_weeks=1
work_days=1 → travel_days = 1 (not 2)
A single work day at employment start/end = departure only OR return only.
```

### Case 7 — cycle_weeks=2, full block

```
weekly, visit_groups: [{nights:10, count:1}], cycle_weeks=2
Block: week1 work_days=5, week2 work_days=5 → block_work_days=10
travel_days = max(2, 10+1-10) = 2
Placement: departure = first work day of week 1, return = last work day of week 2
(block ends before the 11th work day) → each week gets 1 travel day
```

### Case 8 — cycle_weeks=2, partial block at end

```
weekly, visit_groups: [{nights:10, count:1}], cycle_weeks=2
Last block contains only 1 week: work_days=5 → block_work_days=5
travel_days = max(2, 5+1-10) = max(2, -4) = 2
(Partial block still counts as a complete visit with departure + return)
```

### Case 9 — cycle_weeks=2, single work day in block

```
weekly, visit_groups: [{nights:10, count:1}], cycle_weeks=2
Block contains 1 week with work_days=1
travel_days = 1 (BUG FIX applies to blocks too)
```

### Case 10 — Week straddling a month (whole days, Step 5b)

```
weekly, visit_groups: [{nights:4, count:1}], cycle_weeks=1
Week Sun 29.01.2023 – Thu 02.02.2023, 5 work days
travel_days = max(2, 5+1-4) = 2
departure Sun 29.01 → January 1 day; return Thu 02.02 → February 1 day
(NOT 3/5 × 2 = 1.2 January and 0.8 February)
```

### Case 11 — Rate change inside a week

```
No lodging, construction <40km, Sun 31.01.2016 – Thu 04.02.2016 (rate change Mon 01.02.2016)
Sun at 26.40 + 4 × 22.60 = 116.80
Weekly lodging 1 × 4 nights: Sun 26.40 (January) + Thu 22.60 (February) = 49.00
```

## §Split Day

Halls order §60 (halls 2008: the extension order (signed 16.3.2008) to the general collective agreement 7014/2006 of 19.2.2006, gov.il BlobFolder extension-order-halls-2008; user decision 11.12.2026): a split work day gets the travel allowance twice. A split work day = a date with **two or more separate shifts** in the daily records (a break inside one shift is not a split). Implemented in `compute_travel(split_day_double=True)` for industries in `pipeline.SPLIT_DAY_TRAVEL_INDUSTRIES` (`halls`): the date's travel days from home are doubled (a day of leaving the site or returning to it is one way and is not doubled; under monthly lodging the days from home have no dates and are not doubled), `TravelData.split_days` = number of such dates (display). §61 (monthly pass instead) is the employer's option and not modeled.
