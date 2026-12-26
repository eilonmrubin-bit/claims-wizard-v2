---
name: holidays
description: |
  Israeli labor law holiday pay (דמי חגים) module for the Claims Wizard (אשף התביעות).
  Use this skill whenever working on holiday pay calculation, Hebrew calendar date
  resolution, or holiday eligibility logic.
  ALWAYS read this skill before touching any holiday-related code.
---

# דמי חגים — Israeli Labor Law

## CRITICAL WARNINGS

1. **Never invent eligibility rules.** This module computes holiday pay entitlement based on the rules described here. Do not add conditions or exceptions not specified.
2. **Hebrew calendar static data is required.** The system must have a pre-computed file mapping Hebrew-date holidays to Gregorian calendar dates for every year from 1948 to 2148.
3. **Legally, the holiday is the Gregorian calendar day, not the eve.** Hebrew holidays start at sunset the day before, but for labor law purposes the holiday is the calendar day itself.
4. **Holiday pay is a monetary claim, not attendance tracking.** We calculate how many holiday days the worker was entitled to but did not receive pay for. The value of each day = one work day's pay (from SSOT).
5. **Seniority prerequisite is a ONE-TIME gate, not per-year.** The 3-month seniority requirement is checked once. After it is met, it never needs to be checked again. Only exception: a break of more than 6 months resets seniority at this employer, and the gate applies again to the new period (§Break longer than 6 months). There is NO retroactive entitlement for holidays that fell before the eligibility date.

---

## Conceptual Model

```
┌─────────────────────────────────┐
│  Hebrew Calendar Sub-Module     │
│  Maps each holiday to its       │
│  Gregorian date per year        │
│  (1948–2148)                    │
└──────────────┬──────────────────┘
               │ holiday dates
               ▼
┌─────────────────────────────────┐
│  Seniority Gate (one-time)      │
│  Compute seniority_eligibility  │
│  _date from SSOT seniority      │
│  monthly series                 │
└──────────────┬──────────────────┘
               │ eligibility date
               ▼
┌─────────────────────────────────┐
│  Holiday Eligibility Engine     │
│                                 │
│  Per calendar year:             │
│  1. Filter holidays by          │
│     employment period AND       │
│     seniority eligibility date  │
│  2. Exclude holidays on rest    │
│     day / eve-of-rest (5-day)   │
│  3. Add election day            │
│  4. Count entitled days         │
└──────────────┬──────────────────┘
               │
               ▼
┌─────────────────────────────────┐
│  SSOT Storage                   │
│  Per calendar year:             │
│  - Entitled holidays (list)     │
│  - Excluded holidays (list      │
│    + reason)                    │
│  - Election day entitlement     │
│  - Total entitled days          │
│  - Day value (₪)               │
│  - Total claim (₪)             │
└─────────────────────────────────┘
```

---

## Holiday List

The 9 holidays eligible for pay:

| # | Holiday | Hebrew Date |
|---|---------|-------------|
| 1 | ראש השנה א' | א' תשרי |
| 2 | ראש השנה ב' | ב' תשרי |
| 3 | יום כיפור | י' תשרי |
| 4 | סוכות | ט"ו תשרי |
| 5 | שמיני עצרת (שמחת תורה) | כ"ב תשרי |
| 6 | פסח (יום ראשון) | ט"ו ניסן |
| 7 | שביעי של פסח | כ"א ניסן |
| 8 | יום העצמאות | ה' אייר |
| 9 | שבועות | ו' סיוון |

