---
name: claims-wizard-spec
description: |
  Master specification and development instructions for the Claims Wizard (אשף התביעות).
  READ THIS SKILL FIRST before any work on the project. It defines the tech stack,
  project structure, coding conventions, testing policy, and development workflow.
  This skill does not replace module-specific skills — it complements them.
  ALWAYS read this skill at the start of any development session.
  This skill folder contains 3 documents — read ALL of them:
  1. SKILL.md (this file) — conventions, policies, skill list
  2. PIPELINE.md — full execution order
  3. ARCHITECTURE.md — system architecture description (see also architecture_v10.jsx for interactive diagram)
  For SSOT data structures, see docs/skills/ssot/SKILL.md
---

# אשף התביעות — מפרט פיתוח

> **חובה:** קרא סקיל זה במלואו לפני כל עבודה על הפרויקט.
> לא לכתוב קוד, לא ליצור קבצים, לא להתחיל משימה — לפני שקראת את הסקיל הרלוונטי.
> המפרט המלא מורכב מ-3 מסמכים — קרא את כולם:
> - `claims-wizard-spec/SKILL.md` ← אתה כאן
> - `claims-wizard-spec/PIPELINE.md` — סדר הרצה
> - `claims-wizard-spec/ARCHITECTURE.md` — ארכיטקטורה
> - מבנה נתונים: `ssot/SKILL.md`

## מטרה

מערכת לחישוב זכויות עובדים לפי דיני עבודה ישראליים. מקבלת פרטי העסקה, מחשבת זכויות (שעות נוספות, חגים, חופשה, פיצויים ועוד), מחילה התיישנות וניכויים, ומציגה סיכום תביעה.

מופצת כקובץ הפעלה יחיד ל-Windows (בלי התקנה, בלי אתר), עם עדכון אוטומטי מ-GitHub Releases. קהל היעד: משתמשים מבוגרים שאינם טכניים.

## מסמכי המפרט

```
claims-wizard-spec/
├── SKILL.md          ← אתה כאן. נהלים, מוסכמות, רשימת סקילים
├── PIPELINE.md       ← סדר הרצה מלא — מי קורא למי ובאיזה סדר
└── ARCHITECTURE.md   ← תיאור ארכיטקטורה — 5 פאזות, זרימת נתונים
```

**מבנה נתונים (SSOT):** מתועד בסקיל נפרד — `docs/skills/ssot/SKILL.md`. זהו מסמך הייחוס המרכזי לכל מבני הנתונים במערכת. **חובה** לקרוא אותו לפני כל עבודה שנוגעת במבנה נתונים.

---

## אזהרות קריטיות — קרא לפני הכל

1. **פרויקט חדש מאפס.** קיים ריפו קודם (claims-wizard). הפרויקט הנוכחי (claims-wizard-v2) הוא כתיבה מאפס. אסור להעתיק קוד מהגרסה הקודמת, אסור להתבסס על מבני נתונים שלה, ואסור להתייחס אליה כמקור. הסקילים הם המקור היחיד.
2. **לא ממציאים כללים משפטיים.** כל כלל, נוסחה, סף, או התנהגות ספציפית לזכות חייבים להיות מתועדים בסקיל. אם לא כתוב — שואלים את המשתמש. לא מנחשים.
3. **הסקיל הוא מקור האמת, לא הקוד ולא הבדיקות.** אם הקוד סותר את הסקיל — הקוד שגוי. אם בדיקה עוברת אבל הלוגיקה סותרת את הסקיל — הבדיקה שגויה.
4. **סתירה בין סקילים = עצירה.** אם שני סקילים אומרים דברים סותרים — לא לבחור צד. עוצרים ושואלים את המשתמש.
5. **לפני כל עבודה על מודול — קוראים את הסקיל שלו.** בלי יוצא מן הכלל.
6. **זכות בלי סקיל = זכות שלא מפתחים.** אם המשתמש מבקש לפתח זכות (חופשה, פיצויים, פנסיה, הבראה, נסיעות, השלמת שכר, או כל זכות אחרת) ואין לה סקיל מוגדר — יש לסרב ולבקש מהמשתמש להכין סקיל קודם. אין להמציא לוגיקה לזכות לא מתועדת בשום מצב.

---

## סטאק טכנולוגי

### בקאנד

```
שפה: Python 3.12+
מסגרת: FastAPI
ניהול תלויות: Poetry
מבנה: מודולרי — מודול אחד לכל סקיל
```

### פרונטאנד

```
שפה: TypeScript
מסגרת: React 19
בנייה: Vite
רכיבי UI: Ant Design 6 (תמיכת RTL מובנית מלאה)
```

### תמיכת RTL ועברית

