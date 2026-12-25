---
name: overtime-calculation
description: |
  Israeli labor law overtime calculation engine for the Claims Wizard (אשף התביעות).
  Use this skill whenever working on overtime (שעות נוספות) calculation logic, 
  shift classification, weekly/daily threshold computation, rest-window (חלון מנוחה) 
  placement, or overtime pricing. This is the most complex calculation in the system.
  ALWAYS read this skill before touching any overtime-related code.
---

# Overtime Calculation — Israeli Labor Law

## CRITICAL WARNINGS

1. **NO ROUNDING. EVER.** All hours are decimal (e.g., 7.5, 8.4). Never round up or down.
2. **No "lazy" shortcuts.** The algorithm must handle ANY shift pattern, not just common ones. If it only works on golden-test cases, it is BROKEN.
3. **Overtime is per-SHIFT, not per-day.** The law says "daily" but means per-shift. A worker can have multiple shifts in one calendar day.
4. **The claim amount is the DIFFERENCE only.** Overtime section claims 25%/50%/75%/100% — NOT 125%/150%/175%/200%. Base pay (100%) belongs in the salary completion (השלמת שכר) section.
5. **Every right is toggleable.** The user can mark any right as "paid by employer" to exclude it from the claim.
6. **ALL THRESHOLDS MUST BE CONFIGURABLE.** Never hardcode threshold values. Store them in a configuration object with sensible defaults. The user must be able to override any threshold from the UI.

```
OTConfig {
  weekly_cap: 42              // סף שבועי — ברירת מחדל 42
  threshold_5day: 8.4         // סף יומי בשבוע 5 ימים
  threshold_6day: 8.0         // סף יומי בשבוע 6 ימים
  threshold_eve_rest: 7.0     // סף ערב מנוחה
  threshold_night: 7.0        // סף משמרת לילה
  tier1_max_hours: 2          // שעות מקסימום ב-Tier 1 לפני מעבר ל-Tier 2
}
```
All calculation logic reads from this config object, never from inline constants.

**§Industry Overrides.** An industry order can change a threshold: `settings.json → ot_config.industry_overrides = {industry: {field: value}}`, applied on top of the config when the case's industry matches. Today: `halls` → `threshold_night: 6` (halls order §16: a night shift of 6 hours counts as a full work day; §22: the OT premiums are paid after 6 hours; user decision 11.12.2026). Everything else (weekly cap 42, tiers) stays by law, except the orders below.

**Orders whose wording is more favourable than the law (approved by the user, 25.12.2026; replaces the 11.12.2026 decision "overtime by law in every new industry").** The rule: the more favourable wording of the relevant order decides (case-law-reading SKILL, order of authority). Read in the official text of each order.

| Industry | Setting | Rule | Source |
|---|---|---|---|
| `wood` | `threshold_5day: 8` | the regular day is 8 hours, in a five-day week too | order 1985 (up to 20 workers), §5 |
| `wood_large` | `threshold_5day: 8` | the same | order 1985 (over 20 workers), §10 |
| `agriculture`, `gardening` | `rest_regular_rate: 1.75` | every hour in the weekly rest or on a holiday: 175% instead of 150% | order 2001, §17(ב) |
| `agriculture`, `gardening` | `friday_5day_rate: 1.5` | in a five-day workplace, every hour of a Friday worked: 150% | order 2001, §17(ג) |
| `metal_large` | `threshold_5day: 8` | the regular day is 8 hours, in a five-day week too | order 1973, §7(א) (approved 25.12.2026) |
| `metal_large` | `rest_regular_rate: 2` | every hour in the weekly rest or on a holiday: 200% instead of 150% | order 1973, §8(ד): an addition of 100% (approved 25.12.2026) |

- **Wood and metal over 20 workers, the 8-hour day:** the threshold only. The full day a daily wage is divided by, and an hourly wage is multiplied by (salary-conversion), stays the law's 8.4 in a five-day week; so does the full day a global daily wage pays for (stage 8). The wood order writes the 8-hour day beside a week of 47 hours in six days; the shorter 6 and 7-hour eves it pays as 8 are not calculated.
- **Rest rate:** only tier 0 changes (175%, claim 75%). Tier 1 stays 175% and tier 2 stays 200%: the order's 175% is of a regular day, and is not added to the overtime premium. Where the order's rate is above tier 1 (metal over 20 workers: 200%), the tier 1 hours inside the rest window move to tier 2 (200%) in stage 7.5, so an overtime hour is never below a regular one; nothing is added on top of 200%.
- **Friday (stage 7.5, `stage7_5_order_friday.py`):** a five-day workplace is an effective period in which, in more than half of the weeks worked, the worker worked exactly five days, none of them a Friday. There every Friday shift is marked `order_friday`: its regular hours outside the rest window are priced at 150% (claim 50%), and its tier 1 hours outside the rest window move to tier 2 (150%). Hours inside the rest window keep the rest rates. The weekly 42-hour count does not change. Not when Friday is the rest day.
- A minor: the order's rates apply as for an adult.

**§Under 18 (approved by the user, 24.12.2026; checked in Nevo).** Before the 18th birthday the thresholds are those of חוק עבודת הנוער §20, not of חוק שעות עבודה ומנוחה (which does not apply to a minor, §44): `settings.json → ot_config.youth`.

| | Adult | Under 18 |
|---|---|---|
| Week | 42 | **40** |
| Day, 5-day / 6-day week | 8.4 / 8 | **8 / 8** |
| Eve of rest or holiday (§20(ב)) | 7 | 7 |
| Night shift | 7 | **8** (no shorter night day for a minor; night work is forbidden, §24, but gives no premium of its own) |

