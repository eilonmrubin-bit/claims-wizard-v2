---
name: intake-questionnaire
description: קליטת קובץ השאלון מהדרייב - תבנית הקובץ, הבדיקות והמיפוי לשדות הטופס. לקרוא לפני כל שינוי בקליטה.
---

# קליטת שאלון הקליטה

**השאלון אינו חלק מהאשף** (המשתמש, 21.12.2026). הוא פרויקט נפרד: דף השאלון, הנוסח בערבית ובעברית, השליחה ללקוח,
השמירה בדרייב, ההרדמה ובקשות ההשלמה נמצאים שם. אין להוסיף אותם לאשף. המשותף היחיד הוא קובץ הפלט.
האשף קורא את הקובץ מתיקיית הדרייב המסונכרנת במחשב, ולא כותב בקבצי השאלון. שום דבר לא נשלח מהאשף.
מבנה תיקיית הלקוח (המשתמש, 22.12.2026): `<תיקיית השאלונים>\<לקוח>\שאלון\<הקובץ>`. פרויקט השאלון כותב רק ב-"שאלון".
האשף כותב, רק בלחיצה על "שמור בדרייב", לתיקיות "כתב תביעה" ו"תחשיב" של אותו לקוח (hub/SKILL.md "תיקיית הלקוח בדרייב").

## עקרונות

- **הקליטה לא מחליטה החלטות משפטיות**: תשובה שאין לה שדה מדויק נשמרת בהערות הלקוח, ומה שדורש החלטה (למשל התפטרות
  בדין מפוטר) נרשם כדגל צהוב בדף "שאלון קליטה". לא ממציאים ערך.
- **הריפו ציבורי**: אין לכתוב בו מספרי טלפון של המשרד, כתובת שמירה, מפתח או פרטי לקוחות. בבדיקות רק ערכים בדויים.
- **שינוי בתבנית** = שינוי בקובץ `backend/data/questionnaire_format.json`, בקליטה ובסקיל הזה באותו PR, בתיאום עם פרויקט השאלון.

## תבנית הקובץ

- שם: מסתיים ב-"שאלון קליטה.txt", UTF-8, עד 200KB. בתיקיית הלקוח בתוך תיקיית הקליטה, או בתיקיית הלקוח בתוך תיקיית קבוצה.
- תוכן: סיכום קריא (לא נקרא), ובסוף שורה `#שאלון:<base64url של JSON, בלי ריפוד>`. מתקבל גם קובץ שכולו JSON.
- ה-JSON: `{q: 1, lang: "ar"|"he", staff: bool, at: ISO 8601, a: {<מזהה שאלה>: תשובה}, missing?: [מזהים], handover?: "lawyer", sleep?: {at, reason}}`.
- רשימת השאלות (מזהה, סוג, אפשרויות, כותרת): `backend/data/questionnaire_format.json`. אין בה נוסח ערבי, תנאים או עיצוב.
  הכותרת (`he`) היא שם הפרט, קצרה ובלי שאלה ("תאריך סיום העבודה", לא "מתי סיימת"; המשתמש, 22.12.2026). נוסח השאלה ללקוח נמצא בפרויקט השאלון.
- סוגי תשובה: text = מחרוזת; number = מספר (לא מחרוזת); yesno = true/false; choice = מזהה האפשרות; month = "YYYY-MM";
  time = "HH:MM"; days = רשימת מספרים 0–6 (0 = ראשון). טבלאות: "טבלאות לפי תקופות" למטה. שאלה שלא נענתה: לא נכתבת (null, "" ו-[] נחשבים כלא נענתה).

## טבלאות לפי תקופות (המשתמש, 24.12.2026)

הסיבה: לקוח שעבד ביום ואחר כך בלילה מסר זאת במלל חופשי, והקליטה פרסה את משמרת הלילה על כל התקופה.
כל שורה היא חודשים מלאים כולל הקצוות ("YYYY-MM"), לפי הסדר ובלי חפיפה. שורה חסרה, עמודה לא מוכרת, חפיפה או סדר שגוי: כל הטבלה
אינה בתבנית ולא נקלטת. תאריכי הקצה נחתכים לפי תקופת העבודה. שורה שכולה מחוץ לתקופה לא נקלטת, עם דגל צהוב.

| שאלה (סוג) | עמודות | נשאלת כש- |
|---|---|---|
| hours_periods (hours_periods) | from, to, days, start, end; רשות: break_minutes, friday_start + friday_end (ביחד), friday_break_minutes | hours_changed = כן, במקום work_days, start_time, end_time |
| salary_periods (salary_periods) | from, to, type (hourly / daily / monthly), amount (נטו) | salary_changed = כן, במקום salary_type, salary_amount |
| work_breaks (month_ranges) | from, to: חודשים מלאים בלי עבודה | long_break = כן |

