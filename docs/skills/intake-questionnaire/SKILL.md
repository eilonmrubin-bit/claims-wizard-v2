---
name: intake-questionnaire
description: שאלון הקליטה של המשרד (דף השאלון, שמירה בדרייב, קליטה לאשף). לקרוא לפני כל שינוי בשאלות, בדף, בשמירה או בקליטה.
---

# שאלון קליטה

השאלון והאשף הם **יחידה אחת**. רשימת השאלות היחידה היא `questionnaire/questions.json`.
הדף (`questionnaire/`) מציג אותה, והקליטה (`backend/app/questionnaire_import.py`) ממפה כל תשובה לשדה באשף.
הבדיקה `test_every_question_is_handled_by_the_importer` נכשלת אם יש שאלה שהקליטה מתעלמת ממנה.
שינוי בשאלון = שינוי בשלושתם יחד, באותו PR.

## עקרונות (החלטות המשתמש, 17.12–20.12.2026)

- **מינימום עומס על הלקוח**: בשאלון רק מה שהאשף צריך. שאלות משניות מופיעות רק כשתשובה קודמת מצדיקה אותן (שדה `if`).
- **הלקוח ממלא, העובדת משלימה**: לקוח רואה את השאלות בלי `staff`. העובדת פותחת את הדף עם `staff=1`, רואה את כל השאלות,
  ויכולה לטעון את מה שהלקוח כבר שלח ("טעינת שאלון שהלקוח מילא") ולהשלים.
- **ערבית לצד עברית**: כל שאלה ואפשרות עם `he` ו-`ar`. ברירת המחדל ללקוח ערבית (`lang=ar`), לעובדת עברית.
  הנוסח הערבי טעון בדיקה של העובדת דוברת הערבית.
- **השאלון לא מחליט החלטות משפטיות**: תשובה שאין לה שדה מדויק נשמרת בהערות הלקוח, ומה שדורש החלטה (למשל התפטרות בדין מפוטר)
  נרשם כדגל צהוב בלשונית "קליטה". לא ממציאים ערך.
- **פרטיות**: הריפו ציבורי. כתובת השמירה, המפתח ומספר הוואטסאפ של המשרד מועברים רק כפרמטרים בקישור ולא נשמרים בריפו.
  האשף רק קורא את התיקייה המסונכרנת במחשב, ושום דבר לא נשלח ממנו החוצה.

## פורמט השאלון שמולא

טקסט: שורת כותרת "שאלון קליטה", סיכום בעברית (שאלה: תשובה), ובסוף שורה `#שאלון:<base64url של JSON>`.
ה-JSON: `{q: 1, lang: "ar"|"he", staff: bool, at: ISO, a: {<id שאלה>: תשובה}}`.
תנאים (`if`): eq, ne, in, has, not (שונה מ-, כולל ריק), empty (ריק), recent (חודש ריק או החודש הנוכחי ואילך), all.
סוגי תשובה: text = מחרוזת, number = מספר, yesno = true/false, choice = מזהה האפשרות, month = "YYYY-MM",
time = "HH:MM", days = רשימת ימים 0–6 (0 = ראשון).
הקליטה מקבלת גם JSON גולמי עם `q` ו-`a`.

## דרכי שליחה (פרמטרים בקישור)

| פרמטר | משמעות |
|---|---|
| `lang=ar\|he` | שפת הדף |
| `staff=1` | מצב עובדת: כל השאלות, טעינת שאלון קיים, הורדת קובץ |
| `drive=<כתובת Web app>` + `key=<TOKEN>` | **ברירת המחדל (החלטת המשתמש 20.12)**: שמירה ישירה בדרייב |
| `to=<מספר וואטסאפ>` | גיבוי: שליחת הטקסט למשרד בוואטסאפ |

השמירה בדרייב: `questionnaire/drive/Code.gs` (Google Apps Script שרץ בשם חשבון המשרד). הקובץ
"<שם הלקוח> - שאלון קליטה.txt" נשמר בתיקיית הלקוח בתוך תיקיית הקליטה (תיקייה ששמה מכיל את מספר הזהות או זהה לשם;
אחרת נפתחת תיקייה חדשה בשם הלקוח). שליחה חוזרת מחליפה את תוכן הקובץ. הוראות ההתקנה בראש הקובץ.

