# סדר הרצה מלא — מתזמר הצינור

> **חובה:** קרא סקיל זה במלואו לפני כל עבודה על הפרויקט.
> לא לכתוב קוד, לא ליצור קבצים, לא להתחיל משימה — לפני שקראת את הסקיל הרלוונטי.
> מסמך זה הוא חלק מהמפרט המלא:
> - `claims-wizard-spec/SKILL.md` — נהלים ומוסכמות
> - `claims-wizard-spec/PIPELINE.md` ← אתה כאן
> - `claims-wizard-spec/ARCHITECTURE.md` — ארכיטקטורה
> - מבנה נתונים: `ssot/SKILL.md`

## מטרה

מסמך זה מגדיר את סדר ההרצה המדויק של כל מודולי המערכת, מקלט גולמי ועד SSOT מלא מוכן לתצוגה. פונקציה אחת (`run_full_pipeline`) מתזמרת את הכל.

---

## עקרונות

1. **סדר קבוע, אפס הסתעפויות.** הצינור רץ תמיד באותו סדר. אין "אם יש שכר חודשי תעשה X".
2. **כל מודול מקבל פרמטרים, לא ניגש ל-SSOT.** רק המתזמר קורא מ-SSOT וכותב אליו. המודולים הם פונקציות טהורות.
3. **כישלון ולידציה במארג = עצירה.** שאר השגיאות לא אמורות לקרות אם הקלט תקין.
4. **ותק מקבילי ל-OT.** אין תלות ביניהם. בקוד סינכרוני הסדר לא משנה, אבל אין לבנות תלות.
5. **היקף המשרה נגזר מדפוס העבודה** (שעות שבועיות ÷ 42), לא מהאגרגטור. המרת השכר משתמשת בהיקף הדפוס (שכר חודשי = תשלום על היקף הדפוס), ואחריה נכתב היקף המשרה ל-month_aggregates.
6. **זכויות פאזה 2 כמעט מקביליות.** החריג: בענף הניקיון ההבראה נכנסת לבסיס הפיצויים, הפנסיה וקרן ההשתלמות; תמחור השעות הנוספות לבסיס הפיצויים והפנסיה; הנסיעות לבסיס הפנסיה (§9(ב) לצו). לכן הבראה רצה לפני פיצויים וקרן השתלמות, ונסיעות לפני פנסיה. אין לשנות את הסדר הזה.

---

## שרטוט תלויות