- lodging_nights (number): כמה לילות ברצף לן מחוץ לביתו בכל פעם, עד החזרה הביתה. משלים את return_frequency.
- חודש שהלקוח לא זוכר נכתב ב-hours_changed_details, ולא מנחשים שורה.
- טבלה שהלקוח לא הצליח להשלים לא נשלחת: המזהה שלה מופיע ב-`missing`, ומה שמילא נכתב בשדה הפירוט. hours_changed, salary_changed
  ו-long_break נשלחים תמיד. בדף "שאלון קליטה" השורה יורדת כשהשעות, השכר או פיצול התקופה הוזנו בטופס (או כשדגל ההפסקה סומן "טופל").
- טבלאות השעות והשכר רציפות גם על פני חודשי ההפסקה. ההפסקה מופחתת מתקופת העבודה לפי work_breaks בלבד.
- מפתח עליון שהאשף לא מכיר (למשל `draft`) אינו שגיאה, והאשף מתעלם ממנו.
- פרויקט השאלון שולח את השדות האלה רק אחרי שהמשרד עבר לגרסת אשף שמכירה אותם.

## אכיפת התבנית (`app/questionnaire_format.py`)

- קובץ בלי שורת נתונים, עם נתונים פגומים, בלי `a`, או עם `q` שאינו 1: לא נקלט. מוצג בחלון "לקוח חדש" עם הסיבה (`invalid`).
- תשובה אחת שאינה בתבנית (מזהה לא מוכר, סוג שגוי, אפשרות לא מוכרת): לא נכנסת לטופס. נרשם דגל צהוב עם השאלה והערך
  (`type: "questionnaire_format"`), ובשורת השאלון כתוב כמה תשובות כאלה יש (`bad_answers`). שאר התשובות נקלטות.
- הבדיקה `test_every_question_is_handled_by_the_importer` נכשלת אם יש בתבנית שאלה שהקליטה מתעלמת ממנה.

## "לקוח חדש" (הכניסה היחידה)

- "לקוח חדש" במסך הבית ובמנהל התיקים פותח את `NewClaimDialog`: מוכנים להכנה (הממתין הארוך ראשון), ממתינים להשלמה (מקופל),
  עדכונים מנסרין, קבצים שאינם בתבנית, "לקוח חדש ריק". המספר על הכפתור במסך הבית = מוכנים + עדכונים.
- אין הדבקה, בחירת קובץ, גרירה או מילוי שאלון באשף. שאלון נקלט רק מתיקיית השאלונים: `/cases/import {questionnaire_file, details}`
  קורא את הקובץ בעצמו, ותוכן שנשלח בלי `questionnaire_file` מתקבל רק אם הוא קובץ לקוח.
- "בחירה" → `POST /questionnaires/preview {file}` → `details` (first_name, last_name, id_number, defendant_name, defendant_id,
  full_name) + `existing_case_id`. המשתמש מאשר או מתקן, ורק אז הלקוח נפתח (`questionnaire_import.apply_details`).
- לוח השאלון משמאל לטופס: `app/intake/QuestionnairePanel.tsx`, `GET /questionnaires/case-summary?case_id=`.
- תיקיית השאלונים: `questionnaire_inbox.detect()` מחפש "תיקים חדשים להכנה" בדרייב המסונכרן (עומק 3), פעם אחת בכל הרצה,
  ושומר ב-`questionnaire_inbox.json` בתיקיית השער. שינוי: הגדרות › מאגר מקומי › תיקיית השאלונים. קובץ מחוץ לתיקייה נדחה.

## מה מוצג (`app/questionnaire_inbox.py`, `app/questionnaire_waiting.py`)

- **כבר נקלט**: יש לקוח שמור עם אותו מספר זהות, או, כשלאחד הצדדים אין מספר זהות, עם אותו שם. מספר זהות אחר = אדם אחר.
- **כבר הוכן**: הלקוח קיים בהיכל המשפט (`lawpalace.clients()`, hub/SKILL.md): אותו מספר זהות (אפסים מובילים לא נספרים), או,
  כשלאחד הצדדים אין מספר זהות, כל המילים בשם (לפחות שתיים) מופיעות בשמות הלקוח. לא מוצג, וכתוב כמה הוסתרו.