## עותק למשרד בלי אירוח (21.12.2026)
- `questionnaire/build_offline.py <פלט.html>` בונה קובץ HTML אחד (השאלות, העיצוב והקוד בתוכו), שנפתח בלחיצה כפולה במצב עובדת (`window.QUESTIONNAIRE_STAFF`).
- העובדת ממלאת עם הלקוח בטלפון, לוחצת "הורדת קובץ" ("<שם> - שאלון קליטה.txt") ומעלה את הקובץ לתיקיית הלקוח בדרייב. האשף קורא אותו משם.
- לשימוש עד שהדף מתארח והשמירה בדרייב מוגדרת (אחרי השבתת האתר הישן של דני). אין בקובץ כתובת, מפתח או פרטי לקוח.

## באשף: "שאלונים חדשים"

- הגדרות › מאגר › **תיקיית השאלונים** = תיקיית הקליטה כפי שהיא במחשב דרך Google Drive for desktop (קובץ `questionnaire_inbox.json` בתיקיית השער).
- `app/questionnaire_inbox.py` קורא קבצים ששמם מסתיים ב-"שאלון קליטה.txt", בתיקייה ובתיקיות הלקוחות שבה (עומק 2).
- שאלון "כבר נקלט" כשיש לקוח שמור עם אותו מספר זהות, או, כשלאחד הצדדים אין מספר זהות, עם אותו שם.
  לקוח עם מספר זהות אחר הוא אדם אחר גם אם השם זהה.
- שאלון "כבר הוכן" כשהלקוח קיים בהיכל המשפט (לכל לקוח שהוכנה לו תביעה יש תיקייה שם): טבלת CLIENT ב-OFFICE.MDB,
  נקראת ב-`lawpalace.clients()` (hub/SKILL.md). התאמה: אותו מספר זהות (אפסים מובילים לא נספרים); כשלאחד הצדדים
  אין מספר זהות, כל המילים בשם שבשאלון (לפחות שתיים) מופיעות בשמות הלקוח בהיכל, בכל סדר. השדה `in_lawpalace`;
  שאלון כזה לא מוצג, ומתחת לרשימה כתוב כמה הוסתרו. צבע התיקייה בדרייב לא נראה בעותק המסונכרן ולכן לא משמש.
  נקראות רק העמודות ID, F_NAME ו-L_NAME (אומתו בדוח המבנה של המשרד, 20.12.2026).
- API: `GET /questionnaires/inbox`, `PUT /questionnaires/inbox {path}`, `POST /questionnaires/inbox/import {file}`
  (אותה תשובה כמו `/cases/import`; קובץ מחוץ לתיקייה נדחה).

החלטות המשתמש 20.12: לא נשאלים ותק קודם בענף, מנהל עבודה בבנייה ומצב משפחתי (seniority_input.prior_months = 0).

## סיכום בעברית (החלטת המשתמש 21.12.2026)
- מי שמכין את התביעה קורא את התשובות בעברית: הכפתור "סיכום בעברית" בכל שורה ב"שאלונים חדשים" (`GET /questionnaires/inbox/summary?file=`, `app/questionnaire_summary.py`).
- לפי נושאי השאלון, השאלה בנוסח העברי, בחירה/כן-לא/ימים בתווית העברית, חודש כ-MM.YYYY. טקסט חופשי בערבית מוצג כמו שנכתב ומסומן "בערבית, לתרגום" (אין תרגום בענן של פרטי לקוח). הדפסה בחלון נפרד (David 12).
- `questions.json` נארז עם התוכנה (`--add-data` ב-build_exe.bat וב-release.yml).

## מיפוי לשדות האשף (questionnaire_import.build_input)