הממשק כולו בעברית. Ant Design מספקת תמיכת RTL מובנית דרך ConfigProvider:

```tsx
import { ConfigProvider } from 'antd';
import heIL from 'antd/locale/he_IL';

<ConfigProvider direction="rtl" locale={heIL}>
  <App />
</ConfigProvider>
```

כללים נוספים:

- פונטים: שימוש בפונט שתומך עברית היטב (Heebo או Rubik מ-Google Fonts)
- מספרים ותאריכים: תמיד בכיוון LTR בתוך span עם `dir="ltr"` ו-`display: inline-block`
- DatePicker: פורמט DD.MM.YYYY דרך הגדרת format בקומפוננטה
- Table: יישור טקסט לימין, מספרים לשמאל (דרך align בהגדרת עמודה)
- CSS מותאם אישית: מינימלי. להעדיף את רכיבי Ant Design כמו שהם

---

## מבנה הפרויקט

```
claims-wizard-v2/
├── backend/
│   ├── pyproject.toml
│   ├── settings.json                    # הגדרות (OT, התיישנות, היקף משרה)
│   ├── data/                            # נתונים סטטיים
│   │   ├── shabbat_times/               # CSV למחוז (jerusalem.csv, tel_aviv.csv...)
│   │   ├── holiday_dates.csv            # חגים עברי → לועזי
│   │   ├── minimum_wage.csv             # שכר מינימום היסטורי
│   │   ├── holiday_times/               # כניסת חג ויציאתו לפי מחוז
│   │   ├── recreation_day_value.csv     # ערך יום הבראה
│   │   ├── recreation_days.csv          # ימי הבראה לפי ותק וענף
│   │   ├── meal_allowance/              # תעריף אש"ל ללילה
│   │   └── travel_allowance/            # דמי נסיעות
│   ├── app/
│   │   ├── main.py                      # FastAPI app + endpoints
│   │   ├── pipeline.py                  # המתזמר — run_full_pipeline
│   │   ├── ssot.py                      # מבנה נתונים SSOT
│   │   ├── errors.py                    # PipelineError, מבנה שגיאות
│   │   ├── request_validation.py        # בדיקת קלט לפני החישוב (שגיאות בעברית)
│   │   ├── cases.py                     # שמירה/טעינה/חיפוש של קבצי .case, מיזוג כפולים
│   │   ├── case_transfer.py             # שליחה וקליטה של תיקים (.ashaf)
│   │   ├── updates.py                   # בדיקת גרסה חדשה והחלפת קובץ ההפעלה
│   │   ├── preferences.py               # הגדרות התוכנה (preferences.json)
│   │   ├── reference.py                 # נתוני יסוד לתצוגה (GET /reference)
│   │   ├── winpaths.py                  # נתיבי Windows (שולחן עבודה, תיקיית התיקים)
│   │   ├── modules/
│   │   │   ├── pattern_translator.py    # ⓪ מתרגם הדפוסים
│   │   │   ├── weaver/                  # ① מארג
│   │   │   │   ├── orchestrator.py
│   │   │   │   ├── validator.py
│   │   │   │   ├── sweep.py
│   │   │   │   ├── daily_records.py
│   │   │   │   └── gaps.py
│   │   │   ├── overtime/                # ② OT stages 1–7 + stage 8
│   │   │   │   ├── stage1_assembly.py
│   │   │   │   ├── stage2_assignment.py
│   │   │   │   ├── stage3_week_classification.py
│   │   │   │   ├── stage3_5_day_segments.py
│   │   │   │   ├── stage4_threshold.py
│   │   │   │   ├── stage5_daily_ot.py
│   │   │   │   ├── stage6_weekly_ot.py
│   │   │   │   ├── stage7_rest_window.py
│   │   │   │   └── stage8_pricing.py
│   │   │   ├── aggregator.py            # ③ אגרגציה
│   │   │   ├── salary_conversion.py     # ④ המרת שכר
│   │   │   ├── job_scope.py             # ⑤ב היקף משרה
│   │   │   ├── seniority.py             # ⑤א ותק ענפי
│   │   │   ├── holidays.py              # דמי חגים
│   │   │   ├── vacation.py, recreation.py, severance.py, pension.py,
│   │   │   ├── training_fund.py, travel.py, meal_allowance.py, salary_completion.py
│   │   │   ├── limitation.py            # ① התיישנות
│   │   │   ├── deductions.py            # ② ניכויים
│   │   │   └── summary.py              # ③ סיכום תביעה
│   │   └── utils/
│   │       ├── static_data.py           # טעינת CSV סטטיים
│   │       ├── pmr_weights.py           # משקל חלק-חודש (חודש מפוצל)
│   │       └── snapshots.py             # תצוגת יום/שבוע/חודש בעורך הדפוסים
│   └── tests/
│       ├── test_pattern_translator.py
│       ├── test_weaver/
│       ├── test_overtime/
│       ├── test_aggregator.py
│       ├── test_salary_conversion.py
│       ├── test_job_scope.py
│       ├── test_seniority.py
│       ├── test_holidays.py
│       ├── test_limitation.py
│       ├── test_deductions.py
│       ├── test_summary.py
│       ├── test_golden_rules.py         # בדיקות זהב מול "הכללים המשפטיים"
│       ├── test_<זכות>.py               # בדיקה לכל זכות
│       └── test_pipeline.py             # אינטגרציה — קלט → SSOT מלא
├── frontend/
│   ├── package.json
│   ├── src/
│   │   ├── main.tsx                     # נקודת כניסה
│   │   ├── App.tsx                      # מעטפת: state, ניווט מסכים, טאבים, הרכבת הטופס
│   │   ├── ResultsView.tsx              # מעטפת מסך התוצאות: הרכבת הכרטיסים
│   │   ├── types.ts                     # טיפוסי הקלט (SSOTInput) — תואמים ל-SSOT
│   │   ├── app/                         # כל מה שהטופס צריך
│   │   │   ├── sections/                # סקשן אחד לכל פאנל בטופס (XxxSection.tsx)
│   │   │   ├── use*Handlers.ts          # קבוצות handlers לפי נושא (דפוסים, לינה, רשימות…)
│   │   │   ├── useCalculation.ts        # שליחה לחישוב
│   │   │   ├── AppChrome.tsx, StatusBar.tsx
│   │   │   ├── helpers.ts, constants.ts, theme.ts, types.ts
│   │   │   └── exampleCases.ts          # תיקי דוגמה לטאב "קובץ נתונים"
│   │   ├── results/                     # כל מה שמסך התוצאות צריך
│   │   │   ├── rights/                  # קובץ אחד לכל זכות (XxxBreakdown.tsx)
│   │   │   ├── overtime/                # תצוגת שעות נוספות + עזרים
│   │   │   ├── SummaryCard, RightsTable, SalaryBreakdown, LimitationTimeline…
│   │   │   ├── AlternativeResults, AlternativeHeader  # סרגל "תחשיב חלופי" ודף התוצאות החלופי
│   │   │   ├── rightsOrder.ts           # סדר הזכויות = סדר כתב התביעה (עותק של backend/app/rights_order.py)
│   │   │   ├── ClaimExportButton, claimWarnings.ts  # הפקת כתב תביעה + אזהרות לפני הפקה
│   │   │   ├── types.ts                 # טיפוסי התוצאה כפי שמגיעים מה-SSOT
│   │   │   └── format.ts                # עיצוב סכומים/תאריכים/תרגומים משותפים
│   │   ├── components/                  # רכיבים כלליים לשימוש חוזר (DateInput, WeekPanel, Help…)
│   │   ├── hooks/                       # hooks כלליים (autosave, undo/redo, התקדמות טופס)
│   │   ├── guide/                       # המדריך: פרקים ב-chapters/, כל "?" ב-helpTexts.tsx מקושר לנושא (guide)
│   │   └── utils/
│   └── ...
├── docs/
│   ├── skills/                          # המפרט — מקור האמת
│   └── releases/                        # הערות גרסה (vX.Y.Z.md) והוראות הוצאת גרסה
├── .github/workflows/release.yml        # בניית ClaimsWizard.exe ופרסום ב-Releases עם תג vX.Y.Z
├── build_exe.bat                        # בנייה מקומית של קובץ ההפעלה
└── run_dev.bat                          # הרצה בפיתוח
```

