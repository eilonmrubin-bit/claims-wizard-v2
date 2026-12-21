# Claims Wizard v2 — הוראות לקלוד קוד

## כללים מוחלטים

1. **קרא את הסקיל לפני כל עבודה על מודול.** הסקילים נמצאים ב-`docs/skills/`. לפני שאתה נוגע במודול — קרא את הסקיל שלו במלואו.
2. **לא להמציא כללים משפטיים.** אם לא כתוב בסקיל — תשאל.
3. **הסקיל הוא מקור האמת.** אם הקוד סותר את הסקיל — הקוד שגוי.
4. **סתירה בין סקילים = עצירה.** לא לבחור צד. לשאול.
5. **קוד באנגלית, UI בעברית, תיעוד בעברית.**
6. **תאריכים פנימיים: `datetime.date`. תצוגה: DD.MM.YYYY. סריאליזציה: ISO 8601.**
7. **מספרים: לא לעגל בשום שלב ביניים.** עיגול לאגורה רק בתצוגה סופית.
8. **כל מודול = פונקציה ראשית אחת.** מקבלת קלט, מחזירה תוצאה. לא ניגשת ל-SSOT ישירות.
9. **רק `pipeline.py` קורא וכותב ל-SSOT.**
10. **אסור להעתיק קוד מ-claims-wizard (v1).** כתיבה מאפס בלבד.

## מקור סקילים יחיד

**הסקילים נמצאים אך ורק ב-`docs/skills/` בריפו.**
- אין לקרוא סקילים מ-`~/.claude/skills/` — תיקייה זו לא בשימוש.
- אין מקור אחר לסקילים. אם סקיל לא קיים ב-`docs/skills/` — הוא לא קיים.
- כל עדכון סקיל נעשה ב-`docs/skills/` ומתקמט לריפו.

## אכיפת סקילים — תהליך עבודה חובה

### לפני כל שינוי בקוד:

1. **קרא את הסקיל הרלוונטי** (SKILL.md מלא, לא רק חלקים).
2. **קרא את סקיל SSOT** (`docs/skills/ssot/SKILL.md`) אם העבודה נוגעת במבנה נתונים.
3. **ציין בפלט** אילו סקילים קראת.

### אימות מול הסקיל — חובה לפני קומיט:

1. **כל שדה שהסקיל SSOT מגדיר — חייב להיות ממומש בקוד.** אם הסקיל אומר ש-X מכיל שדה Y, ודא שה-dataclass כולל את Y ושמישהו כותב אליו.
2. **כל זכות חייבת לעבור את אותו טיפול.** אם overtime מסונן בהתיישנות, גם holidays חייב להיות מסונן. אם שדה ממולא ל-overtime, הוא חייב להיות ממולא גם לשאר הזכויות. אין "העתקה חלקית".
3. **השווה את ה-dataclass ל-SSOT.** לפני קומיט, ודא שכל שדה בסקיל SSOT (שכבות 1–7) קיים ב-`ssot.py` ונכתב ע"י מודול כלשהו.

### מה לעשות כשמשהו חסר:

- שדה בסקיל שלא ב-dataclass → **הוסף לdataclass**.
- שדה ב-dataclass שלא בסקיל → **שאל את המשתמש** (אולי הסקיל מיושן, אולי השדה מיותר).
- לוגיקה שהסקיל מגדיר ולא מיושמת בקוד → **יישם אותה**.

## סקילים זמינים

