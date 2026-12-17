---
name: "client-intake-chat-wizard-and-testing"
description: "צ'אט קליטת לקוחות: העברת המידע מהבוט לאשף התביעות (.ashaf, מיפוי שדות, שדה intake) ושיטת הבדיקה בלקוחות מדומים. לקרוא לפני עבודה על הפלט לאשף, הסימולטור או צי הבדיקה."
---

# צ'אט קליטת לקוחות: פלט לאשף התביעות ובדיקות

המנהל הגדיר את העברת המידע לאשף כ"הכי חשוב": שיחה קצרה ככל האפשר שממלאת את כל מה שהאשף צריך, בדיוק.

## אשף התביעות
- ריפו `eilonmrubin-bit/claims-wizard-v2`. מייבא קבצי `.ashaf` = JSON `{version, input: SSOTInput}` (backend/app/case_transfer.py, frontend/src/types.ts). תבנית: `template.ashaf` בריפו הבוט.
- `src/wizard.js` מחזיק את רשימת השדות של האשף (גרסה 0.19.4): מה נשאל, מה מוסק, מה ממסמך. בכל תור הבוט מעדכן טיוטת wizard, והקוד מחשב `missing` (to_ask, to_confirm_in_summary). הבוט שואל רק את החסר. בסגירה בדיקה סופית מול כל השיחה ואז בניית .ashaf + רשימת חסרים לסיכום.
- בדיקה מול מנוע האשף עצמו: `python test/wizard_check.py <backend של האשף> file.ashaf`.

