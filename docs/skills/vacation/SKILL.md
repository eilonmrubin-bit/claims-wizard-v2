---
name: vacation
description: |
  Israeli labor law annual vacation (חופשה שנתית) module for the Claims Wizard (אשף התביעות).
  Use this skill whenever working on vacation day calculation, partial year entitlement,
  daily salary averaging, or week-type-based table lookup.
  ALWAYS read this skill before touching any vacation-related code.
---

# חופשה שנתית — Israeli Labor Law

## CRITICAL WARNINGS

1. **Never invent legal rules.** This module computes vacation based only on the rules described here.
2. **Calendar year, not employment year.** Each calendar year (Jan 1 – Dec 31) is a separate vacation year. Seniority is counted in calendar years and never changes inside a year (§Seniority by Calendar Years, user 11.12.2026).
3. **Net days only for general industry.** The law tables show gross days — use the net (בפועל) column only.
4. **Week type is per week, not per year.** Within a mixed year (patterns change mid-year), split proportionally by number of weeks of each type.
5. **No waiting period.** Entitlement begins from day one of employment.
6. **Partial year → partial days, by the Annual Leave Law §3(ב)-(ג)** (user decision 17.12.2026). Relationship the whole calendar year: ≥ 200 work days = full days, fewer = work days ÷ 200. Only part of the year: ≥ 240 = full, fewer = work days ÷ 240. In a five-day week the thresholds are a sixth lower (§Five-Day Week). A part of a day is dropped (whole days, rounded down).
7. **Seniority basis differs by industry.** Construction: industry (ותק ענפי). All others, including cleaning, employer only. Cleaning: order 2014 §15 (Y.P. 6759) counts seniority "אצל המעסיק או במקום העבודה" (user decision 11.12.2026, replacing industry seniority).
8. **Construction age 55:** Split the year at the birthday — days before and after are computed with different tables.
9. **Daily salary = the wage on termination (§13 redemption, user decision 17.12.2026).** Every year's days are valued at the daily vacation pay due had the worker gone on vacation on his last day: monthly-paid → the daily salary of the last month (§10(ב)(1)); any other → the average daily salary of the last 3 months worked, weighted by work days (§10(ב)(2)).

---

## Conceptual Model

```
For each calendar year Y covered by employment:

  1. Determine seniority_years_at_year_start (see §Seniority Basis); a year in which the
     seniority is counted in calendar years, no split (§Seniority by Calendar Years)
  2. Determine week_type distribution for year Y (see §Week Type)
  3. Look up base_days per week type using seniority_years_at_year_start
     Construction only: if worker turns 55 during year Y → split year at birthday
     Under 18: at least 16 / 14 work days, until the 18th birthday (§Under 18)
  4. weighted_base_days = Σ (weight × base_days_for_type)
  5. threshold = 200 if the employment relationship lasted Jan 1 – Dec 31 (a break of up to 6 months inside = unpaid leave) else 240,
     × (6 − five_day_share) / 6 (§Five-Day Week)
     partial_fraction = 1 if actual_work_days ≥ threshold else actual_work_days / threshold
     (None = full year)
  6. entitled_days = weighted_base_days × partial_fraction, rounded DOWN to whole days when < 1 (`utils/whole_days`: a product that is exactly whole, e.g. 12 × 125 ÷ 166.67 = 9, keeps its last day)
  7. avg_daily_salary = termination daily salary (§Daily Salary), the same for every year
  8. year_value = entitled_days × avg_daily_salary
```

---

## §Seniority Basis

| Industry     | Seniority Source                       |
|--------------|----------------------------------------|
| general      | months at this employer only           |
| agriculture  | months at this employer only           |
| construction | total industry months (ותק ענפי)       |
| cleaning     | employer months (order 2014 §15, user decision 11.12.2026) |
| metal, garages | months at this employer (ותק במפעל / במוסך) |
| wood, wood_large, metal_large | months at this employer only         |
| gardening    | months at this employer only           |
| halls        | months at this employer only           |

**Year rank calculation:**
```
seniority_months_at_jan1 = relevant_months_worked_before_this_calendar_year
seniority_years = ceil(seniority_months_at_jan1 / 12) + 1   // §Seniority by Calendar Years
```

For the first calendar year of employment: seniority_months_at_jan1 = prior_seniority_months (for construction) or 0 (for all other industries). So seniority_years = ceil(prior/12) + 1.

For each subsequent year: add the months worked in all prior calendar years at this employer (general/agriculture) or total industry (construction/cleaning).

Gaps in employment: months not worked do not count toward seniority. Nor does a first or last month without a single pattern work day (employment from Saturday, 31.8).