| מודול | קובץ סקיל |
|---|---|
| SSOT (מבנה נתונים) | `docs/skills/ssot/SKILL.md` |
| מפרט כללי | `docs/skills/claims-wizard-spec/SKILL.md` + `PIPELINE.md` + `ARCHITECTURE.md` |
| מתרגם הדפוסים | `docs/skills/pattern-translator/SKILL.md` |
| מארג | `docs/skills/weaver/SKILL.md` |
| שעות נוספות | `docs/skills/overtime-calculation/SKILL.md` |
| אגרגטור | `docs/skills/aggregator/SKILL.md` |
| המרת שכר | `docs/skills/salary-conversion/SKILL.md` |
| גילום נטו לברוטו | `docs/skills/net-to-gross/SKILL.md` |
| היקף משרה | `docs/skills/job-scope/SKILL.md` |
| ותק ענפי | `docs/skills/seniority/SKILL.md` |
| תוספת ותק לפי צו ענפי | `docs/skills/seniority-bonus/SKILL.md` |
| תוספות ענפיות (מענק שנתי, דמי כלכלה, תוספת משפחה) | `docs/skills/industry-bonuses/SKILL.md` |
| שכר תעריפי בבנייה | `docs/skills/construction-tariff/SKILL.md` |
| שכר מינימום ענפי בניקיון | `docs/skills/cleaning-minimum-wage/SKILL.md` |
| דמי חגים | `docs/skills/holidays/SKILL.md` |
| התיישנות | `docs/skills/limitation/SKILL.md` |
| ניכויים | `docs/skills/employer-deductions/SKILL.md` |
| השלמת שכר | `docs/skills/salary-completion/SKILL.md` |
| נתונים סטטיים | `docs/skills/static-data/SKILL.md` |
| חופשה שנתית | `docs/skills/vacation/SKILL.md` |
| פיצויי פיטורים | `docs/skills/severance/SKILL.md` |
| פנסיה | `docs/skills/pension/SKILL.md` |
| דמי הבראה | `docs/skills/recreation/SKILL.md` |
| קרן השתלמות | `docs/skills/training-fund/SKILL.md` |
| דמי נסיעות | `docs/skills/travel/SKILL.md` |
| אש"ל (לינה) | `docs/skills/meal-allowance/SKILL.md` |
| מקורות משפטיים בתוצאות | `docs/skills/legal-sources/SKILL.md` |
| שער הכלים: הגדרות משותפות, מאגר וחיפוש, מדף כלים | `docs/skills/hub/SKILL.md` |
| שאלון קליטה (דף השאלון, שמירה בדרייב, קליטה לאשף) | `docs/skills/intake-questionnaire/SKILL.md` |
| כתב התביעה: עיצוב, מספור, הפניות ונוסח לפי התיק | `docs/skills/claim-export/SKILL.md` |
| שכבת ההצגה (שכבה 8): שורות, סה"כ ועובדות לכתב התביעה, לאקסל ולמסך | `docs/skills/presentation/SKILL.md` |

## פרונטאנד

- **אף קובץ לא עובר ~600 שורות.** `App.tsx` ו-`ResultsView.tsx` הם מעטפות בלבד.
- סקשן חדש בטופס → `frontend/src/app/sections/`. זכות חדשה בתוצאות → `frontend/src/results/rights/`.
- הפירוט המלא: "פרונטאנד — מבנה וגודל קבצים" ב-`docs/skills/claims-wizard-spec/SKILL.md`.

## תיעוד למשתמש — חובה עם כל שינוי בממשק

- שינוי בטופס, בתוצאות או בהתנהגות → לעדכן את המדריך (פרקים ב-`frontend/src/guide/chapters/`) ואת סימני ה-"?" (`frontend/src/helpTexts.tsx`).
- כל "?" מקושר לנושא במדריך (שדה `guide` = מזהה `<Topic>`). בדיקה `guideCoverage.test.tsx` נכשלת אם חסר קישור או נושא.
- כל תווית שמצוטטת במדריך חייבת להיות זהה לטקסט על המסך.
- סגנון: עברית תמציתית, מונחים מקצועיים, בלי הסברים מיותרים. קהל היעד: משתמשים מבוגרים שאינם טכניים.
- כל שינוי שהמשתמשים ירגישו → שורה ב-`docs/releases/vX.Y.Z.md` של הגרסה הבאה (ראו `docs/releases/README.md`).

## מדיניות בדיקות

- בדיקות מקרי קצה מהסקיל — חובה
- בדיקות אנטי-פטרנים מהסקיל — חובה
- מסלול רגיל אחד — חובה
- אינטגרציה אחת — חובה
- **לא ממציאים מקרי בדיקה.** משתמשים בקבצי TEST_FIXTURES כשקיימים
- לא ממשיכים למודול הבא אם הנוכחי לא עובר