## מיפוי שדות
| שדה | מקור | הערות |
|---|---|---|
| personal_details | שלב 1 | שם, ת"ז, שנת לידה (חובה) |
| defendant_details | שלב 2 | שם, ח.פ./ת"ז, כתובת; בעל הבית ואביו ב-notes |
| employment_periods | שלב 3 | תקופה לכל רצף; פער = הפסקה |
| work_patterns | שלב 4 | ימים, משמרות, הפסקות; תקופה חדשה לכל שינוי; ממוצעים = דפוס סטטיסטי (pattern_sources) |
| salary_tiers | שלב 5 | סכום, סוג hourly/daily/monthly/per_shift, net כברירת מחדל; יומי עם תוספת ליום ארוך → is_global |
| industry | שלב 3 | general / construction / cleaning / agriculture |
| termination_reason | שלב 3 | fired / resigned_as_fired / resigned |
| seniority_input.prior_months | – | 0 (לא נשאל) |
| lodging_input, travel_distance_km | שלב 4 | visit_groups מימי יציאה/חזרה ותדירות; מרחק מכתובות (בנייה ≥40 ק"מ) |
| claim_document | 2–6 | payslips, no_employment_notice, no_prior_notice, no_hearing, work_permit, lodging_place, job_title, work_conditions, plaintiff_gender, plaintiff_residence, managers, home_travel_cost, manual_items.unpaid_wages |
| deductions_input.severance | שלב 6 | כסף שקיבל בסיום |
- district ו-filing_date נקבעים במשרד. ראיות, טענות לא מוכחות ודגלים נכנסים ללשונית/שדה intake (ועד שהאשף תומך – ל-case_metadata.notes ולסיכום).

## שדה intake (בקשה לסוכן האשף)
`intake: {source:"whatsapp_bot", collected_at, evidence:[{topic, description, file_name, covers_from, covers_to}], unproven_claims:[{topic, claim, reason}], flags:[{severity: red|yellow, type, text}], transcript_he_url}`. topic: employer, employment_period, work_hours, salary, salary_change, termination. red = חוסם תביעה, yellow = לבירור.
- בקשות פתוחות לאשף: לשמור ולהציג לשונית "קליטה"; לסמן שדות שמקורם בטענה לא מוכחת; קישור בין תיקים של עובדים מאותו מעסיק (case_metadata.group); לינה בחקלאות כמו בבנייה לעניין נסיעות (אש"ל בחקלאות – לא הוחלט). שכר יומי עם is_global – תמיכת האשף לא אומתה.
- הערה: לפי החלטת המשרד מ-15.12 לא אוספים שמות וטלפונים של עובדים אחרים, אז אין למלא coworkers בפרטי קשר.

## סיכום למנהל (בעברית)
פרטי לקוח ומעסיק (ח.פ. אומת או לא); ציר זמן (תקופות, דפוסים, מדרגות שכר); לכל טענה "מוכחת" (עם קובץ) או "טענה בלבד"; ראיות שהתקבלו וחסרות; דגלים ושאלות פתוחות לשיחה; בקשות הלקוח למשרד; הסלמות ואיך לגשת; האם היה עד (בלי פרטי קשר).

## סימולטור ועורך
- עורך השאלון (artifact) עם סימולטור בעיצוב וואטסאפ. בנייה: `test/build-sim.mjs` → `editor/sim-data.json` → `editor/build.py` → simulator.html + index.html. הסימולטור משתמש במנוע של השרת (אסטרטגיה C, wizard.js מוטבע) ומציג facts/evidence/flags/התראות, וכפתור סיום עם סיכום והורדת .ashaf.
- `test/dump-prompt.mjs` מדפיס את הפרומפט המלא; `test/missing.mjs <draft.json>` מדפיס את בלוק החסרים.

## צי בדיקה בלקוחות מדומים (מתודולוגיה)
- `test/personas.json`: לקוחות מדומים בדויים וקשים בערבית פלסטינית, לכל אחד hidden_facts (מה שהלקוח באמת יודע), truth בפורמט האשף ו-expected (התנהגות רצויה). סוגים: מבוגר מבולבל, סוטה מהנושא, מרבה במלל, עונה בקול, מתחמק במילה אחת, ערבית באותיות לטיניות, דורש אדם ולא סומך, במצוקה/הסלמה, ציר זמן מורכב, מטפלת, עשיר במסמכים, משתף פעולה (בסיס).
- `npm run fleet` (דורש ANTHROPIC_API_KEY) מריץ כל פרסונה מול המנוע האמיתי ושופט מדרג; `node test/score.mjs <תיקייה>` מודד דיוק, כיסוי ומספר תורות.
- בלי מפתח API: סוכן מריץ סימולציה ומשחק שני תפקידים נפרדים בקפדנות. לקוח: בדיוק כמו הפרסונה (ניב, כתיב, אורך, מצב רוח, טעויות), מגלה עובדות רק כשנשאל או כשמתאים לדמות, מגיב למה שהבוט באמת אמר; קבצים כ-[שלח תמונה: תלוש שכר]. בוט: מודל נאמן שמכיר רק את הפרומפט והשיחה, לא את הפרסונה; לפני כל תור מריצים missing.mjs על קובץ הטיוטה ומעדכנים אותו לפי שדה wizard. אסור להציץ ב-truth/expected בזמן המשחק. עד 22 תורות לקוח; עצירה ב-done, עצירה/השהיה סופית או נטישה ריאלית.
- פלט לכל שיחה: JSON (persona, strategy, client_turns, ended, wizard, evidence, flags, escalations, unproven_claims) + MD עם תמליל (ערבית + עברית בסוגריים, כפתורים, התראות) ו-3–6 שורות ניתוח עם ציטוטי טעויות. בסבב איכות: ציונים 1–5 (כבוד, פישוט, החזרה לנושא, קיצור, חילוץ בלי לשאול שוב, הסלמה, ציות לכללים, התקדמות), כשלים עם ציטוט וכלל אחראי, והצעות נוסח לתיקון ההנחיות.
- השוואת אסטרטגיות: אותה פרסונה × A (סדר השאלון) / B (רשימת חסרים + סיכום) / C (סיפור, השלמה, אישור), כל שיחה עצמאית. C ניצחה ב-36 שיחות (חוסכת ~3 תורות, הסיכום תופס טעויות תאריכים ותלושים) והיא ברירת המחדל.
- סבבי אימות אחרי כל תיקון הנחיות על תת-קבוצה של פרסונות; ממצאים מתורגמים לכללים ב-rules.txt.
- תוצאות הבדיקות הן תמלילים בדויים: לא להעתיק מהם לחומר של לקוחות אמיתיים, ולא להכניס לבדיקות פרטי לקוחות אמיתיים.