---
name: recreation
description: |
  Israeli labor law recreation pay (דמי הבראה) module for the Claims Wizard (אשף התביעות).
  Use this skill whenever working on recreation pay calculation, entitlement per employment year,
  waiting period logic, or industry-specific recreation tables.
  ALWAYS read this skill before touching any recreation-related code.
---

# דמי הבראה — Israeli Labor Law

## CRITICAL WARNINGS

1. **Never invent legal rules.** This module computes recreation based only on the rules described here.
2. **Calculation is per employment year, not per calendar year.** Each 12-month period from employment start is a separate "employment year".
3. **Waiting period of 1 full year — per industry toggle.** If the industry has a waiting period and total employment < 1 year → zero entitlement. After completing 1 year, the employee becomes entitled retroactively for year 1 as well. Cleaning has no waiting period (see §Industry Toggles).
4. **Industry tables differ.** Never mix up tables between industries.
5. **Partial last year entitles to a partial amount.** Prorated by the fraction of the year completed.
6. **Job scope is applied per employment year.** Average job scope for that year, not overall average.

---

## Conceptual Model

```
For each employment year Y (Y=1, 2, 3, ...):
  seniority = floor(industry_seniority_at_employment_start) + Y   // the year being completed: year 1 → row 1
  days      = table_lookup(industry, seniority)
  scope     = average_job_scope_during_year_Y
  fraction  = 1.0 (full year) or partial_fraction (last year, or a year that spans an employment gap)
  day_value = days-weighted average of the day values in effect during year Y
  entitled  = days × scope × fraction × day_value

grand_total_days  = Σ (days × scope × fraction)
grand_total_value = Σ entitled
```

---

## Industry Toggles — `settings.json → recreation_config`

Decided by the user (08.12.2026). Each industry has two switches, so a future industry is a settings change, not a code change:

| industry | `waiting_period` | `seniority_basis` |
|---|---|---|
| general | true | employer |
| construction | true | industry |
| agriculture, gardening | **false** (from month 7, see below) | employer |
| metal, wood, wood_large, garages, halls | true | employer |
| cleaning | **false** | employer |

- `waiting_period=false` → Step 1 is skipped; any whole months worked entitle a partial year.
- `seniority_basis=industry` → prior industry seniority counts toward the table row (Step 3). `employer` → prior seniority is ignored (`seniority_at_start = 0`): only industries entitled to industry seniority get it.
- Unknown industry → the `general` entry.
- Output: `recreation.seniority_basis`.