```
SSOT.input
    │
    ├─→ ⓪א נרמול קלט (SSOT.input_normalizations)
    │
    ├─→ ⓪ מתרגם הדפוסים
    │       │
    │       ▼
    ├─→ ① מארג ←── employment_periods, salary_tiers, rest_day
    │       │
    │       ├─→ ①ג עבודה בערב חג (holiday_eve_work; לפני ①ב)
    │       ├─→ ①ב הורדת חגים מימי הדפוס (רק חגים שלא עבד בהם)
    │       │
    │       ├─→ ② OT stages 1–7 ←── rest_day, district, shabbat_times, ot_config
    │       │       │
    │       │       ▼
    │       │   ③ אגרגטור
    │       │       │
    │       │       ├─→ ④ המרת שכר ←── minimum_wage, שכר תעריפי בבנייה, מינימום ענפי בניקיון, היקף הדפוס
    │       │       │
    │       │       └─→ ⑤ב היקף משרה ←── היקף הדפוס (שעות שבועיות ÷ 42)
    │       │
    │       └─→ ⑤א ותק ענפי ←── seniority_input, industry
    │                           (מקבילי ל-②, אין תלות)
    │
    ▼
[ SSOT מלא אחרי פאזה 1 ]
    │
    ├─→ שעות נוספות (stage 8) ←── right_toggles
    ├─→ דמי חגים ←── holiday_dates, rest_day
    ├─→ דמי הבראה ──────────────┐ (ניקיון: לבסיס פיצויים, קרן השתלמות, פנסיה)
    ├─→ פיצויי פיטורין ←────────┤ ←── תמחור OT (ניקיון)
    ├─→ חופשה שנתית             │
    ├─→ קרן השתלמות ←───────────┤
    ├─→ השלמת שכר (minimum / שכר תעריפי בבנייה)
    ├─→ תוספת ותק (seniority-bonus)
    ├─→ תוספות ענפיות (מענק שנתי, דמי כלכלה, תוספת משפחה)
    ├─→ ניכויים שלא כדין (עלות אישורי העבודה, מהקלט)
    ├─→ דמי נסיעות ─────────────┐ (ניקיון: לבסיס הפנסיה)
    ├─→ פנסיה ←─────────────────┘ ←── הבראה, תמחור OT (ניקיון)
    └─→ אש"ל (meal-allowance)
    │
    ▼
[ rights_results ]
    │
    ├─→ ① התיישנות ←── limitation_config, filing_date
    │       │
    ├─→ ② ניכויים ←── deductions_input
    │       │
    ├─→ [ פורמטר Duration — ממלא display בכל אובייקט Duration, לפני הסיכום שמעתיק משכים ]
    │       │
    ├─→ ③ סיכום תביעה (per_right לפי סדר כתב התביעה)
    │       │
    └─→ ④ הצגה (presentation): שורות, סה"כ ועובדות לכתב התביעה, לאקסל ולמסך
    │
    ▼
  SSOT מוכן לתצוגה ולייצוא
```

---

## סדר ההרצה המפורט

### פאזה 0 — קלט

כבר קיים ב-`SSOT.input`. אין מה להריץ. המתזמר קורא ממנו.

קריאת הקלט (`ssot_io/read_input.py`) רק ממירה את הטופס ל-`SSOT.input`, בלי שום כלל משפטי. הכללים
שבהם תשובה אחת בטופס קובעת אחרת מרוכזים בשלב הבא.

#### שלב ⓪א: נרמול קלט (`modules/input_normalization.py`)

```
קלט:
  SSOT.input (כפי שהוזן בטופס), יום החישוב

פלט → SSOT:
  SSOT.input — הערכים שלפיהם מחשבים
  SSOT.input_normalizations — רשימה: איזה כלל הופעל, על איזה שדה, מה הוזן ומה נקבע

הכללים (חמישה, ורק הם):
  1. metal_large — industry = "metal" ו-right_specific_inputs.industry.employer_size = "large"
       → industry = "metal_large". צו המתכת 2004 חל על מפעל של עד 20 עובדים; מעל זה חלים צו 1979
       וצו הפנסיה הענפי 2006 (המשתמש, 20.12.2026).
  2. no_permit_no_payslips — claim_document.work_permit = "without" → claim_document.payslips = "none".
       בלי אישור עבודה אין תלושים בהגדרה (המשתמש, 12.12.2026).
  3. sleeps_at_home — claim_document.lodging_place = "home" → lodging_input = null. תקופות הלינה נשארות
       בטופס ולא נכנסות לחישוב: נסיעות בכל יום עבודה, אין אש"ל (המשתמש, 12.12.2026; meal-allowance §3.1).
  4. gardening_general_law — industry = "gardening" ו-alternative.gardening_general_law → industry = "general".
       תחשיב חלופי בלבד: כל הזכויות, המסך והאקסל לפי הדין הכללי, בלי צו החקלאות (המשתמש, 25.12.2026).
  5. future_end — העבודה מסתיימת אחרי היום ואחרי תאריך ההגשה → תקופות ההעסקה, הדפוסים, מדרגות השכר ותקופות
       הלינה נחתכים במאוחר מבין השניים. לא תובעים עבודה שעוד לא נעשתה, וכל הזכויות מחושבות עד אותו יום
       (המשתמש, 25.12.2026). התוצאות מציגות הודעה. עבודה שכולה בעתיד לא נחתכת.

לוגיקה:
  פונקציה טהורה אחת, normalize(). הכללים אינם תלויים זה בזה, והפעלה חוזרת לא משנה דבר.
  כלל שלא הופעל, או שהערך כבר היה כזה, לא נרשם ברשימה.

מה לא נכנס לכאן: ערך לא תקין (request_validation.py), ברירת מחדל לשדה ריק (ssot_io), או כלל של
  זכות מסוימת (מודול הזכות). כלל נוסף = קודם שורה כאן, באישור המשתמש.

הטופס השמור (קובץ הלקוח) לא משתנה. אף מודול, ייצוא או מסך לא בודק שוב את התנאים האלה: קוראים את
  הערך המנורמל מ-SSOT.input.
```