---

## מוסכמות קוד

### שפה

```
קוד (משתנים, פונקציות, מחלקות, הערות): אנגלית בלבד
ממשק משתמש (תוויות, הודעות, טולטיפים): עברית בלבד
מסמכים ותיעוד: עברית
סקילים: עברית + קוד מדומה באנגלית (כמו הסקילים הקיימים)
```

### תאריכים

```
תצוגה למשתמש: DD.MM.YYYY (למשל 23.02.2026)
אחסון פנימי: date object של Python (datetime.date)
סריאליזציה (JSON / קובץ .case): ISO 8601 — YYYY-MM-DD
קלט מהמשתמש: DD.MM.YYYY (הפרונט ממיר)
```

### מספרים

```
שעות: עשרוני, בלי עיגול בשום שלב ביניים
כסף: עשרוני, עיגול לאגורה (2 ספרות) רק בתצוגה סופית
אחוזים: עשרוני (0.85, לא 85%)
```

### פונקציות

```
כל מודול חושף פונקציה ראשית אחת (run, compute, translate...)
הפונקציה מקבלת את כל הקלט כפרמטרים — לא ניגשת ל-SSOT ישירות
הפונקציה מחזירה אובייקט תוצאה — לא כותבת ל-SSOT ישירות
רק המתזמר (pipeline.py) קורא וכותב ל-SSOT
```