**Break longer than 6 months** (user decision 10.12.2026, seniority/SKILL.md §Break Between Employment Periods): seniority at this employer resets to 0 at the start of the next period, so the two periods can have different seniority. General and agriculture (and the statutory floor in every industry) count `employer_seniority_cumulative`; in a calendar year that contains a reset, the part before the reset keeps the seniority at Jan 1 and the part from the reset on starts at employer seniority 1; the two parts are weighted by their actual work days. With no work in that year before the reset, the whole year starts at 1. The next year counts only the months from the reset on. Construction industry seniority is not reset.

### §Seniority by Calendar Years

**החלטת המשתמש (11.12.2026, לפי נבו; מחליפה את הפיצול ביום עליית הוותק מגרסה 0.19.1):** סעיף 1 לחוק חופשה שנתית מגדיר "שנת עבודה" כשנה שמתחילה ב-1 בינואר, וסעיף 3(א) מונה "השנה הראשונה", "השנה השישית". לכן:

- שנת הלוח שבה התחילה העבודה, גם אם חלקית, היא השנה הראשונה, וכל שנת לוח נוספת עם עבודה מוסיפה שנה. דוגמה (נבו): התחיל 1.6.2020 → 2025 היא השנה השישית, כולה.
- אין פיצול של שנה בגלל עליית ותק. כל השנה מקבלת את מספר הימים של מדרגה אחת.
- חישוב: `seniority_years = ceil(months_before_year / 12) + 1`, כשחודשי העבודה לפני השנה נספרים כרגיל (חודש שעבדו בו נספר פעם אחת, הפסקה לא נספרת). כך, בעבודה רצופה, כל שנת לוח מוסיפה בדיוק שנה אחת. בהפסקה (עד 6 חודשים, בלי איפוס) הוותק נצבר כמו ותק בכלל: חודשי ההפסקה לא נספרים, וחודשי העבודה שלפני ההפסקה ואחריה מצטרפים (החלטת המשתמש 12.12.2026: "כמו ותק בכללי"). לכן עובד עונתי צובר ותק לפי חודשי העבודה, ולא שנה לכל שנת לוח שעבד בה. אותו כלל לוותק אצל המעסיק ולוותק בענף (בנייה, כולל ותק קודם).
- פיצול נשאר רק באיפוס אחרי הפסקה של יותר מ-6 חודשים (§Seniority Basis): החלק שמהאיפוס מתחיל בשנה 1, ושנת הלוח הבאה היא שנה 2. החלקים משוקללים לפי ימי העבודה בפועל:
  `weighted_base_days = Σ (work_days_i / Σ work_days) × weighted_base_days_i`
- בניין: שנה עם איפוס וגם גיל 55 מתחלקת גם ביום גיל 55 (§Construction: Age 55 Split).
- SSOT: `VacationYearData.seniority_parts` (ריק כשאין איפוס בשנה), לכל חלק: `part_start`, `part_end`, `seniority_years`, `work_days`, `fraction` (= work_days_i / Σ work_days × partial_fraction), `weighted_base_days`, `entitled_days`. `seniority_years` של השנה = מספר שנת הלוח (לפני איפוס).
- נספח האקסל: שורה לכל חלק שמספר הימים שלו שונה; חלקים סמוכים עם אותו מספר ימים בשורה אחת ("1–2").

---

## §Week Type

Work days per week determine week type (user decision 10.12.2026, same rule as holiday pay):
- **6-day week:** more than 5 work days in the calendar week (Sunday–Saturday).
- **5-day week:** 5 work days or fewer.

Not "includes Friday": the rest day can be Friday or Sunday (a Sat–Thu worker works 6 days without Friday; a Mon–Fri worker works 5 days with Friday). Weekly patterns: the pattern's work days; cyclic/statistical patterns: the days actually worked that week. A week belongs to year Y when its Sunday falls in Y.

**Break weeks and cut weeks** (user decision 25.12.2026, "רובו ככולו"): a week wholly inside a break in the employment is not counted at all. A week cut by the start, a break or the end of the employment goes by most of the year's whole weeks (as many of each = 6-day); a year without a whole week: by the week's own work days. Whole weeks keep their own type, so a real change of pattern still splits the year. The break is the employment's: a pattern entered over it is cut to the employment first. The week in which the employment began is a week of the year even when its Sunday is before the first day (25.12.2026).

When patterns change mid-year, count weeks:
```
weeks_6day = count of weeks in year Y where the active pattern is 6-day
weeks_5day = count of weeks in year Y where the active pattern is 5-day
total_weeks = weeks_6day + weeks_5day
weight_6 = weeks_6day / total_weeks
weight_5 = weeks_5day / total_weeks
weighted_base_days = weight_6 × days_6day + weight_5 × days_5day
```

