---
name: job-scope
description: |
  Job scope (היקף משרה) module for the Claims Wizard (אשף התביעות).
  Use this skill whenever working on job scope calculation or any right
  that depends on job scope percentage.
  ALWAYS read this skill before touching any job-scope-related code.
---

# היקף משרה — Israeli Labor Law

## CRITICAL WARNINGS

1. **היקף משרה הוא נתון חוזי ונגזר מדפוס העבודה** (החלטת המשתמש, 08.12.2026): שעות שבועיות לפי הדפוס ÷ 42 (`settings.full_time_weekly_hours`). **לא** שעות בפועל בחודש ÷ 182 — מספר ימי העבודה בחודש קלנדרי משתנה (20–23) ולא משנה את ההיקף.
2. **Maximum is 100%.**
3. **חודש חלקי** (תחילה/סיום/פער/שינוי דפוס באמצע): ממוצע לפי ימים קלנדריים בחודש.
4. **חג ביום עבודה** שומר את שעות הדפוס שלו (`holiday_pattern_hours`) — לא מקטין את ההיקף. כך גם **ערב חג** שמשמרותיו שונו לפי `holiday_eve_work` (`holiday_eve_pattern_hours`, החלטת המשתמש 12.12.2026).
5. **תצוגה:** בתוצאות כתוב במפורש "X שעות שבועיות לפי דפוס העבודה ÷ 42 שעות שבועיות למשרה מלאה". לא 182.

---

## Calculation

```
FULL_WEEK = settings.full_time_weekly_hours            // 42

// per work pattern (constant across its whole span)
// averaged over the pattern's WHOLE calendar weeks (Sunday–Saturday) only, so a span that
// does not divide into weeks does not distort it (Test 2: Sun–Thu × 4.2 h = 21 h → exactly 0.5)
weekly_hours(pattern) = Σ net pattern hours in its whole weeks ÷ number of whole weeks
// cyclic / statistical pattern: the average of the WHOLE CYCLE, weeks off included (cycle_weekly_hours), whatever
// part of it was worked (user decision 26.12.2026: "לפי מחזורים שלמים"): 45 h and a week off = always 22.5 h →
// 53.6%. By the calendar weeks, an odd number of weeks in a short employment gave 50%
// no whole calendar week in the pattern's span (user decision 22.12.2026):
//   weekly pattern → the net hours of the week it defines (its work days × their shifts), as entered:
//     Sun–Thu × 4.2 h used for only 5 days = 21 h → 0.5 (dividing by 5 ÷ 7 of a week gave 29.4 h → 0.7)
pattern_scope(pattern) = min(1, weekly_hours / FULL_WEEK)

// per calendar month
raw_scope(month) = Σ over employed days in month of pattern_scope(day's pattern) ÷ days_in_month
job_scope(month) = min(raw_scope, 1.0)
```

Net pattern hours of a day = shift templates − break templates (holiday: `holiday_pattern_hours`; changed holiday eve: `holiday_eve_pattern_hours`).

The same `pattern_scope` is used by salary conversion for a monthly salary (salary-conversion/SKILL.md §Part-time scaling).

---

## SSOT Data Structure (on month_aggregates)

```
full_time_weekly_hours: decimal   // 42
pattern_weekly_hours: decimal     // average weekly pattern hours of the employed days
employed_days: integer            // calendar days employed in the month
days_in_month: integer
raw_scope: decimal
job_scope: decimal                // min(raw_scope, 1.0)
```

---

## Edge Cases

1. **Pattern over 42 weekly hours** — capped at 1.0.
2. **Month entirely in a gap** — scope = 0.
3. **Partial month** — scope × employed days ÷ days in month.
4. **Weekly pattern used for less than a whole calendar week** (short employment, or a pattern changed for the last days) — the hours of the week it defines, never its few days stretched to a week.
5. **A week of work and a week off** — the average of the cycle, also when the employment ends in the middle of a cycle.

---

## Anti-Patterns (DO NOT DO)

1. **DO NOT** hardcode 42 inline. Read from system settings.
2. **DO NOT** derive scope from a month's actual hours (÷ 182): short months would lower a full-time worker's scope.
3. **DO NOT** return scope greater than 1.0.