- `ready`: אין תשובה שאינה בתבנית, אין `missing`, אין `handover`, אין `sleep`, אין דגל אדום מהקליטה. `waiting_days` מ-`at`.
- `stale`: לא מוכן, לא מורדם, 7 ימים ומעלה (`STALE_DAYS`).
- קיבוץ עובדים של אותו מעסיק לתיק אחד אינו ממומש. כל עובד נקלט כלקוח נפרד.

## מצב השאלון בתיק הלקוח (`app/questionnaire_status.py`; המשתמש, 22.12.2026)

- פאנל בראש הדף "שאלון קליטה" (כפתור בסרגל העליון משמאל ל"טופס", במקום לשונית "קליטה", בלקוח שנפתח משאלון; המשתמש, 22.12.2026) (`app/intake/QuestionnaireStatus.tsx`, `POST /questionnaires/case-status {input}`, לפי הטופס כפי שהוא עכשיו).
  האשף לא כותב בדרייב, לא שולח ולא מנסח בקשות. בקשות ההשלמה לנסרין נוצרות בפרויקט השאלון, לפי אותם כללים.
- המקור: קובץ השאלון בתיקייה (כל עוד מספר הזהות או השם בו הם של הלקוח), ואם אינו שם, העותק שב-`intake.questionnaire.data`.
- מצב: `asleep` (יש `sleep`), `handover`, `waiting` (יש מה להשלים), `review` (כל התשובות התקבלו ונשאר דגל צהוב שלא סומן "טופל"), `complete`. `stale` = 7 ימים ומעלה (`STALE_DAYS`), לא במורדם.
- מה חסר: `blocking` = דגל אדום מהקליטה, `missing` = מזהי `missing` שעדיין בלי תשובה, `bad_answer` = תשובה שאינה בתבנית.
  שורה יורדת כשהתשובה מגיעה בקובץ, כשהוזנה כאן, או כשהפרט מולא בטופס (רק שדות שריקים עד שממלאים אותם; לא ענף או מין, שיש להם ברירת מחדל).
- ליד כל שורה שדה הזנה לפי סוג השאלה, בלי כפתור: בחירה נכנסת מיד, הקלדה ביציאה מהשדה או ב-Enter. ערך לא סביר (שנת לידה 19) נדחה בהודעה (`app/questionnaire_answer.py`, `POST /questionnaires/case-answer {input, question, value}`; המשתמש, 22.12.2026).
  המיפוי הוא של `build_input`, בלי כללים נוספים. פרט שכבר מולא ביד לא נדרס (הודעה במקום). תשובה בלי שדה נוספת להערות. התשובה נרשמת
  ב-`intake.questionnaire.answered` וגוברת על הקובץ, עד שהמשתמש מאשר עדכון של נסרין לאותה שאלה.
- ליד כל שורה אייקון שפותח את הסעיף בטופס, לפי רשימה קבועה של שאלה מול סעיף (`app/intake/questionSection.ts`; המשתמש, 22.12.2026). תשובה שאין לה שדה
  מקושרת להערות ("פרטי לקוח"). לשאלה שהאשף לא מכיר אין קישור. שאלה חדשה בתבנית בלי סעיף מכשילה את `questionSection.test.ts`.
- **דגל צהוב הוא פריט פתוח** עד שהמשתמש מסמן אותו "טופל" (`handled: true` בדגל; המשתמש, 24.12.2026). מספר הדגלים הפתוחים מופיע ליד
  "שאלון קליטה" בסרגל, ולפני הפקת כתב תביעה, תצהיר או אקסל מוצגת אזהרה (`results/openQuestionnaire.ts`). אפשר להפיק בכל זאת.
- **הבדלים בין השאלון לטופס** (`app/questionnaire_compare.py`, `differences`; המשתמש, 24.12.2026): פרט שהקליטה מילאה ובטופס כתוב אחרת, עם
  אייקון לסעיף. תצוגה בלבד, כי ייתכן שהמשתמש תיקן בכוונה. מה שהשאלון לא מילא, וסימון שכר גלובלי, אינם הבדל.
- שום דבר מהמצב לא משפיע על החישוב.

## עדכון מנסרין (`app/questionnaire_sync.py`; המשתמש בחר להשאיר, 21.12.2026)

- בקליטה נשמר בלקוח `intake.questionnaire = {data, seen, file, imported_at, updated_at?}`: `seen` = התשובות שהמשתמש כבר ראה.
- כשהתשובות בקובץ שונות מ-`seen`, השאלון מופיע ב"יש עדכון מנסרין". `GET /questionnaires/inbox/changes?file=` מחזיר רק
  שאלות שהשתנו, ו-`POST /questionnaires/inbox/update {file, accept}` מכניס את מה שסומן.