For agriculture, gardening, wood, wood_large and metal_large: single column (no week-type split), use `days_6day` value for both types.

---

## §Daily Salary

Annual Leave Law §13 (user decision 17.12.2026): redemption = the vacation pay that would have been paid had the worker gone on vacation on the day he stopped working. One value for all years (`avg_daily_salary` keeps its name):

```
last = last month with work days and salary_daily
if every PMR of `last` is monthly-paid:      // §10(ב)(1)
    termination_daily = weighted salary_daily of `last` (by work days)
else:                                         // §10(ב)(2): the quarter before
    termination_daily = Σ(salary_daily × work_days) / Σ(work_days) over the last 3 months worked
```

Not modelled: the law's quarter wage ÷ 90 calendar days (the app keeps its daily salary per work day).

---

## §Partial Year

A calendar year is **partial** if:
- Employment starts after Jan 1 (first year), OR
- Employment ends before Dec 31 (last year), OR
- A gap in employment exists within that year

```
threshold = 200 if the year is Jan 1 – Dec 31 inside the employment relationship (§3(ב)) else 240 (§3(ג))
partial_fraction = 1 if actual_work_days_in_year_Y ≥ threshold else actual_work_days_in_year_Y / threshold
entitled_days = floor(weighted_base_days × partial_fraction)     // "חלק של יום חופשה לא יובא במנין"
```
A full calendar year with fewer than 200 work days (e.g. 3 days a week) is now proportional too, and a calendar year wholly inside a break (0 work days) gives 0 days. `actual_work_days` = pattern work days in the year (a holiday that removed a pattern day counts). The results show "X ימי עבודה (מלוא החופשה מ-Y ימים)", Y = the year's threshold.