---

### פאזה 1 — עיבוד ראשוני

#### שלב ⓪: מתרגם הדפוסים

```
קלט:
  SSOT.input.work_patterns

פלט:
  work_patterns_resolved — רשימת דפוסים בפורמט רמה א
  (default_shifts, default_breaks, per_day, daily_overrides)

לוגיקה:
  לכל דפוס ב-work_patterns:
    אם רמה א (שבועי פשוט) → העתק כמו שהוא
    אם רמה ב (מחזורי) → פריסת המחזור על ציר הזמן → רמה א
    אם רמה ג (סטטיסטי) → ייצור מחזור סינתטי → פריסה → רמה א
  
  התוצאה: רשימה של work_patterns שכולם בפורמט רמה א.
  המארג לא יודע שהיה תרגום.

שגיאות:
  דפוס לא תקין → שגיאה עם ציון הדפוס הבעייתי.
  עצירה: כן — בלי דפוסים תקינים המארג לא יכול לרוץ.

סקיל: docs/skills/pattern-translator/SKILL.md
```

#### שלב ①: מארג

```
קלט:
  SSOT.input.employment_periods
  work_patterns_resolved (מ-⓪)
  SSOT.input.salary_tiers
  SSOT.input.rest_day

פלט → SSOT:
  effective_periods
  daily_records
  employment_gaps
  total_employment

לוגיקה:
  שלב 1: ולידציה — כיסוי מלא חובה
  שלב 2: sweep line → תקופות אטומיות → מיזוג רצופים
  שלב 3: פירוט יומי (shift_templates, break_templates לכל יום)
  שלב 4: פערים + סיכום תקופת העסקה + Duration מספרי

שגיאות:
  ולידציה נכשלה → רשימת שגיאות מפורטת.
  עצירה: כן — בלי תקופות אפקטיביות שום דבר לא יכול לרוץ.

סקיל: docs/skills/weaver/SKILL.md
```

#### שלב ①ג: עבודה בערב חג (רץ לפני ①ב)

```
לפי SSOT.input.holiday_eve_work (החלטת המשתמש 12.12.2026, holidays/SKILL.md):
  as_eve_of_rest (ברירת מחדל) — ערב חג שהוא יום עבודה לפי הדפוס מקבל את משמרות יום שישי
    (היום שלפני יום המנוחה) של אותו שבוע; אין עבודה בערב המנוחה → אין עבודה בערב החג.
  regular — ללא שינוי. none — ערב החג לא עבוד.
ערב שהשתנה: holiday_eve_name + holiday_eve_pattern_hours (שעות הדפוס המקוריות, להיקף המשרה).
רץ לפני ①ב, כדי שמשמרות שישי שהוא חג עדיין קיימות.
```

#### שלב ①ב: הורדת חגים מימי הדפוס