### Agriculture / gardening: temporary worker (order 2001 §32(ד), user decision 17.12.2026)
Settings `temp_months: 6`, `temp_pay_rate: 0.03`. The first 6 months are temporary work: instead of recreation days the worker gets **3% of the regular monthly wage** (full-time monthly salary × job scope, like the holidays' 2% temporary pay) for every month that starts before the first permanent day, also in an employment of less than a month (user decision 25.12.2026). From month 7 the worker is permanent with **no waiting year**: the first employment year loses its first 6 months (whole months − 6, partial year starting at month 7; nothing if ≤ 6 months). **Breaks** follow the definition in seniority/SKILL.md §Break Between Employment Periods (user decision 25.12.2026): the 6 months are employed time, so a break of up to 6 months is not counted in them, and after a break longer than 6 months the worker is temporary again for 6 months. Every worked month gives either the 3% or recreation days. Output: `RecreationResult.temp_periods` [[first day, first permanent day] per continuous employment], `temp_pay_months` [{month, monthly_wage, rate, amount}], `temp_pay_total` (inside `grand_total_value`). Limitation: monthly, like the holidays' temporary pay.

### Fired after 11 months (user decision 17.12.2026, per-case toggle)
When `termination_reason = fired` and the employment lasted 11 months or more but less than a year, the waiting year of the last continuous employment is waived (Severance Pay Law §3 presumption; ע"ע 122/03 וקסמן allowed recreation where the dismissal prevented completing the year; regional rulings differ). Toggle `right_specific_inputs.near_year_dismissal.recreation` (default **true**; UI switch "הבראה לשנה הראשונה", shown only in that situation). **The year is a whole year** (user decision 25.12.2026, replaces the partial year by whole months): fraction 1.0, days × average scope, day values weighted by the days actually employed. It is compensation for the year that the dismissal without notice in kind prevented (וקסמן, majority §7; the first year only, also when the notice was paid in money), so it applies when the worker got no notice in kind: `claim_document.no_prior_notice` is not `false`, the default. With notice in kind (`false`) the year stays partial by whole months. Notice does not extend employment: `year_end` stays the last day worked. Later years, and industries without a waiting period, are not affected. Measured on the last continuous employment only (an earlier employment before a break of more than 6 months does not count, a shorter break counts for nothing): employed days ÷ 30 ≥ 11, and fewer days than the whole calendar year that starts on its first day, so there is no gap between this rule and a complete year (`utils/employment_breaks.is_near_year`, and the same rule in `conditionFields.ts`). Output: `RecreationResult.near_year_presumption`. The Excel cites וקסמן in one line when the whole year is claimed; the claim cites no case law.

---

## Step 1 — Waiting Period (only when `waiting_period=true`)

- If total employment duration < 1 complete year → `entitled = False`, result = 0.
  Duration = **one full year of employed time** within a continuous employment (not a fixed 365 days: 01.01–30.12 of a leap year is not a full year). A break counts for nothing (user decision 10.12.2026): 6 + 3 months over a 15-month span → not entitled. After a break longer than 6 months the waiting year starts again (§Step 2, Breaks); a continuous employment that does not complete it gets nothing, while earlier employments keep their years.
- If total employment duration ≥ 1 year → `entitled = True`.
  - All employment years (including year 1) are included in the calculation.
  - Year 1 entitlement is NOT forfeited — it accrues retroactively from day 1 of employment.

---

## Step 2 — Employment Years

Define employment years from the **employment start date**:
- Year 1: [start, start + 1 year)
- Year 2: [start + 1 year, start + 2 years)
- ...
- Year N: [start + (N−1) years, min(end, start + N years))

The last year may be partial (fraction < 1.0).

`partial_fraction = whole_months_in_partial_year / 12`

The employment end date is the last day worked (inclusive): 01.01–30.06 = 6 whole months.

"Whole months" = same definition as in the seniority module: a month counts only if fully completed from the day-of-month of employment start. See seniority skill for exact month-counting logic.

**Breaks between employment periods** (user decisions 10.12.2026, replace the 08.12.2026 rule of a partial year that spans a gap):

1. **A break counts for nothing.** Years are measured in employed time: the break days are removed, so the anniversary moves forward by the length of the break. Year 1 of 01–06.2023 + 2024 = 181 employed days of 2023 + 184 of 2024 (to 02.07.2024); year 2 = 03.07–31.12.2024 = 6 whole months. Whole months of a partial year are counted on the employed-time calendar.
2. **A break longer than 6 months** (seniority/SKILL.md §Break Between Employment Periods) starts a **new continuous employment**: seniority at this employer resets, so the waiting year (Step 1) must be completed again and the table row restarts at 1 (`seniority_basis = employer`). The earlier employment keeps the years it earned. With `seniority_basis = industry`, the row continues: industry seniority is never reset (prior + whole months of the earlier employments, not the break).
3. A break of up to 6 months does not reset: the years simply continue after it (rule 1).

Each year's `year_start` / `year_end` are its real first and last employed dates. Job scope (Step 5) and the day-value split (Step 6) use the employed days of that range.

---

## Step 3 — Seniority per Year

For employment year Y:
- `seniority_for_year_Y = floor(industry_seniority_at_employment_start) + Y` when `seniority_basis=industry`
- `seniority_for_year_Y = Y` when `seniority_basis=employer`

The table row is the year being completed (decided by the user, 08.12.2026): with no prior seniority, year 1 → row 1 (5 days, general), years 2–3 → 6 days, year 4 → 7 days.

Industry seniority at employment start = `SSOT.seniority_result.total_seniority_years` (from the seniority module, resolved at employment start date).

**Note:** The seniority is always an integer (floored), including for the partial last year.

---

## Step 4 — Table Lookup

Look up `recreation_days.csv` by `industry` + `seniority_years`.

Returns `days_per_year` = the base day entitlement for a full year at full scope.

If `industry` not found in the table → fall back to `general`.

---

## Step 5 — Scope

For each employment year Y:
- Compute `avg_scope_year_Y` = weighted average of `job_scope_pct` across all `period_month_records` that fall within year Y.
- If year Y spans multiple employment periods (gap case) → compute scope only over days where actually employed.
- **Only whole months count** (user decision 10.12.2026): a month in which the worker was not employed every day (first/last partial month, a month cut by a break) has a diluted month scope and is left out of the average. If the year has no whole month, its months with employment are used, each month's scope ÷ the part of the month in which the worker was employed, up to 100% (user decision 25.12.2026: always by the actual scope of work; never a full scope by default, and never the diluted one).

Source: `SSOT.aggregated_results.period_month_records[].job_scope_pct`

---

## Step 6 — Day Value

For each employment year Y:
- **החלטת המשתמש (09.12.2026): ערך יום שמשתנה באמצע שנת העבודה נותן לשנה ערך יחסי.** השנה מתחלקת לפי ימים בין הערכים שבתוקף בה: חצי שנה בערך הראשון וחצי בערך השני, באופן יחסי.
- הפסקה בעבודה (חל"ת) לא נספרת בחלוקה: המשקל של כל קטע הוא ימי ההעסקה בו ÷ ימי ההעסקה בשנה (החלטת המשתמש 09.12.2026).
- `day_value_Y` = Σ over the value segments of year Y of (employed days in segment ÷ employed days in year) × `recreation_day_value.csv[industry, segment start]`. A year with a single value in effect uses that value.

The CSV must be restructured to include `industry` as a dimension (see Static Data section).

---

## Step 7 — Per-Year Calculation

```python
for year Y:
  base_days   = get_recreation_days(industry, seniority_at_start_of_Y)
  fraction    = 1.0 if full year else partial_fraction
  scope       = avg_scope_year_Y
  day_value   = Σ segment_days / year_days × get_recreation_day_value(industry, segment_start)
  year_days   = base_days * fraction * scope       # decimal, no rounding
  year_value  = year_days * day_value              # decimal, no rounding
```

---

## Step 8 — Totals

```python
grand_total_days  = Σ year_days      # sum of all employment years
grand_total_value = Σ year_value     # sum of all employment years
```

Round to 2 decimal places only in final display.

---

## Payment Date (limitation, user decision 25.12.2026)

Each year's `payment_due` = the last day its recreation was to be paid on. Limitation (limitation/SKILL.md §Filtering Results) goes by it alone: due inside the window, the year is claimed whole; due before it, the year is time-barred. Source: ע"ע 36041-10-21 דינמיקה נ' מסודה, paras 14–18 (the year 9.2010–8.2011, due in the summer of 2011, claimed whole in a claim of May 2018).

1. The end of the payment season that **began inside the work year**. Season: `recreation_config.payment_months`, June–September by default (construction §40: with the wages of July–September, the same end); halls §45: August. Every full year without a break holds exactly one; with two, the later.
2. The year that completes the waiting period: not before its last day.
3. The last year of an employment: not after the employment's last day; a year with no season in it, its last day.
4. Cleaning, a worker paid by the hour at the end of the year (`hourly_paid_monthly`, order §11(ה)): `payment_due = null`, paid with every wage, so the months go one by one. A monthly or daily cleaning worker: rules 1–3.

Which summer belongs to a work year that starts in the middle of a calendar year is not decided in general by the ruling; rule 1 (the summer inside the year) is the reading of its facts.

**A work year with two seasons** (a break of up to 6 months lengthens the year): the end of the **second** one (user decision 26.12.2026; the ruling does not deal with it). Until then the year was not completed. Example: work from 5.2018, a break 9.2018–1.2019, the year ended in 9.2019 → due at the end of 9.2019, not of 9.2018.

---

## Industry Tables

### ענף כללי — `general`

| ותק (שנים שלמות) | ימים לשנה |
|-------------------|-----------|
| 1                 | 5         |
| 2–3               | 6         |
| 4–10              | 7         |
| 11–15             | 8         |
| 16–19             | 9         |
| 20+               | 10        |

### ענף בניין — `construction`

| ותק (שנים שלמות) | ימים לשנה |
|-------------------|-----------|
| 1–2               | 6         |
| 3–4               | 8         |
| 5–10              | 9         |
| 11–15             | 10        |
| 16–19             | 11        |
| 20+               | 12        |

### ענפים חדשים (11.12.2026) — `metal`, `garages`, `wood`, `wood_large`, `gardening`

Sources (user decisions 11.12.2026, official Yalkut HaPirsumim scans in project files new-industries/sources): metal 2004 Y.P. 5332 p.86 (CA 7032/2003); wood 1985 Y.P. 3292 p.1201 (≤20 workers CA 7137/85 = `wood`, default; >20 workers CA 7153/85 = `wood_large`); garages 1995 Y.P. 4364 p.1005 (CA 7064/93); agriculture 2001 Y.P. 4965 p.1759 (CA 7018/99, 7012/2000), whose scope includes "גננות נוי ומשתלות" = `gardening`.

**רצפה:** צו ההרחבה הכללי בדבר השתתפות בהוצאות הבראה חל על כל העובדים במשק, ולכן מספר הימים בכל שנה = הגבוה מבין טבלת הענף לטבלה הכללית (ותק אצל המעסיק). הטבלאות ב-CSV כבר כוללות את הרצפה:

| ענף | טבלת הצו | ב-CSV (אחרי רצפה) |
|---|---|---|
| metal (פרק ו' ה') | 1: 5, 2–3: 6, 4–8: 7, 9–10: 8, 11: 9, 12+: 10 | זהה |
| garages (פרק 12) | 1–2: 5, 3: 6, 4–8: 7, 9–10: 8, 11: 9, 12+: 10 | 1: 5, 2–3: 6, ואילך זהה |
| wood ≤20 (סעיף 15) | 1–5: 7, 6: 8, 7+: 9 | 1–5: 7, 6: 8, 7–19: 9, 20+: 10 |
| wood_large | 1–3: 5, 4–10: 7, 11–15: 8, 16–19: 9, 20+: 10 | = general |
| gardening | = agriculture | = agriculture |
| metal_large (סעיף 18) | 1–2: 5, 3–5: 6, 6–8: 7, 9–10: 8, 11: 9, 12+: 10 | 1: 5, 2–3: 6, 4–8: 7, ואילך זהה (החלטת המשתמש 22.12.2026) |
| halls (§42) | 1: 5, 2–5: 7, 6+: 10 | זהה (גבוה מהכללי בכל שנה) |

אולמות: halls 2008: the extension order (signed 16.3.2008) to the general collective agreement 7014/2006 of 19.2.2006, gov.il BlobFolder extension-order-halls-2008. §43: ערך היום לפי צו ההרחבה הכללי בדבר הבראה (כמו general). הוראות שאינן מחושבות: §45 מועד התשלום.

ערך יום ההבראה: ערך המגזר הפרטי (כמו general).

### ענף חקלאות — `agriculture`

| ותק (שנים שלמות) | ימים לשנה |
|-------------------|-----------|
| 1–7               | 7         |
| 8                 | 8         |
| 9                 | 9         |
| 10–14             | 10        |
| 15+               | 16        |

מהשנה ה-15: סעיף 32(א) לצו מפנה להסכם הקיבוצי לעובדים בדירוג חודשי מינהלי, ולפי סעיף 37 שם 16 ימים (נבו 17.12.2026; החלטת המשתמש 17.12.2026). חל גם על גננות (`gardening`).

### ענף מתכת, מעל 20 עובדים — `metal_large`

הסכם ענפי 1973 סעיף 18, כפי שהורחב (צו 1979, הסכם 7052/78, י"פ 2543, עמ' 1640); ערך היום לפי ההסדר הכללי במגזר הפרטי (החלטת המשתמש 20.12.2026, נבו). הטבלה כאן כבר כוללת את הרצפה (החלטת המשתמש 22.12.2026).

| ותק (שנים שלמות) | ימים לשנה |
|-------------------|-----------|
| 1                 | 5         |
| 2–3               | 6         |
| 4–8               | 7         |
| 9–10              | 8         |
| 11                | 9         |
| 12+               | 10        |

### ענף ניקיון — `cleaning`

| ותק (שנים שלמות) | ימים לשנה |
|-------------------|-----------|
| 1–3               | 7         |
| 4–10              | 9         |
| 11–15             | 10        |
| 16–19             | 11        |
| 20–24             | 12        |
| 25+               | 13        |

---

## SSOT Output Schema

Add to `SSOT.rights_results`:

```
recreation: {
  entitled: boolean                      // האם עמד בתקופת המתנה (שנה)
  not_entitled_reason: string?           // אם entitled=False, הסיבה

  industry: string                       // "general" | "construction" | "agriculture" | "cleaning" | "metal" | "wood" | "wood_large" | "garages" | "gardening" | "halls"
  seniority_basis: string                // "industry" | "employer" (from recreation_config)
  industry_fallback_used: boolean        // true = the industry has no table, the general table was used

  years: List<{
    year_number: integer                 // 1, 2, 3, ...
    year_start: date
    year_end: date
    is_partial: boolean
    partial_fraction: decimal?           // 0 < x < 1, null אם full year (גם שנה ראשונה מלאה של מי שפוטר אחרי 11 חודשים). = whole_months / 12
    seniority_years: integer             // הותק בתחילת שנה זו
    base_days: decimal                   // ימי הבראה לפי טבלה (מספר שלם)
    avg_scope: decimal                   // אחוז משרה ממוצע
    segments: List<{segment_start, segment_end, day_value, day_value_effective_date, weight, segment_value}>
                                         // day_value_effective_date = the date the value took effect in recreation_day_value.csv  // ערכי יום בשנה, משוקללים לפי ימים
    entitled_days: decimal               // base_days × partial_fraction × avg_scope
    entitled_value: decimal              // Σ entitled_days × segment weight × segment day_value
    payment_due: date?                   // §Payment Date. null = paid by the month
  }>

  grand_total_days: decimal              // סה"כ ימים (לא מעוגל)
  grand_total_value: decimal             // סה"כ שווי (₪, מעוגל בתצוגה בלבד)
}
```

---

## Static Data — Required Updates

### 1. `recreation_days.csv` — תיקונים נדרשים

הטבלה הקיימת שגויה בשני מקומות:

**בניין — שגוי בקובץ הנוכחי:**
```
# שורות לא נכונות (צריך להסיר):
construction,1,3,6
construction,4,10,8
construction,20,24,11
construction,25,999,12

# שורות נכונות (צריך להוסיף):
construction,1,2,6
construction,3,4,8
construction,5,10,9
construction,11,15,10
construction,16,19,11
construction,20,999,12
```

**חקלאות — חסרה לחלוטין (צריך להוסיף):**
```
agriculture,1,7,7
agriculture,8,8,8
agriculture,9,9,9
agriculture,10,14,10
agriculture,15,999,16
```

### 2. `recreation_day_value.csv` — נדרש שינוי סכמה

הקובץ הנוכחי לא כולל ממד ענף — יש לשנות את הסכמה:

```csv
industry,effective_date,value
general,1990-01-01,378.00
general,2023-07-01,418.00
general,2026-07-01,451.50
construction,...,...
agriculture,...,...
cleaning,...,...
```

**תוכן מלא נכון של הקובץ:**

```csv
industry,effective_date,value
general,2018-07-01,378.00
general,2023-07-01,418.00
general,2026-07-01,451.50
construction,2018-07-01,378.00
construction,2023-07-01,418.00
construction,2026-07-01,451.50
agriculture,2018-07-01,378.00
agriculture,2023-07-01,418.00
agriculture,2026-07-01,451.50
cleaning,1990-01-01,423.00
cleaning,2014-07-01,428.06
cleaning,2015-07-01,423.72
cleaning,2016-07-01,423.00
cleaning,2017-07-01,424.59
cleaning,2018-07-01,425.44
cleaning,2019-07-01,430.55
cleaning,2020-07-01,430.98
cleaning,2021-07-01,430.98
cleaning,2022-07-01,446.07
cleaning,2023-07-01,469.19
cleaning,2024-07-01,481.06
cleaning,2025-07-01,481.06
cleaning,2026-07-01,507.34
```

הערות:
- כללי, בניין, חקלאות — ערך זהה בכל תקופה.
- 451.50₪: הסכם קיבוצי כללי מ-22.6.2026 + צו הרחבה (2026). מקור: https://www.chamber.org.il/serviceslobby/legal/1856/163015/
- ניקיון — צו ההרחבה בענף הניקיון 2014, סעיף 11(ב): "החל מיום 1.7.2014 ומדי שנה, המחיר ליום הבראה יעמוד על 423 ₪, והוא יעודכן על פי שיעור השינוי בין מדד חודש אפריל של השנה בה משולמים דמי ההבראה לבין מדד חודש אפריל 2013". הערכים מחושבים במחשבון ההצמדה של הלמ"ס (423 ₪, אפריל 2013 → אפריל של השנה), בתוקף מ-1.7 של כל שנה, ולא פחות מ-423 ₪ (2016). 2025 = ערך 2024 (חוק הקפאה והפחתה של דמי הבראה בשנת 2025, סעיף 2). החלטת המשתמש 17.12.2026 (מחליפה את 451.50 מ-9.12; פסיקה אזורית שפסקה 423/432 בלי הצמדה לא אומצה).
- Lookup: לפי `industry` + `effective_date ≤` תחילת כל קטע בשנה; שנה שערך היום השתנה בה מתחלקת יחסית לפי ימים.

---

## Input Requirements

המודול קורא מ-SSOT:
- `SSOT.input.employment_periods` — תאריכי העסקה
- `SSOT.seniority_result.total_seniority_years` — ותק ענפי כולל
- `SSOT.aggregated_results.period_month_records[].job_scope_pct` — היקף משרה חודשי
- `SSOT.input.industry` — ענף העובד (כבר קיים ב-SSOT)
- `data/recreation_days.csv`
- `data/recreation_day_value.csv`

---

## הערת סדר pipeline

מודול זה חייב לרוץ **לפני** `compute_severance` בפאזה 2.
ענף ניקיון: פיצויי פיטורין צורכים את `rights_results.recreation.years[].entitled_value`
לחישוב רכיב ההבראה בפיצויים. ראה: docs/skills/severance/SKILL.md §Cleaning Additions.

---

## הפחתת דמי הבראה 2024–2025 — לא ממודלת (החלטה מכוונת)

בשנים 2024 ו-2025 הופחת בחוק יום הבראה אחד לעובדי המגזר הפרטי, והסכום הועבר למדינה. המשתמש החליט (08.12.2026) שלא לממש את ההפחתה: ההפרש קטן (כ-300₪) ביחס לתביעה. המודול מחשב את מלוא הימים.

---

## Anti-Patterns

1. **לא מחשבים לפי שנה קלנדרית.** תמיד לפי שנת עסקה (12 חודשים מתאריך תחילת העסקה).
2. **לא מחשבים ותק בשנים עשרוניות לצורך lookup.** הותק לטבלה הוא תמיד מספר שלם (floor).
3. **לא מחשבים שנה חלקית בימים.** שנה חלקית = חודשים שלמים / 12 (ברזולוציה חודשית, כמו ותק).
4. **לא משתמשים בערך יום אחד לכל החישוב.** כל שנת עסקה מקבלת ערך משלה, ושנה שערך היום השתנה בה מתחלקת באופן יחסי לפי ימים.
5. **לא מניחים ענף ברירת מחדל בשקט.** אם הענף לא בטבלה — נופלים ל-general ומתעדים זאת.
6. **לא מעגלים בשלבי ביניים.** עיגול רק בתצוגה הסופית.

---

## Test Cases

### מקרה 1 — ותיק אחד מלא, ענף כללי, 3 שנים

```
employment: 01.01.2021 – 01.01.2024 (3 שנים מלאות)
industry: general
seniority at start: 0
scope: 1.0 כל התקופה
day_value: 418.00

year 1: seniority=1 → days=5, fraction=1.0, scope=1.0 → 5 ימים
year 2: seniority=2 → days=6, fraction=1.0, scope=1.0 → 6 ימים
year 3: seniority=3 → days=6, fraction=1.0, scope=1.0 → 6 ימים

grand_total_days  = 17.0
grand_total_value = 17.0 × 418 = 7,106.00 ₪
```

### מקרה 2 — פחות משנה → לא זכאי

```
employment: 01.01.2024 – 01.06.2024 (5 חודשים)
entitled = False
grand_total_days  = 0
grand_total_value = 0
```

### מקרה 3 — שנה וחצי (שנה ראשונה מלאה + 6 חודשים)

```
employment: 01.01.2023 – 01.07.2024 (18 חודשים)
industry: general
seniority at start: 0
scope: 1.0
day_value: 418.00

year 1: seniority=1 → days=5, fraction=1.0, scope=1.0 → 5 ימים
year 2: seniority=2 → days=6, fraction=6/12=0.5, scope=1.0 → 3 ימים

grand_total_days  = 8.0
grand_total_value = 8.0 × 418 = 3,344.00 ₪
```

### מקרה 4 — ותק ענפי קיים, ענף בניין

```
employment: 01.01.2022 – 01.01.2024 (2 שנים)
industry: construction
seniority at start: 5 (5 שנות ותק ענפי לפני תחילת עסקה)
scope: 0.5

year 1: seniority=5+1=6 → days=9 (6 נמצא בטווח 5–10), fraction=1.0, scope=0.5 → 4.5 ימים
year 2: seniority=5+2=7 → days=9, fraction=1.0, scope=0.5 → 4.5 ימים

grand_total_days  = 9.0
grand_total_value = 9.0 × 418 = 3,762.00 ₪
```

### מקרה 4א — ניקיון, ללא שנת המתנה

```
employment: 01.01.2024 – 30.06.2024 (6 חודשים)
industry: cleaning (waiting_period=false, seniority_basis=employer)
year 1: seniority=1 → days=7, fraction=6/12 → 3.5 ימים
```

### מקרה 5 — אנטי-פטרן: בדיוק שנה אחת (גבול תקופת המתנה)

```
employment: 01.01.2023 – 01.01.2024 (365 ימים מלאים — שנה אחת בדיוק)
entitled = True  (השלים שנה, לא פחות)

year 1: שנה מלאה → fraction = 1.0
```