| שאלה | שדה |
|---|---|
| full_name | personal_details.first_name (מילה ראשונה) + last_name. **שם בן 4 מילים ומעלה** (פרטי, אב, סב, משפחה): השם הפרטי והשם הרביעי ואילך בלבד (החלטת המשתמש 21.12.2026, "אבו X" נשאר שלם) + דגל צהוב עם השם המלא. פחות מ-4 מילים: מילה ראשונה + השאר |
| id_number, birth_year | personal_details |
| settlement = כן | personal_details.residency = "area" |
| gender | claim_document.plaintiff_gender |
| residence, job_title | claim_document.plaintiff_residence, job_title |
| employer_name / employer_id / employer_address | defendant_details (בלי ח"פ: דגל אדום) |
| industry | industry; wood + employer_over_20 → wood_large; metal + employer_over_20 → right_specific_inputs.industry.employer_size = "large" |
| start_month, end_month, still_working | employment_periods[0]: מהיום הראשון בחודש עד היום האחרון. "עדיין עובד" נשאל רק כשחודש הסיום ריק או החודש הנוכחי, ואז הסיום = יום המילוי |
| work_days, start_time, end_time, friday_*, break_minutes, friday_break_minutes | work_patterns[0] (weekly_simple, per_day); הפסקה בשישי נשאלת רק כששישי שונה |
| salary_type, salary_amount | salary_tiers[0], net |
| long_day_paid | is_global: same → true, extra → false |
| end_reason | termination_reason (fired / resigned / other_stop) |
| notice_given, hearing = כן | claim_document.no_prior_notice / no_hearing = false |
| work_permit, payslips | claim_document; בלי היתר, או בלי תשובה על תלושים → payslips = none (ברירת המחדל: לא קיבל תלושים, המשתמש 21.12.2026) |
| contract | none → no_employment_notice; hebrew_only → contract_hebrew_only |
| home_daily, lodging_place, travel_cost | claim_document.lodging_place, home_travel_cost |
| unpaid_amount | claim_document.manual_items.unpaid_wages |
| end_payment_amount | deductions_input.severance |
| pension_before | pension insured_at_start |
| holidays_worked, cleaning_supervisor | השדות המקבילים באשף |
| same_payer = לא, intermediary = כן | דגל צהוב לבדיקת נתבעים נוספים (חברת כוח אדם / חברת משתמש) + פרטים בהערות |
| owner_father | נשאל רק כשאין ח"פ; בהערות, לאיתור המעסיק |
| employer_proof | נשאל רק כשאין ח"פ (חשבונית, קבלה, צילום שלט, תלוש או היתר של חבר שעובד שם כדין); בהערות |
| work_phone, employer_phone | בהערות (הטלפון שממנו דיבר עם המעסיק וחברת הסלולר משמש ראיה לקשר) |
| speaks_hebrew | שורה בהערות ("לא דובר עברית" = לבדוק צורך במתורגמן) |
| ot_premium_paid, ot_premium_details | כן = דגל צהוב לבדיקת התוספת ששולמה וניכויה + פרטים בהערות |
| friday_pay_different, friday_pay | שורה בהערות (שכר שונה ביום שישי) |
| home_days, lodging_paid, slept_with_unpermitted, driver | בהערות (ימי היציאה הביתה, תשלום על לינה, עובדים בלי היתר שישנו איתו, הנהג) |
| permit_deducted, permit_deduction_amount, permit_deduction_from, permit_deduction_to | נשאל כשהיה היתר (מהמעסיק או שנקנה). כן = ניכוי שלא כדין (החלטת המשתמש 21.12.2026): דגל צהוב עם הסכום החודשי והתקופה (בלי "עד" = עד סוף העבודה), להוסיף עילה "השלמת שכר - ניכויים שלא כדין"; וגם claim_document.permit_deduction = {monthly_amount, start "YYYY-MM", end "YYYY-MM"} (תקופה כולל הקצוות; גבול ריק = החודש הראשון / האחרון של העבודה; המבנה סוכם עם שרשור העילה) |
| כל השאר (טקסט חופשי, אופן תשלום, הפסקות, שינויים) | case_metadata.notes + דגל צהוב לבירור |

ניכוי עלות ההיתר מהשכר נכנס לתביעה רק כשבשאלון כתוב במפורש שניכו (permit_deducted = כן). אחרת לא מזכירים אותו
(המשתמש 21.12.2026).

intake.source = "questionnaire" (ssot/SKILL.md). השכר תמיד נטו, כמו בבוט.

## מקור: השאלון הקודם (lawyerit), 20.12.2026

המשתמש העלה את קוד האתר הקודם (React + פונקציות Netlify + MongoDB). הקוד **לא** נכנס לריפו: הריפו ציבורי, והקוד כולל סיסמאות כתובות בגלוי ושמירה במסד נתונים שהוחלפה בדרייב. ממנו נלקחו רק השאלות שחסרו כאן (הטלפון שממנו דיבר עם המעסיק וחברת הסלולר, טלפון המעסיק, מסמכים עם שם העסק, דובר עברית, תוספת על שעות נוספות, שכר בשישי, ימי היציאה הביתה, תשלום על לינה, עובדים בלי היתר, הנהג). עלות הנסיעה היומית לא נשאלת (החלטת המשתמש 20.12): דמי הנסיעות לפי 22.60 ליום, ומחיר גבוה יותר מוזן ידנית באשף. הניסוח בערבית כאן מדובר (כמו בבוט), ולא הערבית הספרותית של האתר הקודם.