```
רק חגים שהעובד לא עבד בהם: לפי worked_holidays ו-worked_holiday_exceptions (חג ושנה), ובלעדיהם לפי
  worked_on_holidays (ברירת המחדל מ-12.12.2026: לא עבד בחגים; עד אז: עבד). holidays/SKILL.md §Which Holidays.
חג שנופל ביום עבודה לפי הדפוס — המשמרת שלו יורדת מ-daily_records לפני ספירת השעות.
פלט → SSOT: pattern_holidays (הימים שהורדו).
דמי חגים ממשיכים לקבוע week_type לפי הדפוס, לא לפי מה שנשאר אחרי ההורדה.
```

#### שלב ②: ספירת שעות (OT stages 1–7)

```
קלט:
  SSOT.daily_records (מ-①)
  SSOT.input.rest_day
  SSOT.input.rest_hours_notice
  SSOT.input.district
  static_data.shabbat_times (CSV למחוז)
  settings.ot_config

פלט → SSOT:
  shifts — רשימת משמרות עם שעות + דרגות + חלון מנוחה (בלי ₪)
  weeks — רשימת שבועות עם week_type + OT שבועי + חלון מנוחה

לוגיקה:
  Stage 1: הרכבת משמרות מ-shift_templates (פער ≤3h = משמרת אחת)
  Stage 2: שיוך משמרת ליום ושבוע (majority rule)
  Stage 3: סיווג שבוע (5/6 ימים)
  Stage 3.5: כתיבת day_segments ל-daily_records (regular/eve_of_rest/rest)
  Stage 4: קביעת סף יומי למשמרת (7/8/8.4)
  Stage 5: OT יומי (tier 1 = 2 שעות ראשונות, tier 2 = השאר)
  Stage 6: OT שבועי (מעל 42 regular → ייחוס כרונולוגי)
  Stage 7: מיקום חלון מנוחה 36h (אופטימיזציה)

שגיאות:
  לא צפויות — הקלט כבר עבר ולידציה במארג.

סקיל: docs/skills/overtime-calculation/SKILL.md
```

#### שלב ⑤א: ותק ענפי (מקבילי ל-②)

```
קלט:
  SSOT.daily_records (מ-①)
  SSOT.input.seniority_input
  SSOT.input.industry

פלט → SSOT:
  seniority_monthly — סדרה חודשית מצטברת
  seniority_totals — סיכומי ותק

לוגיקה:
  לפי שיטת הקלט (א/ב/ג):
    א: ותק קודם + ספירת חודשי עבודה מ-daily_records
    ב: הזנה ידנית → כתיבה ישירה
    ג: חילוץ מ-PDF מת"ש → ספירה
  כל חודש: worked = עבד לפחות יום אחד? (בינארי)

תלויות: רק ① (מארג). לא תלוי ב-② (OT), לא ב-③ (אגרגטור).

סקיל: docs/skills/seniority/SKILL.md
```

#### שלב ③: אגרגציה

```
קלט:
  SSOT.shifts (מ-②)
  SSOT.effective_periods (מ-①)
  SSOT.daily_records (מ-①)

פלט → SSOT:
  period_month_records — שדות שעות בלבד:
    work_days_count, shifts_count
    total_regular_hours, total_ot_hours
    avg_regular_hours_per_day, avg_regular_hours_per_shift
  month_aggregates — שדות שעות בלבד:
    total_regular_hours, total_ot_hours
    total_work_days, total_shifts

לוגיקה:
  לכל (effective_period × חודש קלנדרי):
    סכום shifts באותה תקופה ובאותו חודש
    חישוב ממוצעים
  לכל חודש קלנדרי:
    סכום מכל ה-period_month_records באותו חודש

הערה: האגרגטור לא ממציא מידע. הוא רק מסכם.
       period_month_records = ברמת תקופה×חודש
       month_aggregates = ברמת חודש (חוצה תקופות)

טרם הוגדר כסקיל עצמאי. הלוגיקה מפוזרת ב:
  - docs/skills/ssot/SKILL.md (מבנה נתונים, שכבות 3-4)
  - docs/skills/salary-conversion/SKILL.md (צורך period_month_records)
  - docs/skills/job-scope/SKILL.md (צורך month_aggregates)
```