### טיפול בשגיאות

```
שגיאת ולידציה (קלט לא תקין): מוחזרת כרשימת שגיאות, לא exception
שגיאה פנימית (באג): exception רגיל של Python
המתזמר עוטף הכל ומחזיר PipelineResult עם success/errors

מבנה שגיאה:
  PipelineError {
    phase: string        // "weaver", "ot_pipeline", "salary_conversion"...
    module: string       // שם הקובץ
    errors: [{
      type: string       // "uncovered_range", "invalid_range"...
      message: string    // הודעה בעברית ל-UI
      details: object    // פרטים טכניים
    }]
  }
```

### פרונטאנד — מבנה וגודל קבצים

```
גודל: אף קובץ לא עובר ~600 שורות. מתקרבים לגבול → מפצלים לפני שמוסיפים.
App.tsx ו-ResultsView.tsx הם מעטפות בלבד: state, הרכבה וניווט. לא מוסיפים בהם JSX של סקשן או זכות.

איפה שמים קוד חדש:
  סקשן/פאנל חדש בטופס      → app/sections/XxxSection.tsx, ומוסיפים פריט ל-Collapse ב-App.tsx
  handlers חדשים לטופס      → קובץ use*Handlers.ts המתאים בנושא, או חדש ב-app/
  זכות חדשה במסך התוצאות    → results/rights/XxxBreakdown.tsx, ומרכיבים אותה ב-ResultsView.tsx
  טיפוס תוצאה חדש           → results/types.ts
  עזר עיצוב משותף לתוצאות   → results/format.ts (עזר של רכיב אחד נשאר בקובץ שלו)
  רכיב שמשמש כמה מסכים      → components/
  חיפוש בתוכנה (Ctrl+F)     → search/: מילים נרדפות ב-synonyms.ts; שדה חדש עם "?" → FIELD_SECTION ב-staticIndex.ts (בדיקה נכשלת אם חסר)
  hook כללי                 → hooks/

כללים:
  רכיבים מוגדרים ברמת המודול, לעולם לא בתוך גוף של רכיב אחר (אחרת הם נבנים מחדש בכל רינדור ושדות מאבדים פוקוס).
  state של הטופס נשאר ב-App. הסקשנים מקבלים props בלבד (Pick<EditorSectionProps, …>) ולא מחזיקים state משלהם.
  ייבוא טיפוסים: import type.
  לפני קומיט: npm run build ו-npx eslint src — בלי שגיאות חדשות.
```

---

## מדיניות בדיקות

### עקרון: מעט בדיקות ממוקדות, לא הרבה בדיקות גנריות

בדיקות רבות מדי שנכתבות אוטומטית מובילות לאישור לוגיקה שגויה. הגישה:

### מה חובה לכל מודול

1. **בדיקות מקרי קצה מהסקיל.** כל סקיל מפרט מקרי קצה — לכל אחד בדיקה.
2. **בדיקות אנטי-פטרנים.** כל סקיל מפרט "מה לא לעשות" — בדיקה שמוודאת שזה לא קורה.
3. **בדיקת מסלול רגיל אחת.** קלט פשוט ותקין → תוצאה צפויה.
4. **בדיקת אינטגרציה אחת.** קלט שעובר דרך כל הצינור עד הסוף.

### מה אסור

1. **לא ממציאים מקרי בדיקה.** מקרי הבדיקה באים מהסקיל, מקבצי TEST_FIXTURES (אם קיימים), או מהמשתמש. לא מקלוד קוד.
2. **לא כותבים בדיקות שמאשרות ניחוש.** אם לא ברור מה התוצאה הנכונה — שואלים, לא מנחשים ובודקים שהניחוש עובד.
3. **לא כותבים בדיקות כפולות.** שתי בדיקות שבודקות את אותו דבר בשמות שונים = בזבוז.

### קבצי TEST_FIXTURES

הסקילים הבאים כוללים קבצי בדיקה מוכנים:
- overtime-calculation: OVERTIME_TEST_FIXTURES.md
- salary-conversion: SALARY_CONVERSION_TEST_FIXTURES.md
- seniority: SENIORITY_TEST_FIXTURES.md
- job-scope: JOB_SCOPE_TEST_FIXTURES.md
- limitation: LIMITATION_TEST_FIXTURES.md
- employer-deductions: EMPLOYER_DEDUCTIONS_TEST_FIXTURES.md

**חובה** להשתמש בהם. הם כתובים ע"י בעל הדומיין ומשקפים את הדין הנכון.