## באג בנוסחה או בחישוב — הוראה קבועה (המשתמש, 21.12.2026)

- כל באג בנוסחה: לבדוק היטב ומספר פעמים עד מקור הבאג, ולחסום כל אפשרות שהוא או באג דומה יחזרו.
- בכל בדיקה: לבחון את כל הסיטואציות הדומות (זכויות, ענפים, סוגי שכר, דפוסים, הפסקות, התיישנות) האם גם בהן נפלה אותה טעות.
- התיק נכנס ל-`REGRESSION_CASES` (`backend/tests/qa_cases.py`) עם שכניו, לתמיד.
- כתב התביעה לא מחשב מספרים בעצמו: הכול מה-SSOT. הבודק `app/export/claim_check.py` רץ בכל הפקה ובבדיקות (`tests/test_claim_consistency.py`).
- חשבון חדש בקוד כתב התביעה נחסם ע"י `tests/test_claim_arith_guard.py`. עדכון קובץ הבסיס רק אחרי בדיקה שהחשבון רק מסדר נתוני SSOT, ועם הסבר ב-PR.
- הפירוט: "באג בנוסחה או בחישוב" ו"בדיקת העקביות של כתב התביעה" ב-`docs/skills/claims-wizard-spec/SKILL.md`.

## בדיקה משפטית מול נבו — הוראה קבועה (המשתמש, 21.12.2026)

- **פתיחת סבב עדכון = סקירה מלאה קודם לכול.** המשתמש מתחבר ל-Claude רק מדי פעם. כשהוא חוזר אחרי הפסקה (הדוח האחרון ב-`docs/legal-review/reports/` ישן מחודש), המשימה הראשונה: כל `docs/legal-review/CHECKLIST.md` מול נבו, כולל הערכים השנתיים החדשים. לבקש ממנו להתחבר לנבו לפני כן.
- הסקירה המלאה כוללת סקירת חידושים (פסיקה, חקיקה, צווי הרחבה) מאז הדוח הקודם, מהמקורות שבסקיל הראשי. כל חידוש מוצג למנהל עם מקורו ואיך בודקים אותו.
- לפני כל גרסה באותו סבב: בדיקה ממוקדת מול נבו של הנקודות שהגרסה נוגעת בהן.
- שום שינוי משפטי לא מוחל בלי אישור מפורש של המשתמש. כל הצעה מוסברת מול המצב הקודם: מה היה, מה השתנה, המקור, מה ישתנה בתוכנה.
- דוח לכל בדיקה ב-`docs/legal-review/reports/`. נבו: רק בדפדפן המובנה של אפליקציית Claude (Ctrl+Shift+B), בלי פרטי לקוחות.
- סקיל, נושא משפטי, ענף, קובץ נתונים או הגדרה חדשים → שורה ברשימה (`tests/test_legal_review_checklist.py`).
- הפירוט: "בדיקה משפטית מול נבו" ב-`docs/skills/claims-wizard-spec/SKILL.md`.

## קבצי TEST_FIXTURES

- `docs/skills/seniority/SENIORITY_TEST_FIXTURES.md`
- `docs/skills/job-scope/JOB_SCOPE_TEST_FIXTURES.md`
- `docs/skills/limitation/LIMITATION_TEST_FIXTURES.md`
- `docs/skills/employer-deductions/EMPLOYER_DEDUCTIONS_TEST_FIXTURES.md`

## גיט

- עבודה בענף נפרד ו-PR ל-`main`. לפני פתיחת PR: למזג את `main` העדכני (כמה שרשורים עובדים במקביל).
- שינוי מהותי בחישוב — רק אחרי אישור מפורש של המשתמש.
- קומיט בעברית: `[מודול] מה נעשה`
- קומיט רק על קוד שעובר
- הוצאת גרסה: `docs/releases/README.md`. מתפרסמת רק כשהמשתמש מבקש.