#### שלב ④: המרת שכר

```
קלט:
  SSOT.period_month_records (שדות שעות מ-③)
  SSOT.effective_periods (מדרגות שכר מ-①)
  static_data.minimum_wage (CSV)
  היקף הדפוס (compute_pattern_scopes — שעות שבועיות ÷ 42) — שכר חודשי הוא תשלום על היקף זה
  שכר תעריפי בבנייה לפי דרגה (construction-tariff/SKILL.md) — רצפה במקום המינימום כשגבוה ממנו
  שכר מינימום ענפי בניקיון (cleaning-minimum-wage/SKILL.md) — רצפה במקום המינימום כשגבוה ממנו

פלט → SSOT:
  period_month_records — שדות שכר נוספים:
    salary_gross_amount, net_monthly_basis, gross_monthly_basis, net_to_gross_ratio, net_to_gross, net_to_gross_method,
    minimum_wage_value, minimum_applied, minimum_gap
    effective_amount, salary_hourly, salary_daily, salary_monthly

לוגיקה:
  לכל רשומה ב-period_month_records:
    1. נרמול לברוטו: שכר נטו מגולם לפי ניכויי החובה של החודש (docs/skills/net-to-gross/SKILL.md)
    2. בדיקת מינימום (lookup לפי חודש, השוואה לפי סוג הקלט)
    3. המרה לכל הסוגים דרך שעתי כציר

סקיל: docs/skills/salary-conversion/SKILL.md
```

#### שלב ⑤ב: היקף משרה

```
קלט:
  SSOT.daily_records + SSOT.effective_periods (לשיוך יום → דפוס)
  settings.full_time_weekly_hours (42)

פלט → SSOT:
  month_aggregates — שדות job_scope (full_time_weekly_hours, employed_days, job_scope וכו')

לוגיקה:
  לכל דפוס: שעות שבועיות ממוצעות לפי הדפוס (כל השעות, כולל אלה שהופכות לנוספות) ÷ 42, מוגבל ל-1.0.
  לכל חודש: ממוצע היקפי הדפוסים לפי ימי ההעסקה בחודש.
  לא שעות בפועל בחודש ÷ 182 (החלטת המשתמש 08.12.2026).
  היקף הדפוס מחושב לפני המרת השכר ומשמש גם אותה.

סקיל: docs/skills/job-scope/SKILL.md
```

---

### פאזה 2 — חישוב זכויות

הזכויות כמעט מקביליות. סדר ההרצה בקוד: תמחור שעות נוספות → דמי חגים → הבראה → פיצויים → חופשה → קרן השתלמות → השלמת שכר → תוספת ותק → תוספות ענפיות → ניכויים שלא כדין → נסיעות → פנסיה → אש"ל. התלויות היחידות (ענף הניקיון): הבראה → פיצויים, קרן השתלמות, פנסיה; תמחור OT → פיצויים, פנסיה; נסיעות → פנסיה.

#### שעות נוספות (OT stage 8 — תמחור)

```
קלט:
  SSOT.shifts (מ-②, שעות + דרגות + חלון מנוחה)
  SSOT.period_month_records.salary_hourly (מ-④)
  SSOT.input.right_toggles.overtime

פלט → SSOT:
  shifts — ממלא claim_amount + pricing_breakdown בכל משמרת
  rights_results.overtime — סיכומים חודשיים + סה"כ

לוגיקה:
  לכל משמרת, לכל שעה: tier × rest × salary_hourly → סכום
  סכום התביעה = ההפרש בלבד (25%/50%/75%/100%, לא 125%/150%...); בשכר גלובלי — במלואה
  (טוגל "מעביד שילם פרמיית מנוחה" הוסר — החלטת המשתמש 10.12.2026)

סקיל: docs/skills/overtime-calculation/SKILL.md (חלק stage 8)
```

