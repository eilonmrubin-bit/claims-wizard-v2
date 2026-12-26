---
name: limitation
description: |
  Israeli labor law limitation (התיישנות) engine for the Claims Wizard (אשף התביעות).
  Use this skill whenever working on limitation (התיישנות) calculation,
  freeze periods (הקפאות התיישנות), vacation special limitation (התיישנות חופשה 3+שוטף),
  or filtering claim results by limitation windows.
  ALWAYS read this skill before touching any limitation-related code.
---

# התיישנות — Israeli Labor Law

## CRITICAL WARNINGS

1. **Calculate everything, filter at the end.** Rights are computed over the FULL employment period. The limitation engine is a POST-PROCESSING filter — it determines which results to INCLUDE in the final claim, not which periods to calculate.
2. **Freeze periods affect ALL limitation types.** Both the general 7-year limitation and the special vacation limitation (3+שוטף) are extended by freeze periods.
3. **NO HARDCODED FREEZE PERIODS.** The war freeze (7.10.2023–6.4.2024) is a default, but freeze periods must be configurable. The user can add/remove freeze periods from the UI.
4. **NO HARDCODED LIMITATION TYPES.** The system ships with two limitation types (general 7-year, vacation 3+שוטף). The architecture must support adding new limitation types in the future without code changes.
5. **The limitation window is per-RIGHT, not global.** Each right references a limitation type. Different rights may use different limitation windows.

---

## Conceptual Model

The limitation engine is NOT part of the calculation pipeline — it sits AFTER it.

```
┌──────────────────────────────────┐
│  Rights Calculation Pipeline     │
│  (overtime, vacation, severance, │
│   pension, recreation, etc.)     │
│                                  │
│  Computes over FULL employment   │
│  period, ignoring limitations    │
└──────────────┬───────────────────┘
               │ List<RightResult> (each with date/period attribution)
               ▼
┌──────────────────────────────────┐
│  Limitation Engine               │
│                                  │
│  1. Resolve limitation window    │
│     per limitation type          │
│  2. Filter/trim results          │
│     to limitation window         │
└──────────────┬───────────────────┘
               │ List<RightResult> (filtered)
               ▼
         Final Claim Output
```

---

## Configuration

**תאריך הגשה חסר (החלטת המשתמש, 09.12.2026):** התיישנות חלה תמיד. אם לא הוזן תאריך הגשת התביעה, תאריך ביצוע החישוב משמש כתאריך ההגשה, ו-`limitation_results.filing_date_is_calculation_date = true`. בתצוגה התאריך מסומן "(לא הוזן תאריך הגשה, לפי תאריך החישוב)". המתזמר מקבל `calculation_date` (ברירת מחדל: היום) כדי שהחישוב יהיה ניתן לשחזור בבדיקות.

```
LimitationConfig {
  filing_date: date                    // מועד הגשת התביעה. לא הוזן → תאריך ביצוע החישוב (ראו למטה)

  limitation_types: List<LimitationType> {
    id: string                         // e.g., "general", "vacation"
    name: string                       // e.g., "התיישנות כללית", "התיישנות חופשה"
    window_calc: WindowCalcMethod      // how to compute the base window
  }

  freeze_periods: List<FreezePeriod> {
    id: string                         // unique identifier
    name: string                       // e.g., "הקפאת מלחמת התקומה"
    start_date: date                   // inclusive
    end_date: date                     // inclusive
    days: integer                      // redundant but explicit (end - start + 1)
  }
}
```

### Limitation Types — Configurable Registry

The system maintains a **registry** of limitation types. Each type defines how to compute its base window from the filing date. New types can be added by the user without code changes.

**Adding a new limitation type requires:**
1. An ID and display name
2. A window calculation rule (how far back from filing date)
3. Assignment to one or more rights (each right references a limitation type by ID)

When a right is calculated, it looks up its limitation type from the registry. If the type doesn't exist, the system falls back to `general`.

#### Built-in Type: General (התיישנות כללית)
- **ID:** `general`
- **Rule:** 7 years back from `filing_date`
- **Base window start:** `filing_date - 7 years`
- **Used by:** All rights unless explicitly overridden