Sukkot = 2 paid days: ט"ו תשרי and כ"ב תשרי (שמיני עצרת). הושענא רבה (כ"א תשרי) is חול המועד, not a paid holiday. Source: https://www.kolzchut.org.il/he/חגים_יהודיים

Plus, **construction industry only**: **יום בחירה** — 1 additional entitled day per year (not tied to a specific date). Source: צו ההרחבה בענף הבנייה; the general extension order and the cleaning order have no such day (https://www.kolzchut.org.il/he/דמי_חגים).

**Total maximum per year: 9 days (general, cleaning); 10 days in construction** (9 holidays + 1 election day) and in the industries below.

## §Industry Rules (user decisions 11.12.2026)

Sources: official Yalkut HaPirsumim scans (project files new-industries/sources). Code: `HOLIDAY_INDUSTRY_RULES` in `modules/holidays.py`; the pipeline builds the gate from it.

| Industry | Days | Gate | Rest day / eve of rest | Source |
|---|---|---|---|---|
| general, cleaning | 9 | 3 months, no retroactivity | excluded | general order |
| construction | 9 + election day | 3 months **in the industry** (§41(b)) | excluded | construction order 2015 |
| metal | 9 + a day of choice | 3 months | excluded | Y.P. 5332, ch. 6 C |
| garages | 9 + the worker's choice day | 3 months | **paid** (also on Shabbat) | Y.P. 4364, ch. 10 |
| wood_large (>20 workers) | 9 + a day of choice | **none** (from day one) | **paid** | Y.P. 3292, CA 7153/85 |
| metal_large (>20 workers) | 9 + a day of the workers' choice | 3 months at the plant | **paid** | industry agreement 1973 §16, unchanged by order 1979 (CA 7052/78, Y.P. 2543 p. 1640); user 20.12.2026 |
| wood (≤20 workers, default) | 9 + **1 May** (a dated holiday, 01.05; like every holiday not worked, its shift is removed in step 1b, user decision 25.12.2026. The form's list has no 1 May, so it is worked only under "עבד בכל החגים") | **75 actual work days, then retroactive** to the start of the continuous employment | excluded ("not on Shabbat") | Y.P. 3292, CA 7137/85 §13 |
| agriculture, gardening | 9 + a day of choice (= 10 a year, §28(a)) | **6 months**, no retroactivity | **paid** | Y.P. 4965, §28 |
| halls | 9 | 3 months, no retroactivity | excluded (daily/hourly worker not paid for a holiday on Shabbat, §33) | halls order 2008 §30–§33 (= general) |

- The day of choice has no date: it is computed exactly like construction's election day (same fields `election_day_*`, value = the highest daily salary of the year, limitation: whole in a year worked in part inside the window, limitation/SKILL.md). `HolidaysResult.extra_day_kind` = "election" (construction) | "choice".
- **Metal (≤20) and wood_large: no day of choice on a monthly wage** (user decision 26.12.2026; metal: "כל עובד יומי", wood: "לעובד המקבל שכרו בשכר יומי"; `HolidayIndustryRules.extra_day_daily_only`). A year gets the day when he worked in it, after the gate, in a period that is not on a monthly wage, and its value is the highest daily salary of those periods. Limitation: he worked in such a period inside the claim period (`election_day_claimed`). `include_monthly` and `absence_deduction` don't give it. The other industries are unchanged: a monthly worker gets it.
- **1 May on Independence Day** (wood ≤20; 2025, 2036): one holiday is paid (user decision 26.12.2026: one work day was lost; the order is silent). 1 May is excluded with "חל באותו יום עם יום העצמאות, ומשולם יום חג אחד", and whether the day was worked follows the mark of Independence Day.
- "work_days" gate: actual work days = daily records with shift templates (or a holiday removed from the pattern), counted inside each continuous employment (a break over 6 months starts a new count). Not reached → no holiday at all.
- **Agriculture / gardening temporary worker (§28(c)):** every month that starts before the 6-month gate gets **2% of the regular monthly wage** (full-time `salary_monthly` weighted like pension × job scope) instead of holidays: `HolidayYearResult.temp_pay_months` / `temp_pay_total`, added to the year's `total_claim`. Limitation: monthly, boundary month split (like pension). The claim adds a line "תקופת עובד זמני (ששת החודשים הראשונים): 2% משכרו הרגיל".
- A monthly-salaried worker stays excluded by default in every industry (§Monthly-Salaried Worker).
- Not implemented (orders' conditions the app does not track): working the day before / after a holiday.

---

## Hebrew Calendar — Static Data File

### Approach

במקום חישוב בזמן ריצה, המערכת משתמשת בקובץ נתונים סטטי שמכיל את התאריכים
הלועזיים של כל 9 החגים לכל שנה בטווח 1948–2148.

**מבנה הקובץ:**
```
data/holiday_dates.csv
```

**פורמט:**
```
year,holiday_id,hebrew_date,gregorian_date
2024,rosh_hashana_1,א' תשרי,2024-10-03
2024,rosh_hashana_2,ב' תשרי,2024-10-04
2024,yom_kippur,י' תשרי,2024-10-12
2024,sukkot,ט"ו תשרי,2024-10-17
2024,shmini_atzeret,כ"ב תשרי,2024-10-24
2024,pesach,ט"ו ניסן,2024-04-23
2024,pesach_7,כ"א ניסן,2024-04-29
2024,yom_haatzmaut,ה' אייר,2024-05-14
2024,shavuot,ו' סיוון,2024-06-12
...
```

**ייצור הקובץ:** סקריפט חד-פעמי (`scripts/generate_holiday_dates.py`) שמשתמש
בספריית לוח עברי (e.g., `hebcal` for JS/TS, `pyluach` or `hdate` for Python)
לייצר את כל התאריכים פעם אחת. הסקריפט רץ בפיתוח בלבד.

**נפח:** 9 חגים × 200 שנה = 1,800 שורות. זניח.

**אימות:** לאחר הייצור, מדגם של תאריכים ידועים (ראה מבחן 10 בקובץ הבדיקות)
מאומת מול מקור חיצוני.

**גישה בקוד:**
```
function getHolidayDates(gregorian_year) → List<{holiday_id, name, hebrew_date, gregorian_date}>
```
טוען מהקובץ, מסנן לפי שנה.

**יום העצמאות:** יום העצמאות יכול לזוז כדי להימנע מסמיכות לשבת.
הסקריפט צריך לטפל בתאריך הרשמי (כפי שהספרייה מחזירה).
אם הספרייה לא מטפלת בזה, ה' אייר הוא ברירת המחדל.

### Constraints
- הקובץ חייב לכסות 1948–2148
- התאריך הלועזי הוא **יום החג הקלנדרי**, לא הערב שלפניו
- הלוח העברי כולל שנים מעוברות עם אדר שני — הסקריפט חייב לטפל בזה

---

## Seniority Prerequisite (תנאי ותק)

### Rule

A worker is entitled to holiday pay only after completing **3 months of seniority at the defendant** (`at_defendant_months >= 3` from SSOT seniority data). This is a **one-time gate**:

**Construction exception (user decision 11.12.2026):** the construction order 2015 §41(b) (Y.P. 7134) counts 3 months of seniority **in the industry in Israel**. For construction the gate counts `total_industry_cumulative` (prior industry seniority + months at the defendant) and never resets after a break. If the industry seniority was already ≥ 3 before a month, eligibility starts on the first day of that month (a worker with prior industry seniority is entitled from his first day). Rule field: `HolidayIndustryRules.seniority_basis = "industry"`.

1. Find the first month in `SSOT.seniority.monthly` where `at_defendant_cumulative >= 3`.
2. The **seniority eligibility date** = the first day of the **following** calendar month.
3. Only holidays whose `gregorian_date >= seniority_eligibility_date` are eligible.
4. **No retroactive entitlement** — holidays that fell before the eligibility date are never entitled, even after the threshold is crossed.

### Computation

```
function computeSeniorityEligibilityDate():
  monthly_series = SSOT.seniority.monthly

  for entry in monthly_series:
    if entry.at_defendant_cumulative >= 3:
      // This month is the 3rd work month. Eligibility starts next month.
      eligibility_date = first_day_of_next_month(entry.month)
      return eligibility_date

  // Worker never reached 3 months — no holiday entitlement at all
  return null
```

### Example

Worker started January 15, 2024. Worked every month:
- Jan 2024: cumulative = 1
- Feb 2024: cumulative = 2
- Mar 2024: cumulative = 3 → **eligibility date = April 1, 2024**
- Holidays before April 1, 2024 → not entitled (e.g., Pesach on April 23 IS eligible; but if a holiday fell in February, it would NOT be)

Worker started January 15, 2024. Did NOT work in February:
- Jan 2024: cumulative = 1
- Feb 2024: cumulative = 1 (didn't work)
- Mar 2024: cumulative = 2
- Apr 2024: cumulative = 3 → **eligibility date = May 1, 2024**

### Break longer than 6 months (החלטת המשתמש, 10.12.2026)
A break of more than 6 months between employment periods resets seniority at this employer (seniority/SKILL.md §Break Between Employment Periods). The gate is then passed again for the new period: a second `seniority_eligibility_date` is computed from `employer_seniority_cumulative` after the reset, and holidays of the new period before it are excluded with "טרם השלמת 3 חודשי ותק". A break of up to 6 months does not re-open the gate.

### Election Day

**Only in an industry whose order grants it** (§Industry Rules). In every other industry `election_day_entitled = false` in every year.

The same seniority prerequisite applies to election day. Once the seniority gate is passed, the worker is entitled to 1 election day in **every calendar year** in which they were employed at least 1 day (i.e., at least one `daily_record` exists in that year). The day counts from the eligibility date on: a year whose only employed days came before it (the gate was reached during a break, or as the employment ended) gives none. No further per-year threshold applies.

**CRITICAL:** The old 1/10-of-year threshold does NOT exist. It has been fully replaced by this one-time seniority gate.

---

## Eligibility Algorithm

### Per Calendar Year:

```
function calculateHolidayEntitlement(year, rest_day, seniority_eligibility_date):
  // All data read from SSOT

  // Step 0: Check seniority gate
  // If seniority_eligibility_date is null, the worker never reached 3 months — no entitlement
  if seniority_eligibility_date == null:
    return { entitled_days: 0, reason: "לא השלים 3 חודשי ותק אצל הנתבע" }

  // Step 1: Get holiday dates for this year
  holidays = getHolidayDates(year)  // 9 holidays with Gregorian dates

  // Step 2: Filter by employment period AND seniority eligibility
  // A holiday is "active" if:
  //   (a) the worker was employed on that date (daily_record exists)
  //   (b) the holiday date >= seniority_eligibility_date
  active_holidays = holidays.filter(h =>
    SSOT.daily_records.has(h.date) AND
    h.date >= seniority_eligibility_date
  )

  // Holidays where employed but before seniority eligibility:
  pre_seniority_holidays = holidays.filter(h =>
    SSOT.daily_records.has(h.date) AND
    h.date < seniority_eligibility_date
  )
  // These are stored for display with exclude_reason "טרם השלמת 3 חודשי ותק"

  // Step 3: Exclude based on rest day and week type
  for each holiday in active_holidays:
    day_of_week = holiday.date.dayOfWeek
    holiday_week_type = getWeekTypeForHoliday(holiday.date)  // per holiday!

    // User decision 24.12.2026: a worker who works seven days a week is paid for a holiday on his
    // own rest day too (whichever day it is, not Shabbat specifically): it is one of his work days
    if day_of_week == rest_day AND NOT pay_on_rest_day AND NOT is_seven_day_week(holiday.date):
      holiday.excluded = true
      holiday.exclude_reason = "חג שחל ביום המנוחה"

    else if holiday_week_type == 5 AND day_of_week == eve_of_rest(rest_day):
      holiday.excluded = true
      holiday.exclude_reason = "חג שחל בערב מנוחה (שבוע 5 ימים)"

    // User decision 16.12.2026 ("כן, בכל הדפוסים"), law per ע"ע 38313-03-18 איל"ן (1.6.2020):
    // a holiday on a day the worker does not work by his pattern is not paid. Pattern work day =
    // a daily record with shift templates, or a holiday that removed the pattern's shift.
    // Not in industries whose order pays a holiday on any day (pay_on_rest_day: garages,
    // wood_large, agriculture, gardening).
    else if NOT pay_on_rest_day AND NOT is_pattern_work_date(holiday.date):
      holiday.excluded = true
      holiday.exclude_reason = "חג שחל ביום שאינו יום עבודה לפי הדפוס"

    else:
      holiday.excluded = false

  entitled_holidays = active_holidays.filter(h => !h.excluded)

  // Step 4: Election day
  // Entitled if: (a) seniority gate passed, AND (b) at least 1 daily_record in this year
  employed_in_year = SSOT.daily_records.any(d => d.date.year == year)

  // Also check: was the seniority gate passed before the end of this year?
  // (If eligibility_date is in 2025, election day for 2024 is NOT entitled)
  election_day_entitled = industry_rules.extra_day AND employed_in_year AND
    seniority_eligibility_date <= last_day_of_year(year)

  // Step 5: Calculate per-holiday value
  // Each holiday gets its salary_daily from the period_month_record
  // of the effective_period active on that holiday's date
  for each holiday in entitled_holidays:
    ep = getEffectivePeriod(holiday.date)    // from SSOT
    pmr = SSOT.period_month_records[ep.id, holiday.date.month]
    holiday.day_value = pmr.salary_daily
    holiday.claim_amount = pmr.salary_daily
    // No PMR for that month (no work day in it, e.g. a cyclic off-month): use the latest
    // EARLIER month's PMR, same period first (user decision 10.12.2026: the previous salary,
    // in the employer's favour). Never the next month.

  // Step 5b: Election day value
  // Election day has no specific calendar date, so its value =
  // the HIGHEST salary_daily across all period_month_records in this year.
  // If there are multiple salary tiers in the same year, election day
  // is valued at the highest one (not chronologically dependent).
  if election_day_entitled:
    election_day_value = max(
      pmr.salary_daily
      for pmr in SSOT.period_month_records
      where pmr.month.year == year
    )

  // Step 6: Sum
  total_entitled_days = entitled_holidays.length + (1 if election_day_entitled)
  total_claim = sum(h.claim_amount for h in entitled_holidays)
               + (election_day_value if election_day_entitled else 0)

  return {
    year,
    seniority_eligibility_date,
    holidays: active_holidays + pre_seniority_holidays,  // all with status
    excluded_holidays,              // with reasons
    election_day_entitled,
    total_entitled_days,
    total_claim
  }
```

### Eve of Rest Resolution

```
function eve_of_rest(rest_day):
  // The calendar day before the rest day
  if rest_day == Saturday: return Friday
  if rest_day == Friday: return Thursday
  if rest_day == Sunday: return Saturday
```

---

## Monthly-Salaried Worker (החלטת המשתמש, 08.12.2026)

A holiday that falls in a period whose salary tier is **monthly** is excluded by default with reason "עובד בשכר חודשי: דמי החג כלולים בשכר החודשי" (the monthly salary is not reduced in a month with holidays).
Input toggle: `right_toggles.holidays.include_monthly` (default `false`). When `true`, monthly periods are treated like the others. Election day is not affected (except metal ≤20 and wood_large, which give a monthly worker none: §Industry Rules).

**What is claimed for a monthly worker (user, 24.12.2026):** the holiday pay is already inside the monthly wage, so only a holiday that was deducted from it can be claimed, and the cause is the **return of the deduction**, not holiday pay on top: framework order 2000 §7(ב), Wage Protection Law §25; ד"מ (ת"א) 5480-04-22 גליק. The claim writes "השבת הניכוי בגין ימי החג" when the claim is by `absence_deduction` in every monthly tier. `include_monthly` without `absence_deduction` keeps the calculation, and the form shows a warning that without a deduction nothing is due.

### Monthly wage cut for absences (החלטת המשתמש, 10.12.2026)

Salary tier `absence_deduction` + `absence_divisor_days` = N (monthly tiers only): the employer deducted `monthly ÷ N` for every day not worked (e.g. 10,000 ÷ 24 in a six-day week). Such an employer deducted holidays too, so:

- Holidays in that tier's periods are **not** excluded as "monthly" (as if `include_monthly` were on for that tier only).
- Day value = `effective_amount ÷ N` of the month (the gross monthly pay after the minimum-wage floor; a net input is grossed up first, net-to-gross/SKILL.md), not `salary_daily`. 10,000 ÷ 24 = 416.67.
- The hourly wage is unchanged (`monthly ÷ (182 × scope)`). Election day keeps `max salary_daily of the year`.
- N missing or ≤ 0 with the toggle on = input error.

## Holiday on a Pattern Work Day (החלטת המשתמש, 08.12.2026 + 09.12.2026)

Input `worked_on_holidays` (default **false**, user decision 12.12.2026; from 09.12.2026 until then the default was true):

- **true:** the holiday stays a work day. Its shifts are kept, its hours from the holiday's entry to exit are priced like the rest day in overtime (overtime-calculation/SKILL.md §7.1), a travel day is counted, and **holiday pay is due in addition** (double pay: pay for the work + holiday pay). National Labor Court, Ilan (ע"ע 24481-11-17, 1.6.2020).
- **false:** as below.

**Holiday pay on a worked holiday is always due** (user decision 10.12.2026): the former toggle `right_toggles.holidays.pay_when_worked` was removed. A worked holiday always gets holiday pay on top of the (rest-day priced) work pay. An old case file that still carries `pay_when_worked: false` is ignored.

When `worked_on_holidays = false`, a holiday that falls on a pattern work day is not a work day: pipeline step 1b empties its shift templates (no shift, overtime or travel day). Its net pattern hours are kept, so job scope (from the pattern) is not reduced. The holiday entry is flagged `removed_from_pattern`, and the results show an explanation in the holidays table and under the claim summary.

## Which Holidays (החלטת המשתמש, 24.12.2026)

The worker may have worked on some holidays only. The form's field "עבודה בחגים" has three answers:

| UI label | Input |
|---|---|
| "לא עבד" (**default**) | `worked_on_holidays = false`, `worked_holidays = null` |
| "עבד בכל החגים" | `worked_on_holidays = true`, `worked_holidays = null` |
| "עבד בחלק מהחגים" | `worked_holidays` = list of `holiday_id`; `worked_holiday_exceptions` = single years that differ |

Whether a holiday was worked is decided per holiday and calendar year (`is_worked_holiday` in `modules/holidays.py`):

1. `worked_holidays = null` → `worked_on_holidays` decides for every holiday (a case file from before 24.12.2026: the same amounts).
2. Otherwise an exception `{year, holiday_id, worked}` for that holiday in that year decides.
3. Otherwise: worked if the holiday is in `worked_holidays`.

- Each holiday is then treated exactly by the **true** / **false** rules of the section above. Pipeline step 1b removes the shifts of the holidays that were not worked and keeps the others.
- Holiday pay itself does not depend on the mark: it is due for a worked and an unworked holiday alike.
- It applies only to a holiday on a pattern work day: a mark never adds a shift to a day off. The holiday eve follows `holiday_eve_work` only.
- An unknown holiday, or an exception without a year or an answer, is refused (request_validation), never ignored.
- **Default of a new client:** Settings › לקוחות › "עבודה בחגים בלקוח חדש" (`worked_holidays_default`, empty list = did not work). It is written into a client opened in the form and belongs to it from then on; existing clients don't change. A client imported from a questionnaire follows the worker's own answer, and a new answer (`worked_on_holidays`) replaces the marks.

## Work on a Holiday Eve (החלטת המשתמש, 12.12.2026)

Input `holiday_eve_work`. The holiday eve = the calendar day before a holiday (including Yom HaAtzmaut), unless that day is itself a holiday (e.g. the eve of Rosh Hashana 2). It applies only when the eve is a pattern work day (has shifts after the weaver). Pipeline step 1c, which runs **before** step 1b (so a Friday that is a holiday still has its shifts to copy):

| Value | UI label | Meaning |
|---|---|---|
| `as_eve_of_rest` (**default**) | "כמו בערב המנוחה" | The eve gets the shifts and breaks of the eve-of-rest day (Friday when the rest day is Saturday; Thursday for Friday; Saturday for Sunday) of the **same Sunday–Saturday week**. If that day is outside the employment: the nearest such day in the same effective period. No work on that day → no work on the eve. An eve that is itself the eve-of-rest day is unchanged. |
| `regular` | "לפי הדפוס" | Unchanged: the eve is worked like any day of its weekday in the pattern (the behaviour before 12.12.2026). |
| `none` | "לא עבד" | The eve is not worked (no shift, overtime or travel day). |

Whatever the value, the eve's remaining shifts are an eve of rest in overtime (threshold 7, hours after the holiday's entry priced as rest; overtime-calculation §7.1). A changed eve is marked `holiday_eve_name` ("ערב פסח") and keeps its original net pattern hours in `holiday_eve_pattern_hours`: job scope does not drop, and it stays a pattern work day for the holiday week type below.

**Saved clients (user decision 12.12.2026):** the new defaults apply to saved clients too. A case file that does not state the two inputs (never chose) gets `worked_on_holidays = false` and `holiday_eve_work = as_eve_of_rest` when opened, and is recalculated by them. A file that states a value keeps it.

## Week Type Source

**החלטת המשתמש (09.12.2026): סוג השבוע לדמי חגים נקבע לפי דפוס העבודה, ולא לפי המשמרות שבוצעו בפועל.** שעות נוספות, לעומת זאת, מחושבות רק לפי מה שבוצע בפועל (`SSOT.weeks`), ולכן אין להשתמש כאן ב-`SSOT.weeks`: חג מוחק את המשמרת שלו (שלב 1b), ועובד 6 ימים היה נספר בשבוע החג כעובד 5 ימים ומאבד חג ביום שישי.

The week type (5 or 6) is determined **per holiday individually**, from the calendar week (Sunday–Saturday) in which the holiday falls: count the days of that week that are work days by the pattern, including days whose shift was removed because of a holiday. More than 5 → 6-day week.

```
function getWeekTypeForHoliday(holiday_date):
  sunday = Sunday on or before holiday_date
  days = count of d in sunday..sunday+6 where
         daily_record(d) has shift templates OR daily_record(d).holiday_name
                         OR daily_record(d).holiday_eve_name                    // pattern work day
  return 6 if days > 5 else 5
```

**A week cut by the start or the end of the employment, or by a break (user decision 25.12.2026):** it goes by the nearest whole week,
up to four weeks away (the later one first when two are as near). Otherwise a six-day worker's first or last week would
count as a five-day one, and a holiday on the eve of rest would be lost. With no whole week near it, the days of the cut week itself.

The pipeline builds this function from the daily records and passes it to the module.

**CRITICAL:** Do NOT use a "dominant" or "average" week type for the year. Each holiday's eve-of-rest exclusion depends on the week type of **its own week**. A holiday in a 5-day week is excluded if it falls on eve-of-rest; the same holiday in a 6-day week would NOT be excluded.

---

## SSOT Data Structure

```
HolidayData {
  seniority_eligibility_date: date?        // first day eligible for holidays (null = never reached 3 months)

  per_year: List<{
    year: integer

    holidays: List<{
      name: string                      // "ראש השנה א'"
      hebrew_date: string               // "א' תשרי"
      gregorian_date: date              // resolved date
      employed_on_date: boolean         // was worker employed?
      before_seniority: boolean         // holiday fell before seniority_eligibility_date
      day_of_week: string               // "Sunday".."Saturday"
      week_type: integer?               // 5 or 6 — of THIS holiday's week (null if not employed)
      is_rest_day: boolean
      is_eve_of_rest: boolean
      excluded: boolean
      in_monthly_wage: boolean           // חל בתקופה של שכר חודשי שכולל את דמי החג
      removed_from_pattern: boolean      // החג חל ביום עבודה לפי הדפוס ולא נספר כיום עבודה (אין שעות נוספות/נסיעות) (החלטת המשתמש, 08.12.2026)
      exclude_reason: string?           // "חג שחל ביום המנוחה" / "חג שחל בערב מנוחה (שבוע 5 ימים)" / "טרם השלמת 3 חודשי ותק" / "לא הועסק בתאריך החג"
      entitled: boolean                 // final: employed AND after seniority AND not excluded
      day_value: decimal?               // ₪ — salary_daily from period_month_records for this date
      claim_amount: decimal?            // = day_value if entitled, null if not
    }>

    election_day_entitled: boolean
    election_day_value: decimal?          // highest salary_daily in that year (if entitled)
    election_day_claimed: boolean?        // written by the limitation phase: worked inside the claim period on a wage that gives it

    total_entitled_days: integer        // count of entitled holidays + election day
    total_claim: decimal                // sum of claim_amounts
  }>

  grand_total_days: integer
  grand_total_claim: decimal
  gate_kind: "months" | "work_days" | "none"   // the entitlement gate of the industry (holiday rules)
  gate_count: integer                          // its size (months or work days); shown in the not-entitled reason
}
```

**Every calendar year in the employment period must be stored**, even if entitled days = 0 (before seniority or no holidays fell on work days).

---

## Display

Per calendar year, show a table:

| חג | תאריך עברי | תאריך לועזי | יום בשבוע | זכאות | הערה |
|----|-----------|-------------|----------|-------|------|
| ראש השנה א' | א' תשרי | 2024-10-03 | Thursday | ✓ | |
| יום כיפור | י' תשרי | 2024-10-12 | Saturday | ✗ | חל ביום המנוחה |
| פסח | ט"ו ניסן | 2024-04-23 | Tuesday | ✗ | טרם השלמת 3 חודשי ותק |
| ... | | | | | |
| יום בחירה | — | — | — | ✓ | |
| **סה"כ** | | | | **8 ימים** | **₪X** |

Years where seniority was never reached show: "לא השלים 3 חודשי ותק אצל הנתבע — אין זכאות לדמי חגים"

---

## Claim Wording (כתב התביעה) — החלטות המשתמש, 12.12.2026

Wording only; the calculation above is unchanged. Code: `backend/app/export/claim_docx.py` (`holidays`, `holidays_basis`, `holiday_days_sentence`, `holidays_check_sentence`).

- **Claim period only** (the part not time-barred): holidays dated inside it; an election day whole when he worked in that year inside the period (as the limitation phase counts it).
- **Basis, every industry incl. construction:** "לצרכי התביעה ובהיעדר כל הסכם עבודה יחשב התובע את רכיב תביעה זה על בסיס לוח השנה העברי על פיו פעלה הנתבעת." The construction "חופשה כפויה" sentence is removed. A worker of seven days a week throughout the claim period (by the pattern) adds "התובע הועסק על בסיס יומיומי שבעה ימים בשבוע ומשכך היה זכאי לתשלום בגין כל ימי החג שבתקופה הרלוונטית." The sentence on absence before/after a holiday always follows.
- **Work days a week:** "התובע עבד בממוצע כ-X ימים בשבוע במהלך התקופה שלא התיישנה" — the pattern's days a week averaged over the claim period. When the days are a whole number and the same in every period, the template's sentence stays.
- **Days due:** "מבדיקה שערך התובע בלוח השנה העברי עולה כי במהלך התקופה הרלוונטית זכאי הוא ל-N ימי חג אשר לא חלו ב..." — the rest-day names follow the form's `rest_day` (not always "שישי ושבת"): only 5-day weeks → "בימי המנוחה (ימי {ערב} ו{מנוחה})"; some holidays excluded as eve of rest → "(ימי {מנוחה}, וימי {ערב} בשבועות של חמישה ימי עבודה)"; otherwise "ביום המנוחה (ימי {מנוחה})". Industries that pay on the rest day omit the clause. An election day counted by a partial year adds "(מתוכם יום בחירה, שחושב לפי החלק היחסי של השנה שלא התיישן)". Ends with the appendix reference ("וכמפורט בנספח X'").
- The list of holidays that fell on the rest day is not written in the claim (the detail is in the Excel appendix).
- Plaintiff gender is agreed afterwards ("מבדיקה שערכה התובעת").

---

## Edge Cases

1. **Holiday falls on Saturday AND rest day is Saturday** — excluded regardless of week type.

2. **Holiday falls on Friday, rest day is Saturday, week type 5** — excluded (Friday is eve of rest for Saturday rest day in 5-day week).

3. **Holiday falls on Friday, rest day is Saturday, week type 6** — entitled (in 6-day week, only rest day itself is excluded, not eve of rest).

4. **Holiday falls on Friday, rest day is Friday** — excluded (it IS the rest day).

   Cases 1 and 4: **not** excluded for a seven-day worker (user, 24.12.2026). `is_seven_day_week(d)` (pipeline): every day of the Sunday–Saturday week of the holiday is a pattern work day; a week cut by the start or the end of the work is judged by the nearest whole week. Sources: ע"ע 21920-02-13 דיאמנט, ע"ע 38313-03-18 איל"ן, ע"ע 33793-12-16 אביגל.

5. **Seniority gate crossed mid-year** — worker started Jan 2024, eligibility date = April 1, 2024. Holidays in Jan–Mar 2024 are NOT entitled (no retroactivity). Holidays from April onward in 2024 ARE checked for entitlement normally.

6. **Worker never reached 3 months** — short employment (e.g., 2 months). No holiday entitlement at all, including no election day.

7. **Seniority gap delays eligibility** — worker started Jan 2024, did not work in Feb, Mar. Cumulative reaches 3 only in June 2024. Eligibility date = July 1, 2024. All holidays before July are not entitled.

8. **Election day in the first eligible year** — the seniority gate was crossed in April 2024. Election day for 2024 IS entitled (the worker was employed at least 1 day in 2024, and the gate was crossed within 2024).

9. **Election day in a year entirely before the seniority gate** — if employment started Dec 2023 and eligibility date = March 1, 2024, election day for 2023 is NOT entitled (gate was not yet passed in 2023).

10. **Two holidays on the same Gregorian date** — should not happen with the standard list, but if it does, count each separately.

11. **יום העצמאות moved** — the static data file should contain the official date. If the generation script handled it, the data is correct. Otherwise ה' אייר is the default.

12. **Leap year (Hebrew)** — the Hebrew calendar has leap years with an extra month (Adar II). This affects when Nisan holidays fall in the Gregorian calendar. The generation script must handle this correctly (the library does).

13. **Election day with multiple salary tiers in the same year** — worker earned ₪250/day in Jan–Jun and ₪300/day in Jul–Dec. Election day value = ₪300 (the highest). This is not tied to chronological order — even if the higher tier was earlier in the year, it would still be selected.

14. **Partial first year — started in October** — no 1/10 threshold check needed. The only question is whether the seniority gate was passed (3 months at defendant). If employment started Oct 1, eligibility date is Jan 1 of the following year. Holidays in Oct–Dec are NOT entitled. If the worker had prior months at defendant (unusual), that could accelerate the gate.

---

## Anti-Patterns (DO NOT DO)

1. **DO NOT** hardcode Gregorian dates for holidays. They change every year. Use the static data file.
2. **DO NOT** calculate week type inside this module. The pipeline passes `get_week_type`, built from the pattern (daily records), not from `SSOT.weeks`.
3. **DO NOT** treat election day like a calendar holiday. It has no date — it's always 1 entitled day per eligible year. Its monetary value = the highest salary_daily from any period_month_record in that calendar year.
4. **DO NOT** skip years where entitlement is 0. Store and display them for transparency.
5. **DO NOT** confuse Hebrew day start (sunset) with legal day. The legal holiday = the Gregorian calendar day.
6. **DO NOT** assume rest day is always Saturday. It's a per-worker input.
7. **DO NOT** apply a 1/10-of-year threshold. This rule has been removed. The only prerequisite is 3 months seniority at defendant (one-time).
8. **DO NOT** grant retroactive holiday entitlement. Holidays that fell before the seniority eligibility date are never entitled, even after the gate is crossed.
9. **DO NOT** re-check the seniority gate per year. It is computed once and applies globally. Once the eligibility date is set, it is permanent (except after a break of more than 6 months, which resets employer seniority).
