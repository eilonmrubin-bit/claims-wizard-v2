# אשף התביעות — ארכיטקטורת מערכת

> **חובה:** קרא סקיל זה במלואו לפני כל עבודה על הפרויקט.
> לא לכתוב קוד, לא ליצור קבצים, לא להתחיל משימה — לפני שקראת את הסקיל הרלוונטי.
> מסמך זה הוא חלק מהמפרט המלא:
> - `claims-wizard-spec/SKILL.md` — נהלים ומוסכמות
> - `claims-wizard-spec/PIPELINE.md` — סדר הרצה
> - `claims-wizard-spec/ARCHITECTURE.md` ← אתה כאן
> - מבנה נתונים: `ssot/SKILL.md`

## תרשים אינטראקטיבי

ראה קובץ architecture_v10.jsx לתרשים אינטראקטיבי מלא עם כל הצמתים, החיצים, ופאנל פרטים לכל רכיב.

## מבנה נתונים

מבנה ה-SSOT (מקור אמת יחיד) מתועד בסקיל: `docs/skills/ssot/SKILL.md`

---

## 5 פאזות

### פאזה 0 — מקורות

שלושה סוגי מקורות:

**קלט משתמש:**
- מטא-דאטא (שם תיק, הערות)
- פרטים אישיים (שנת לידה חובה)
- פרטי נתבע
- 3 צירי קלט: תקופות העסקה, דפוסי עבודה, מדרגות שכר
- יום מנוחה, מחוז, ענף
- תאריך הגשה
- קלט ותק
- טוגלים (הפעלה/השבתה של זכויות)
- ניכויי הפרשות (קלט)
- קלט ייחודי לזכויות

**מאגרי מידע סטטיים:**
- זמני שבת (CSV למחוז)
- תאריכי חגים (עברי → לועזי)
- שכר מינימום (היסטורי)
- ערך יום הבראה
- דמי נסיעות
- ניתן להרחבה (פורמט אחיד: effective_date + ערכים)

**הגדרות:**
- הגדרות OT (סיפים)
- הגדרות התיישנות (חלונות + הקפאות)
- בסיס היקף משרה (182)

---

### פאזה 1 — עיבוד ראשוני

סדר חובה. כל שלב תלוי בקודמו (מלבד ותק שמקבילי).

```
⓪ מתרגם הדפוסים
   קלט: work_patterns (3 רמות)
   פלט: work_patterns_resolved (הכל ברמה א)

① מארג
   קלט: employment_periods + work_patterns_resolved + salary_tiers + rest_day
   פלט: effective_periods, daily_records, employment_gaps, total_employment
   לוגיקה: ולידציה → sweep line → פירוט יומי → פערים

② OT stages 1–7
   קלט: daily_records, rest_day, district, shabbat_times, ot_config
   פלט: shifts (שעות + דרגות), weeks (week_type)
   לוגיקה: הרכבה → שיוך → סיווג שבוע → סף → OT יומי → OT שבועי → חלון מנוחה

⑤א ותק ענפי (מקבילי ל-②)
   קלט: daily_records, seniority_input, industry
   פלט: seniority_monthly, seniority_totals

③ אגרגטור
   קלט: shifts, effective_periods
   פלט: period_month_records (שעות), month_aggregates (שעות)
   לוגיקה: קיבוץ לפי תקופה×חודש, ואז לפי חודש

④ המרת שכר
   קלט: period_month_records (שעות), effective_periods (מדרגות), minimum_wage
   פלט: period_month_records (שדות שכר)
   לוגיקה: נרמול → מינימום → המרה דרך שעתי

⑤ב היקף משרה
   קלט: month_aggregates (שעות), job_scope_config
   פלט: month_aggregates (שדות job_scope)
   לוגיקה: regular_hours / base, מוגבל ל-1.0
```

---

### פאזה 2 — חישוב זכויות

כל הזכויות מקביליות. אין תלות בין זכות לזכות. כל זכות קוראת מ-SSOT וכותבת ל-rights_results.

כל הזכויות מוגדרות בסקיל משלהן. זכות שכבויה ב-right_toggles לא מחושבת ולא נכנסת לסיכום.

