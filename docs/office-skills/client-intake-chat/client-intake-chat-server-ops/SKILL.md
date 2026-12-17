---
name: "client-intake-chat-server-ops"
description: "צ'אט קליטת לקוחות: מבנה שרת בוט הוואטסאפ (Node, Meta Cloud API, Claude, ElevenLabs, Google Drive), משתני סביבה, פקודות מנהל, הסכמה ושמירת ראיות. לקרוא לפני שינוי קוד או הפעלה."
---

# צ'אט קליטת לקוחות: השרת וההפעלה

## איפה הקוד
- ריפו פרטי `eilonmrubin-bit/intake-bot` (השרת בשורש, `editor/` = עורך השאלון והסימולטור, `docs-wizard-request.md`). README בעברית.
- בפרויקט Claude יש עותק עבודה בתיקיית הקבצים המשותפת `intake-bot/server/`; כשהוא משתנה צריך לסנכרן לריפו (ולהפך).
- המנהל לא מפתח: הסברים בעברית פשוטה, צעדים מעשיים.

## רכיבים
- `src/server.js`: Express, webhook של Meta Cloud API (אימות X-Hub-Signature-256 עם WA_APP_SECRET), תור הודעות, פקודות מנהל, תזכורות, /admin להדבקת שאלון, /privacy.
- `src/engine.js`: בונה את הפרומפט (rules.txt + questionnaire.json + תבנית האשף + מצב), קורא ל-Claude ומחזיר JSON. סגירת תיק: סיכום למנהל + בדיקה ותיקון של טיוטת האשף.
- חוזה ה-JSON בכל תור: client_he, replies[{ar, he, options[{ar,he}]}], stage (s0–s6|done), voice_mode, stopped, facts, evidence, flags, unproven_claims, wizard, office_requests, wants_human, privacy_request (stop|delete|access|correct), manager_alert_he, escalation{level none|normal|urgent, pause, reason_he, summary_he, approach_he}.
- `src/wizard.js`: רשימת שדות אשף התביעות, חישוב חסרים בכל תור, בניית .ashaf (ראו סקיל client-intake-chat-wizard-and-testing), employerGuard.
- `src/whatsapp.js`: שליחה, sendChoices (עד 3 כפתורים, יותר כרשימה), מדיה. מעבר ל-360dialog: כתובת בסיס, כותרת D360-API-KEY, הורדת מדיה.
- `src/voice.js`: ElevenLabs STT/TTS. `src/drive.js`: Google Drive. `src/docs.js`: זיהוי מסמכים ומיזוג PDF. `src/store.js`: תיקים בקבצים על דיסק (DATA_DIR).
- מודל: CLAUDE_MODEL (ברירת מחדל claude-opus-5-5, אפשר sonnet לחיסכון), CLAUDE_EFFORT=medium.