#### Built-in Type: Vacation (התיישנות חופשה)
- **ID:** `vacation`
- **Rule:** 3 + שוטף — שלוש השנים הקלנדריות שלפני שנת **סיום העבודה**, ושנת הסיום עצמה (החלטת המשתמש 11.12.2026; סעיפים 7 ו-31 לחוק חופשה שנתית, ע"ע 547/06). העוגן הוא יום העבודה האחרון, לא תאריך ההגשה (אם תאריך ההגשה מוקדם ממנו — תאריך ההגשה).
- **Base window start:** January 1st of (`employment_end_year - 3`)
- **Freezes:** applied exactly as before, walking back from the anchor (only freezes that start on or before the anchor count).
- **Late filing (§31):** if the claim was filed more than 3 years after the end of employment (freezes not counted: the cutoff = 3 years back from filing, walked back like the general window), nothing is claimable: the window starts the day after the last day of employment.
- **Examples:**
  - Employment ended January 15, 2025 → window starts January 1, 2022
  - Employment ended December 20, 2025 → window starts January 1, 2022
  - Employment ended 31.12.2024, filed 10.05.2026 → base 01.01.2021, the war freeze (183 days, during employment) → 02.07.2020
- **Used by:** חופשה

#### Right-to-Limitation Mapping

| Right | Limitation Type |
|-------|----------------|
| חופשה (vacation) | vacation |
| כל שאר הזכויות | general |

This mapping is configurable. When a new limitation type is added, the user can assign it to any existing right from the UI.

### Freeze Periods — Configurable List

The system maintains an **editable list** of freeze periods. The user can:
- **Add** new freeze periods (name, start date, end date)
- **Remove** existing freeze periods (including the default war freeze)
- **Edit** existing freeze periods

All freeze periods apply to ALL limitation types equally.

#### Built-in Default:

**הקפאת מלחמת התקומה**
- **Start:** October 7, 2023
- **End:** April 6, 2024
- **Days:** 183

---

## רכיבים שלא מצומצמים בהתיישנות, ואזהרות (החלטות המשתמש, 12.12 ו-24.12.2026)

- פיצויי פיטורים לפי החוק מתיישנים 7 שנים מסיום העבודה, ולא חודש בחודשו. גם הודעה מוקדמת ופיטורים שלא כדין
  נספרים מסיום העבודה. הפרשות לפיצויים לפי הצו מתיישנות חודש בחודשו.
- הפיצוי לפי חוק הודעה לעובד נספר מהמועד שבו היה צריך למסור את ההודעה: 30 ימים מ**תחילת** העבודה. לכן הוא
  עשוי להתיישן גם כשהעבודה הסתיימה לאחרונה.
- התיישנות היא טענת הגנה (סעיף 3 לחוק ההתיישנות), ולכן התוכנה **לא מורידה** את הרכיבים האלה. היא מזהירה לפני
  ההפקה: כשהעבודה הסתיימה יותר מ-7 שנים לפני ההגשה, וכשחלפו 7 שנים ו-30 ימים מתחילת העבודה והפיצוי לפי חוק הודעה
  לעובד נתבע (`frontend/src/results/claimWarnings.ts`). אזהרה אחת בלבד בכל פעם.
- כשכל תקופת העבודה התיישנה, לא נכתב משפט על "כ-0 חודשים" שלא התיישנו.
- מקורות: סעיף 3 לחוק ההתיישנות; ע"ע 48123-12-16 זעזוע; סע"ש 3051-12-24 אבו זרד; ע"ע 40952-10-19 טל נ' נעים.

## התיישנות פיצויי הלנה בכתב התביעה

מחקר נבו AI, 15.12.2026 (`backend/app/export/claim_delay.py`). חל רק על נוסח כתב התביעה, לא על הסכומים.

- **רכיבים שנושאים הלנת שכר (ס' 1, 17 לחוק הגנת השכר; ע"ע 731/07 אבראהים):** שכר שלא שולם, השלמה לשכר מינימום, שעות נוספות ומנוחה שבועית, דמי חגים (גם 2% מהשכר במקום דמי חגים לעובד זמני בחקלאות ובגננות: תשלום בעד חגים הוא שכר לפי סעיף 1; 25.12.2026), תוספת ותק, תוספת משפחה.
- **פיצויי פיטורים:** "הלנת פיצויי פיטורים" (ס' 20). רק על פיצויים לפי החוק: תביעה להפרשות לפיצויים בלבד אינה נושאת הלנה (המשתמש, 24.12.2026; ע"ע 48675-03-19 ביטון, סע"ש 4097-08-20 גאלי).
- **לא נושאים הלנה:** פדיון חופשה (ע"ע 43694-12-11 אפי אבטחה), דמי הבראה (ע"ע 1182/02), נסיעות ואש"ל (החזר הוצאות), פיצוי חלף פנסיה וקרן השתלמות (ע"ע 34111-07-15), הודעה מוקדמת, פיטורים שלא כדין, פיצויים לדוגמה, מענק שנתי, דמי כלכלה.
- **התיישנות (ס' 17א(א)):** שכר שלא שולם כלל: שנה מהיום שבו הולן. שכר של חודש מולן מה-10 בחודש שאחריו (ס' 1 "היום הקובע", ס' 9). פיצויי פיטורים: שנה מתום 15 ימים אחרי סיום העבודה (ס' 20(ב), (ד)). הקפאות ההתיישנות (ס' 15א לחוק ההתיישנות) חלות גם כאן: החלון = `compute_effective_window(filing_date, filing_date - 1 year, freezes)`.
- **ס' 17א(ב) (שלוש שנים)** חל רק על שכר ששולם באיחור שלוש פעמים לפחות בתוך 12 חודשים, ולעולם לא על שכר שלא שולם כלל (ע"ע 402/07 ניצנים; ס' 17א(ג)). כתב התביעה אינו נשען עליו.
- **רכיב נושא הלנה שלא התיישן** = יש בו לפחות חודש עם סכום שהולן ביום תחילת החלון או אחריו. שכר שלא שולם (סכום אחד שהוזן ידנית) נבחן לפי החודש האחרון של העבודה.
- **מקום החישוב (21.12.2026):** החלון ותוצאת כל רכיב מחושבים בשלב ההתיישנות ונשמרים ב-`limitation_results.wage_delay` (ssot/SKILL.md שכבה 6). כתב התביעה רק קורא משם. גם `limitation_results.month_fractions` (חלק כל חודש בחלון, לכל סוג התיישנות) נכתב כאן, והוא המקור היחיד לחלק החודש הנתבע בכתב התביעה ובאקסל.
- **הלנה שהתיישנה** משאירה ריבית והצמדה (ס' 18א): כל שורה מסתיימת ב"בתוספת ריבית והצמדה כדין"; רכיב שההלנה בו לא התיישנה מוסיף "ו/או הלנת שכר" (פיצויים: "ו/או הלנת פיצויי פיטורים"). ההלנה מוזכרת בראש כתב התביעה, בסעדים ובבקשה המסכמת רק כשיש רכיב כזה.

---

## Algorithm: Computing the Effective Limitation Window

### Core Concept

A freeze period **pauses** the limitation clock. The limitation period is defined in "active days" — days that are NOT frozen. To find the effective window start, we walk backwards from `filing_date`, counting only active (non-frozen) days, until we've accumulated enough active days to match the base limitation period.

### Optimized Algorithm (Single Pass)

```
function computeEffectiveWindow(filing_date, base_window_start, freeze_periods):
  merged = mergeAndSort(freeze_periods)  // merge overlapping, sort by start ascending

  active_needed = daysBetween(base_window_start, filing_date)

  // Walk backward from filing_date in chunks (between freeze periods)
  cursor = filing_date
  active_accumulated = 0

  // Process freeze periods from latest to earliest
  for freeze in reversed(merged):
    if freeze.end >= cursor:
      if freeze.start < cursor:
        // cursor is INSIDE this freeze — jump past it
        cursor = freeze.start - 1 day
      continue  // freeze is entirely after cursor, or we already jumped past it

    // Active gap: from (freeze.end + 1) to cursor
    gap_start = freeze.end + 1 day
    if gap_start > cursor:
      gap_days = 0
    else:
      gap_days = daysBetween(gap_start, cursor)

    if active_accumulated + gap_days >= active_needed:
      // Answer is within this gap
      remaining = active_needed - active_accumulated
      return cursor - remaining + 1 day

    active_accumulated += gap_days
    cursor = freeze.start - 1 day  // jump over the freeze

  // Final gap: from beginning of time to cursor
  remaining = active_needed - active_accumulated
  return cursor - remaining + 1 day
```

**Complexity:** O(F log F) where F = number of freeze periods (for merge+sort). The walk itself is O(F).

### Why This Works

Instead of day-by-day iteration, we process the timeline in chunks between freeze periods. Each chunk is a continuous block of "active" days. We accumulate active days going backward until we reach the required total. Freeze periods are simply skipped — the cursor jumps over them.

---

## Filtering Results

Once the effective limitation window is computed, results are filtered:

Each result item has an associated period (typically a month or a year).

**Rule (user decision 25.12.2026; statute §6, "the day the cause of action was born"):** limitation runs from the day the payment was **due**, not from the day of work. A payment due inside the window is claimed whole, a payment due before it is time-barred whole. It replaces the proportional split of the boundary month and year (and the decisions of 09.12.2026 on the choice day's share and of 10.12.2026 on whole travel days / nights, at the window's start).

| Right | Due | At the window's start |
|---|---|---|
| Overtime, wage completion, seniority bonus, allowances, unlawful deductions, travel, lodging, pension, training fund, the order's severance contributions, a temporary worker's share | the end of the month (Wage Protection Law §9; ע"ע 49974-09-12 פלקוביץ, paras 42–44) | the boundary month is claimed whole |
| Recreation | the order's payment season (recreation/SKILL.md §Payment Date; ע"ע 36041-10-21 מסודה, paras 14–18) | the work year is claimed whole or not at all |
| Recreation of an hourly cleaning worker | with every wage (cleaning order §11(ה); מסודה, para 17) | the year's months from the boundary month on |
| Holidays | the holiday's date (no national ruling) | unchanged |
| Choice day ("יום בחירה") | it could be taken until the end of the year | whole when the worker worked in that year inside the window (metal ≤20 and wood_large: on a wage that is not monthly, holidays/SKILL.md) |
| Vacation | its own window | unchanged: a year split by the window is divided by employed days |

- In the code: `LimitationWindow.claim_start` = the first day of the month that holds `effective_window_start` (general window; vacation: the window's own start). Every monthly right, `month_fractions`, the claim's "months not time-barred" and the screens go by it. `effective_window_start` stays the legal date shown, and the date holidays go by.
- An hourly or daily worker's wage may be due at the middle of the month (§10), unless it is paid once a month. Payment once a month is assumed.
- A window that starts on the 1st: the previous month is not claimed, although its cause was born on that day (the careful side).

**The filing date's end:** a month or a year cut by the filing date (still employed) is claimed by its days inside the period, `amount × fraction`. Travel days and lodging nights are then rounded **down** to whole ones (user decision 10.12.2026), stored in `per_right.partial_months[].claimable_units` (`utils/whole_days`).

**Employed days only (user decision 10.12.2026):** the fraction counts only days inside an employment period. A break between employment periods (unpaid leave) counts nowhere: `fraction = employed days of the period inside the window ÷ employed days of the period`. Applies wherever a period is still split: the filing date's end and vacation years. If the period has no employed day, the calendar fraction is used.

---

## Data Flow Integration

### Each Right Declares Its Limitation Type

```
RightDefinition {
  id: string              // e.g., "overtime", "vacation", "pension"
  name: string
  limitation_type: string // references LimitationConfig.limitation_types[].id
  // ... calculation logic
}
```

### Pipeline Integration Point

**בקוד (21.12.2026, אושר ע"י המשתמש):** פונקציה ראשית אחת, `apply_limitation` ב-`backend/app/modules/limitation_apply.py`. היא מקבלת את הקלט, תקופת העבודה, תוצאות הזכויות ותאריך ההגשה, ומחזירה את `limitation_results` כולו (חלונות, תוצאה לכל זכות, ציר זמן, `month_fractions`, `wage_delay`) ועותקים של חגים, הבראה וחופשה עם שדות התצוגה של כל שנה (החלק הנתבע). `pipeline.py` קורא לה פעם אחת וכותב את הפלט ל-SSOT. כלי העזר (חלון, סינון חודש, ימי העסקה) נשארים ב-`modules/limitation.py`; זכות שמסוננת לפי חודשים (`filter_monthly_right`) ב-`modules/limitation_scope.py`; חגים, הבראה וחופשה, שנספרים לפי שנים, ב-`modules/limitation_yearly.py` (פיצול הקובץ 22.12.2026, בלי שינוי חישוב).

```
function applyLimitation(results: List<RightResult>, config: LimitationConfig): List<RightResult> {
  // Pre-compute effective windows for each limitation type
  windows = {}
  for type in config.limitation_types:
    base_start = type.window_calc(config.filing_date)
    windows[type.id] = computeEffectiveWindow(config.filing_date, base_start, config.freeze_periods)

  // Filter each result, tracking excluded amounts
  included = []
  excluded = []
  for r in results:
    window = windows[r.right.limitation_type]
    if r.period_end >= window.effective_start AND r.period_start <= config.filing_date:
      included.append(r)
    else:
      excluded.append(r)

  return { included, excluded }
}
```

---

## Results Display — Timeline Visualization

The limitation results must be displayed as an interactive **timeline** (ציר זמן) in the system UI (not in exports).

### Timeline Layout — Dual Bar Design

The display consists of **two parallel horizontal bars** (פסים צמודים):

**Bar 1 — Limitation (התיישנות):**
Shows the limitation window with its cutoff point and freeze periods.

**Bar 2 — Actual Employment (עבודה בפועל):**
Shows the periods where the worker actually worked. The worker may not have worked during the entire non-expired window (e.g., employment started after the effective window start, or there were gaps in employment).

```
RTL: ימין = ישן, שמאל = חדש

         הגשת תביעה          הקפאה            effective    base     תחילת עבודה
              │            ┌────────┐          window_start window     │
              ▼            │        │             │         │          ▼
Bar 1:   ├────────────────▓▓▓▓▓▓▓▓▓▓────────────┼─ ─ ─ ─ ─┼─────────┤
  התיישנות│    לא התיישן   ▓ הקפאה  ▓ לא התיישן  │ התיישן   │ התיישן  │
         │  (highlighted) ▓(marked)▓(highlighted)│(grayed)  │(grayed) │

Bar 2:   ├──────────────────────────────────────────────┼─────────────┤
  עבודה   │               עבודה בפועל                    │  לא עבד    │
         │              (highlighted)                   │ (grayed)   │
```

**Key observations:**
- The freeze period sits **inside** the non-expired zone (chronologically between filing date and effective window start). It does NOT separate expired from non-expired.
- The freeze **causes** the effective_window_start to be earlier than base_window_start. The gap between them shows the freeze's effect.
- The base_window_start marker (dashed line or subtle marker) shows where limitation would have fallen WITHOUT freezes.
- Bar 2 shows actual employment independently — the worker's employment period may be shorter than the limitation window.

### Required Elements

1. **Full span:** Both bars run from `filing_date` (left, most recent) to the earlier of `employment_start_date` or `effective_window_start` (right, earliest). RTL layout.

2. **Bar 1 — Limitation bar:**
   - **Claimable zone** (לא התיישן): from `filing_date` to `effective_window_start` — highlighted (colored, full opacity). This zone MAY contain freeze periods within it.
   - **Excluded zone** (התיישן): from `effective_window_start` to `employment_start` — grayed out, reduced opacity.
   - **Freeze periods:** Marked as distinct overlay blocks (hatched pattern / different color) at their **chronological position** on the timeline. They appear WITHIN the claimable zone. Tooltip shows freeze name and dates.
   - **Base vs. effective markers:** Two vertical lines — `base_window_start` (dashed, subtle) and `effective_window_start` (solid, prominent). The distance between them visually represents the total freeze extension.

3. **Bar 2 — Employment bar:**
   - **Worked periods:** Highlighted where worker actually worked.
   - **Non-work periods:** Grayed out (before employment start, gaps, after employment end).

4. **Per-limitation-type view:** If multiple limitation types are active (general + vacation), show a pair of bars per type so the user can see each cutoff independently.

### Display Data Structure

```
TimelineData {
  employment_start: date
  employment_end: date
  filing_date: date

  limitation_windows: List<{
    type_id: string               // "general", "vacation"
    type_name: string             // "התיישנות כללית", "התיישנות חופשה"
    base_window_start: date       // without freezes
    effective_window_start: date  // with freezes
  }>

  freeze_periods: List<{
    name: string
    start_date: date
    end_date: date
  }>

  work_periods: List<{            // actual employment periods
    start_date: date
    end_date: date
  }>

  summary: {
    total_employment_days: integer
    claimable_days_general: integer
    excluded_days_general: integer
    claimable_days_vacation: integer
    excluded_days_vacation: integer
    total_freeze_days: integer
  }
}
```

### Interaction

- Hovering over the excluded zone shows: "תקופה זו התיישנה — X חודשים, ₪Y הוחרגו מהתביעה"
- Hovering over a freeze period shows: "הקפאת [name] — [start] עד [end] ([days] ימים)"
- Hovering over the claimable zone shows: "תקופת התביעה: X חודשים" and, on the next line, the date range
- Hovering over the gap between base and effective markers shows: "הארכה בשל הקפאות — [days] ימים"

---

## Edge Cases

1. **Freeze period entirely BEFORE the base window** — no effect on limitation. The freeze only matters if it overlaps with (or is reached by extension of) the limitation window.

2. **Freeze period entirely AFTER filing_date** — irrelevant. Limitation is always backwards from filing date.

3. **Multiple overlapping freeze periods** — merge before computing. If freeze A is Jan 1–Jun 30 and freeze B is Mar 1–Sep 30, merged = Jan 1–Sep 30 (273 days, not 362).

4. **Freeze period spans the entire base window** — the window extends backwards by the full freeze duration.

5. **Employment started AFTER effective_window_start** — the window doesn't extend the claimable period beyond employment. The limitation window defines the MAXIMUM claimable range; employment dates define the ACTUAL range. The intersection is what counts.

6. **Filing date is within a freeze period** — the freeze period still counts. Days from freeze start to filing date are frozen; the limitation window extends accordingly.

7. **Vacation limitation edge — December 31 filing** — Filing on Dec 31, 2025: current year = 2025, window starts Jan 1, 2022. Filing on Jan 1, 2026: current year = 2026, window starts Jan 1, 2023. One day difference → one full year difference in coverage. This is correct per the "3 + שוטף" rule.

8. **No freeze periods configured** — effective window = base window. The algorithm handles this naturally (zero freeze gaps to skip).

9. **No limitation types configured** — should not happen (general is always present). If it does, treat all rights as using general.

10. **Election day (יום בחירה) in a year split by limitation** — claimed whole when the worker worked in that year inside the window (user decision 25.12.2026, replaces the share of 09.12.2026): the day could be taken until the end of the year. Its value: the highest `salary_daily` among the year's months inside the window (including the month in which the window starts), never a wage of the time-barred part.

---

## Anti-Patterns (DO NOT DO)

1. **DO NOT** cut input periods before calculation. Calculate all rights over the full employment period, then filter.
2. **DO NOT** hardcode the war freeze. It must be a configurable entry in the freeze periods list.
3. **DO NOT** hardcode limitation durations or types. Use the configurable limitation type registry.
4. **DO NOT** assume monthly granularity. Some rights may have daily granularity. The filter must handle both.
5. **DO NOT** silently discard limited-out amounts. Track them separately for transparency.
6. **DO NOT** apply limitation during calculation. Limitation is a POST-PROCESSING step.
7. **DO NOT** forget to merge overlapping freeze periods before computing. Two overlapping freezes should not double-count days.
8. **DO NOT** confuse calendar years with anniversary years for vacation limitation. "3 + שוטף" means calendar years (Jan 1 to Dec 31), not years from employment start.
9. **DO NOT** hardcode the right-to-limitation mapping. It must be configurable so new limitation types can be assigned to rights from the UI.