**A break inside the year** (25.12.2026, decided from the full texts by the user's rule that the statute decides): the test is whether the employment relationship existed all year (§3(ב)-(ג)). A break of up to 6 months is unpaid leave: the relationship goes on, 200, also when the break covers January 1 or December 31. A break of more than 6 months ended the relationship (seniority/SKILL.md §Break Between Employment Periods): 240 in every calendar year it touches, also when the worker was employed on both January 1 and December 31. Code: one group of `split_continuous` must cover the whole year.

**§Five-Day Week** (user decision 22.12.2026, after Nevo: ע"ע (ארצי) 44382-04-13 מנצור §21(ו), obiter): 200 and 240 were set for a six-day week. In a week of exactly five work days they are reduced by a sixth: 166⅔ and 200. A week of four days or fewer keeps 200 / 240 (the rulings differ; user: "רק ל-5 ימים"), and so does a six-day week.
```
five_day_share(Y) = the share of Y's whole weeks inside employment with exactly 5 work days (0–1); the week of 31.12 belongs to the year of its Sunday
full_year_threshold(Y) = (200 or 240) × (6 − five_day_share) / 6       // never rounded; display: 166.67
```
A year that changed its week is weighted by its weeks. The claim adds the sentence `vacation.partial_year.five_day` (no case law), the Excel notes add `vacation_five_day`.

**Year part shorter than a week** (user decision 10.12.2026): when the part of year Y inside employment contains no Sunday (e.g. employment ends Wed 03.01), the week it falls in sets the week type, so the worked days still get their share. The results show for every partial year "X ימי עבודה מתוך Y בשנה מלאה".

`full_year_work_days_in_year_Y` = total work days that would be worked if employed all year under the applicable pattern(s).

If multiple employment periods fall in one calendar year, sum their actual work days for the numerator. The denominator is always the full year's work days.

---

## §Construction: Age 55 Split

**Birthday convention:** The system stores only `birth_year`. Use **January 1 of (birth_year + 55)** as the age-55 turning point. This must be clearly labeled in the UI.

When age_55_date falls within calendar year Y:
```
days_A = (age_55_date - year_start).days      # before turning 55
days_B = (year_end - age_55_date).days + 1    # from birthday onward
total_days = days_A + days_B

base_days_under55 = lookup(construction, seniority_years, week_type)
base_days_55plus  = lookup(construction_55plus, seniority_years, week_type)
                    # construction_55plus only applies to seniority_years >= 11
                    # if seniority_years < 11, use same as under-55

weighted_base_days = (days_A/total_days) × base_days_under55
                   + (days_B/total_days) × base_days_55plus
```

---

## §Statutory Floor

**The law is a floor** (decided by the user, 08.12.2026). For every industry other than general, each year's base days per week type =
`max(industry_table(industry_seniority), general_table(seniority at this employer))`.

Why: the construction, cleaning and agriculture tables were written under the old law (14 calendar days in the first years = 12/10 work days). Amendment in force from 01.01.2017 raised years 1–5 to 16 calendar days = 14/12 work days. The industry orders were not updated, and חוק חופשה שנתית is protective (חוק מגן), so the higher value wins. Sources: https://protocol.co.il/number-vacation-days/ ; https://www.kolzchut.org.il/he/חופשה_שנתית_לעובדי_בניין_ושיפוצים

Examples (5-day week): construction years 1–2 → max(10, 12) = 12; cleaning seniority 3 → max(11, 12) = 12; agriculture years 1–3 in a 6-day week → max(12, 14) = 14. Higher industry values (e.g. cleaning 9+ → 23) stay.

---

## §Under 18

**נער עובד** (המשתמש אישר 24.12.2026, אחרי אימות בנבו): סעיף 27(א) לחוק עבודת הנוער, התשי"ג-1953: לגבי נער קוראים בסעיף 3(א) לחוק חופשה שנתית "18 יום" במקום "14 יום". נוסח הסעיף לא תוקן כשסעיף 3(א) עלה ל-16 ימים, והוא עדיין בתוקף.

- 18 ימים קלנדריים = **16 ימי עבודה** בשבוע של 6 ימים, **14** בשבוע של 5 ימים (אותו תרגום כמו שנה 6 בטבלת החוק).
- זו רצפה: `max(ימי הטבלה הענפית, ימי החוק לפי הוותק, 16 / 14)`, בכל הענפים. צו ענפי נמוך אינו גובר על החוק.
- חל עד יום ההולדת ה-18 ולא מעבר לו (סע"ש 37409-07-18 פלוני נ' ששון; ד"מ (חי') 16683/99 ח'לאילה). גם על מי שהועסק מתחת לגיל המותר (סעיף 40א).
- **השנה שבה מלאו 18:** לא נמצאה פסיקה על אופן החלוקה. מפצלים ביום ההולדת, כל חלק לפי ימי העבודה שבו (`seniority_parts`, כמו איפוס ותק). יום ההולדת: `utils/age.py: worker_birthday` (בלי תאריך מלא: 1 בינואר, ולכן אין פיצול).
- `youth_days` = הרצפה העלתה את ימי השנה; `turned_18` = יום הפיצול. כשהרצפה אינה מעלה דבר, אין סימון ואין פיצול.
- הסף לשנה חלקית (200 / 240) אינו משתנה.

---

## §Entitlement Tables

### General (חוק חופשה שנתית תשי"א — ערכי נטו בלבד)

Seniority = years at this employer.

| ותק (שנים) | 6 ימים/שבוע | 5 ימים/שבוע |
|------------|------------|------------|
| 1–5        | 14         | 12         |
| 6          | 16         | 14         |
| 7          | 18         | 15         |
| 8          | 19         | 16         |
| 9          | 20         | 17         |
| 10         | 21         | 18         |
| 11         | 22         | 19         |
| 12         | 23         | 20         |
| 13+        | 24         | 20         |

### Construction (בנייה — ותק ענפי)

| ותק ענפי (שנים) | 6 ימים | 5 ימים |
|----------------|--------|--------|
| 1–2            | 12     | 10     |
| 3              | 13     | 11     |
| 4              | 16     | 14     |
| 5              | 18     | 15     |
| 6–7            | 19     | 17     |
| 8              | 19     | 17     |
| 9+             | 26     | 23     |

**גיל 55+ ו-seniority 11+** (מחליף את שורת 9+ עבור עובדים שעברו גיל 55):

| ותק ענפי (שנים) | 6 ימים | 5 ימים |
|----------------|--------|--------|
| 11+            | 28     | 24     |

### Agriculture (חקלאות — ללא תלות בסוג שבוע)

Seniority = years at this employer.

| ותק (שנים) | ימי חופשה |
|------------|-----------|
| 1–3        | 12        |
| 4–6        | 16        |
| 7–9        | 20        |
| 10         | 24        |
| 11+        | 26        |

### Metal (מתכת, חשמל ואלקטרוניקה) and Garages (מוסכים) — seniority at this employer

Sources (user decisions 11.12.2026, official Yalkut HaPirsumim scans in project files new-industries/sources): metal 2004 Y.P. 5332 p.86 (CA 7032/2003); wood 1985 Y.P. 3292 p.1201 (≤20 workers CA 7137/85 = `wood`, default; >20 workers CA 7153/85 = `wood_large`); garages 1995 Y.P. 4364 p.1005 (CA 7064/93); agriculture 2001 Y.P. 4965 p.1759 (CA 7018/99, 7012/2000), whose scope includes "גננות נוי ומשתלות" = `gardening`.

Metal ch. 6 D, garages ch. 11, halls §36 (same table; garages' first year by days worked is covered by the statutory floor). Halls: halls 2008: the extension order (signed 16.3.2008) to the general collective agreement 7014/2006 of 19.2.2006, gov.il BlobFolder extension-order-halls-2008. Not implemented: halls §37–§38 (a year with fewer than 200 / 240 work days gives a proportional share); the statutory floor covers most such years.

| ותק (שנים) | 6 ימים | 5 ימים |
|------------|--------|--------|
| 1–2        | 12     | 10     |
| 3–4        | 13     | 11     |
| 5          | 14     | 12     |
| 6–8        | 19     | 17     |
| 9+         | 26     | 23     |

### Wood (עץ) — both orders, seniority at this employer, single column

≤20 workers §14 and >20 workers: 1–2: 12, 3–4: 13, 5: 14, 6–8: 19, 9+: 26.

### Gardening (גננות ונוי)

Same table as agriculture (agriculture order 2001 §24–25).

### Cleaning (נקיון — ותק אצל המעסיק, §15)

| ותק אצל המעסיק (שנים) | 6 ימים | 5 ימים |
|----------------|--------|--------|
| 1–2            | 12     | 10     |
| 3–4            | 13     | 11     |
| 5              | 15     | 13     |
| 6              | 20     | 18     |
| 7–8            | 21     | 19     |
| 9+             | 26     | 23     |

---

## §Limitation

Vacation uses **`limitation_type_id = "vacation"`**:
- Window start: `date(employment_end.year - 3, 1, 1)` — the three calendar years before the year employment ended, plus that year (user decision 11.12.2026; Annual Leave Law §§7, 31; ע"ע 547/06). Not the filing date.
- Freeze periods apply (same mechanism as general limitation), walking back from the end of employment
- **Late filing (§31):** if the claim was filed more than 3 years after the end of employment (freezes not counted: the cutoff = 3 years back from filing, walked back like the general window), nothing is claimable: the window starts the day after the last day of employment.
- A calendar year is claimable if: `vacation_window_start <= year_end`

See: `docs/skills/limitation/SKILL.md` §Vacation.

---

## §Used Days — ניכוי ימי חופשה שנוצלו (אופציונלי)

**ברירת המחדל: התביעה כוללת את כל ימי החופשה שהעובד זכאי להם** (החלטת המשתמש, 08.12.2026: תובעים הכל, ואם המעסיק מוכיח ניצול — מתפשרים אחר כך). הניכוי כבוי כברירת מחדל ומופעל רק ביוזמת המשתמש.

### כללים מאושרים (המשתמש אישר, 08.12.2026)

1. **ברירת מחדל:** אין ניכוי. תובעים את כל ימי החופשה.
2. **קלט:** מספר ימים כולל אחד לכל תקופת העבודה (לא לפי שנה). סומן בלי מספר = הסימון מתבטל בחישוב, עם הודעה (המשתמש, 22.12.2026).
3. **סדר ניכוי — ברירת מחדל "שנות התביעה בלבד":** מנכים רק מימים שבתוך חלון ההתיישנות, מהשנה הישנה לחדשה.
4. **סדר ניכוי חלופי — "כל השנים, מהישנה":** מנכים קודם מהשנים הישנות, גם אם התיישנו, ורק היתרה יורדת משנות התביעה.
5. **שנה שההתיישנות חוצה:** בחלופה "כל השנים, מהישנה" — קודם החלק שהתיישן, אחריו החלק שבתביעה. בברירת המחדל — רק החלק שבתביעה.
6. **תמחור:** כל יום מנוכה מתומחר בשכר היומי במועד סיום העבודה, כמו כל ימי החופשה (§Daily Salary).
7. **אין ערך שלילי:** אף שנה לא יורדת מתחת לאפס ימים.
8. **עודף:** ימים שהוזנו מעבר למה שאפשר לנכות לא מנוכים, ומוצגת אזהרה עם מספרם.
9. **נפרד מניכוי כספי:** הניכוי בימים נפרד מ"חופשה ששולמה" (סכום בש"ח) בהפרשות מעסיק; שניהם יכולים לחול.

### קלט

```
right_specific_inputs["vacation"] = {
  deduct_used_days: boolean        // ברירת מחדל false
  used_days_total: decimal         // סה"כ ימים שנוצלו בכל תקופת העבודה (מספר אחד)
  used_days_order: "claim_period_only" | "oldest_first"   // ברירת מחדל claim_period_only
}
```

### אלגוריתם (פאזה 3, אחרי שנקבע claimable_fraction לכל שנה)

כל שנה מחולקת לשני "סלים" לפי סדר הזמן:
```
barred_part    = entitled_days × (1 − claimable_fraction)   // החלק שהתיישן
claimable_part = entitled_days × claimable_fraction         // החלק שבתביעה
```
הימים שנוצלו "נצרכים" מהסלים לפי סדר כרונולוגי, מהשנה הישנה לחדשה:
- **`claim_period_only` (ברירת מחדל) — שנות התביעה בלבד:** רק סלי claimable_part. שנים שהתיישנו לא נוגעים בהן.
- **`oldest_first` — כל השנים, מהישנה:** כל הסלים, כולל החלק שהתיישן. בשנה מפוצלת — קודם החלק שהתיישן ואחריו החלק שבתביעה.

```
for year in years (ascending):
  if order == oldest_first: take min(remaining, barred_part)
  take min(remaining, claimable_part)
  used_days_applied = taken from both buckets
  used_days_value   = used_days_applied × avg_daily_salary
  net_days          = entitled_days − used_days_applied
  net_value         = net_days × avg_daily_salary
  claimable_days    = claimable_part − taken from claimable bucket
  claimable_value   = claimable_days × avg_daily_salary
used_days_unallocated = מה שנשאר (מוצג כאזהרה; לעולם לא ערך שלילי)
```

### השפעה על ההתיישנות והסיכום

```
per_right["vacation"].full_amount      = grand_total_net_value     // = grand_total_value כשהניכוי כבוי
per_right["vacation"].claimable_amount = Σ claimable_value
vacation.claimable_total_days          = Σ claimable_days
```

### תצוגה

- בטופס: בסעיף "הפרשות מעסיק", מתג "ניכוי ימי חופשה שנוצלו" + "?" ; כשמופעל — שדה ימים ובחירה "לנכות מ:" (שנות התביעה בלבד / כל השנים, מהישנה) עם "?".
- בדף התוצאות, בכרטיס החופשה: אותו פקד, עם כפתור "עדכן חישוב" שמעדכן את הקלט ומריץ את החישוב מחדש. עמודת "נוצלו" בטבלת השנים כשהניכוי פעיל.
- הניכוי בימים נפרד מ-`deductions_input["vacation"]` (סכום בש"ח ששולם) — שניהם יכולים לחול.

---

## §SSOT Schema

Add to `backend/app/ssot/`:

```python
@dataclass
class VacationWeekTypeSegment:
    """A segment within a calendar year with uniform week type."""
    segment_start: date | None = None
    segment_end: date | None = None
    week_type: str = ""               # "five_day" | "six_day"
    weeks_count: Decimal = Decimal("0")
    weight: Decimal = Decimal("0")    # weeks_count / total_weeks_in_year
    base_days: int = 0                # days per table for this week type
    weighted_days: Decimal = Decimal("0")  # weight × base_days


@dataclass
class VacationSeniorityPart:
    """Part of a calendar year with one seniority (§Seniority Change Within a Year)."""
    part_start: date | None = None
    part_end: date | None = None
    seniority_years: int = 0
    work_days: int = 0
    fraction: Decimal = Decimal("0")            # work_days / Σ work_days × partial_fraction
    weighted_base_days: Decimal = Decimal("0")  # full-year days at this seniority
    entitled_days: Decimal = Decimal("0")       # weighted_base_days × fraction


@dataclass
class VacationYearData:
    """Vacation data for a single calendar year."""
    year: int = 0
    year_start: date | None = None    # Jan 1 or employment start (partial)
    year_end: date | None = None      # Dec 31 or employment end (partial)
    is_partial: bool = False
    partial_fraction: Decimal | None = None   # None if full year
    work_days: int = 0                        # pattern work days in the year
    full_year_threshold: Decimal = Decimal("0")   # work days that give the whole entitlement (§Five-Day Week)
    five_day_share: Decimal = Decimal("0")    # share of the year's weeks with exactly 5 work days
    partial_description: str = ""     # e.g. "9 חודשים (אפריל–דצמבר)" for UI
    seniority_years: int = 0
    age_at_year_start: int | None = None      # construction only
    age_55_split: bool = False                # construction: turned 55 this year
    is_55_plus: bool = False                  # construction: the whole year computed with the 55+ table (55+ at year start, seniority >= 11)
    youth_days: bool = False  # under 18: the Youth Labour Law §27 gave more days this year (§Under 18)
    turned_18: date | None = None  # the day inside this year on which youth_days stop (split in seniority_parts)
    week_type_segments: list[VacationWeekTypeSegment] = field(default_factory=list)
    seniority_parts: list[VacationSeniorityPart] = field(default_factory=list)  # §Seniority Change Within a Year
    weighted_base_days: Decimal = Decimal("0")
    entitled_days: Decimal = Decimal("0")
    avg_daily_salary: Decimal = Decimal("0")
    year_value: Decimal = Decimal("0")
    claimable_fraction: Decimal | None = None # נקבע בפאזה 3 (התיישנות)
    # §Used Days — נכתב בפאזה 3 ע"י apply_used_days
    used_days_applied: Decimal = Decimal("0")
    used_days_value: Decimal = Decimal("0")
    net_days: Decimal = Decimal("0")
    net_value: Decimal = Decimal("0")
    claimable_days: Decimal = Decimal("0")
    claimable_value: Decimal = Decimal("0")


@dataclass
class VacationResult:
    """Annual vacation calculation result."""
    entitled: bool = True

    industry: str = ""
    seniority_basis: str = ""         # "employer" | "industry"

    years: list[VacationYearData] = field(default_factory=list)

    grand_total_days: Decimal = Decimal("0")
    grand_total_value: Decimal = Decimal("0")
    claimable_total_days: Decimal = Decimal("0")   # פאזה 3

    # §Used Days
    deduct_used_days: bool = False
    used_days_order: str = ""                      # "claim_period_only" | "oldest_first"
    used_days_input: Decimal = Decimal("0")
    grand_total_used_days: Decimal = Decimal("0")
    grand_total_used_value: Decimal = Decimal("0")
    used_days_unallocated: Decimal = Decimal("0")
    grand_total_net_days: Decimal = Decimal("0")
    grand_total_net_value: Decimal = Decimal("0")
```

Add to `RightsResults`:
```python
vacation: VacationResult | None = None
```

---

## §Static Data

The entitlement tables are embedded as constants in the module code (not CSV files — they are stable legal constants).

```python
# Format: (min_seniority_years, max_seniority_years_inclusive, days_6day, days_5day)
VACATION_DAYS_TABLES: dict[str, list[tuple[int, int, int, int]]] = {
    "general": [
        (1, 5, 14, 12), (6, 6, 16, 14), (7, 7, 18, 15),
        (8, 8, 19, 16), (9, 9, 20, 17), (10, 10, 21, 18),
        (11, 11, 22, 19), (12, 12, 23, 20), (13, 999, 24, 20),
    ],
    "construction": [
        (1, 2, 12, 10), (3, 3, 13, 11), (4, 4, 16, 14),
        (5, 5, 18, 15), (6, 7, 19, 17), (8, 8, 19, 17),
        (9, 999, 26, 23),
    ],
    "construction_55plus": [
        # Replaces "construction" rows for seniority >= 11 when worker is age 55+
        (11, 999, 28, 24),
    ],
    "agriculture": [
        (1, 3, 12, 12), (4, 6, 16, 16), (7, 9, 20, 20),
        (10, 10, 24, 24), (11, 999, 26, 26),
    ],
    "cleaning": [
        (1, 2, 12, 10), (3, 4, 13, 11), (5, 5, 15, 13),
        (6, 6, 20, 18), (7, 8, 21, 19), (9, 999, 26, 23),
    ],
    "metal":      [(1, 2, 12, 10), (3, 4, 13, 11), (5, 5, 14, 12), (6, 8, 19, 17), (9, 999, 26, 23)],
    "garages":    [(1, 2, 12, 10), (3, 4, 13, 11), (5, 5, 14, 12), (6, 8, 19, 17), (9, 999, 26, 23)],
    "wood":       [(1, 2, 12, 12), (3, 4, 13, 13), (5, 5, 14, 14), (6, 8, 19, 19), (9, 999, 26, 26)],
    "wood_large": [(1, 2, 12, 12), (3, 4, 13, 13), (5, 5, 14, 14), (6, 8, 19, 19), (9, 999, 26, 26)],
    # metal >20 workers: order 1979 §3 (CA 7052/78, Y.P. 2543 p. 1640), work days (user 20.12.2026)
    "metal_large": [(1, 2, 12, 12), (3, 4, 13, 13), (5, 5, 14, 14), (6, 8, 19, 19), (9, 999, 26, 26)],
    "gardening":  [(1, 3, 12, 12), (4, 6, 16, 16), (7, 9, 20, 20), (10, 10, 24, 24), (11, 999, 26, 26)],
    "halls":      [(1, 2, 12, 10), (3, 4, 13, 11), (5, 5, 14, 12), (6, 8, 19, 17), (9, 999, 26, 23)],
}
```

---

## §Pipeline Integration

### Phase 2 — add after recreation

```python
from .modules.vacation import compute_vacation

if ssot.input.employment_periods and ssot.period_month_records:
    vacation_result = compute_vacation(
        employment_periods=ssot.input.employment_periods,
        work_patterns=ssot.input.work_patterns,
        period_month_records=ssot.period_month_records,
        industry=ssot.input.industry,
        seniority_totals=ssot.seniority_totals,
        birth_year=ssot.input.personal_details.birth_year,
        right_toggles=ssot.input.right_toggles,
    )
    ssot.rights_results.vacation = vacation_result
```

Vacation has no dependencies on other rights. It can run in any order within Phase 2.

### Phase 3 — limitation

```python
from .modules.vacation import apply_used_days

if ssot.rights_results.vacation:
    vac = ssot.rights_results.vacation
    # 1. effective vacation window start (3 + current year, extended by freeze periods)
    # 2. claimable_fraction per year: 0 (before window) / 1 (inside) / proportional (split year)
    # 3. used-days deduction (§Used Days) — fills net_* / claimable_* and claimable_total_days
    apply_used_days(vac, used_days_total_or_None, used_days_order)

    full_amount = vac.grand_total_net_value
    claimable_amount = sum(y.claimable_value for y in vac.years)
    per_right_results["vacation"] = RightLimitationResult(
        limitation_type_id="vacation",
        full_amount=full_amount,
        claimable_amount=claimable_amount,
        excluded_amount=full_amount - claimable_amount,
        ...
    )
```

---

## §Frontend

### Right Toggle

Add `vacation` to the right_toggles input section (enabled by default).

### VacationBreakdown Component

Display in ResultsView after RecreationBreakdown:

**Header card stats:**
- סה"כ ימי חופשה
- סה"כ שווי (לפני התיישנות)
- סה"כ שווי (אחרי התיישנות)

**Per-year table — one row per calendar year:**

| שנה | חלקיות | ותק | בסיס ימים | ימים מזכים | שכר יומי ממוצע | שווי |
|-----|--------|-----|-----------|-----------|----------------|------|

- Partial years: show `Tag` with `"שנה חלקית"` + `partial_description` in a tooltip or sub-row
- Expandable row for years with mixed week type: show `VacationWeekTypeSegment` breakdown
- Expandable row for construction age-55 split years

---

## §Week In Which The Pattern Changes (24.12.2026)

Each day of the week follows the pattern active on that day. The week is not the union of the two
patterns (a change from Sun-Thu to Mon-Fri in mid-week is not a six-day week). A day before or after
the employment follows the week's own pattern. Code: `vacation_weeks.py`.

## §Test Cases

### Case 1 — General, 5-day, 3 full years, limitation cuts year 1
- Employment: 2021-01-01 – 2023-12-31, prior=0, salary 10,000₪/month, filing 2025-01-01
- Vacation window: from 2020-01-01 (three years + the current one, counted back from the end of the employment; §Limitation)
- Expected:
  - Year 2021: seniority=1, base=12 days (5-day), full year → claimable
  - Year 2022: seniority=2, base=12 days → claimable
  - Year 2023: seniority=3, base=12 days → claimable

### Case 2 — Cleaning, partial first/last year, employer seniority (prior industry seniority ignored)
- Employment: 2021-04-01 – 2023-09-30, prior=12m (1y, not counted), 5-day, salary 40₪/h
- Year 2021 (9 months Apr–Dec): seniority 1 → max(cleaning 10, law 12) = 12 days × 9/12 = 9 days
- Year 2022 (12 months): seniority 2 (the second calendar year, §Seniority Basis) → max(10, 12) = 12 days × 1.0 = 12 days
- Year 2023 (9 months Jan–Sep): seniority 3 (the third calendar year) → max(10, 12) = 12 days × 9/12 = 9 days

### Case 3 — Construction, mixed week, age 55 in year 10
- Employment: 2015-01-01 – 2024-12-31, prior=24m (2y), birth_year=1969
- Age 55 turns on 2024-01-01 (Jan 1, 1969+55)
- Year 2024: seniority=floor((24+108)/12)+1 = floor(132/12)+1 = 11+1 = 12 years
  Wait: seniority at Jan 1 2024 = prior(24m) + months at defendant 2015-2023(108m) = 132m = 11 years → seniority_years = 12
  Age 55 on Jan 1 2024 → full year at 55+ → base = 28 (6-day) or 24 (5-day)

---

## §Anti-Patterns (DO NOT DO)

1. **DO NOT** use gross days for general industry. Net only.
2. **DO NOT** use employment anniversary year — always calendar year.
3. **DO NOT** apply industry seniority for general/agriculture.
4. **DO NOT** apply employer-only seniority for construction, nor industry seniority for cleaning.
5. **DO NOT** assume avg_daily_salary = monthly/22 — compute from actual days.
6. **DO NOT** use months for partial_fraction — use actual work days.
7. **DO NOT** deduct used days unless the user turned it on. Default = claim every entitled day.
8. **DO NOT** let used days push any year below zero or move into another year's value at a different salary — each deducted day is valued at the daily salary of the year it was deducted from.