### סדר: קוד → בדיקות → אור ירוק → מודול הבא

לא ממשיכים למודול הבא אם הנוכחי לא עובר את כל הבדיקות.

---

## גיט

### ריפו

```
https://github.com/eilonmrubin-bit/claims-wizard-v2
```

### ענפים ו-PR

כל עבודה בענף נפרד ו-PR ל-main. כמה שרשורים עובדים במקביל: ממזגים את main העדכני לפני פתיחת PR ולפני מיזוג.
שינוי מהותי בחישוב — רק אחרי אישור מפורש של המשתמש.

### הודעות קומיט

קצרות וברורות בעברית. פורמט:

```
[מודול] מה נעשה

דוגמאות:
[מארג] ולידציה חוצת צירים
[OT] שלב 6 — OT שבועי
[אגרגטור] קיבוץ תקופה × חודש
[תשתית] מבנה SSOT + טעינת CSV
[בדיקות] מארג — מקרי קצה
[תיקון] המרת שכר — חלוקה באפס בחודש ריק
```

### תדירות קומיטים

קומיט אחרי כל יחידת עבודה שעובדת — מודול שלם, תיקון באג, סט בדיקות. לא קומיט על קוד שבור.

### קובץ .gitignore

```
__pycache__/
*.pyc
.venv/
node_modules/
dist/
.env
*.case
```

---

## גרסאות

### פורמט

```
vX.Y.Z

X = גרסה ראשית — שינוי שובר (מבנה SSOT השתנה, פורמט קובץ case השתנה)
Y = גרסת משנה — זכות חדשה, מודול חדש, פיצ'ר משמעותי
Z = תיקון — באג, שיפור ביצועים, תיקון תצוגה
```

### מתי מעדכנים

```
X עולה כש:
  מבנה SSOT השתנה באופן שלא תואם לאחור
  פורמט קובץ .case השתנה
  (מאפס Y ו-Z)

Y עולה כש:
  זכות חדשה נוספה (למשל חופשה, פיצויים)
  מודול חדש נוסף
  פיצ'ר משמעותי (למשל ייצוא PDF)
  (מאפס Z)

Z עולה כש:
  תיקון באג
  שיפור ביצועים
  שינוי תצוגה
  תיקון בדיקות
```

### איפה מצוין

```
backend/app/__init__.py: __version__ — מספר הגרסה היחיד של התוכנה
  (משוכפל ב-backend/pyproject.toml וב-frontend/package.json)
קובץ .case: version field = גרסת התוכנה ששמרה את הקובץ (לבדיקת תאימות בטעינה)
  קבצים ישנים מלפני איחוד הגרסאות נושאים "1.0" — נחשבים גרסה 0.8.0
X = 0 → בטא. התצוגה בהגדרות: "0.10.0 (בטא)"
```

### פרסום ועדכון

```
כל גרסה מתפרסמת כ-GitHub Release (תג vX.Y.Z) עם ClaimsWizard.exe מצורף.
הבנייה והפרסום אוטומטיים: .github/workflows/release.yml (פירוט: docs/releases/README.md).
התוכנה בודקת בכל פתיחה אם יש גרסה חדשה יותר ומציעה "עדכן עכשיו".
בלי אינטרנט — לא מוצג דבר. התיקים לא נוגעים בעדכון.
```

### גרסה התחלתית

```
v0.1.0 — תשתית + מארג
v0.2.0 — OT stages 1–7
v0.3.0 — אגרגטור + המרת שכר + היקף משרה + ותק
v0.4.0 — OT stage 8 + חגים (פאזה 2 ראשונית)
v0.5.0 — התיישנות + ניכויים + סיכום (פאזה 3)
v0.6.0 — פרונטאנד
v1.0.0 — גרסה ראשונה שלמה עם כל הזכויות המוגדרות
```

---

## ממשק בקאנד–פרונט

### נקודת קצה ראשית

```
POST /calculate
  גוף הבקשה: SSOT.input (כל הקלט)
  תשובה: SSOT מלא (קלט + תוצאות), בלי daily_records — שדה פנימי של החישוב
         (ממנו נבנות המשמרות; התוצאות, הייצוא והתיק השמור לא קוראים אותו).
         החלטת המשתמש 10.12.2026: מקטין את התשובה ואת קובץ התיק בכרבע.
  שגיאה: PipelineError עם רשימת שגיאות בעברית
```

### נקודות קצה נוספות