#### דמי חגים

```
קלט:
  SSOT.weeks (מ-②)
  SSOT.daily_records (מ-①)
  SSOT.effective_periods (מ-①)
  SSOT.period_month_records.salary_daily (מ-④)
  static_data.holiday_dates (CSV)
  SSOT.input.rest_day

פלט → SSOT:
  rights_results.holidays

לוגיקה:
  לכל שנה קלנדרית:
    שער ותק חד-פעמי לפי הענף (ברירת מחדל 3 חודשים אצל המעסיק; אין סף 1/10)
    לכל חג: week_type לפי הדפוס, סינון (מנוחה, ערב מנוחה ב-5 ימים)
    ערך יום = salary_daily מ-period_month_records ליום החג

סקיל: docs/skills/holidays/SKILL.md
```

#### זכויות מוגדרות

##### דמי הבראה
סקיל: docs/skills/recreation/SKILL.md

קלט: employment_periods, seniority_totals.prior_seniority_months, month_aggregates, industry
פלט: rights_results.recreation

**חשוב:** מודול זה חייב לרוץ לפני פיצויי פיטורין בפאזה 2.
הסיבה: ענף ניקיון — פיצויי פיטורין כוללים רכיב הבראה שנתי שמחושב כאן.
זוהי תלות מכוונת, לא טעות. אל תשנה את הסדר.

##### פיצויי פיטורין
סקיל: docs/skills/severance/SKILL.md

קלט: termination_reason, industry, period_month_records, month_aggregates,
      effective_periods, total_employment_months, actual_deposits, shifts,
      rights_results.recreation (לענף ניקיון בלבד — חובה שיחושב קודם)
פלט: rights_results.severance

##### שאר הזכויות

כל אחת מוגדרת בסקיל משלה וכותבת ל-rights_results.{right_id}:

| זכות | סקיל | הערה לסדר |
|---|---|---|
| חופשה שנתית | vacation | — |
| קרן השתלמות | training-fund | אחרי הבראה (ניקיון) |
| השלמת שכר | salary-completion | כולל פער לשכר התעריפי בבנייה |
| תוספת ותק | seniority-bonus | — |
| תוספות ענפיות (מענק שנתי, דמי כלכלה, תוספת משפחה) | industry-bonuses | — |
| ניכויים שלא כדין | unlawful-deductions | — |
| דמי נסיעות | travel | לפני פנסיה. lodging_input מועבר בכל הענפים, רק כשלן באתרי הנתבעת (או לא צוין); תעריף יומי = הנמוך מהעלות שהוזנה ומהתקרה; בעץ עד 20 עובדים, חקלאות וגננות = הגבוה מהעלות ומהתעריף הכללי (`modules/travel_cost.py`, travel §Daily Cost) |
| פנסיה | pension | אחרי הבראה, תמחור OT ונסיעות (ניקיון §9(ב)) |
| אש"ל | meal-allowance | לא רץ כש-lodging_place = home / own_apartment (meal-allowance §3.1). לפניו `lodging_demand()`: האם הלילות נתבעים (§3.2) |
| אש"ל ליום עבודה | meal-allowance §14 | אחרי אש"ל: הלילות שנתבעו יורדים מימי העבודה. רק עובד שיפוצים |

---

### פאזה 3 — פוסט-פרוססינג

סדר חובה. כל שלב תלוי בקודמו.

#### שלב ①: התיישנות

```
קלט:
  SSOT.rights_results (מפאזה 2)
  settings.limitation_config
  SSOT.input.filing_date

פלט → SSOT:
  limitation_results — חלונות + תוצאות לכל זכות + נתוני ציר זמן

לוגיקה:
  חישוב חלון אפקטיבי (עם הקפאות) לכל סוג התיישנות
  סינון תוצאות: מה בתוך החלון, מה בחוץ
  חודשים חצויים: שבר עשרוני
  month_fractions: חלק כל חודש בחלון, לכל סוג התיישנות (המקור היחיד לחלק החודש הנתבע)
  wage_delay: חלון הלנת השכר (סעיף 17א, שנה לפני ההגשה)

סקיל: docs/skills/limitation/SKILL.md
```