## זרימת לקוח
1. אדם מהמשרד פותח קבוצת וואטסאפ עם הלקוח (כמו היום), מדבר איתו ושם בקבוצה קישור wa.me לבוט. הלקוח כותב ראשון, ולכן לא צריך תבנית מאושרת.
2. פתיחה → כפתורי הסכמה (handleConsent). עד "מסכים" שום דבר לא נשלח ל-AI, לא מתומלל ולא יורד. "לא" → העובדת תתקשר + התראה.
3. הודעה קולית מתומללת; לקוח קולי מקבל תשובות בקול.
4. התראות והסלמות למנהל בעברית (🔴 דחוף משהה את הבוט ומעביר הודעות; 🟠 מומלץ ממשיך בגרסה פשוטה), כולל 4 ההודעות האחרונות. תזכורת יומית כשלקוח ממתין.
5. סגירה: סיכום עברי, שיחה מתורגמת, .ashaf, PDF מאוחדים, קישור לתיקייה למנהל.
- אופציונלי: `קבוצה <מספר> <קישור>` שומר את קישור הקבוצה כדי שהפתיחה תסתיים בו; בלי קבוצה – HUMAN_LINK. CREATE_GROUPS=1 פותח קבוצה דרך Groups API (דורש זכאות OBA, עד 8 משתתפים, קישור הזמנה בלבד, הבוט תמיד חבר). כלים לא רשמיים (Green-API וכו') – סיכון חסימה/הפרת תנאים.

## פקודות מנהל (מהטלפון של המנהל או העובדת למספר הבוט)
`תיקים` | `סכם <מספר>` | `שיחה <מספר>` | `השהה <מספר>` | `המשך <מספר>` | `קבוצה <מספר> <קישור>` | `מחק <מספר>` (מוחק מהשרת ומעביר את תיקיית הדרייב לאשפה). קובץ שהלקוח שלח בקבוצה: Forward למספר הבוט עם כיתוב `<מספר הלקוח> <מה זה>` (officeFile).

## ראיות ודרייב
- המשרד משתמש בגוגל. Service Account (GOOGLE_SA_JSON) עם הרשאת עורך לתיקייה ב-Shared Drive (DRIVE_FOLDER_ID). תיקייה לכל לקוח "תיק <טלפון>", שמה משתנה ל"שם טלפון" בסגירה.
- כל קובץ עולה מיד ונמחק מהשרת אחרי הצלחה. הבוט מבקש ראיות בצ'אט שלו, לא בקבוצה.
- כל תמונה/PDF מסווגים פעם אחת ב-Claude vision (סוג, חודש, מעסיק, מספר) → "[זוהה אוטומטית…]" בתמליל, כדי שהבוט לא ישאל מה המסמך.
- בסגירה PDF מאוחד לכל סוג לפי חודש ("מאוחד - תלושי שכר.pdf", נוכחות, צ'קים ובנק, היתרים, חוזה ומכתבים, צילומי וואטסאפ) עם pdf-lib; המקוריים נשארים. בלי דרייב – נשלחים למנהל.
- RETENTION_DAYS (90) – תיק סגור נמחק מהשרת. קבצי הקלטה לא מתומללים.

## משתני סביבה
ANTHROPIC_API_KEY, CLAUDE_MODEL, CLAUDE_EFFORT, WA_PHONE_NUMBER_ID, WA_TOKEN, WA_VERIFY_TOKEN, WA_APP_SECRET, MANAGER_PHONE, EMPLOYEE_PHONE, MANAGER_LIVE, ELEVENLABS_API_KEY, ELEVEN_VOICE_ID, ADMIN_TOKEN, GOOGLE_SA_JSON, DRIVE_FOLDER_ID, HUMAN_LINK, CREATE_GROUPS, INTERVIEW_STRATEGY (C), PUBLIC_URL, RETENTION_DAYS, OFFICE_PHONE/EMAIL/ADDRESS, DATA_DIR.

## עדכון השאלון
עורך השאלון (artifact עם db) → "העתק JSON לבוט" → `https://<שרת>/admin?token=<ADMIN_TOKEN>`. אפשרויות לכל שאלה: options[{ar ≤20 תווים, he}].

## ציות לפני השקה (סטטוס)
- בדיקה בנבו AI: מותר עקרונית, לא כמו שהוא. נדרש: הודעה והסכמה בערבית (בוצע), מסמך הגדרות מאגר, נוהל אבטחה, MFA, שמירה ומחיקה (תקנות 2017), התחייבויות בכתב מספקים בחו"ל (Anthropic, Meta, Google: בלי אימון/שימוש עצמי; לבדוק ElevenLabs), כללי סודיות 19–21, התחייבות סודיות של עובדים, אין נוסחי שידול (ס' 56). מומלץ ייעוץ פרטיות ואתיקה לפני השקה.
- מסמך ציות (מאגר, נוהל אבטחה, ספקים, משימות לבעלים) קיים כ-artifact בפרויקט.

## מגבלות ידועות
- הודעות יזומות מחוץ לחלון 24 שעות (תזכורת 3 ימים, הודעה למנהל) דורשות תבנית מאושרת. זמנית: המנהל שולח "תיקים" פעם ביום.
- אחסון קבצים בדיסק: לאב-טיפוס, לא לעשרות תיקים במקביל.
- עלות מוערכת (השוואת פלטפורמות): 360dialog €49 + Claude + ElevenLabs + שרת קטן, כ-₪300–500 לחודש ב-50 תיקים. הפלטפורמה טרם נבחרה סופית; הצעד הבא: מספר בדיקה של Meta ואחסון.