```
POST /snapshot/day|week|month   — כלי מפתחים (הממשק לא משתמש בו); מתוצאות /calculate אין רשומה יומית
GET  /reference                 — נתוני יסוד לעמוד "מדריך"
GET|PUT /preferences, POST /preferences/reset, GET /preferences/info,
POST /preferences/open-cases-folder — הגדרות התוכנה
POST /cases/save, /cases/load; GET /cases/list, /cases/search; DELETE /cases/{id}
POST /cases/{id}/share          — שמירת .ashaf על שולחן העבודה
POST /cases/import, /cases/stage-import — קליטת תיק (כולל לחיצה כפולה וגרירה)
POST /export/excel              — נספח חישובים (החישוב הרגיל בלבד)
POST /export/excel/detailed     — פירוט חישובים לתצהיר (החישוב הרגיל בלבד)
POST /export/excel/alternatives — תחשיב חלופי (רק SSOT שחושב עם alternative)
POST /export/claim              — כתב תביעה (החישוב הרגיל בלבד)
GET  /export/saved, POST /export/show — קבצים שכבר הופקו, "הצג בתיקייה"
GET  /update/check, POST /update/apply — עדכון התוכנה
GET  /health
```

---

## קובץ תיק (.case)

### פורמט

קובץ JSON עם סיומת .case. מכיל שני חלקים:

```json
{
  "version": "0.3.0",
  "last_modified_by": "חנוך",
  "last_modified_at": "2026-02-23T18:30:00",
  "input": { ... },
  "cache": {
    "input_hash": "sha256...",
    "ssot": { ... }
  }
}
```

### לוגיקה

```
שמירה:
  1. מחשב hash של input
  2. שומר input + cache (תוצאות + hash)

טעינה:
  1. קורא את הקובץ
  2. מחשב hash של input
  3. אם תואם ל-cache.input_hash → מציג תוצאות מיד (בלי חישוב)
  4. אם לא תואם → מריץ צינור מחדש

בדיקת גרסה:
  1. בודק version בקובץ מול version של המערכת
  2. אם הקובץ מגרסה חדשה יותר → לא נפתח, הודעה "עדכנו את התוכנה"
  3. אם X שונה → הקובץ לא תואם, מציג אזהרה
  4. אם רק Y/Z שונים → טוען רגיל. התוצאות השמורות מוצגות כמו שהן אם החישוב עצמו
     לא השתנה מאז שנשמרו (טביעת חישוב, ראו להלן); אחרת מריץ חישוב מחדש.

טביעת חישוב (cache.calc_fingerprint):
  - hash של כל מה שיכול לשנות תוצאה לאותו קלט: קוד החישוב ב-backend/app (בלי קבצי לקוחות,
    שיתוף, תיקים, העדפות, עדכונים וייצוא Word/Excel), הנתונים הסטטיים, settings.json,
    וקבצי הפרונטאנד שבונים את בקשת החישוב (calcRequest.ts, helpers.ts). ראו app/calc_fingerprint.py.
  - נכתבת עם כל שמירה של תוצאות עדכניות. עדכון גרסה שלא נגע בחישוב לא מחשב מחדש.
  - בקובץ ההפעלה (EXE) היא מחושבת בזמן הבנייה (scripts/write_calc_fingerprint.py, ב-build_exe.bat
    וב-release.yml). אם חסרה (קובץ ישן או בנייה בלעדיה) → לפי מספר הגרסה כמו קודם.

גודל הקובץ:
  - JSON דחוס (בלי הזחות). התוצאות הן רוב הקובץ (תיק של 15 שנה ≈ 8MB).
  - תוצאות שאינן תואמות עוד לנתונים (נערכו אחרי החישוב) לא נכתבות שוב:
    נשמר רק סימון {"input_hash": "stale", "computed_at": ...} בלי ssot,
    כדי שבפתיחה תוצג ההודעה שהתוצאות אינן עדכניות.

אינדקס תיקים (data/cases/.index.json):
  - תקציר לכל תיק: שמות, תאריכים, has_results, hash של ה-input.
  - רשומה תקפה רק כל עוד גודל הקובץ וזמן השינוי שלו לא השתנו; אחרת הקובץ נקרא מחדש.
  - רשימת התיקים, החיפוש, בדיקת הכפולים והקליטה משתמשים בו, ולא קוראים קבצים שלמים.
  - מחיקת האינדקס תקינה תמיד: הוא נבנה מחדש.
```

### העברת תיקים בין מחשבים