#### שלב ②: ניכויי הפרשות

```
קלט:
  SSOT.limitation_results (מ-①)
  SSOT.input.deductions_input

פלט → SSOT:
  deduction_results — לכל זכות: calculated, deduction, net, show

לוגיקה:
  לכל זכות: net = calculated - deduction
  ניכוי ≥ חישוב → אזהרה, הזכות לא מוצגת
  ניכוי = 0 → שורת ניכוי לא מוצגת

סקיל: docs/skills/employer-deductions/SKILL.md
```

#### שלב ③: סיכום תביעה

```
קלט:
  SSOT.limitation_results (מ-①)
  SSOT.deduction_results (מ-②)
  SSOT.total_employment (מפאזה 1)
  SSOT.input.personal_details
  SSOT.input.defendant_details
  SSOT.input.filing_date

פלט → SSOT:
  claim_summary — סיכום סופי:
    total_before_limitation, total_after_limitation, total_after_deductions
    per_right: רשימה עם כל הסכומים לכל זכות, ממוינת לפי סדר הרכיבים בכתב התביעה
               (backend/app/rights_order.py)
    employment_summary: שמות, תאריכים

לוגיקה:
  אגרגציה בלבד. אפס חישובים חדשים.

סקיל: מוגדר ב-docs/skills/ssot/SKILL.md (שכבה 7)
```

#### שלב ④: הצגה

```
קלט:
  SSOT.input, period_month_records, month_aggregates, rights_results,
  limitation_results, deduction_results, claim_summary, settings, נתונים סטטיים

פלט → SSOT:
  presentation — לכל זכות קבוצות שורות חישוב (כל שורה "מוכפלת" בדיוק), סה"כ ועובדות;
  עובדות התיק (שכר לפי תקופה, היקף משרה, שעות בחודש); שורות הגילום

לוגיקה:
  סידור בלבד. אפס חישוב זכות חדש. סה"כ כל זכות = claim_summary.per_right.after_deductions.
  כתב התביעה, האקסל והמסך קוראים רק מכאן.

סקיל: docs/skills/presentation/SKILL.md
```

#### תחשיב חלופי (SSOT.input.alternative)

```
לא שלב נפרד: כשהקלט כולל alternative, אותו pipeline רץ עם השינויים:
  net_as_gross — בהמרת השכר (שלב 4) נטו נחשב כברוטו, בלי גילום (salary-conversion/SKILL.md)
  gardening_general_law — בנרמול הקלט (שלב ⓪א) ענף הגננות מחושב כענף הכללי
  daily_threshold — בזיהוי השעות הנוספות (stages 1-7) הסף היומי בשבוע של 5 ימים הוא 9 במקום 8.4
  אפשרויות התמחור של השעות הנוספות — אחרי כל הזכויות ולפני ההתיישנות, שורות התמחור של stage 8 מתומחרות מחדש
  ותוצאת השעות הנוספות נבנית מחדש (overtime-calculation/SKILL.md §Alternative Calculations)
ההתיישנות, הניכויים והסיכום רצים כרגיל. ריצה נפרדת מהסרגל הצדדי בתוצאות, לא נשמרת כתביעה.
```

---

### פאזה 4 — פורמוט תצוגה

#### פורמטר Duration