- **Why a premium at all:** a minor employed beyond §20 or in the weekly rest gets a "שכר ראוי" at a rate similar to חוק שעות עבודה ומנוחה (סע"ש (חי') 16566-10-18 ואניו איאנאו נ' סבריה, 11.4.2021; §40א). So the tiers, the rest window and the rates (125 / 150, rest 150 / 175 / 200) do not change.
- **Ages 16-18:** §20(א1) allows up to 9 hours a day in some workplaces when the week does not exceed 40. The threshold stays 8: the ruling that calculated it for a worker who had turned 16 counted from 8 hours and 40 a week (סע"ש (י-ם) 17270-10-19 אבו שאקרה נ' שרפלר, 1.8.2021).
- Both rulings are of regional courts; no National Court ruling was found.
- **Per day:** a shift's thresholds are by the age on its `assigned_day`; the birthday itself is already adult. The birthday comes from `utils/age.py: worker_birthday` (year only: 1 January). `threshold_reason` gets ` + under 18`.
- **The birthday's week:** the weekly cap is the one of each shift's day (stage 6): regular hours are counted up to 40 before the birthday, and up to 42 from it on.
- An industry order that shortens the day still applies to a minor (halls night: 6).
- The full day a daily / per-shift wage pays for is 8 hours too (salary-conversion/SKILL.md, "A minor's daily / per-shift wage").
- Unchanged: job scope (÷ 42).

---

## Conceptual Model

Overtime calculation is a **pipeline** with distinct stages. Each stage has clear inputs and outputs. **Never collapse stages together** — that's what caused the previous project to fail.

```
Raw Work Entries
       │
       ▼
┌─────────────────┐
│ 1. SHIFT        │  Group raw entries into shifts
│    ASSEMBLY     │  (break ≤ 3h = same shift)
└────────┬────────┘
         │ List<Shift>
         ▼
┌─────────────────┐
│ 2. SHIFT        │  Assign each shift to a calendar day & week
│    ASSIGNMENT   │  (majority rule, tie → earlier)
└────────┬────────┘
         │ List<AssignedShift>
         ▼
┌─────────────────┐
│ 3. WEEK         │  Determine week type (5/6) per week
│    CLASSIFICATION│  Count distinct work days in the week
└────────┬────────┘
         │ List<ClassifiedWeek>
         ▼
┌─────────────────┐
│ 4. THRESHOLD    │  For each shift: determine applicable daily threshold
│    RESOLUTION   │  (8.4 / 8 / 7 based on week type + exceptions)
└────────┬────────┘
         │ List<ShiftWithThreshold>
         ▼
┌─────────────────┐
│ 5. DAILY OT     │  Per shift: hours beyond threshold → OT tiers
│    DETECTION    │  Tier 1 = first 2 OT hours, Tier 2 = remaining
└────────┬────────┘
         │ List<ShiftWithDailyOT>
         ▼
┌─────────────────┐
│ 6. WEEKLY OT    │  Per week: sum regular hours, if > 42 →
│    DETECTION    │  assign weekly OT to shifts chronologically
└────────┬────────┘
         │ List<ShiftWithAllOT>
         ▼
┌─────────────────┐
│ 7. REST WINDOW  │  Per week: compute 36h rest window placement
│    PLACEMENT    │  (optimization: minimize work hours in window)
└────────┬────────┘
         │ List<ShiftWithRestWindow>
         │
═════════╪═══════════════════════════════════════════════
  STAGES │ 1-7 → run in INPUT PROCESSING (step 2)
  OUTPUT │ → writes shifts + weeks to SSOT (hours only, no ₪)
         │
  STAGE  │ 8 → runs in RIGHTS CALCULATION (step 4)
  REASON │ → needs salary_hourly from salary conversion (step 3)
═════════╪═══════════════════════════════════════════════
         │
         │ + salary_hourly from SSOT.period_month_records
         ▼
┌─────────────────┐
│ 8. PRICING      │  Per shift-hour: combine OT tier (0/1/2) ×
│                 │  day type (regular/rest) → rate
│                 │  Then subtract base (100%) → claim amount
└─────────────────┘
```

### Why the split?

Stages 1–7 produce `regular_hours` and `week_type` which are consumed by:
- **Salary conversion** (needs regular_hours per month to compute salary_hourly)
- **Job scope** (needs regular_hours per month)
- **Holidays** (needs week_type per week)

Stage 8 needs `salary_hourly` which only exists after salary conversion runs. The dependency chain is: stages 1–7 → salary conversion → stage 8. Stages 1–7 cannot be deferred.

---

## Stage Details

### Stage 1: Shift Assembly

**Input:** Raw work entries (start_time, end_time per work segment, plus break definitions from work pattern)

**Rules:**
- A shift = continuous work minus breaks
- If gap between two work segments ≤ 3 hours → they are ONE shift with a break
- If gap > 3 hours → two separate shifts
- **Around midnight too (user decision 25.12.2026):** the same rule holds between the last shift of one date and the first of
  the next: 15:00–23:00 and 01:00–05:00 are ONE shift with a two-hour break. Hours of Work and Rest Law §20(b) (a break inside a
  work day is up to three hours) and §21 (at least eight hours between two work days). The gap is a break and is not paid.
  Limits: the joined shift is at most 24 hours from start to end; shifts under two different wages are not joined (each is
  priced by its own); shifts of a statistical pattern are not joined, because their clock times and dates are assumed by the
  software (22:00, 07:00) and not stated by the client. Overlapping shifts are not joined: the form warns about them.
- Shift net hours = total time minus break time (breaks are not worked hours)
- A break is a clock time without a date. In a shift that crosses midnight, a break after midnight (00:00–00:30 in an 18:00–06:30 shift) is on the next calendar day and is subtracted like any other break. Each break is placed on the day (the shift's date or the next) where it overlaps the day's worked segments more; a tie goes to the shift's date

**Output:** `List<Shift>` where each Shift has:
- `segments: List<{start: datetime, end: datetime}>` (the actual work parts)
- `breaks: List<{start: datetime, end: datetime}>`
- `net_hours: decimal` (total worked time, no rounding)
- `start: datetime` (start of first segment)
- `end: datetime` (end of last segment)

### Stage 2: Shift Assignment (Day & Week)

**Input:** `List<Shift>`

**Rules for day assignment:**
- A shift belongs to the calendar day (00:00–24:00) in which the MAJORITY of its net hours fall
- Tie → assign to the EARLIER day
- Calendar day = midnight to midnight

**Rules for week assignment:**
- Same majority rule applied to weeks
- Week = Sunday 00:00 to Saturday 24:00
- Tie → assign to EARLIER week

**Rule for the month (22.12.2026):**
- `assigned_month` = the month of `assigned_day`
- A night shift that starts on the last day of its effective period (end of employment, a break, a change of wage or pattern) can be assigned to the next day, which is no longer in that period. Its `assigned_month` is then the month of `shift.date`, the day it started. Otherwise a period ending on the last day of a month gets a row for a month it does not have.
- Only the month changes: `assigned_day` (thresholds, travel day) and `assigned_week` stay by the majority rule.
- Day lists (the detailed tab and the daily Excel sheet) show such a shift on `shift.date`, inside its month (`Shift.listed_day`).
- Every monthly figure (aggregator, pricing, monthly breakdown, travel, limitation, screen, Excel) reads the shift's month from here (`Shift.month`), never from `assigned_day`.

**Output:** `List<AssignedShift>` — each shift now has `assigned_day: date`, `assigned_week: (year, week_number)` and `assigned_month: (year, month)`

### Stage 3: Week Classification

**Input:** `List<AssignedShift>` grouped by week

**Rules:**
- Count the number of DISTINCT `assigned_day` values in the week that have at least one shift
- If distinct work days > 5 → week type = "6" (six-day week)
- If distinct work days ≤ 5 → week type = "5" (five-day week)

**Output:** Each week tagged with `week_type: 5 | 6`

### Stage 4: Threshold Resolution

**Input:** Each `AssignedShift` with its week's `week_type`

**Base thresholds:**
| Week Type | Daily (Shift) Threshold |
|-----------|------------------------|
| 5         | 8.4 hours              |
| 6         | 8.0 hours              |

**Weekly threshold:** Always 42 hours (regardless of week type); 40 under 18 (§Under 18)

**Exception 1 — Eve of Rest (ערב מנוחה):**
- Threshold = **7.0 hours** (always)
- Definition: The 24-hour period BEFORE the start of the rest day
- For Saturday rest: 24 hours before candle lighting (כניסת שבת)
  - Candle lighting time varies by DATE and DISTRICT (מחוז)
  - The system must have a lookup table: `(date, district) → candle_lighting_time`
  - Eve of rest starts 24 hours before candle lighting
- For Friday/Sunday rest: the calendar day before (simple 00:00–24:00)
- A shift is classified as "eve of rest" if its `assigned_day` falls within the eve-of-rest window
- **Holiday eve = eve of rest** (user decision 09.12.2026): a shift that starts within the 24 hours before a holiday's entry also gets threshold 7.0. Applies whether or not the holiday itself was worked.

**Exception 2 — Night Shift (משמרת לילה):**
- Threshold = **7.0 hours** (`threshold_night`; halls: 6.0, §Industry Overrides)
- Definition: A shift where ≥ 2 hours fall within the 22:00–06:00 window
- Count actual hours of the shift (including across midnight) that overlap with any 22:00–06:00 band. A break is not work: its minutes are not counted (user decision 25.12.2026)

**Combined exceptions:** If a shift qualifies as BOTH eve-of-rest AND night shift → threshold = min(threshold_eve_rest, threshold_night) = 7.0 by default (no stacking); halls 6.0

**Output:** Each shift now has `threshold: decimal` (7.0, 8.0, or 8.4)

### Stage 5: Daily (Per-Shift) Overtime Detection

**Input:** Each shift with `net_hours` and `threshold`

**Rules:**
- If `net_hours <= threshold` → all hours are regular (Tier 0)
- If `net_hours > threshold`:
  - Hours up to threshold → Tier 0 (regular)
  - Next 2 hours → Tier 1 (first overtime tier)
  - Remaining hours → Tier 2 (second overtime tier)

**Example:** Shift of 11h, threshold 8.0:
- 8.0h Tier 0, 2.0h Tier 1, 1.0h Tier 2

**Output:** Each shift annotated with:
- `regular_hours: decimal`
- `ot_tier1_hours: decimal`
- `ot_tier2_hours: decimal`
- `daily_ot_total: decimal` (tier1 + tier2)

### Stage 6: Weekly Overtime Detection

**Input:** All shifts in a week, already annotated with daily OT

**Rules:**
1. Sum all `regular_hours` (Tier 0 only!) across all shifts in the week
2. If sum ≤ 42 → no weekly overtime
3. If sum > 42 → the excess = weekly overtime hours
4. These weekly OT hours are **attributed to the shifts where they were worked**, in **chronological order** (by shift start time)

**CRITICAL — UNIFIED TIER ASSIGNMENT:**
After attributing weekly OT to shifts, each shift has a total OT count = daily OT + weekly OT.
Tier assignment happens **ONCE per shift** on the combined total:
- First 2 OT hours (from any source) → Tier 1
- All remaining OT hours → Tier 2
- **Maximum 2 hours Tier 1 per shift. No exceptions. No separate counting.**

**CRITICAL:** Weekly OT only applies to hours that were NOT already counted as daily OT. The weekly threshold is a "safety net" that catches hours that escaped daily detection.

**Example:** 6 shifts × 8h in week type "6" (threshold 8.0):
- Daily OT per shift: 0 (8h ≤ 8.0)
- Weekly regular total: 48h
- Weekly OT: 48 - 42 = 6h
- Attribution: shifts 1-5 contribute 8h regular each (40h), shift 6 contributes 2h regular (reaching 42), then 6h weekly OT
- Shift 6 total OT: 6h → 2h Tier 1 + 4h Tier 2

**Detailed attribution algorithm:**
1. Sort shifts by start time (chronological)
2. Walk through shifts, accumulating regular hours
3. When accumulated regular > 42, the current shift is the "crossover" shift
4. In the crossover shift: some hours are regular (up to reaching 42 total), rest are weekly OT
5. All subsequent shifts: ALL their regular hours become weekly OT
6. **Per shift: combine daily_ot + weekly_ot → total_ot. First 2h = Tier 1, rest = Tier 2.**

**Output:** Each shift now has:
- `regular_hours: decimal` (may have decreased from stage 5)
- `total_ot_hours: decimal` (daily + weekly combined)
- `ot_tier1_hours: decimal` (first 2 of total_ot, max 2)
- `ot_tier2_hours: decimal` (remainder)

### Stage 7: Rest Window Placement

> **הערה ארכיטקטונית:** שלב 7 מתועד כאן בתוך סקיל שעות נוספות כי זו הזכות העיקרית
> שמשתמשת בו. אבל בקוד — חלון המנוחה צריך להיות **שירות נפרד** (RestDayWindowService)
> כי גם השלמת שכר מולן משתמשת בו. ארכיטקטורת הקוד:
> ```
> ShabbatTimesService (שכבה תחתונה — שליפת זמנים)
>     ↓
> RestDayWindowService (שכבה אמצעית — אופטימיזציית חלון)
>     ↓
> OvertimeCalculator + MulanCalculator (שכבה עליונה — צרכנים)
> ```
> שני הסקיל הנפרדים (זמני שבת, חלון מנוחה) מתועדים כאן לנוחות.
> בקוד — מודולים נפרדים עם ממשק ברור.

**Input:** All shifts in a week + rest day definition + district

**Output:** Per week: `rest_window: {start: datetime, end: datetime}`

#### 7.1 Legal Basis

חוק שעות עבודה ומנוחה, תשי"א-1951, סעיף 7:
המנוחה השבועית חייבת להיות לפחות 36 שעות רצופות, ולעובד יהודי חייבת לכלול את השבת.

**חלון 36 השעות** מחושב לכל שבוע סביב יום המנוחה בלבד. גם לשבוע בלי עבודה שלפני שבוע עבודה או אחריו יש חלון (החלטת המשתמש 25.12.2026): משמרת ליל שבת שנגמרת ביום ראשון, אצל מי שנח בראשון, היא עבודה במנוחה גם כשבשבוע שאחריה לא עבד.

**חגים (החלטת המשתמש, 09.12.2026):** בנוסף לחלון השבועי, כל חג הוא חלון מנוחה משלו — מכניסת החג (הדלקת נרות בערב החג) ועד צאתו (הבדלה), לפי המחוז, מ-`data/holiday_times/{district}.csv` (static-data/SKILL.md). ביום מנוחה שישי/ראשון: היום הקלנדרי של החג. שעות שבתוך חלון של חג מתומחרות כעבודה במנוחה (150% / 175% / 200%); משמרת שנוגעת בחג מסווגת מול האיחוד של חלונות החגים והחלונות השבועיים סביבה (שלב 7, מעבר 3). דמי חגים משולמים בנוסף, בזכות "דמי חגים" (כפל). משמרות בחג קיימות רק כש-`worked_on_holidays = true`; אחרת (ברירת המחדל מ-12.12.2026) שלב 1b מוחק אותן (holidays/SKILL.md). משמרות ערב החג נקבעות לפני שעות נוספות לפי `holiday_eve_work` (ברירת מחדל: כמו בערב המנוחה של אותו שבוע, לפי יום המנוחה שבטופס; holidays/SKILL.md), ומה שנשאר בערב החג מתומחר כערב מנוחה.

#### 7.2 Four Rules (סדר עדיפויות)

החלון חייב לקיים את כל ארבעת הכללים, בסדר עדיפות יורד:

1. **בדיוק 36 שעות** — לא 35:59, לא 36:01
2. **כיסוי מלא של יום המנוחה** — אף חלק ממנו לא נשאר מחוץ לחלון. כשיום המנוחה שבת, הסוף תלוי בהודעת המעסיק (החלטת המשתמש 25.12.2026, לפי ע"ע (ארצי) 9623-02-18 מיקוד, סעיפים 87 עד 89 ו-93):
   - `rest_hours_notice = false` (ברירת המחדל: לא נמסרה הודעה ברורה על שעות המנוחה) — מהדלקת נרות ועד **חצות של מוצאי שבת**. עבודה אחרי חצות אינה מנוחה, אלא אם 36 השעות הושלמו שם לפי כלל 4
   - `rest_hours_notice = true` — מהדלקת נרות ועד הבדלה
   - יום מנוחה שישי או ראשון הוא יום לוח שלם, והשדה אינו משפיע
   - הסבר באקסל כשעבד במוצאי שבת בתקופת התביעה: `export/ot_method_notes.py`, לפי `Week.saturday_night_hours`
3. **רציפות** — בלוק אחד ללא הפסקות
4. **מינימום שעות עבודה בתעריף מנוחה** — מיקום החלון על ציר הזמן כך שיכלול כמה שפחות שעות עבודה בפועל מחוץ ליום המנוחה עצמו (כלל 2)

#### 7.3 Shabbat Times — Data Source

הגדרת "שבת" בחוק הישראלי עוקבת אחרי **ההגדרה ההלכתית**:
- **כניסה:** הדלקת נרות — מספר דקות קבוע לפני השקיעה, לפי מנהג המקום
- **יציאה:** הבדלה / צאת הכוכבים — שלושה כוכבים קטנים (שמש 8.5 מעלות מתחת לאופק)

**מקור נתונים: קבצים סטטיים מחושבים מראש**

במקום קריאת API בזמן ריצה, המערכת משתמשת בקבצי נתונים סטטיים שמכילים
זמני כניסת שבת (הדלקת נרות) ויציאת שבת (הבדלה) לכל שבוע, לכל מחוז,
בטווח 1948–2148.

**מבנה הקבצים:**
```
data/shabbat_times/
├── jerusalem.csv
├── tel_aviv.csv
├── haifa.csv
├── south.csv
└── galil.csv
```

**פורמט כל קובץ (CSV):**
```
date,candles,havdalah
2024-01-05,16:13,17:28
2024-01-12,16:19,17:34
...
```

- `date`: תאריך יום שישי (הגרגוריאני) של אותו שבוע
- `candles`: שעת הדלקת נרות (local time, `HH:MM`)
- `havdalah`: שעת הבדלה (local time, `HH:MM`)

**ייצור הקבצים:** סקריפט חד-פעמי (`scripts/generate_shabbat_times.py`) שמחשב
את הזמנים באמצעות ספריית חישוב אסטרונומי (או שואב מ-Hebcal API) ושומר לקבצים.
הסקריפט רץ פעם אחת בפיתוח, לא בזמן ריצה.

**פרמטרי הייצור:** הסקריפט צריך את אותם פרמטרים שהיו נשלחים ל-API:
- קואורדינטות למחוז (ראה 7.4)
- ערך `b` (דקות הדלקת נרות לפני שקיעה, לפי מחוז)
- אזור זמן: `Asia/Jerusalem`
- שיטת חישוב הבדלה: צאת הכוכבים (8.5 מעלות)

**אימות:** לאחר הייצור, מדגם אקראי של ~50 תאריכים מאומת מול Hebcal API
כ-sanity check.

**יתרונות:**
- אפס תלות בשירות חיצוני בזמן ריצה
- אפס latency (lookup ישיר במקום ~20 שניות לתקופה של 3 שנים)
- דטרמיניסטי — אותו קלט תמיד נותן אותה תוצאה
- עובד offline
- נפח: ~10,400 שורות × 5 מחוזות ≈ 2.5MB סה"כ (זניח)

**גישה בקוד:**
```
function getShabbatTimes(date, district) → { candles: datetime, havdalah: datetime }
```
טוען את הקובץ הרלוונטי למחוז, מוצא את השורה לפי תאריך שישי הקרוב ביותר.

#### 7.4 District Configuration (מחוזות)

| מפתח | מחוז | קו רוחב | קו אורך | b (דקות) |
|-------|------|----------|----------|----------|
| `jerusalem` | ירושלים | 31.7683 | 35.2137 | 40 |
| `tel_aviv` | תל אביב-יפו | 32.0853 | 34.7818 | 18 |
| `haifa` | חיפה | 32.7940 | 34.9896 | 30 |
| `south` | באר שבע | 31.2530 | 34.7915 | 18 |
| `galil` | נוף הגליל | 32.7070 | 35.3273 | 18 |

שלושת ערכי ה-b (40, 30, 18) הם מנהגים הלכתיים מבוססים.
ירושלים מקבלת את הדלקת הנרות המוקדמת ביותר (40 דקות לפני שקיעה).

**הערה:** הפער בפועל בין המחוזות הוא דקות בודדות ברוב המקרים, אבל
הקפדה על הזמנים הנכונים חיונית לעמידה בדרישות החוק.

#### 7.5 Optimization Algorithm (אלגוריתם אופטימיזציה)

**מודל:**
```
ציר זמן (שישי → שבת → ראשון):

     שישי בוקר   שישי ערב   שבת בוקר   שבת ערב   ראשון בוקר
     ──────────┬─────────────────────┬──────────────
               │       שבת           │
               │ (נרות → הבדלה)      │
     ──────────┴─────────────────────┴──────────────
     
     ◄─לפני──►│                     │◄───אחרי────►
     (ריפוד)   │    חובה לכלול       │  (ריפוד)
     
     לפני + משך_שבת + אחרי = 36
```

**בעיית אופטימיזציה:**
- משתנה: `before` (שעות ריפוד לפני שבת)
- `after = padding_total - before`
- `window_start = shabbat_start - before`
- `window_end = shabbat_end + after`
- `shabbat_end` = סוף יום המנוחה לפי כלל 2: חצות של מוצאי שבת, או הבדלה כשנמסרה הודעה
- **מטרה:** מזער `work_in_padding = work_hours_in(window_start, shabbat_start) + work_hours_in(shabbat_end, window_end)`

**שיטה — נקודות שבירה (Breakpoints):**

פונקציית המטרה היא **ליניארית למקוטעין** — היא משנה שיפוע רק בנקודות שבהן
מתחילה או נגמרת משמרת. לכן מספיק לבדוק רק את הנקודות הללו:

1. `before = 0` (כל הריפוד אחרי)
2. `before = padding_total` (כל הריפוד לפני)
3. לכל משמרת שנגמרת לפני כניסת שבת: `before = (shabbat_start - entry.end)` ו-`before = (shabbat_start - entry.start)`
4. לכל משמרת שמתחילה אחרי יציאת שבת: `before = padding_total - (entry.start - shabbat_end)` ו-`before = padding_total - (entry.end - shabbat_end)`
5. סנן: רק ערכים בטווח `[0, padding_total]`

**חישוב לכל נקודה:** סכום שעות עבודה שחופפות עם אזורי הריפוד.
**בחר:** הנקודה עם הסכום המינימלי. שוויון → העדף ריפוד אחרי (שרירותי אך עקבי).

**מספר איטרציות:** מקסימום `2 + 4 × מספר_משמרות_סוף_שבוע`. בפועל 2-10.

#### 7.6 Hour Classification

לאחר קביעת החלון, כל שעת עבודה מסווגת:
- שעה שנופלת **בתוך** `[window_start, window_end]` → תעריף יום מנוחה
- שעה שנופלת **מחוץ** → תעריף רגיל

משמרת שחוצה את גבול החלון **מפוצלת** — חלק בתעריף מנוחה, חלק בתעריף רגיל.
דירוג השעות הנוספות (tier) נקבע על פי **כלל המשמרת** ולא משתנה בגבול החלון.

#### 7.7 Data Loading

הנתונים נטענים מקובץ CSV סטטי (ראה 7.3). בתחילת החישוב, טען את כל
השורות הרלוונטיות לטווח התאריכים של תקופת ההעסקה למילון ב-memory:

```
shabbat_cache = loadShabbatTimes(district, start_date, end_date)
// Returns Map<friday_date, {candles: datetime, havdalah: datetime}>
```

כל קריאה ל-`getShabbatTimes(date, district)` מגיעה מה-cache. אין I/O בזמן חישוב.

#### 7.8 Seasonal Variation

משך השבת יציב יחסית (~25 שעות) כל השנה, כי גם כניסה וגם יציאה זזות יחד.
הריפוד תמיד בסביבות 10-11 שעות.

| עונה | דוגמה (תל אביב) | נרות | הבדלה | ריפוד |
|------|-----------------|------|-------|-------|
| חורף (ינואר) | 16:37 | 17:42 | ~10:55 |
| קיץ (יוני) | 19:30 | 20:30 | ~11:00 |

### Stage 8: Pricing

**⚠ ARCHITECTURE NOTE:** Stage 8 runs in the **Rights Calculation phase**, NOT in the Input Processing phase with stages 1–7. This is because pricing requires `salary_hourly` from the salary conversion module, which in turn requires `regular_hours` from stages 1–7. The dependency chain is: stages 1-7 → salary conversion → stage 8 (pricing).

**Input:** Each shift with OT tiers + rest window + salary_hourly (from SSOT period_month_records)

**Rate table:**

| OT Tier | Regular Day | Rest Window |
|---------|-------------|-------------|
| Tier 0  | 100% (order Friday: 150%) | 150% (agriculture, gardening: 175%) |
| Tier 1  | 125%        | 175%        |
| Tier 2  | 150%        | 200%        |

**Per-hour pricing for cross-boundary shifts:**
- For each hour (or fraction) in a shift, determine if it falls inside or outside the rest window
- Apply the rate based on BOTH its tier AND its rest/regular status
- A single shift can have hours at multiple different rates

**Claim calculation:**
- The overtime CLAIM is only the DIFFERENCE from base pay:

| OT Tier | Regular Day Claim | Rest Window Claim |
|---------|-------------------|-------------------|
| Tier 0  | 0% (order Friday: 50%) | 50% (agriculture, gardening: 75%) |
| Tier 1  | 25%               | 75%               |
| Tier 2  | 50%               | 100%              |

**Global pay — unpaid hours (החלטת המשתמש, 09.12.2026):**
Only for a salary tier marked global (`is_global`, salary-conversion/SKILL.md). Unmarked pay = a fixed hourly rate → premium only.
- Monthly global (`overtime_base_unpaid`): every tier 1/2 hour is claimed at 100% + the premium.
- Daily / per-shift global: a daily or per-shift wage pays for a legal full day only, on every pattern kind (user decisions 09.12 + 20.12.2026; `period_month_records.daily_pay_covers_hours` marks it, salary-conversion/SKILL.md). The full day is that of the shift's WEEK by stage 3: 8 h in a 6-day week, 8.4 h in a 5-day week (`run_pricing(week_full_day=...)`), and 8 h before the 18th birthday (`youth_full_day`, `adult_from`). In each day, every minute beyond it (day's net hours − full day) was never paid, so their claim is **100% + the premium** (e.g. 125% / 150% / 175% / 200%) instead of the premium only. Only the day's shifts that are themselves paid by the day count (user decision 25.12.2026): a night that began before the wage changed and ends on the day of the change is priced wholly by the wage of the day it began, and neither fills nor empties the other wage's day; the Excel says so (`export/ot_method_notes.py`). They are the day's last hours: taken from the latest shift of the day, and within a shift from the highest tier first (rest tier 2, tier 2, rest tier 1, tier 1, rest tier 0, tier 0). The breakdown row is marked `unpaid_base = true`.

**Global pay below the minimum wage (correction 24.12.2026):** the full claim of an `unpaid_base` hour is on the minimum-based hourly wage, so it already holds the minimum-wage gap. Salary completion therefore leaves these hours out (salary-completion/SKILL.md).

**No "employer paid rest premium" option** (user decision 09.12.2026): an employer who paid the rest premium but not the overtime premium does not occur in practice. The rest premium is always claimed (rest window: 50% / 75% / 100%).

**Toggle: "Employer paid base salary"** — If OFF:
- Base salary gap goes to "salary completion" (השלמת שכר מולן) section, not here

---

## Alternative Calculations (תחשיב חלופי) — החלטות המשתמש, 09.12.2026, 13.12.2026 ו-25.12.2026

**Purpose:** an extra calculation beside the claim. The legal calculation above stays the claim figure everywhere (results, summary, Word claim, Excel appendix, affidavit details). The alternative is never saved as the claim and never reaches the Word claim or the court appendix (the export endpoints refuse an SSOT computed with an alternative).

**Wording rule (user, 13.12.2026):** no user-facing text (screen, Excel, guide, help), and no code comment or doc, says what the alternative is for or names a purpose for it, and no warning line, tag or sentence says it is not part of the claim: it may be shown to the judge or the parties.

**Where (user, 13.12.2026):** not in the input form. On the results page a tab at the right edge ("תחשיב חלופי") opens a collapsible side panel (right) with every option: net as gross (salary-conversion/SKILL.md, only with a net tier), gardening by the general law (below, only in gardening) and the four overtime choices below. "הצג תחשיב חלופי" runs `/calculate` with `SSOTInput.alternative` and shows an alternative results page (title "תחשיב חלופי", the options, the regular total vs. this total and the difference, "חזרה לחישוב הרגיל"). Export: Excel only ("תחשיב חלופי לאקסל", POST /export/excel/alternatives = the appendix sheets with prefix "תחשיב חלופי" and the options in the summary sheet). One alternative at a time; nothing is saved.

**Input:** `SSOT.input.alternative` (ssot/SKILL.md): `net_as_gross`, and:

| Choice | Options |
|---|---|
| `hourly_basis` — hourly value | `"legal"`: the legal hourly wage (stage 8). `"actual_hours"`: the pay is spread over **all** hours worked, not only the hours it legally pays for. |
| `claim_scope` — what is claimed | `"legal"`: as stage 8 (base + premium for unpaid hours of global pay). `"premium_only"`: premium only, the base is treated as paid (removes the +100% of `unpaid_base` rows). |
| `monthly_ot_cap` — hours | `null`: all hours. A number N (0 < N ≤ 60): at most N overtime hours per calendar month — Wage Protection Law amendment 24, sec. 26ב (presumption up to 60 overtime hours a month without an attendance record). The user may enter fewer hours than 60 (e.g. the worker's own version). |

**Algorithm (deterministic, per stage-8 pricing row of every shift; applied after every other right was computed, so only overtime changes):**

```
month(shift) = shift.assigned_month

// 1. Hours cap — per calendar month, across all effective periods
ot_hours(month) = Σ row.hours where row.tier ∈ {1, 2}           // incl. rest-window tier 1/2
f(month) = 1 if cap is null or ot_hours(month) ≤ cap else cap / ot_hours(month)
counted_hours(row) = row.hours × (f(month) if row.tier ∈ {1,2} else 1)
// Proportional: every overtime row of the month shrinks by the same factor (no row is preferred).
// Rest-window tier 0 hours are not overtime hours and are never capped.

// 2. Hourly value — per (effective_period_id, month)
paid_hours   = Σ row.hours            where not row.unpaid_base      // hours the pay legally covers (uncapped)
unpaid_hours = Σ counted_hours(row)   where row.unpaid_base          // after the cap
ratio = paid_hours / (paid_hours + unpaid_hours)   if hourly_basis == "actual_hours" and paid_hours + unpaid_hours > 0
      = 1                                          otherwise
// Monthly global 10,000 ₪, 300 hours in a month, 118 of them overtime: 10,000/182 × 182/300 = 10,000/300.
// No minimum-wage floor.

// 3. The row is re-priced in place
row.hours = counted_hours(row); row.hourly_wage ×= ratio
if claim_scope == "premium_only" and row.unpaid_base: row.claim_multiplier −= 1; row.unpaid_base = false
row.claim_amount = row.hourly_wage × row.claim_multiplier × row.hours
shift.claim_amount = Σ row.claim_amount
```

**`daily_threshold` (user, 25.12.2026)** — `"legal"`: the config's thresholds. `"nine"`: in a 5-day week, overtime starts after 9 hours a day instead of 8.4. It replaces `threshold_5day` in the config of stages 1–7 only, before the options above:

- The 6-day threshold (8), night work, eve of rest or holiday (7), the weekly cap (42), the tiers and the rates do not change. Regular hours above 42 a week are still weekly overtime (stage 6), so the sum can be lower or higher than in the claim.
- An industry order that sets its own `threshold_5day` (§Industry Overrides) and a worker under 18 (§Under 18) keep their day.
- The hours a daily or per-shift wage pays for, and the value of a day (vacation, holidays), stay 8.4 / 8: only the overtime threshold changes. Of a global daily wage, an hour between 8.4 and 9 was not paid and is not overtime: claimed at 100% (`unpaid_base`, tier 0).
- Enabled in the panel only when a shift of the regular calculation has the threshold 8.4.

**`gardening_general_law` (user, 25.12.2026)** — gardening only: the whole case is calculated, shown and exported by the general law and orders, without the agriculture order (input normalization, PIPELINE.md §שלב ⓪א). The rights only that order grants drop out, and the rest follow the general rules (e.g. the pension waiting period of a worker not insured at the start).

Only overtime is re-priced by the pricing options. Salary completion is the same as in the claim, except with `premium_only`: the base is treated as paid, so the minimum-wage gap is due on every hour (salary-completion/SKILL.md).

The overtime result is rebuilt from the re-priced shifts; limitation, deductions (overtime already paid) and the summary follow as in the claim.

---

## Claim Wording (כתב התביעה) — החלטות המשתמש, 12.12.2026

Wording only, every salary type; the calculation is unchanged. Code: `backend/app/export/claim_docx.py` (`overtime` and the overtime-wording helpers). Claim period only (not time-barred).

- The monthly number of overtime hours is "כ-X", never "בממוצע", and the calculation lines stand only in the Excel appendix: the layout is in claim-export SKILL (user, 24.12.2026, replaces the weekly average and the calculation lines of 12.12.2026).
- An explanation paragraph built from the stage-8 pricing rows that actually occur: hours not paid at all → full rate (125% / 150%); hours paid at the regular wage only → the difference (25% / 50%); rest-day hours separately (150% / 175% / 200%, full or difference); unpaid regular hours (limited global pay, `unpaid_base`).
- "שכר כולל" / "השכר הגלובלי" only when the pay was global (a monthly tier, unless marked `is_global: false`, or a daily / per-shift tier marked `is_global`), and only by the tiers of the claim period: a wholly time-barred tier does not choose the wording.
- The hourly wage is written with 3 decimals, as in the salary section (65.934).
- The מת"ש reports sentence only for a worker with a work permit who received payslips.

---

## Input Data Requirements

The overtime engine requires:
1. **Work pattern** (דפוס עבודה): defines typical shifts, breaks, work days
2. **Employment periods**: date ranges with potentially different work patterns/wages
3. **Rest day**: which day is the worker's rest day (Saturday / Friday / Sunday / other)
4. **District** (מחוז): for candle lighting time lookup (only relevant if rest day = Saturday)
5. **Hourly wage per period**: from SSOT `period_month_records.salary_hourly` (available only at stage 8, after salary conversion)
6. **Toggles**: which components the employer already paid (from SSOT `right_toggles.overtime`)

---

## Edge Cases to Handle

1. **Shift crossing midnight** → belongs to the day with majority of hours
2. **Shift crossing week boundary (Sat 24:00)** → belongs to week with majority of hours
3. **Shift crossing INTO rest window** → split pricing: hours outside = regular rates, hours inside = rest rates. OT tier stays the same across the entire shift.
4. **Shift crossing OUT OF rest window** → same as above
5. **Worker with zero shifts in a week** → skip week entirely
6. **Very short shift (e.g., 0.5h)** → still counts, still accumulates toward weekly total
7. **Multiple shifts in one calendar day** → each is independent for daily OT, all count toward weekly total
8. **Eve of rest AND night shift** → threshold = 7, no stacking
9. **Week with mixed 5/6 threshold** → NOT POSSIBLE. Week type is determined once per week. All shifts in that week use the same base threshold (though exceptions may override for specific shifts).
10. **Holiday (חג)** (החלטת המשתמש, 09.12.2026) → חג שעבדו בו מתומחר כיום מנוחה מכניסתו ועד צאתו (ראו 7.1), ערב חג = ערב מנוחה (סף 7), ודמי חגים משולמים בנוסף. אילו משמרות יש בערב החג — לפי `holiday_eve_work` (החלטת המשתמש, 12.12.2026).
11. **Partial week (שבוע חלקי)** → Employment starts, ends, or has a gap mid-week. The weekly OT threshold (42) still applies as-is — fewer shifts simply means less chance of reaching it. No special rules. The week must be annotated with partial status for display:

```
WeekRecord {
  ...existing fields...
  is_partial: boolean
  partial_reason: "employment_start" | "employment_end" | "gap_start" | "gap_end" | null
  partial_detail: string    // e.g., "T2 started 2024-02-01 (Thursday)"
}
```

12. **Rest window crossing week boundary (חלון מנוחה חוצה שבוע)** → The 36-hour rest window is anchored to the rest day, not to the week. When the window extends beyond the week boundary (into the next or previous week), shifts from the adjacent week must be considered:

    **For optimization:** When computing optimal window placement for week A, include shifts from:
    - The last day of the previous week (e.g., Friday shifts from week A-1 if rest=Saturday)
    - The first day of the next week (e.g., Sunday shifts from week A+1 if rest=Saturday)

    **For classification:** After all windows are placed, classify ALL shifts against the rest window of their adjacent week if the window extends across the boundary:
    - A Sunday shift in week B may fall partially in the rest window of week A
    - A Friday shift in week A may fall partially in the rest window of week A-1
    - A shift can be affected by at most ONE rest window (its own week's or the adjacent week's)
    - If a shift is already classified with rest hours by its own week's window, do not overwrite

    **Implementation in `place_rest_windows`:**
    1. First pass: compute all windows (optimization) considering adjacent shifts
    2. Second pass: classify shifts — for each shift, check both its own week's window AND the adjacent week's window

    **Example:** rest_day=Saturday, Havdalah 17:32 → window ends Sunday ~04:30. A Sunday shift starting 02:00 has ~2.5h inside the previous week's rest window. Without cross-week handling, these hours are priced at regular rates instead of rest rates (150%+).

---

## Testing Strategy

### Unit Tests per Stage
Each pipeline stage must be independently testable with known inputs → expected outputs.

### Integration Test Cases

**Case 1: Simple week, no OT**
- 5 shifts × 8h, week type 5 (threshold 8.4)
- Expected: 40h regular, 0h OT, 0h weekly OT

**Case 2: Daily OT only**
- 5 shifts × 10h, week type 5 (threshold 8.4)
- Expected per shift: 8.4h regular, 1.6h tier1, 0h tier2
- Weekly regular: 42h → 0h weekly OT

**Case 3: Weekly OT only**
- 6 shifts × 8h, week type 6 (threshold 8.0)
- Expected: 0h daily OT per shift, 48h - 42h = 6h weekly OT
- Attribution: distributed across last shift(s)

**Case 4: Mixed daily + weekly OT**
- 6 shifts × 10h, week type 6 (threshold 8.0)
- Daily OT per shift: 2h tier1, 0h tier2
- Regular hours per shift: 8h → weekly total regular = 48h → 6h weekly OT
- Total OT: 12h daily + 6h weekly = 18h

**Case 5: Night shift threshold**
- Shift 20:00–05:00 (9h, 4h in 22:00–06:00 band ≥ 2h → night shift)
- Threshold = 7.0 → 7h regular, 2h tier1

**Case 6: Eve-of-rest threshold**
- Friday shift when Shabbat candle lighting is 16:30
- Eve of rest starts 24h before = Thursday 16:30
- Friday shift starts 07:00 → inside eve-of-rest window → threshold 7.0

**Case 7: Rest window cross-boundary**
- Shift 14:00–22:00, rest window starts at 16:30
- 2.5h regular-day rates, 5.5h rest-day rates
- OT tier determined by total shift hours vs threshold

**Case 8: Weekly OT across multiple shifts**
- Week: 5 shifts of 9h + 1 shift of 4h
- Daily OT: first 5 shifts have 1h tier1 each (threshold 8 in week 6)
- Regular: 5×8 + 4 = 44h → 2h weekly OT in last shift
- Last shift (4h): 2h regular (reaching 42 total) + 2h weekly OT tier1

---

## Anti-Patterns (DO NOT DO)

1. **DO NOT** calculate overtime as `total_weekly_hours - 42`. This ignores the per-shift structure entirely.
2. **DO NOT** hardcode candle lighting times. They change every week and vary by district. Use the static data files (see 7.3).
3. **DO NOT** treat daily and weekly OT as interchangeable. They are detected separately, attributed separately.
4. **DO NOT** assume shifts are always within one calendar day.
5. **DO NOT** round hours at any intermediate step.
6. **DO NOT** collapse the pipeline stages — each must be a separate, testable function.
7. **DO NOT** optimize for common cases at the expense of edge cases. A shift of 0.3 hours at 23:50 on Saturday night crossing into Sunday is a valid input.
8. **DO NOT** use "golden test" driven development where the algorithm is reverse-engineered from expected outputs. Build the algorithm from RULES, then verify with tests.

---

## Reference: Rate Calculation Formulas

```
hourly_wage = regular_hourly(SSOT.period_month_records[shift.effective_period_id, shift.month])
              // salary_hourly + the order's seniority bonus and family allowance ÷ salary_month_hours
              // (law §18; user decision 25.12.2026, seniority-bonus/SKILL.md §In the base of other rights)

For each hour in a shift:
  tier = 0 | 1 | 2  (from stages 5-6)
  in_rest = true | false  (from stage 7)
  
  if not in_rest:
    rate_multiplier = {0: 1.00, 1: 1.25, 2: 1.50}[tier]
  else:
    rate_multiplier = {0: 1.50, 1: 1.75, 2: 2.00}[tier]
  
  # What goes in the overtime CLAIM section:
  if not in_rest:
    claim_multiplier = {0: 0.00, 1: 0.25, 2: 0.50}[tier]
  else:
    claim_multiplier = {0: 0.50, 1: 0.75, 2: 1.00}[tier]
  
  claim_amount = hourly_wage × claim_multiplier × hours_at_this_rate
```