```
שעות נוספות (stage 8 — תמחור)        overtime-calculation
   קלט: shifts, period_month_records.salary_hourly, is_global, right_toggles
   לוגיקה: tier × rest × salary_hourly → claim_amount (תוספת בלבד; בשכר גלובלי — במלואה)
   עבודה בחג: שעות החג מתומחרות כיום מנוחה (holiday_times לפי מחוז)

דמי חגים                              holidays
   קלט: daily_records, effective_periods, salary_daily, holiday_dates, rest_day
   לוגיקה: זכאות 3 חודשים → week_type לכל חג לפי הדפוס → סינון → ערך יום; יום בחירה בבנייה

חופשה                                 vacation
הבראה                                 recreation
פיצויי פיטורין                        severance
פנסיה                                 pension
קרן השתלמות                           training-fund
דמי נסיעות                            travel
אש"ל                                  meal-allowance
השלמת שכר מינימום                     salary-completion
```

---

### פאזה 3 — פוסט-פרוססינג

סדר חובה. כל שלב תלוי בקודמו.

```
① התיישנות
   קלט: rights_results, limitation_config, filing_date
   פלט: limitation_results
   לוגיקה: חלון אפקטיבי (עם הקפאות) → סינון → שבר עשרוני לחודשים חצויים

② ניכויי הפרשות
   קלט: limitation_results, deductions_input
   פלט: deduction_results
   לוגיקה: calculated - deduction = net

③ סיכום תביעה
   קלט: limitation_results, deduction_results, total_employment, פרטים אישיים
   פלט: claim_summary
   לוגיקה: אגרגציה סופית בלבד, אפס חישובים חדשים

④ תחשיבים חלופיים לשעות נוספות (למשא ומתן)
   פלט: overtime_alternatives — לא נכנס לסיכום, לכתב התביעה או לנספח
```

בלי filing_date — ההתיישנות רצה לפי תאריך החישוב (תמיד רצה).

---

### פאזה 4 — תצוגה

```
פורמטר Duration
   עובר על כל אובייקט Duration ב-SSOT, ממלא שדה display
   מספר ימים → "X שנים, Y חודשים ו-Z ימים"

תצוגה
   פירוט מלא לכל זכות, ציר זמן התיישנות, סיכום
   אפס חישובים — הכל מה-SSOT

ייצוא
   Excel: נספח חישובים (backend/app/export/, POST /export/excel) — ריכוז + גיליון לכל זכות,
   כל סכום נוסחה, אפס חישובים משפטיים (הכל מה-SSOT). PDF: עתידי
   Word: כתב תביעה (POST /export/claim)
   מסירה: עם {"open": true, "file_name"} בתוכנת Windows — נשמר ב-מסמכים\אשף התביעות ונפתח
   ב-Word/Excel (בלי סימון "הורד מהאינטרנט", כלומר בלי תצוגה מוגנת). אחרת — הקובץ חוזר לדפדפן
```

---

## זרימת נתונים

### מאגרים סטטיים — מי צורך מה

```
שכר מינימום     → פאזה 1: המרת שכר (④)
זמני שבת        → פאזה 1: OT stages 1–7 (②)
תאריכי חגים     → פאזה 2: דמי חגים
ערך יום הבראה   → פאזה 2: הבראה (עתידי)
דמי נסיעות      → פאזה 2: נסיעות (עתידי)
```

כל מאגר סטטי הוא טבלת lookup עם effective_date. הזכות/המודול שצריך אותו שולף לפי תאריך — לא דרך המארג.

### SSOT — שכבות נתונים

```
שכבה 0: קלט גולמי (פאזה 0)
שכבה 1: תקופות אפקטיביות + פערים (מארג)
שכבה 2: אינדקס יומי + משמרות + שבועות (מארג + OT)
שכבה 3: סיכומי תקופה×חודש (אגרגטור + המרת שכר)
שכבה 4: סיכומי חודש + ותק (אגרגטור + היקף משרה + ותק)
שכבה 5: תוצאות זכויות (פאזה 2)
שכבה 6: תוצאות פוסט-פרוססינג (פאזה 3)
שכבה 7: סיכום תביעה (פאזה 3)
```

### עיקרון המתזמר

```
כל מודול = פונקציה טהורה (קלט → פלט)
רק המתזמר (pipeline.py) קורא מ-SSOT וכותב אליו
אין תלות ישירה בין מודולים — רק דרך SSOT
```
