---
name: ssot
description: |
  SSOT (Single Source of Truth) schema for the Claims Wizard (אשף התביעות).
  Use this skill whenever working on data structures, adding fields to the SSOT,
  creating new modules that read/write to the SSOT, or debugging data flow issues.
  ALWAYS read this skill before touching any SSOT-related code or adding new rights.
---

# SSOT Schema — אשף התביעות

## עקרונות

1. **מקור אמת יחיד.** כל מודול כותב לכאן וקורא מכאן.
2. **קובץ .case = קלט בלבד (שכבה 0).** שכבות 1–7 מחושבות מחדש בכל לחיצת "חשב".
3. **לא זורקים מידע.** כל שביב מידע ביניים נשמר — לתצוגה, לדיבוג, לביקורת.
4. **דיוק יומי בכל מקום, דיוק לדקה במשמרות.**
5. **3 שכבות אגרגציה:** יום/משמרת → תקופה×חודש → חודש.
6. **אפס חישובים בפרונטאנד ובייצוא.** כל ערך נגזר (duration, אחוז, display string, שורת חישוב, סה"כ) מחושב ב-backend בצינור ונשמר ב-SSOT. פורמטר Duration (פאזה 4) יוצר display strings. כל מספר שכתב התביעה, נספח האקסל או מסך התוצאות מציגים נלקח משכבה 8 (presentation/SKILL.md). קוד הייצוא והמסך רק בוחרים, מעצבים ומשבצים (החלטת המשתמש 21.12.2026).
7. **חותמת חישוב.** תשובת `/calculate` כוללת `calc_stamp` (טביעת קוד החישוב). הפקה עם חותמת שאינה של הקוד הנוכחי, או עם `input` שמפתחו (`input_key`) שונה מזה שחושב, מחשבת מחדש מ-`input` (`api/exports._export_ssot`).

---

## Duration — טיפוס משותף

כל מקום שיש תקופה עם start/end מקבל גם אובייקט duration מחושב.
**ערכים מספריים** (days, months_decimal וכו') — מחושבים ע"י המודול שיוצר את התקופה (למשל: המארג עבור effective_periods).
**שדה display** (מחרוזת עברית) — נוצר בפאזה 4 ע"י פורמטר Duration.

```
Duration {
  days: integer              // 410
  months_decimal: decimal    // 13.67
  years_decimal: decimal     // 1.139
  months_whole: integer      // 13
  days_remainder: integer    // 20
  years_whole: integer       // 1
  months_remainder: integer  // 1
  display: string            // "שנה, חודש ו-20 יום"
}
```

ה-display מוכן לתצוגה בעברית. הפרונטאנד לא מחשב כלום — רק מציג.

---

## שכבה 0 — קלט (נשמר לקובץ .case)

```
SSOT.input {

  // ═══ מטא-דאטא ═══
  case_metadata: {
    case_name: string                    // שם התיק (חופשי)
    created_at: datetime                 // תאריך יצירת התיק
    notes: string?                       // הערות חופשיות (סעיף "פרטי לקוח")
    section_notes: { <section>: string } // הערות חופשיות לכל סעיף אחר בטופס (המשתמש, 24.12.2026). המפתח = מפתח הסעיף:
                                         // personal | defendant | employment | patterns | salary | settings | seniority |
                                         // toggles | deductions | claim_document. סעיף בלי הערה לא נשמר. לא משתתף בחישוב.
                                         // notes ו-section_notes נכנסות לתצהיר עדות ראשית, בסוגריים מרובעים ובצהוב (סקיל affidavit, 4א).
  }

  // ═══ פרטים אישיים (רשות חוץ משנת לידה) ═══
  personal_details: {
    id_number: string?                   // ת"ז — רשות
    first_name: string?                  // שם פרטי — רשות
    last_name: string?                   // שם משפחה — רשות
    birth_year: integer                  // שנת לידה — חובה (זכויות תלויות גיל). חסרה = לא מחשבים ולא מפיקים (PIPELINE.md, נתוני חובה)
    birth_date: date | null              // תאריך לידה מלא — רשות (משתמש 24.12.2026: אפשר להזין לקוח שהחל לעבוד לפני גיל 18, בלי גיל מינימום).
                                         // השדה מופיע בטופס כשלפי השנה ייתכן שהעובד היה מתחת ל-21 בתחילת העבודה (עד 25.12.2026: 18). קובע גם את גיל הזכאות לפנסיה ולהפרשות לפיצויים. כשהוזן, birth_year = השנה שלו.
                                         // יום ההולדת נקרא רק דרך worker_birthday (utils/age.py): התאריך המלא, ובלעדיו 1 בינואר של שנת הלידה
    // גילום נטו לברוטו בלבד (net-to-gross, משתמש 13.12.2026)
    residency: "resident" | "non_resident" | "area"   // ברירת מחדל: non_resident; area = תושב שטחים שהועסק באזור (התנחלות/אתר צבאי), משתמש 20.12.2026
    tax_credit_points: decimal           // ברירת מחדל: 0
    worker_status: string | null         // נקודות זיכוי לפי סוג עובד ושנה, מטבלת העזר בטופס (net-to-gross); null = tax_credit_points
    net_to_gross_method: "brackets" | "fixed_12"  // ברירת מחדל: brackets; fixed_12 = נטו × 1.12 (net-to-gross)
    marital_status: "single" | "married" | "divorced" | "widowed" | null  // לתצוגה בלבד
  }

  // ═══ פרטי מעביד/נתבע (רשות — לתצוגה ולייצוא) ═══
  defendant_details: {
    name: string?                        // שם המעביד / החברה
    id_number: string?                   // ח.פ. / ע.מ.
    address: string?                     // כתובת
    notes: string?                       // הערות
    role: "employer" | "owner" | "manpower" | "user_company"  // ברירת מחדל employer. כתב התביעה בלבד
    gender: "male" | "female" | null     // בחירה מגרסה קודמת. לנתבע הראשון null (ב-claim_document.defendant_gender)
    kind: "company" | "male" | "female" | null  // סוג הנתבע בכתב התביעה: חברה (נתבעת, ח.פ) / גבר (נתבע, ת.ז) /
                                         // אישה (נתבעת, ת.ז). null = זיהוי לפי שם ומספר (export/defendant_type.py):
                                         // בע"מ/חברה/עמותה/שותפות או 9 ספרות שמתחילות ב-5 = חברה; שם פרטי מוכר =
                                         // גבר/אישה; לא זוהה = חברה (בעל מניות או מנהל: גבר). סדר: kind, gender ישן, זיהוי
  }

  // ═══ נתבעים נוספים (2, 3, ...), נתבעים ביחד ולחוד. כתב התביעה בלבד ═══
  additional_defendants: List<{          // אותו מבנה כמו defendant_details
    name, id_number, address, notes
    role: "employer" | "owner" | "manpower" | "user_company"
                                         // owner = בעל מניות או מנהל, נתבע אישית; משויך לחברה
                                         // הקרובה שלפניו ברשימה (הרמת מסך)
    gender: "male" | "female" | null     // בחירה מגרסה קודמת
    kind: "company" | "male" | "female" | null  // כמו בנתבע הראשון
  }>
  // יש נתבע נוסף אחד לפחות → כתב התביעה ברבים ("הנתבעים", כולן נקבה: "הנתבעות"), כותרת ממוספרת,
  // סעיפי תפקיד אחרי "התובע, יליד", פרק עילות אישיות לפני "העילות", ו"ביחד ולחוד" בסעדים ובבקשה

  // ═══ ציר 1: תקופות העסקה ═══
  employment_periods: List<{
    id: string                           // מזהה ייחודי
    start: date                          // תאריך התחלה
    end: date                            // תאריך סיום
    duration: Duration                   // מחושב (מספרי; display בפאזה 4)
  }>

  // ═══ ציר 2: דפוסי עבודה ═══
  work_patterns: List<{
    id: string
    start: date                          // תחילת תוקף
    end: date                            // סיום תוקף
    duration: Duration                   // מחושב (מספרי; display בפאזה 4)
    work_days: List<integer>             // ימים בשבוע (0=ראשון..6=שבת)

    // תבניות משמרות — 3 מצבים (סדר עדיפויות: daily_overrides > per_day > default):
    default_shifts: List<{               // מצב א — אחיד לכל ימי העבודה
      start_time: time
      end_time: time
    }>
    default_breaks: List<{               // הפסקות ברירת מחדל
      start_time: time
      end_time: time
    }>
    per_day: Map<integer, {              // מצב ב — לפי יום בשבוע (null אם לא רלוונטי)
      shifts: List<{start_time, end_time}>
      breaks: List<{start_time, end_time}>?
    }>?
    daily_overrides: Map<date, {         // מצב ג — לפי תאריך קלנדרי (null אם לא רלוונטי)
      shifts: List<{start_time, end_time}>
      breaks: List<{start_time, end_time}>?
    }>?
    cycle_six_day_week: boolean?         // כותב מתרגם הדפוסים, לדפוס מחזורי / סטטיסטי בלבד: ברוב שבועות המחזור יותר מ-5 ימי עבודה (שוויון = כן)
    cycle_weekly_hours: decimal?         // כותב מתרגם הדפוסים: ממוצע השעות נטו לשבוע במחזור שלם, כולל שבועות חופש
  }>

  // ═══ ציר 3: מדרגות שכר ═══
  salary_tiers: List<{
    id: string
    start: date
    end: date
    duration: Duration                   // מחושב (מספרי; display בפאזה 4)
    amount: decimal                      // סכום
    type: "hourly" | "daily" | "monthly" | "per_shift"
    net_or_gross: "net" | "gross"
    is_global: boolean?                  // שכר גלובלי: סכום קבוע שלא גדל עם שעות נוספות (סימון המשתמש). ברירת מחדל: יומי/למשמרת לא, חודשי כן (null = כן, 10.12.2026)
    day_hours_basis: "regular" | "average"?  // שכר יומי/למשמרת: לפי כמה שעות לחלק. ברירת מחדל (null/"regular") = יום עבודה מלא, 8 / 8.4 (החלטת המשתמש 20.12.2026, salary-conversion)
    absence_deduction: boolean           // שכר חודשי בלבד: המעסיק ניכה חודשי ÷ absence_divisor_days על כל יום היעדרות (holidays)
    absence_divisor_days: decimal?       // חובה כש-absence_deduction (למשל 24)
  }>

  // ═══ קלט פשוט (לא ציר) ═══
  rest_day: "saturday" | "friday" | "sunday"
  rest_hours_notice: boolean             // המעסיק הודיע לעובד בבירור על שעות המנוחה השבועית. ברירת מחדל false; משפיע רק כשיום המנוחה שבת (overtime-calculation §7.2)
  district: "jerusalem" | "tel_aviv" | "haifa" | "south" | "galil"
  industry: string                       // ענף עבודה
  is_cleaning_supervisor: boolean        // ניקיון: אחראי ניקיון (שכר מינימום ענפי גבוה יותר, cleaning-minimum-wage). ברירת מחדל false
  is_renovation_worker: boolean          // בנייה: עובד שיפוצים לפי צו 2015 §6(ו)-(ז) (construction-tariff). ברירת מחדל false
  employer_meal_days: int?               // עובד שיפוצים: ימים בשבוע עם ארוחה מהמעסיק (0-7). null = לא צוין (meal-allowance §14)
  work_sites: WorkSite[]                 // עובד שיפוצים: אתרי העבודה לזמן הנסיעה (travel §Travel Time). ריק = לא צוינו
    // WorkSite {place: string, start: date?, end: date? (ריק = כל תקופת העבודה), days: int? (ריק = כל יום שנותר),
    //           days_unit: "week"|"month", origin: "home"|"employer_apartment"|"own_apartment"|"pickup", distance_km: decimal?, travel_minutes: decimal?,
    //           estimated: boolean}     // המרחק והזמן הם אומדן שעוד לא נבדק
  filing_date: date?                     // תאריך הגשת תביעה. לא הוזן → תאריך ביצוע החישוב (limitation/SKILL.md)
  worked_on_holidays: boolean            // העובד עבד בחגים שחלו בימי עבודה לפי הדפוס (ברירת מחדל false מ-12.12.2026, holidays/SKILL.md)
  worked_holidays: List<holiday_id>?     // החגים שעבד בהם. null = הכול או כלום לפי worked_on_holidays (המשתמש, 24.12.2026, holidays/SKILL.md §Which Holidays)
  worked_holiday_exceptions: List<{      // חג בשנה קלנדרית אחת ששונה מהרשימה. חל רק כשיש רשימה
    year: integer, holiday_id: string, worked: boolean
  }>
  holiday_eve_work: "as_eve_of_rest" | "regular" | "none"  // עבודה בערב חג: כמו ביום שישי (ברירת מחדל) / לפי הדפוס / לא עבד (holidays/SKILL.md)

  // ═══ קלט ותק ═══
  seniority_input: {
    method: "prior_plus_pattern" | "total_plus_pattern" | "matash_pdf"
    prior_months: integer?               // שיטה א — ותק קודם (לפני הנתבע)
    total_industry_months: integer?      // שיטה ב — סה"כ ותק ענפי כולל
    matash_file: binary?                 // שיטה ג
  }

  // ═══ טוגלים לזכויות ═══
  pattern_sources: List<PatternSource>?  // דפוסים ברמה B/C לתרגום (pattern-translator/SKILL.md). דפוס מחזורי
                                         // נושא level_b (PatternLevel_B) על WorkPattern עצמו
  right_toggles: Map<string, Map<string, boolean>>
  // דוגמה:
  // {
  //   "overtime": {
  //     "employer_paid_base_salary": false       // השבתה
  //   },
  //   "salary_completion": {
  //     "molon_enabled": true                    // הפעלה
  //   }
  // }

  // ═══ ניכויי הפרשות מעסיק ═══
  deductions_input: Map<string, decimal>
  // דוגמה: { "pension": 15000, "severance": 22000 }

  // ═══ קלט ייחודי לזכויות ═══
  right_specific_inputs: Map<string, Map<string, any>>
  // דוגמה:
  // {
  //   "travel": { "distance_over_40km": true },
  //   "vacation": {                               // ניכוי ימים שנוצלו — ראה vacation/SKILL.md §Used Days
  //     "deduct_used_days": false,                // כבוי כברירת מחדל
  //     "used_days_total": 8,
  //     "used_days_order": "claim_period_only"    // | "oldest_first"
  //   },
  //   "family_allowance": { "spouse_status": "not_working" },  // | "working" | null (industry-bonuses/SKILL.md)
  //   "pension": { "insured_at_start": false },   // תקופת המתנה של 6 חודשים (pension/SKILL.md §Waiting Period); משמש גם את הפרשות הפיצויים
  //   "near_year_dismissal": { "recreation": true },  // פוטר אחרי 11 חודשים: הבראה לשנה הראשונה (recreation/SKILL.md)
  //   "severance": { "deposit_periods": [{ "start": "2019-01-01", "end": "2020-12-31" }] },  // הפקדות בחלק מהתקופה (severance/SKILL.md §Section 14 by Deposit Periods)
  //      לכל תקופה גם snap_ids ו-from_age: הצמדה לתקופת העסקה ו"החל מגיל 21", לטופס בלבד (25.12.2026)
  //   "industry": { "shift_work": true },         // מתכת מעל 20 עובדים: תוספת משמרות (industry-bonuses/SKILL.md §5)
  //   "industry": { "employer_size": "small" },   // מתכת: "large" = מעל 20 עובדים → industry = "metal_large" (נרמול קלט, PIPELINE.md שלב ⓪א)
  //   "other_right": { "custom_field": "value" }
  // }

  // ═══ פרטים לכתב התביעה (ייצוא בלבד, לא משפיעים על החישוב) ═══
  claim_document: {
    court_city: string?                  // בית הדין (עיר). ריק = לפי district
    case_number: string?                 // מספר תיק (סע"ש)
    plaintiff_residence: string?         // מקום מגורים של התובע
    deponent_language: "arabic" | "hebrew" | null  // שפת העובד. רק לתצהיר: נוסח הפתיחה (affidavit §3)
    job_title: string?                   // תפקיד
    work_conditions: string?             // תנאי עבודה (פירוט עובדתי). שורה חדשה = פסקה חדשה
    additional_facts: string?            // פירוט עובדתי נוסף. שורה חדשה = פסקה חדשה
    termination_details: string?         // נסיבות הפסקת העבודה. שורה חדשה = פסקה חדשה
    hours_full_version: string?          // גרסת התובע המלאה לשעות העבודה, כשהחישוב נעשה על הצד הנמוך (21.12.2026)
    plaintiff_gender: "male" | "female"  // מין העובד (ברירת מחדל male, המשתמש 22.12.2026). לשון כתב התביעה והתצהיר,
                                         // גיל הזכאות לפנסיה (pension) ונקודות הזיכוי בגילום (net-to-gross)
    defendant_gender: "female" | "male" | null  // בחירה מגרסה קודמת (נתבעת / נתבע). היום: defendant_details.kind
    work_permit: "with" | "bought" | "without" | null  // אישור עבודה. רק "with" (ועם תלושים) מביא לכתב התביעה את
                                         // הסעיף על דו"חות אגף המת"ש ואת הדיווח החלקי למשרד התמ"ת.
                                         // "bought" = אישור שקנה מצד שלישי: תלושים לפי הבחירה, בלי דו"חות המת"ש
    managers: List<{ role: string, name: string }>  // מי ניהל את התובע בשוטף. ריק = מקום למילוי
    permit_deduction: { monthly_amount: decimal, start: "YYYY-MM" | "", end: "YYYY-MM" | "" } | null
                                         // הנתבעת ניכתה מהשכר את עלות אישורי העבודה (21.12.2026): משפט עובדתי אחרי
                                         // אישור העבודה + עילה "השלמת שכר - ניכויים שלא כדין" (סכום נומינלי לחודש
                                         // × החודשים שלא התיישנו, הלנת שכר). ריק = תחילת/סוף העבודה. null = לא נוכה
    payslips: "received" | "none" | "fictitious" | null  // תלושי שכר. none / fictitious = נכלל
                                         // רכיב פיצויים לדוגמה לפי סעיף 26 לחוק הגנת השכר. null = לא צוין.
                                         // work_permit = "without" → תמיד "none" (נרמול קלט, PIPELINE.md שלב ⓪א)
    lodging_place: "home" | "sites" | "employer_apartment" | "own_apartment" | null  // היכן לן התובע. משפיע על
                                         // החישוב (12.12.2026): home = lodging_input לא נכנס לחישוב; רק sites (ו-null
                                         // עם תקופות לינה, לקוחות שמורים) מקטין נסיעות, בכל הענפים; own_apartment = אין אש"ל.
                                         // ראו meal-allowance/SKILL.md §3.1. (סעיף
                                         // עובדות לפני דפוס העבודה; תדירות החזרה הביתה נגזרת מ-lodging_input)
    lodging_demand: "employer" | "no_way_home" | "own_choice" | null  // בנייה: מי דרש ללון. קובע אם האש"ל נתבע
                                         // (meal-allowance/SKILL.md §3.2, המשתמש 25.12.2026)
    lodging_demand_details: string?      // מי דרש, מתי ומה אמר. לכתב התביעה ולתצהיר
    employer_transport: bool?            // הסעה הביתה מטעם המעסיק. null = לא ידוע, ולא "לא"
    lodging_claim_anyway: bool           // לתבוע אש"ל גם כשאחד משלושת התנאים חסר. ברירת מחדל false
    home_travel_cost: decimal?           // עלות נסיעה הביתה הלוך ושוב. סעיף הנסיעות מפנה לסעיף הזה
    resignation_reason: string?          // רק כשהתפטר כדין פיטורים: "wage_withholding" | "pay_cut" | "no_payslips" |
                                         // "humiliation". קובע את נימוק ההתפטרות בכתב התביעה
    no_employment_notice: bool           // לא נחתם הסכם עבודה ולא נמסרה הודעה לעובד = סעיף עובדתי ורכיב
                                         // פיצויים לפי חוק הודעה לעובד. לקוח חדש: true, אלא אם צוין שנמסר
                                         // הסכם או הודעה (המשתמש, 24.12.2026); לקוח שמור לא משתנה
    no_prior_notice: bool                // ברירת מחדל true. רק כשפוטר: רכיב הודעה מוקדמת בסוף העילות,
                                         // סכום = לפי ימי החוק וסוג השכר, presentation/SKILL.md (או prior_notice שהוקלד)
    no_hearing: bool                     // ברירת מחדל true. רק כשפוטר: רכיב פיצויים בגין פיטורים שלא כדין,
                                         // סכום = 5,000 (או unlawful_dismissal שהוקלד)
    manual_items: Map<string, decimal>   // רכיבים שהתוכנה לא מחשבת, סכום לכל רכיב:
                                         // unpaid_wages, prior_notice, unlawful_dismissal,
                                         // section_26, notice_law. נכנסים לכתב התביעה ולסכום שבו בלבד.
                                         // section_26 / notice_law נכללים רק לפי payslips /
                                         // no_employment_notice; בלי סכום = 5,000 / 15,000.
                                         // notice_law נכתב בלקוח חדש כשהוא נוצר, מההגדרה
                                         // notice_law_default של המחשב (משתמש, 21.12.2026). מאז הוא של
                                         // הלקוח: ההפקה לא קוראת הגדרות מחשב (דטרמיניזם).
                                         // טווח: notice_law 500–15,000 (סעיף 5(ב)(2)); section_26 500 עד
                                         // 5,000 לכל חודש עבודה (סעיף 26א(ב)(3), לכל תלוש)
    defendant_periods: List<{            // מעסיקים שונים בתקופות שונות (משתמש, 15.12.2026). רק עם 2+ נתבעים
      start: date, end: date             // ISO, start ≤ end
      defendants: List<int>              // מקום בטופס: 0 = defendant_details, k = additional_defendants[k-1]
    }>                                   // ימים מחוץ לכל טווח = כל הנתבעים. מפצל רק את הסכומים בכתב התביעה:
                                         // "מאת הנתבעים X: סכום" לכל זכות + "סכומים אלה חופפים."
                                         // הודעה מוקדמת ופיטורים שלא כדין = נתבעי היום האחרון;
                                         // סעיף 26, חוק הודעה לעובד ושכר שלא שולם = כל הנתבעים
  }

  // ═══ תחשיב חלופי (overtime-calculation/SKILL.md §Alternative Calculations) ═══
  alternative: {                         // null = החישוב הרגיל (התביעה). נבחר בסרגל הצדדי בתוצאות,
                                         // לא נשמר, לא לכתב התביעה ולא לנספח (overtime-calculation/SKILL.md)
    net_as_gross: bool                   // שכר נטו נחשב כברוטו, בלי גילום (salary-conversion/SKILL.md)
    employee_pension: "auto" | "with" | "without"  // חלק העובד בפנסיה בגילום: auto = לפי התלושים (פיקטיביים → כולל) (net-to-gross/SKILL.md)
    hourly_basis: "legal" | "actual_hours"
    claim_scope: "legal" | "premium_only"
    monthly_ot_cap: decimal?             // null = כל השעות; 0 < N <= 60
    daily_threshold: "legal" | "nine"    // שבוע של 5 ימים: "nine" = שעות נוספות מעבר ל-9 שעות ביום (המשתמש, 25.12.2026)
    gardening_general_law: bool          // גננות: לפי הדין הכללי, בלי צו החקלאות (נרמול קלט, PIPELINE.md שלב ⓪א)
  }?

  // ═══ קליטה מכלי חיצוני (בוט ווטסאפ, שאלון הקליטה). אופציונלי. נשמר ומוצג בלבד ═══
  // לא נכנס ל-SSOTInput בצד השרת ולא משפיע על החישוב. נשמר כפי שהוא בקובץ הלקוח
  // (ובקובץ .ashaf), ומוצג בלשונית "קליטה" (בדף "שאלון קליטה" שבסרגל העליון, כשנפתח משאלון) רק כשיש בו תוכן.
  intake: {
    source: string?                      // "whatsapp_bot" | "questionnaire" (intake-questionnaire/SKILL.md)
    collected_at: string?                // ISO 8601
    evidence: List<{ topic, description, file_name, covers_from: date?, covers_to: date? }>
    unproven_claims: List<{ topic, claim, reason }>
    flags: List<{ severity: "red" | "yellow", type: string, text: string, handled: bool? }>
                                         // red = חוסם תביעה, yellow = לברר עם הלקוח. handled = המשתמש סימן "טופל" (רק בלקוח משאלון)
    transcript_he_url: string?
    questionnaire: { data, seen, file, imported_at, updated_at?, answered? }?
                                         // צילום השאלון שנקלט, לתצוגה ליד הטופס ולעדכון. answered = תשובות שהמשתמש הזין בדף "שאלון קליטה" (intake-questionnaire/SKILL.md)
  }?                                     // topic: employer | employment_period | work_hours |
                                         //        salary | salary_change | termination
}
```

### input_normalizations (פאזה 0, שלב ⓪א)

```
// הכללים שבהם תשובה אחת בטופס קבעה ערך אחר (PIPELINE.md שלב ⓪א). ריק = הקלט חושב כפי שהוזן.
SSOT.input_normalizations: List<{
  rule: "metal_large" | "gardening_general_law" | "no_permit_no_payslips" | "sleeps_at_home" | "future_end"
  field: string                          // "industry" | "claim_document.payslips" | "lodging_input" | "employment_periods"
  entered: any                           // מה הוזן (בלינה: מספר התקופות שהוזנו; בסיום עתידי: התאריך שהוזן)
  used: any                              // לפי מה חושב
}>
```

---

## שכבה 1 — מצליב תקופות (המארג)

```
// ═══ תקופות אפקטיביות (המארג יוצר, כולל Duration מספרי) ═══
SSOT.effective_periods: List<{
  id: string                             // מזהה ייחודי (e.g., "EP1", "EP2")
  start: date
  end: date
  duration: Duration                     // מחושב ע"י המארג (display בפאזה 4)
  employment_period_id: string           // → input.employment_periods[].id
  work_pattern_id: string                // → input.work_patterns[].id
  salary_tier_id: string                 // → input.salary_tiers[].id

  // שדות שנאספים מהצירים (denormalized)
  pattern_work_days: List<integer>       // ימי עבודה בשבוע
  pattern_default_shifts: List<{start_time, end_time}>   // ברירת מחדל
  pattern_default_breaks: List<{start_time, end_time}>   // ברירת מחדל
  pattern_per_day: Map<integer, {shifts, breaks?}>?      // לפי יום (null אם לא רלוונטי)
  pattern_daily_overrides: Map<date, {shifts, breaks?}>? // לפי תאריך (null אם לא רלוונטי)
  pattern_cycle_six_day_week: boolean?   // מהדפוס (מחזורי / סטטיסטי בלבד)
  pattern_cycle_weekly_hours: decimal?   // מהדפוס (מחזורי / סטטיסטי בלבד)
  salary_amount: decimal
  salary_type: "hourly" | "daily" | "monthly" | "per_shift"
  salary_net_or_gross: "net" | "gross"
  salary_is_global: boolean?             // מהמדרגה
  salary_day_hours_basis: string?        // מהמדרגה
  salary_absence_deduction: boolean      // מהמדרגה
  salary_absence_divisor_days: decimal?  // מהמדרגה
}>

// ═══ פערים בהעסקה (המארג יוצר, כולל Duration מספרי) ═══
SSOT.employment_gaps: List<{
  start: date                            // יום ראשון שלא מועסק
  end: date                              // יום אחרון שלא מועסק
  duration: Duration                     // מחושב ע"י המארג (display בפאזה 4)
  before_period_id: string               // תקופה שלפני הפער
  after_period_id: string                // תקופה שאחרי הפער
}>

// ═══ סיכום תקופת העסקה (המארג יוצר, כולל Duration מספרי) ═══
SSOT.total_employment: {
  first_day: date                        // יום ראשון של תקופה ראשונה
  last_day: date                         // יום אחרון של תקופה אחרונה
  total_duration: Duration               // מתחילה ראשונה עד סוף אחרונה (כולל פערים)
  worked_duration: Duration              // סה"כ ימי העסקה בפועל (בניכוי פערים)
  gap_duration: Duration                 // סה"כ ימי פער
  periods_count: integer                 // מספר תקופות
  gaps_count: integer                    // מספר פערים
}
```

---

## שכבה 2 — רשומות יומיות + משמרות

**כותבים:**
- `daily_records` ← המארג (①). שדה `day_segments` נכתב בנפרד ע"י OT stage 3.5.
- `shifts` ← OT pipeline (② stages 1–7, שעות בלבד. stage 8 pricing ממלא claim_amount בפאזה 2).
- `weeks` ← OT pipeline (② stage 3, מועשר ב-stages 6–7).

### pattern_holidays

```
SSOT.pattern_holidays: List<{            // חגים שחלו ביום עבודה לפי הדפוס ולא נספרו כימי עבודה (החלטת המשתמש, 08.12.2026)
  date: date
  name: string
  effective_period_id: string
  pattern_hours: decimal
}>
```

### daily_records

```
SSOT.daily_records: List<{
  date: date                             // תאריך קלנדרי
  effective_period_id: string            // → effective_periods[].id
  day_of_week: integer                   // 0=ראשון..6=שבת
  is_work_day: boolean                   // מדפוס עבודה בלבד (לא מביא בחשבון חגים/היעדרויות)
  is_rest_day: boolean                   // יום המנוחה — boolean קלנדרי (rest_day == day_of_week)

  // ═══ תבניות משמרות (המארג כותב, OT stage 1 צורך) ═══
  shift_templates: List<{               // ריק אם !is_work_day
    start_time: time                     // 07:00
    end_time: time                       // 16:00
  }>
  break_templates: List<{               // ריק אם !is_work_day
    start_time: time
    end_time: time
  }>

  // ═══ חג ביום עבודה (pipeline שלב 1b) ═══
  holiday_name: string?                  // חג שחל ביום עבודה לפי הדפוס: התבניות מתרוקנות, לא נוצרת משמרת
  holiday_pattern_hours: decimal         // שעות הדפוס נטו של אותו יום — נשמרות לחישוב היקף המשרה

  // ═══ ערב חג ביום עבודה (pipeline שלב 1c, holiday_eve_work) ═══
  holiday_eve_name: string?              // "ערב פסח" — רק כשהמשמרות של ערב החג שונו (as_eve_of_rest / none)
  holiday_eve_pattern_hours: decimal?    // שעות הדפוס נטו המקוריות — להיקף המשרה; היום נשאר יום עבודה לפי הדפוס (סוג שבוע בדמי חגים)

  // ═══ day_segments (OT stage 3.5 כותב, null עד שרץ) ═══
  day_segments: List<{
    start: time                          // 00:00
    end: time                            // 17:30
    type: "regular" | "eve_of_rest" | "rest"
  }>?                                    // null = טרם חושב
}>
```

### shifts (מ-OT stages 1–7, שעות בלבד)

```
SSOT.shifts: List<{

  // ═══ זיהוי ═══
  id: string                             // מזהה ייחודי
  date: date                             // תאריך היום שאליו שויכה המשמרת
  shift_index: integer                   // אינדקס המשמרת ביום (0, 1, 2...)
  effective_period_id: string            // → effective_periods[].id

  // ═══ Stage 1 — הרכבה ═══
  start: datetime                        // תחילת הסגמנט הראשון
  end: datetime                          // סוף הסגמנט האחרון
  segments: List<{                       // חלקי עבודה בפועל
    start: datetime
    end: datetime
  }>
  breaks: List<{                         // הפסקות
    start: datetime
    end: datetime
  }>
  net_hours: decimal                     // סה"כ שעות עבודה (ללא הפסקות)

  // ═══ Stage 2 — שיוך ═══
  assigned_day: date                     // היום שאליו שויכה (majority rule)
  assigned_week: string                  // (year, week_number) → weeks[].id
  assigned_month: (year, month)          // החודש שבו המשמרת נספרת: החודש של assigned_day; כש-assigned_day כבר מחוץ לתקופה האפקטיבית של המשמרת, החודש של date

  // ═══ Stage 4 — סף ═══
  threshold: decimal                     // 7.0 | 8.0 | 8.4
  threshold_reason: string               // "5-day week" | "6-day week" | "eve of rest" | "night shift" | "eve of rest + night shift"; מתחת לגיל 18 נוסף " + under 18"
  eve_name: string                       // תצוגה בלבד: איזה ערב מנוחה ("ערב שבת", "ערב יום כיפור"); ריק אם אינו ערב מנוחה

  // ═══ Stage 5 — OT יומי ═══
  regular_hours: decimal                 // שעות רגילות (Tier 0) — אחרי stages 5+6
  ot_tier1_hours: decimal                // שעות נוספות 125% — אחרי stage 6
  ot_tier2_hours: decimal                // שעות נוספות 150% — אחרי stage 6
  daily_ot_hours: decimal                // סה"כ OT יומי מ-stage 5
  weekly_ot_hours: decimal               // OT שבועי שנוסף ב-stage 6

  // ═══ Stage 7 — חלון מנוחה ═══
  rest_window_regular_hours: decimal     // שעות רגילות בתוך חלון מנוחה
  rest_window_ot_tier1_hours: decimal    // שעות tier1 בתוך חלון מנוחה
  rest_window_ot_tier2_hours: decimal    // שעות tier2 בתוך חלון מנוחה
  non_rest_regular_hours: decimal        // שעות רגילות מחוץ לחלון
  non_rest_ot_tier1_hours: decimal       // שעות tier1 מחוץ לחלון
  non_rest_ot_tier2_hours: decimal       // שעות tier2 מחוץ לחלון
  order_friday: boolean                  // stage 7.5: יום שישי במקום עבודה של 5 ימים, שהצו הענפי משלם עליו 150% (חקלאות וגננות)
  rest_name: string                      // תצוגה בלבד: באיזו מנוחה חלות שעות החלון ("שבת", "שמחת תורה"); ריק אם אין

  // ═══ Stage 8 — pricing (ממולא בשלב זכויות, לא בעיבוד) ═══
  claim_amount: decimal?                 // סה"כ ₪ לתביעה — null עד שרץ pricing
  pricing_breakdown: List<{              // פירוט לכל חלק במשמרת
    hours: decimal
    tier: 0 | 1 | 2
    in_rest: boolean
    rate_multiplier: decimal             // 1.00 / 1.25 / 1.50 / 1.75 / 2.00
    claim_multiplier: decimal            // 0.00 / 0.25 / 0.50 / 0.75 / 1.00
    hourly_wage: decimal                 // מ-period_month_records
    claim_amount: decimal                // hours × claim_multiplier × hourly_wage
    unpaid_base: boolean                 // שעות מעבר ליום המלא ששכר יומי/למשמרת משלם: claim_multiplier = 1 + התוספת
  }>?
}>
```

### weeks (מ-OT stage 3, מועשר ב-stages 6–7)

```
SSOT.weeks: List<{
  id: string                             // e.g., "2024-W15"
  year: integer
  week_number: integer
  start_date: date                       // ראשון של השבוע
  end_date: date                         // שבת של השבוע

  // ═══ Stage 3 — סיווג ═══
  distinct_work_days: integer            // מספר ימי עבודה שונים
  week_type: 5 | 6                       // סוג שבוע

  // ═══ Stage 6 — OT שבועי ═══
  total_regular_hours: decimal           // סה"כ regular hours בשבוע (לפני weekly OT)
  weekly_ot_hours: decimal               // שעות שהפכו ל-OT שבועי
  weekly_threshold: decimal              // 42; מתחת לגיל 18: 40 (לפי המשמרת האחרונה בשבוע)

  // ═══ Stage 7 — חלון מנוחה ═══
  rest_window_start: datetime?           // תחילת חלון 36h
  rest_window_end: datetime?             // סוף חלון 36h
  rest_window_work_hours: decimal        // שעות עבודה בתוך החלון (מינימיזציה)
  saturday_night_hours: decimal          // עבודה מצאת השבת עד חצות, כשהיא מנוחה כי לא נמסרה הודעה (0 בכל מקרה אחר); להסבר באקסל

  // ═══ שבוע חלקי ═══
  is_partial: boolean
  partial_reason: "employment_start" | "employment_end" | "gap_start" | "gap_end" | null
  partial_detail: string?                // e.g., "T2 started 2024-02-01 (Thursday)"
}>
```

---

## שכבה 3 — רשומות תקופה×חודש (אגרגטור ③ + המרת שכר ④)

```
SSOT.period_month_records: List<{
  effective_period_id: string            // → effective_periods[].id
  month: (integer, integer)              // (year, month)

  // ═══ שעות — אגרגטור (③) כותב ═══
  work_days_count: integer               // ימי עבודה בתקופה זו בחודש זה
  shifts_count: integer                  // מספר משמרות
  total_regular_hours: decimal           // סה"כ regular hours
  total_ot_hours: decimal                // סה"כ OT hours
  avg_regular_hours_per_day: decimal     // regular ÷ work_days
  avg_regular_hours_per_shift: decimal   // regular ÷ shifts

  // ═══ שכר גולמי — המרת שכר (④) כותבת ═══
  salary_input_amount: decimal           // הסכום שהוזן
  salary_input_type: "hourly" | "daily" | "monthly" | "per_shift"
  salary_input_net_or_gross: "net" | "gross"
  salary_gross_amount: decimal           // אחרי נטו→ברוטו (גילום לפי net-to-gross אם נטו)
  // נטו בלבד (net-to-gross): נטו חודשי לפי הדפוס, הברוטו שמותיר אותו, ברוטו÷נטו, וכל שלבי התחשיב
  net_monthly_basis: decimal?
  gross_monthly_basis: decimal?
  net_to_gross_ratio: decimal?
  net_to_gross: dict?                    // modules/net_to_gross.to_record + weekly_hours, avg_day_hours, avg_shift_hours; ni_minor = תושב ישראל מתחת לגיל 18: בלי ביטוח לאומי ובריאות
  net_to_gross_method: string?           // "brackets" | "fixed_12"; None לשכר ברוטו. ב-fixed_12: ratio = 1.12, net_to_gross = None

  // ═══ בדיקת מינימום — המרת שכר (④) כותבת ═══
  minimum_wage_value: decimal            // ערך המינימום לסוג ההשוואה (lookup לפי חודש!)
  minimum_wage_type: string              // "hourly" | "daily" | "monthly"
  minimum_applied: boolean               // האם הושלם למינימום?
  minimum_gap: decimal                   // הפרש (0 אם לא הושלם)
  minimum_source: string                 // "national" | "youth" (מתחת לגיל 18) | "tariff" (בנייה) | "cleaning" (ניקיון) — מי קבע את הרצפה
  minimum_youth_factor: decimal?         // נער: החלק משכר המינימום (0.70 / 0.75 / 0.83), בחודש של יום הולדת: של תחילת החודש
  minimum_youth_parts: List<{days, factor, minimum}>?  // רק בחודש שבו יום הולדת משנה את החלק; factor ריק = מגיל 18
  tariff_grade: int?                     // בנייה: דרגת השכר התעריפי
  tariff_monthly: decimal?               // בנייה: שכר תעריפי חודשי למשרה מלאה
  industry_min_monthly: decimal?         // ניקיון: שכר מינימום ענפי חודשי למשרה מלאה (cleaning-minimum-wage)
  industry_min_hourly: decimal?          // ניקיון: שכר מינימום ענפי לשעה
  effective_amount: decimal              // סכום אפקטיבי (אחרי מינימום, בסוג הקלט)

  // ═══ שכר מעובד — המרת שכר (④) כותבת ═══
  salary_hourly: decimal                 // שעתי (pivot)
  salary_daily: decimal                  // יומי
  salary_monthly: decimal                // חודשי
  daily_pay_covers_hours: decimal?       // שכר גלובלי יומי/למשמרת, בכל סוגי הדפוס: היום המלא שהשכר משלם (8.4 / 8 לפי הדפוס, ולקטין 8 לכל היותר; שלב 8 לפי סוג כל שבוע והגיל ביום המשמרת). אחרת null
  no_regular_day: boolean                // רק בתיקים שחושבו לפני 20.12.2026 (כלל יום העבודה הרגיל הוחלף ביום מלא): חושב לפי ממוצע הדפוס. היום תמיד false
  salary_unit_hours: decimal             // לתצוגה: השעות שבהן חולק הקלט (שעות יום/משמרת, 182 × היקף ולקטין 173 לכל היותר, 1 לשעתי)
  salary_full_day_hours: decimal         // לתצוגה: יום עבודה מלא לפי דפוס השבוע (8.4, ו-8 בשבוע של שישה ימים ולעובד מתחת לגיל 18). לפיו נקבע אם יום הוא "יום עבודה מלא"
  salary_month_hours: decimal            // לתצוגה: שעתי × השעות האלה = salary_monthly. 182, ופחות בשכר חודשי, יומי ולמשמרת של קטין
  seniority_supplement: decimal          // תוספת הוותק לפי הצו, ערך חודש מלא. חלק מהשכר הרגיל של שע"נ, פיצויים ופנסיה
  family_supplement: decimal             // תוספת המשפחה לפי הצו, ערך חודש מלא (seniority-bonus/SKILL.md)
  salary_day_hours: decimal              // לתצוגה: שעות היום שמהן נבנה השכר היומי
  salary_hours_basis: string             // לתצוגה: full_day | full_day_youth | full_day_youth_18 (קטין: יום מלא של 8 שעות גם בשבוע של 5 ימים; השני בחודש שבו מלאו 18) | longest_day | average | average_paid (יומי/למשמרת), hourly_full_day | hourly_longest_day | hourly_full_day_youth | hourly_full_day_youth_18 (שעתי; השניים האחרונים לקטין), monthly_youth | monthly_youth_18 (שכר חודשי של קטין שחולק ב-173; השני בחודש שבו מלאו 18), אחרת סוג השכר
  pattern_day_lengths: List<[decimal, int]>  // לתצוגה: אורכי ימי הדפוס וכמה ימים מכל אורך (יומי/למשמרת)
  overtime_base_unpaid: boolean          // שכר גלובלי חודשי: כל שעה נוספת נתבעת במלואה (בסיס + תוספת)
}>
```

---

## שכבה 4 — אגרגציות חודשיות (היקף משרה ⑤ + ותק ⑤)

### month_aggregates

```
SSOT.month_aggregates: List<{
  month: (integer, integer)              // (year, month)

  // ═══ שעות — אגרגטור (③) כותב (סיכום מכל period_month_records באותו חודש) ═══
  total_regular_hours: decimal           // סה"כ regular hours מכל התקופות
  total_ot_hours: decimal                // סה"כ OT
  total_work_days: integer               // סה"כ ימי עבודה
  total_shifts: integer                  // סה"כ משמרות

  // ═══ היקף משרה — מודול היקף משרה (⑤) כותב ═══
  full_time_weekly_hours: decimal        // מהגדרות (42)
  pattern_weekly_hours: decimal          // שעות שבועיות ממוצעות לפי הדפוס בימי ההעסקה בחודש
  employed_days: integer                 // ימים קלנדריים בהעסקה בחודש
  days_in_month: integer
  raw_scope: decimal                     // Σ היקף הדפוס ליום ÷ ימי החודש (job-scope/SKILL.md)
  job_scope: decimal                     // min(raw_scope, 1.0)
}>
```

### seniority_monthly

```
SSOT.seniority_monthly: List<{
  month: (integer, integer)              // (year, month)
  worked: boolean                        // עבד לפחות יום אחד בחודש?
  at_defendant_cumulative: integer       // חודשי ותק מצטברים אצל נתבע
  at_defendant_years_cumulative: decimal // at_defendant_cumulative ÷ 12
  total_industry_cumulative: integer     // prior + at_defendant_cumulative
  total_industry_years_cumulative: decimal // total_industry_cumulative ÷ 12
  employer_seniority_cumulative: integer  // ותק אצל המעסיק מאז האיפוס האחרון (הפסקה של יותר מ-6 חודשים מאפסת, seniority/SKILL.md)
  employer_seniority_years_cumulative: decimal // employer_seniority_cumulative ÷ 12
}>

SSOT.seniority_totals: {
  input_method: "prior_plus_pattern" | "total_plus_pattern" | "matash_pdf"
  prior_seniority_months: integer        // חודשי ותק לפני הנתבע
  at_defendant_months: integer           // סה"כ חודשי ותק אצל נתבע
  at_defendant_years: decimal
  total_industry_months: integer         // סה"כ ותק ענפי
  total_industry_years: decimal
  employer_seniority_months: integer     // ותק אצל המעסיק מאז האיפוס האחרון
  employer_seniority_resets: List<date>  // תחילת כל תקופה שהתחילה מאפס (הפסקה של יותר מ-6 חודשים)

  // שיטה ג — רשומות מת"ש (לתצוגה וביקורת)
  matash_records: List<{
    employer_name: string
    start_date: date
    end_date: date
    duration: Duration                   // מחושב
    industry: string
    is_defendant: boolean
    is_relevant_industry: boolean
    months_counted: integer
  }>?
}
```

---

## שכבה 5 — תוצאות זכויות (פאזה 2)

### rights_results

```
SSOT.rights_results: {

  // ═══ שעות נוספות (pricing — stage 8) ═══
  overtime: {
    // claim_amount + pricing_breakdown כבר ב-shifts[]
    // כאן רק אגרגציות
    total_claim: decimal                 // סה"כ ₪
    monthly_breakdown: List<{
      month: (integer, integer)
      claim_amount: decimal
      regular_hours: decimal
      ot_hours: decimal
      shifts_count: integer
    }>
  }

  // ═══ דמי חגים ═══
  holidays: {
    per_year: List<{
      year: integer
      met_threshold: boolean
      employment_days_in_year: integer
      holidays: List<{
        name: string                     // "ראש השנה א'"
        hebrew_date: string              // "א' תשרי"
        gregorian_date: date
        employed_on_date: boolean
        day_of_week: string
        week_type: 5 | 6                 // של השבוע הספציפי של החג!
        is_rest_day: boolean
        is_eve_of_rest: boolean          // output מחושב לתצוגה (day_of_week == eve_of_rest(rest_day))
        excluded: boolean
        exclude_reason: string?
        removed_from_pattern: boolean    // חל ביום עבודה לפי הדפוס ולא נספר כיום עבודה
        in_monthly_wage: boolean         // חל בתקופה של שכר חודשי שכולל את דמי החג
        entitled: boolean
        day_value: decimal?              // salary_daily מ-period_month_records ליום החג
        claim_amount: decimal?
      }>
      election_day_entitled: boolean
      election_day_claimed: boolean?     // נכתב בשלב ההתיישנות: עבד בתקופת התביעה בשכר שמזכה ביום בחירה
      total_entitled_days: integer
      total_claim: decimal
      claimable_claim: decimal?          // תצוגה בלבד, נכתב בשלב ההתיישנות: חגים שתאריכם בחלון
                                         // + חלקו של יום הבחירה. סכום השנים = per_right.holidays.claimable_amount
    }>
    grand_total_days: integer
    grand_total_claim: decimal
    gate_kind: string                    // תנאי הסף שהופעל (holidays/SKILL.md §SSOT Data Structure)
    gate_count: integer                  // מספר הימים/החודשים שנספרו לתנאי הסף
  }

  // ═══ חופשה ═══
  vacation: VacationResult               // ראה vacation/SKILL.md §SSOT Schema (כולל §Used Days)

  // ═══ פיצויי פיטורין ═══
  severance: SeveranceResult             // ראה severance/SKILL.md §SSOT Data Structure

  // ═══ פנסיה ═══
  pension: PensionResult                 // ראה pension/SKILL.md §SSOT Schema

  // ═══ הבראה ═══
  recreation: RecreationResult           // ראה recreation/SKILL.md §SSOT Output Schema
                                         // (כולל day_value_effective_date לכל מקטע ו-industry_fallback_used)
  // הערה: לכל שנת עבודה (years[]) נכתבים בשלב ההתיישנות, לתצוגה בלבד:
  // payment_due לכל שנה: היום האחרון לתשלום ההבראה, שלפיו נקבעת ההתיישנות. ריק = משולם מדי חודש (recreation/SKILL.md §Payment Date)
  // claimable_fraction (1 = כל השנה בחלון, 0 = התיישנה, ביניהם = שנה חצויה, לפי ימי העסקה)
  // ו-claimable_value = entitled_value × claimable_fraction. סכום השנים = per_right.recreation.claimable_amount.

  // ═══ השלמת שכר ═══
  salary_completion: SalaryCompletionResult?  // ראה salary-completion/SKILL.md

  // ═══ דמי נסיעות ═══
  travel: TravelResult                   // ראה travel/SKILL.md §SSOT Output Schema
  // קלט: travel_daily_fare (עלות יומית, כל הענפים), travel_route (מסלול, טקסט), claim_document.home_travel_cost.
  // missing_details ו-cost_below_cap: אזהרה בתוצאות ונוסח באקסל (travel/SKILL.md §Daily Cost).
  // cost_day, cost_one_way: עלות יום נסיעה מהבית ועלות יום יציאה/חזרה (דרך אחת), לנוסח כתב התביעה.
  // הערה: שינוי תעריף נסיעות (מהמאגר) = גבול תקופה בפירוט הזכות.
  // הזכות שולפת travel_allowance לפי חודש ומקבצת חודשים רצופים עם אותו תעריף.
  // ימי נסיעה הם ימים שלמים בתאריכים בפועל — לא מתחלקים בשברים בין שבועות או חודשים.
  // monthly_breakdown.travel_days ו-grand_total_travel_days הם int; כל יום נסיעה שייך לחודש
  // הקלנדרי של התאריך שלו ומתומחר לפי התעריף בתאריך זה (travel/SKILL.md Step 5b,
  // החלטת המשתמש 09.12.2026).
  // monthly_breakdown.commute_days: int — מתוך travel_days, ימי נסיעה יומית מהבית (ימי עבודה מחוץ
  // לביקורי הלינה); השאר ימי יציאה/חזרה של ביקורים. לנוסח כתב התביעה בלבד (travel/SKILL.md §Claim Wording).

  // ═══ קרן השתלמות ═══
  training_fund: TrainingFundResult      // ראה training-fund/SKILL.md §SSOT (כולל month_total_regular_hours)

  // ═══ אש"ל ═══
  meal_allowance: MealAllowanceResult    // ראה meal-allowance/SKILL.md §8

  // ═══ אש"ל ליום עבודה, עובד שיפוצים ═══
  daily_meals: IndustryAllowanceResult?  // ראה meal-allowance/SKILL.md §14
  shift_supplement: IndustryAllowanceResult?  // מתכת מעל 20 עובדים, ראה industry-bonuses/SKILL.md §5

  // ═══ זמן נסיעה מעבר ל-50 ק"מ, עובד שיפוצים ═══
  travel_time: TravelTimeResult {        // ראה travel/SKILL.md §Travel Time
    entitled, source, grand_total,
    sites: [{minutes_beyond: decimal?, days: int, status: "counted"|"near"|"missing"|"no_days"}]  // לפי הסדר ב-input.work_sites
    monthly_breakdown: [{month, effective_period_id, site: int, days, trips, hours, rate, claim_amount}]
    not_entitled_reason: "no_sites"|"missing"|"near"|"no_days"|null
  }

  // ═══ תוספת ותק לפי צו ענפי ═══
  seniority_bonus: SeniorityBonusResult?  // ראה seniority-bonus/SKILL.md (כולל source, offset ל-tariff_gap)

  // ═══ מענק שנתי / דמי כלכלה / תוספת משפחה (חקלאות, גננות) ═══
  annual_grant: IndustryAllowanceResult?      // ראה industry-bonuses/SKILL.md
  meal_money: IndustryAllowanceResult?
  family_allowance: IndustryAllowanceResult?
  // IndustryAllowanceResult: {entitled, right_id, industry, source, spouse_status,
  //   monthly_breakdown: List<{month, effective_period_id, basis ("work_days"|"monthly_wage"|"job_scope"|"second_shift"|"night_shift"),
  //   base, rate, claim_amount, shifts, shift_hours (שני האחרונים: תוספת משמרות בלבד)}>, grand_total}

  // ═══ ניכויים שלא כדין (עלות אישורי העבודה) ═══
  unlawful_deductions: UnlawfulDeductionsResult?  // ראה unlawful-deductions/SKILL.md
  // UnlawfulDeductionsResult: {entitled, monthly_amount, monthly_breakdown: List<{month, claim_amount}>,
  //   grand_total}. מקור: input.claim_document.permit_deduction. נכלל בהתיישנות, בהלנה ובסיכום.

  // ═══ זכויות נוספות ═══
  // הוספת זכות חדשה:
  // 1. הוסף null placeholder כאן (e.g., "new_right: null")
  // 2. הגדר את הלוגיקה בסקיל ייעודי
  // 3. הוסף right_limitation_mapping ב-settings.json
  // 4. הזכות קוראת מ-SSOT (period_month_records, daily_records, seniority, מאגרים סטטיים)
  //    וכותבת לכאן. פורמט חופשי — כל זכות מגדירה את ה-schema שלה.
  // 5. זכות שתלויה בנתון מסד (כמו תעריף נסיעות/ערך הבראה): lookup לפי חודש,
  //    קיבוץ חודשים רצופים עם אותו ערך ל"תקופות תצוגה".
}
```

---

## שכבה 6 — התיישנות (פאזה 3 — פוסט-פרוססינג)

```
SSOT.limitation_results: {

  // ═══ חלונות לכל סוג התיישנות ═══
  windows: List<{
    type_id: string                      // "general", "vacation"
    type_name: string                    // "התיישנות כללית", "התיישנות חופשה"
    base_window_start: date              // ללא הקפאות
    effective_window_start: date         // עם הקפאות
    claim_start: date                    // היום הראשון שנתבע ממה שמשתלם מדי חודש: תחילת החודש שבו מתחיל החלון (limitation/SKILL.md). בחופשה: effective_window_start
    freeze_periods_applied: List<{       // הקפאות שהשפיעו
      name: string
      start_date: date
      end_date: date
      days: integer
      duration: Duration                 // מחושב
    }>
  }>

  // ═══ תוצאות לכל זכות ═══
  per_right: Map<string, {
    limitation_type_id: string           // סוג ההתיישנות שחל
    full_amount: decimal                 // סכום מלא לפני התיישנות
    claimable_amount: decimal            // סכום אחרי סינון
    excluded_amount: decimal             // סכום שהתיישן
    claimable_duration: Duration         // מ-effective_window_start עד filing_date
    excluded_duration: Duration?         // מתחילת עבודה עד effective_window_start (אם רלוונטי)
    partial_months: List<{               // חודשים חצויים
      month: (integer, integer)
      full_amount: decimal
      fraction: decimal                  // e.g., 18/30
      claimable_amount: decimal
      claimable_units: decimal?          // נסיעות/אש"ל בחודש שנחתך במועד ההגשה: ימים/לילות שלמים (עיגול כלפי מטה, 10.12.2026)
    }>?
  }>

  // ═══ חלק כל חודש בתקופת התביעה (21.12.2026) ═══
  month_fractions: Map<type_id, List<{   // לכל סוג התיישנות, כל חודש עבודה, וגם כל חודש של month_aggregates
                                         // (משמרת שגולשת אחרי היום האחרון לעבודה)
    month: (integer, integer)
    fraction: decimal                    // 1 = כל החודש בחלון, 0 = התיישן, ביניהם = חודש חצוי (ימים)
  }>>
  // זה המקור היחיד לחלק החודש הנתבע. הייצוא לא מסנן חלון בעצמו (לשעבר Ctx.frac / filter_period_by_window).

  // ═══ חלון הלנת שכר (סעיף 17א לחוק הגנת השכר) ═══
  wage_delay: {
    window_start: date?                  // שנה לפני תאריך ההגשה, עם הקפאות (לשעבר חושב ב-export/claim_delay.py)
    per_right: Map<right_id, "wage" | "severance" | null>   // הלנה שלא התיישנה; null = ריבית והצמדה בלבד
  }

  filing_date_is_calculation_date: boolean  // לא הוזן תאריך הגשה → חושב לפי תאריך החישוב

  // ═══ נתוני תצוגה — ציר זמן ═══
  timeline_data: {
    employment_start: date
    employment_end: date
    filing_date: date                    // תאריך ההגשה שהוזן, או תאריך החישוב
    limitation_windows: List<{
      type_id: string
      type_name: string
      base_window_start: date
      effective_window_start: date
      claim_start: date                  // כמו ב-limitation_results
      claimable_duration: Duration       // effective_window_start → filing_date
    }>
    freeze_periods: List<{
      name: string
      start_date: date
      end_date: date
      duration: Duration                 // מחושב
    }>
    work_periods: List<{
      start_date: date
      end_date: date
      duration: Duration                 // מחושב
    }>
    summary: {
      total_employment_days: integer
      claimable_days_general: integer
      excluded_days_general: integer
      total_freeze_days: integer
    }
  }
}
```

---

## שכבה 7 — ניכויים + סיכום (פאזה 3 — פוסט-פרוססינג)

```
SSOT.deduction_results: Map<string, {
  right_id: string
  calculated_amount: decimal             // מ-limitation (אחרי התיישנות)
  deduction_amount: decimal              // מ-input.deductions_input
  net_amount: decimal                    // calculated - deduction
  show_deduction: boolean                // deduction > 0?
  show_right: boolean                    // net > 0?
  warning: boolean                       // deduction ≥ calculated?
}>

// ═══ סיכום תביעה סופי (מוכן לתצוגה) ═══
SSOT.claim_summary: {
  total_before_limitation: decimal       // סה"כ כל הזכויות לפני התיישנות
  total_after_limitation: decimal        // סה"כ אחרי סינון התיישנות
  total_after_deductions: decimal        // סה"כ סופי אחרי ניכויים

  per_right: List<{                      // ממוין לפי סדר הרכיבים בכתב התביעה (backend/app/rights_order.py,
                                         // 12.12.2026): כך גם התוצאות, טבלת הזכויות וגיליונות האקסל
    right_id: string                     // e.g., "overtime"
    name: string                         // "שעות נוספות"
    full_amount: decimal                 // לפני התיישנות
    after_limitation: decimal            // אחרי התיישנות
    after_deductions: decimal            // אחרי ניכויים
    deduction_amount: decimal            // סכום הניכוי
    show: boolean                        // net > 0?
    limitation_type: string              // "general" | "vacation" | "dynamic" (פיצויים) | "none"
    limitation_excluded: decimal         // סכום שהתיישן
  }>

  employment_summary: {                  // מוכן לתצוגה (display מפורמטר Duration, פאזה 4)
    worker_name: string?                 // שם פרטי + משפחה (או null)
    defendant_name: string?              // שם המעביד (או null)
    total_duration_display: string       // "3 שנים, 4 חודשים ו-12 יום"
    worked_duration_display: string      // "3 שנים ו-2 חודשים"
    filing_date: date
    filing_date_display: string          // "19.2.2026"
  }

  monthly_hours: {                       // ממוצע שעות חודשי (aggregator/SKILL.md §ממוצע שעות חודשי, 16.12.2026)
    months: List<{                       // חודשי תקופת התביעה בלבד
      month: [year, month]
      employed_days: integer
      days_in_month: integer
      claim_share: decimal               // חלק החודש בתקופת התביעה
      weight: decimal                    // employed_days ÷ days_in_month × claim_share
      regular_hours: decimal             // החלק הנתבע
      ot_hours: decimal                  // החלק הנתבע
      total_hours: decimal
    }>
    weight_total: decimal
    total_hours: decimal
    regular_hours: decimal
    ot_hours: decimal
    avg_total_hours: decimal             // "כ-X שעות חודשיות"
    avg_regular_hours: decimal           // "מתוכם כ-Y שעות המזכות בשכר רגיל"
    ot_months: integer                   // חודשים עם שעות נוספות
    avg_ot_hours: decimal                // "בממוצע כ-Z שעות נוספות בחודש"
  }
}
```

---

## שכבה 8 — הצגה (פאזה 3, אחרי הסיכום)

```
SSOT.presentation: Presentation          // ראה presentation/SKILL.md (מבנה מלא, שורות לכל זכות, עובדות)
```

כתב התביעה, נספח האקסל ומסך התוצאות קוראים ממנה בלבד. כל `claimed` של זכות שווה
ל-`claim_summary.per_right.after_deductions` שלה, וכל שורה "מוכפלת" בדיוק (presentation/SKILL.md).

---

## שאילתות נפוצות — איך מגיעים למידע

### "מה המצב ביום 15.3.2024?"

```
daily = SSOT.daily_records[date=2024-03-15]
  → effective_period_id: "EP3"
  → is_work_day: true, is_rest_day: false
  → shift_templates: [{start_time: 07:00, end_time: 16:15}]
  → day_segments: [{00:00–17:30, "regular"}, {17:30–24:00, "eve_of_rest"}]  // אם שישי
  // day_segments = null אם OT pipeline טרם רץ

shifts = SSOT.shifts[date=2024-03-15]
  → [{id: "S001", start: 07:00, end: 16:15, net_hours: 8.75,
      regular_hours: 8.0, ot_tier1: 0.75, threshold: 8.0, ...}]

ep = SSOT.effective_periods[id="EP3"]
  → pattern: א'–ו' 06:00–14:00, salary: ₪42 שעתי

pmr = SSOT.period_month_records[ep="EP3", month=(2024,3)]
  → salary_hourly: 42.00, salary_daily: 336.00, minimum_applied: false

ma = SSOT.month_aggregates[month=(2024,3)]
  → job_scope: 1.0 (דפוס 42 שעות שבועיות), total_regular_hours: 168

sen = SSOT.seniority_monthly[month=(2024,3)]
  → at_defendant_cumulative: 14, total_industry_years: 3.5
```

### "כמה שעות נוספות בינואר 2024?"

```
shifts = SSOT.shifts.filter(s => s.date.month == (2024,1))
  → sum(s.ot_tier1_hours + s.ot_tier2_hours)

// או מ-rights_results:
SSOT.rights_results.overtime.monthly_breakdown[(2024,1)]
  → { ot_hours: 24.5, claim_amount: 1225.00 }
```

### "מה הותק ב-15.6.2024?"

```
sen = SSOT.seniority_monthly.last(s => s.month <= (2024,6))
  → at_defendant_years_cumulative: 2.5, total_industry_years: 4.5
```

### "מה השכר השעתי ביום שבו חל חג הפסח 2024?"

```
holiday_date = 2024-04-23  // מקובץ סטטי
ep = SSOT.effective_periods.find(ep => ep.start <= holiday_date <= ep.end)
pmr = SSOT.period_month_records[ep.id, (2024,4)]
  → salary_hourly: 39.20, salary_daily: 313.60
```

---

## אנטי-פטרנים — טעויות שכבר נעשו

1. **week_type "דומיננטי" שנתי.** טעות: להשתמש ב-week_type הנפוץ ביותר בשנה לכל החגים. נכון: week_type של השבוע הספציפי של כל חג בנפרד.

2. **day_value אחיד לכל חגי השנה.** טעות: שכר יומי אחד לכל השנה. נכון: salary_daily מ-period_month_records לתאריך הספציפי של כל חג (כי שכר יכול להשתנות באמצע שנה).

3. **המצאת נוסחאות לזכויות לא מוגדרות.** טעות: לנחש איך מחושבת חופשה/פיצויים/פנסיה. נכון: לרשום "טרם הוגדר" ולשאול.

4. **stage 8 (pricing) בתוך צינור OT.** טעות: להריץ pricing ביחד עם stages 1–7. נכון: pricing תלוי בשכר שעתי שמחושב אחרי stages 1–7 → חייב לרוץ בזכויות.

5. **monthly_records בלבד לשכר.** טעות: רשומה חודשית אחת — לא מכסה שינוי שכר באמצע חודש. נכון: period_month_records (תקופה × חודש) — שתי רשומות לאותו חודש אם השכר השתנה.

6. **חישובים בפרונטאנד.** טעות: לשלוח start+end ולחשב duration ב-JS. נכון: Duration מספרי מחושב ע"י המארג, display strings נוצרים בפאזה 4 (פורמטר) — הפרונטאנד רק מציג.

7. **is_eve_of_rest כ-boolean סטטי ב-daily_records.** טעות: לשמור boolean "ערב מנוחה?" ברמת היום. נכון: OT stage 3.5 כותב `day_segments` עם סוגי קטעים (regular/eve_of_rest/rest). OT stage 4 קובע לכל *משמרת* אם היא ערב מנוחה לפי כלל ≥2h חפיפה. משמרת בוקר בערב שבת ≠ משמרת לילה בערב שבת — ה-boolean לא תופס את זה.

8. **shift_templates חסרות ב-daily_records.** טעות: לשמור רק is_work_day בלי את הדפוס. נכון: המארג כותב shift_templates + break_templates לכל יום. OT stage 1 צורך אותן כדי ליצור משמרות קונקרטיות (datetime).

9. **חישוב בייצוא.** טעות (נמצאה 21.12.2026): כתב התביעה חישב בעצמו חודשי פנסיה וחופשה ולכן סתר את התוצאות. נכון: כל מספר מגיע משכבה 8, הייצוא רק מעצב.

---

## מבנה הקובץ .case

```
{
  "version": "1.0",
  "input": { ... },                      // SSOT.input בלבד — מקור אמת
  "cache": {                             // אופטימיזציה — אפשר למחוק בכל רגע
    "settings_hash": "a3f8c2...",        // hash של settings.json בזמן החישוב
    "computed_at": "2025-02-19T14:30:00",// מתי חושב
    "ssot": { ... }                      // העתק מלא של שכבות 1–7
  }
}
```

### מחזור חיים

```
פותח תיק:
  → קורא .case מדיסק
  → cache קיים + settings_hash תואם?
    כן → SSOT = input + cache.ssot, מציג מיד
    לא → SSOT = input בלבד, שכבות 1-7 ריקות
       → מציג "תוצאות לא עדכניות — יש לחשב מחדש"

לוחץ "חשב":
  → מריץ צינור מלא מ-input + settings → SSOT מלא בזיכרון
  → שומר input + cache חדש (עם hash נוכחי) לקובץ

הגדרות השתנו (settings.json):
  → hash משתנה → בפתיחה הבאה cache לא תואם → דורש חישוב מחדש

שמירה אוטומטית (כל X זמן + ביציאה):
  → כותבת input + cache (אם קיים) לדיסק

שמירה בלחיצת "חשב":
  → כותבת input + cache חדש לדיסק
```

### עקרון: ה-cache הוא לא מקור מידע

- שום מודול חישוב לא קורא מה-cache
- ה-cache משרת רק את התצוגה (פתיחה מיידית בלי המתנה)
- מחיקת cache = תקין. פשוט צריך לחשב מחדש
- ה-cache הוא העתק מלא של SSOT שכבות 1–7 — לא תקציר, לא חלקי

## מבנה settings.json

```
{
  "ot_config": {
    "weekly_cap": 42,
    "threshold_5day": 8.4,
    "threshold_6day": 8.0,
    "threshold_eve_rest": 7.0,
    "threshold_night": 7.0,
    "tier1_max_hours": 2,
    "industry_overrides": {
      "halls": { "threshold_night": 6 },
      "wood": { "threshold_5day": 8 }, "wood_large": { "threshold_5day": 8 },
      "agriculture": { "rest_regular_rate": 1.75, "friday_5day_rate": 1.5 },
      "gardening": { "rest_regular_rate": 1.75, "friday_5day_rate": 1.5 }
    },
    "youth": { "weekly_cap": 40, "threshold_5day": 8, "threshold_6day": 8, "threshold_eve_rest": 7, "threshold_night": 8 }
  },
  "full_time_hours_base": 182,
  "limitation_config": {
    "limitation_types": [
      { "id": "general", "name": "התיישנות כללית", "window_years": 7 },
      { "id": "vacation", "name": "התיישנות חופשה", "window_calc": "3_plus_current" }
    ],
    "freeze_periods": [
      { "id": "war_2023", "name": "הקפאת מלחמת התקומה", "start_date": "2023-10-07", "end_date": "2024-04-06", "days": 183 }
    ],
    "right_limitation_mapping": {
      "overtime": "general",
      "holidays": "general",
      "vacation": "vacation",
      "severance": "dynamic",
      "pension": "general",
      "recreation": "general",
      "training_fund": "general",
      "salary_completion": "general",
      "travel": "general",
      "meal_allowance": "general",
      "daily_meals": "general",
      "travel_time": "general",
      "shift_supplement": "general",
      "seniority_bonus": "general",
      "annual_grant": "general",
      "meal_money": "general",
      "family_allowance": "general"
    }
  }
}
```