- המיזוג: build_input לפני ואחרי, ורק העלים שהשתנו נכתבים על הלקוח, גם בתוך שורה של רשימה (תקופה, דפוס, מדרגת שכר) כל עוד בלקוח יש אותן שורות. כשהשורות שונות, הרשימה מוחלפת כולה. מה שהמשתמש תיקן בעצמו בשדות אחרים נשאר.

## סיכום בעברית (`app/questionnaire_summary.py`)

- לפי נושאי השאלון, השאלה והאפשרויות בעברית, חודש כ-MM.YYYY. טקסט חופשי בערבית מסומן "בערבית, לתרגום" (אין תרגום בענן של
  פרטי לקוח). תשובה פתוחה או מעורבת (טווח, "לפעמים", "בערך") מסומנת בצהוב בלוח שליד הטופס.

## מיפוי לשדות האשף (questionnaire_import.build_input)

| שאלה | שדה |
|---|---|
| full_name | personal_details.first_name (מילה ראשונה) + last_name. **שם בן 4 מילים ומעלה** (פרטי, אב, סב, משפחה): השם הפרטי והשם הרביעי ואילך בלבד (החלטת המשתמש 21.12.2026, "אבו X" נשאר שלם) + דגל צהוב עם השם המלא. פחות מ-4 מילים: מילה ראשונה + השאר |
| id_number, birth_year | personal_details |
| settlement = כן | personal_details.residency = "area" |
| gender | claim_document.plaintiff_gender |
| residence, job_title | claim_document.plaintiff_residence, job_title |
| employer_name / employer_id / employer_address | defendant_details (בלי ח"פ: דגל אדום) |
| industry | industry; right_toggles.training_fund לפי הענף (training-fund §Toggle); wood + employer_over_20 → wood_large; metal + employer_over_20 → right_specific_inputs.industry.employer_size = "large" |
| start_month, end_month, still_working | employment_periods[0]: מהיום הראשון בחודש עד היום האחרון. "עדיין עובד" נשאל רק כשחודש הסיום ריק או החודש הנוכחי, ואז הסיום = יום המילוי |
| work_breaks | employment_periods: התקופה מתפצלת, בלי חודשי ההפסקה. long_break בלי הטבלה: דגל צהוב |
| hours_periods | work_patterns: דפוס לכל שורה |
| hours_changed = כן, בלי hours_periods | **לא מנחשים ולא פורסים שעות** (המשתמש, 24.12.2026): דפוס אחד בלי ימים ושעות, ולכן אין חישוב (PIPELINE.md §נתוני חובה), ודגל אדום `hours_periods` שיורד כשיש שעות בכל הדפוסים |
| nights, nights_per_month | דגל צהוב: להוסיף משמרות לילה. כשבשעות שהוזנו כבר יש משמרת שחוצה חצות: לא להוסיף פעמיים |
| work_days, start_time, end_time, friday_*, break_minutes, friday_break_minutes | בלי שינוי בשעות: work_patterns[0] (weekly_simple, per_day); הפסקה בשישי נשאלת רק כששישי שונה |
| long_days, long_days_min, long_days_max, long_end_from, long_end_to | ימים ארוכים (המשתמש, 21.12.2026): בטופס נכנס הצד הנמוך: long_days_min הימים הרגילים הראשונים בשבוע (לא שישי ושבת) מסתיימים ב-long_end_from (רק אם מאוחרת משעת הסיום הרגילה). claim_document.hours_full_version = הטווח המלא, משלים את "לגרסת התובע," בלי נושא ובלי נקודה: "לכל הפחות 2-3 ימים בשבוע עבד עד השעה 20:00-21:00" (עבדה לאישה; גבול אחד בלי טווח). דגל צהוב: אילו ימים ושעה הוזנו, לבדיקת המנהל. ימים ארוכים שאי אפשר להזין (חסרים מספר או שעת סיום, או שהשעות השתנו): דגל צהוב |
| salary_type, salary_amount | salary_tiers[0], net |
| salary_periods | salary_tiers: מדרגה לכל שורה, net |
| long_day_paid | same → דגל צהוב, והשכר לא מסומן כגלובלי: זו החלטה של המשתמש (24.12.2026, במקום סימון אוטומטי) |
| end_reason | termination_reason (fired / resigned / other_stop). מי שעדיין עובד: השדה נשאר ריק ודגל מבקש להשלים (המשתמש, 25.12.2026). אין תשובה: הלקוח נפתח עם "פוטר" (המשתמש, 22.12.2026) ודגל |
| notice_given, hearing = כן | claim_document.no_prior_notice / no_hearing = false |
| work_permit, payslips | claim_document; בלי היתר, או בלי תשובה על תלושים → payslips = none (ברירת המחדל: לא קיבל תלושים, המשתמש 21.12.2026) |
| contract | none → no_employment_notice = true; hebrew_only → contract_hebrew_only (ו-no_employment_notice = false); signed → no_employment_notice = false; בלי תשובה → true, ברירת המחדל של לקוח חדש (המשתמש, 24.12.2026) |
| home_daily, lodging_place, travel_cost | claim_document.lodging_place, home_travel_cost |
| lodging_demand (employer / no_way_home / own_choice), lodging_demand_details | בבנייה: claim_document באותם שמות (meal-allowance §3.2). חסר = לא צוין, בלי הנחה |
| employer_transport | בבנייה: claim_document.employer_transport. חסר או "לא זוכר" = לא ידוע, ולא "לא". לא מסיקים אותו מ-no_way_home |
| renovation_work, renovation_employer | בבנייה: is_renovation_worker, רק כשהתשובה על שתיהן כן. renovation_work = כן בלי renovation_employer: דגל צהוב |
| meals_days | employer_meal_days (0-7; 0 הוא תשובה). חסר = לא צוין |
| return_frequency + lodging_nights | lodging_input: תקופת לינה לכל תקופת עבודה, שהייה אחת של lodging_nights לילות לשבוע / לשבועיים (cycle_weeks = 2) / לחודש. בלי מספר, תדירות "אחר" או מספר שלא נכנס ביחידה: דגל צהוב |
| unpaid_amount | claim_document.manual_items.unpaid_wages |
| end_payment_amount | deductions_input.severance |
| pension_before | pension insured_at_start |
| holidays_worked | worked_on_holidays (כל החגים או אף אחד; תשובה חדשה מחליפה סימון לפי חג) |
| cleaning_supervisor | השדה המקביל באשף |
| same_payer = לא, intermediary = כן | דגל צהוב לבדיקת נתבעים נוספים (חברת כוח אדם / חברת משתמש) + פרטים בהערות |
| owner_father | נשאל רק כשאין ח"פ; בהערות, לאיתור המעסיק |
| employer_proof | נשאל רק כשאין ח"פ (חשבונית, קבלה, צילום שלט, תלוש או היתר של חבר שעובד שם כדין); בהערות |
| work_phone, employer_phone | בהערות (הטלפון שממנו דיבר עם המעסיק וחברת הסלולר משמש ראיה לקשר) |
| speaks_hebrew | claim_document.deponent_language (כן = hebrew, לא = arabic), ושורה בהערות ("לא דובר עברית" = לבדוק צורך במתורגמן) |
| ot_premium_paid, ot_premium_details | כן = דגל צהוב לבדיקת התוספת ששולמה וניכויה + פרטים בהערות |
| friday_pay_different, friday_pay | שורה בהערות (שכר שונה ביום שישי) |
| home_days, lodging_paid, slept_with_unpermitted, driver | בהערות (ימי היציאה הביתה, תשלום על לינה, עובדים בלי היתר שישנו איתו, הנהג) |
| permit_deducted, permit_deduction_amount, permit_deduction_from, permit_deduction_to | נשאל כשהיה היתר (מהמעסיק או שנקנה). כן = ניכוי שלא כדין (החלטת המשתמש 21.12.2026): דגל צהוב עם הסכום החודשי והתקופה (בלי "עד" = עד סוף העבודה), להוסיף עילה "השלמת שכר - ניכויים שלא כדין"; וגם claim_document.permit_deduction = {monthly_amount, start "YYYY-MM", end "YYYY-MM"} (תקופה כולל הקצוות; גבול ריק = החודש הראשון / האחרון של העבודה; המבנה סוכם עם שרשור העילה) |
| כל השאר (טקסט חופשי, אופן תשלום, הפסקות, שינויים) | case_metadata.notes + דגל צהוב לבירור |

ניכוי עלות ההיתר מהשכר נכנס לתביעה רק כשבשאלון כתוב במפורש שניכו (permit_deducted = כן). אחרת לא מזכירים אותו
(המשתמש 21.12.2026).

intake.source = "questionnaire" (ssot/SKILL.md). השכר תמיד נטו, כמו בבוט.

לא נשאלים, לפי החלטת המשתמש (20.12.2026): מצב משפחתי, ותק קודם בענף (`seniority_input.prior_months` = 0), מנהל עבודה בבנייה,
ועלות נסיעה יומית.