```
שליחה: כפתור "שלח" בתיקים השמורים שומר את התיק כקובץ .ashaf על שולחן העבודה,
  בשם קריא (שם התיק, או "עובד נגד נתבע"), ופותח את התיקייה כשהקובץ מסומן.
  תוכן הקובץ = קובץ .case + case_id, בלי התוצאות (הן כבדות). לתיק שהיו לו תוצאות נשמר
  רק הסימון "stale", ולכן אצל המקבל התיק מחושב מחדש בפתיחה.
קליטה: לחיצה כפולה על קובץ .ashaf (סוג הקובץ נרשם למשתמש בכל הפעלה), כפתור
  "פתיחת תיק מקובץ", או גרירת הקובץ לחלון.
  - תיק זהה לחלוטין לתיק קיים → לא נוצר עותק, התיק הקיים נפתח
  - אותו תיק (אותו case_id) עם נתונים אחרים → שאלה: להחליף את הקיים / לשמור את שניהם
    (העותק נשמר בשם "<שם> (עותק)")
  - אחרת → נשמר כתיק חדש
קליטה מכלי חיצוני (בוט ווטסאפ): הכלי מייצר קובץ .ashaf רגיל, ויכול לצרף ל-input
  את השדה האופציונלי intake (ssot/SKILL.md). השדה נשמר כפי שהוא, מוצג בלשונית
  "קליטה" של העורך, ואינו משפיע על הטופס או על החישוב.
קליטת שאלון הקליטה (intake-questionnaire/SKILL.md): טקסט עם השורה "#שאלון:<JSON ב-base64url>"
  (קובץ בתיקיית השאלונים, קובץ .txt או הדבקה) הופך ללקוח חדש דרך אותה קליטה בדיוק.
  "שאלונים חדשים" ברשימת הלקוחות = השאלונים בתיקיית הדרייב המסונכרנת שעוד אין להם לקוח.
```

### תיקים כפולים

```
"זהים לחלוטין" = input זהה (אותו hash). זמני שמירה וגרסה לא נלקחים בחשבון.
בכל הפעלה: מכל קבוצת תיקים זהים נשאר זה שנשמר אחרון.
השאר מועברים (לא נמחקים) לתת-תיקייה "כפולים שהוסרו" בתיקיית התיקים.
```

### לקוחות ותיקים (משתמש, 11.12.2026)

```
קובץ .case = לקוח (עובד אחד: קלט, חישוב, כתב תביעה משלו). בממשק: "לקוח".
תיק = קבוצה של לקוחות, למשל אחים שעבדו אצל אותו מעסיק. נשמר בקובץ אחד ליד הלקוחות:
  matters.json: {"format": 1, "matters": [{"id", "name", "client_ids": [...], "created_at"}]}
  קובצי הלקוחות לא נכתבים מחדש כשמשייכים לתיק (התוצאות השמורות נשארות תקפות).
לקוח בתיק אחד לכל היותר. לקוח בלי תיק מוצג לבד (כל הלקוחות שנשמרו לפני כן).
פירוק תיק / הוצאה מתיק לא מוחקים לקוח. מחיקת לקוח מוציאה אותו מהתיק.
לקוח חדש בתיק: מקבל מהלקוח האחרון בתיק את הנתבעים (defendant_details, additional_defendants,
  claim_document.defendant_gender), industry, district, rest_day. נכנס לתיק בשמירה הראשונה.
שליחת לקוח (.ashaf) שולחת לקוח אחד בלי השיוך לתיק.
כתב תביעה: אחד לכל לקוח. כתב תביעה משותף לכמה תובעים: בהמשך.
API: GET/POST /matters, PUT/DELETE /matters/{id}, POST /matters/{id}/clients/{case_id},
  DELETE /matters/clients/{case_id}, GET /matters/{id}/new-client, /cases/save עם matter_id.
```

### עבודה משותפת ברשת (משתמש, 21.12.2026)

```
תיקיית הלקוחות נבחרת בכל מחשב לחוד (app/case_folder.py), ונשמרת ב-
  %LOCALAPPDATA%\ClaimsWizard\cases_folder.json: {"path": "<נתיב>" | null}.
  null = התיקייה של המחשב הזה (Documents\אשף התביעות\תיקים). אחרת: תיקייה משותפת ברשת
  המשרד (‎\\מחשב\שיתוף\...‎). בלי ענן. בהגדרות › לקוחות › תיקיית הלקוחות › שינוי.
בחירת תיקייה: חייבת להיות קיימת וניתנת לכתיבה; תת-תיקייה אחרונה שחסרה נוצרת.
  "להעתיק לשם את הלקוחות": מעתיק *.case שאין ביעד (לעולם לא דורס ולא מוחק), וממזג
  את matters.json (תיק שאין ביעד נוסף; תיק קיים מקבל את הלקוחות שחסרים בו).
תיקייה משותפת שלא זמינה (המחשב הראשי כבוי): לא שומרים במקום אחר (פיצול לקוחות).
  שמירה/טעינה מחזירות הודעה, רשימה וכל פעולה אחרת → 503 עם הודעה למשתמש.
נעילת עריכה (app/case_locks.py): לקוח פתוח = קובץ ‎.locks/<case_id>.json‎ בתיקייה
  {session, computer, since}. החלון מחדש אותו כל דקה; נעילה שלא חודשה 3 דקות פגה.
  פתיחת לקוח נעול במחשב אחר → לצפייה בלבד (read_only בתשובת /cases/load), שורת המצב
  אומרת זאת, ושום דבר לא נשמר. פתיחת לקוח אחר / סגירה / סגירת החלון משחררות.
שמירה מוגנת (/cases/save): נדחית (conflict) כשמחשב אחר מחזיק בנעילה, או כשמחשב אחר
  שמר אחרי base_modified (זמן השמירה שהחלון מכיר). החלון עובר אז לצפייה בלבד.
בקובץ הלקוח: last_modified_by = שם המחשב, saved_by_session = התוכנה שרצה ושמרה.
קבצים זמניים בשמות ייחודיים לכל מחשב (שני מחשבים לא כותבים לאותו קובץ זמני).
API: GET/POST /cases/folder, POST /cases/{id}/lock, POST /cases/{id}/unlock.
```