```
קלט:
  SSOT (כל אובייקט Duration שיש בו ערכים מספריים אבל display ריק)

פלט → SSOT:
  ממלא שדה display בכל אובייקט Duration:
    effective_periods[].duration.display
    employment_gaps[].duration.display
    total_employment.total_duration.display
    total_employment.worked_duration.display
    total_employment.gap_duration.display
    limitation_results.*.duration.display
    claim_summary.employment_summary.*_display

לוגיקה:
  מספר ימים → "X שנים, Y חודשים ו-Z ימים"
  פונקציית עזר טהורה. אפס לוגיקה עסקית.

סקיל: מוגדר ב-docs/skills/ssot/SKILL.md (פאזה 4)
```

---

## טיפול בשגיאות

```
כלל: שגיאה = עצירה + דיווח. לא ממשיכים עם נתונים חלקיים.

נתוני חובה (required_inputs.py; המשתמש, 22.12.2026):
  שנת לידה חסרה, או דפוס עבודה בלי ימי עבודה ושעות → לא מחשבים ולא מפיקים מסמך.
  הבדיקה אחת לכל הדרכים: הטופס, פתיחת לקוח שמור, הפקה מרשימת הלקוחות והחישוב מחדש לפני ייצוא.
  סכום שכר ריק או אפס אינו חסום: הוא מחושב כשכר שלא שולם (המשתמש, 22.12.2026).
  אין השלמה שקטה של ערך: שדה חובה חדש = קודם שורה כאן, באישור המשתמש.
  מחזור שיש בו שבוע בלי עבודה תקין; מחזור שאין בו אף משמרת חסום.
  מתג שסומן בלי מספר (ימי חופשה שנוצלו, ניכוי עלות אישורי העבודה) → הטופס מבטל את הסימון בחישוב ומודיע.
  מדרגת קרן השתלמות עם 0% אינה שדה ריק (training-fund, מקרה קצה 5) ונשארת.

מתרגם הדפוסים:
  דפוס לא תקין → עצירה לפני המארג

מארג (ולידציה):
  כיסוי חסר / חפיפות / טווח לא תקין → עצירה. רשימת שגיאות ל-UI.

שאר המודולים:
  לא אמורות להיות שגיאות אם הקלט עבר ולידציה.
  אם בכל זאת קורה → עטיפה ב-PipelineError עם ציון הפאזה והמודול.

מבנה שגיאה:
  PipelineError {
    phase: "weaver" | "ot_pipeline" | "salary_conversion" | ...
    module: string
    errors: List<{
      type: string          // "uncovered_range", "invalid_range", ...
      message: string       // הודעה בעברית ל-UI
      details: object       // פרטים טכניים
    }>
  }

תגובת ה-UI:
  שגיאת ולידציה → מציג שגיאות, מבקש תיקון
  שגיאה פנימית → מציג "שגיאה בחישוב, פנה לתמיכה" + לוג טכני
```

---

## סיכום: מי קורא למי

```
run_full_pipeline
  ├── input_normalization.normalize() → כותב את SSOT.input המנורמל ו-input_normalizations
  ├── pattern_translator.translate()
  ├── weaver.run()                    → כותב 4 שדות ל-SSOT
  ├── ot_pipeline.run_stages_1_7()    → כותב 2 שדות ל-SSOT
  ├── seniority.compute()             → כותב 2 שדות ל-SSOT
  ├── aggregator.run()                → כותב 2 שדות ל-SSOT
  ├── salary_conversion.run()         → משלים שדות ב-period_month_records
  ├── job_scope.run()                 → משלים שדות ב-month_aggregates
  ├── ot_pipeline.run_stage_8()       → משלים שדות ב-shifts + כותב rights_results
  ├── holidays.compute()              → כותב rights_results
  ├── recreation → severance → vacation → training_fund → salary_completion
  │   → seniority_bonus → industry_allowances → unlawful_deductions → travel → travel_time → pension → meal_allowance → daily_meals → shift_supplement
  ├── limitation.compute()            → כותב limitation_results
  ├── deductions.compute()            → כותב deduction_results
  ├── duration_formatter.fill_all()   → משלים display בכל Duration
  └── summary.compute()               → כותב claim_summary
```