---

## סדר פיתוח מומלץ

### שלב 1: תשתית

```
1. מבנה SSOT (ssot.py + types)
2. טעינת נתונים סטטיים (CSV)
3. מתזמר ריק (pipeline.py — שלד בלבד)
4. טיפול בשגיאות (errors.py)
```

### שלב 2: פאזה 1 — צינור עיבוד

```
1. מתרגם הדפוסים (⓪)
2. מארג (①) — הכי קריטי, הכל תלוי בו
3. OT stages 1–7 (②) — הכי מורכב
4. ותק ענפי (⑤א) — פשוט, מקבילי
5. אגרגטור (③) — פשוט, תלוי ב-②
6. המרת שכר (④) — תלוי ב-③
7. היקף משרה (⑤ב) — פשוט, תלוי ב-③
```

### שלב 3: פאזה 2 — זכויות

```
1. שעות נוספות stage 8 (תמחור)
2. דמי חגים
3. (זכויות נוספות — רק אחרי שהמשתמש מכין סקיל לכל אחת)
```

### שלב 4: פאזה 3 — פוסט-פרוססינג

```
1. התיישנות
2. ניכויים
3. סיכום תביעה
```

### שלב 5: פאזה 4 + פרונט

```
1. פורמטר Duration
2. פרונטאנד — טפסי קלט
3. פרונטאנד — תצוגת תוצאות
4. ייצוא: Excel (נספח חישובים, פירוט לתצהיר, תחשיב חלופי) ו-Word (כתב תביעה) — קיים; PDF — עתידי.
   פירוט: ARCHITECTURE.md, "ייצוא — מבנה וכללים"
```

---

## רשימת סקילים

כל סקיל נמצא ב-`docs/skills/{name}/SKILL.md`

| מודול | סקיל | סטטוס |
|-------|-------|--------|
| SSOT (מבנה נתונים) | ssot | מוגדר — **מסמך ייחוס מרכזי** |
| מתרגם הדפוסים | pattern-translator | מוגדר |
| מארג | weaver | מוגדר |
| OT (שעות נוספות) | overtime-calculation | מוגדר |
| אגרגטור | aggregator | מוגדר |
| המרת שכר | salary-conversion | מוגדר |
| גילום נטו לברוטו | net-to-gross | מוגדר |
| היקף משרה | job-scope | מוגדר |
| ותק ענפי | seniority | מוגדר |
| דמי חגים | holidays | מוגדר |
| התיישנות | limitation | מוגדר |
| ניכויים | employer-deductions | מוגדר |
| חופשה | vacation | מוגדר |
| פיצויי פיטורין | severance | מוגדר |
| פנסיה | pension | מוגדר |
| הבראה | recreation | מוגדר |
| קרן השתלמות | training-fund | מוגדר |
| דמי נסיעות | travel | מוגדר |
| אש"ל | meal-allowance | מוגדר |
| השלמת שכר | salary-completion | מוגדר (08.12.2026) |
| תוספת ותק לפי צו ענפי | seniority-bonus | מוגדר (11.12.2026, ניקיון) |
| שכר תעריפי בבנייה | construction-tariff | מוגדר (11.12.2026) |
| שכר מינימום ענפי בניקיון | cleaning-minimum-wage | מוגדר (12.12.2026) |
| תוספות ענפיות (מענק, כלכלה, משפחה) | industry-bonuses | מוגדר |
| מקורות משפטיים (תוצאות + מסגרת נורמטיבית) | legal-sources | מוגדר |
| נתונים סטטיים | static-data | מוגדר |

**זכות שמסומנת "טרם הוגדר" — אסור לפתח אותה. יש לבקש מהמשתמש להכין סקיל.**
