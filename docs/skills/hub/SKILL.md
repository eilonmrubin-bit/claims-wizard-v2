---
name: hub
description: The hub (שער הכלים) of the Claims Wizard (אשף התביעות) - shared settings, local library + search, tool shelf - and the contract every other office tool (affidavit generator, case analyzer, future tools) follows to connect to it. Read before touching backend/app/hub or frontend/src/hub, and give this file to any other project that must talk to the wizard.
---

# השער לכל הכלים (Hub)

אשף התביעות הוא השער לכל כלי המשרד (מחולל תצהירים, מנתח תיקים וכל כלי עתידי). הכלים לא מדברים זה עם זה דרך
שיחות עם Claude: הקשר יושב **במחשב** ובקוד, בתיקייה קבועה אחת ובממשק מקומי אחד.

## כללים מוחלטים

1. **הכול נשאר במחשב.** שום מסמך של לקוח, טקסט מתוכו או נתון מהמאגר לא נשלח לענן או לבינה מלאכותית בענן (החלטת המשתמש, 12.12.2026).
2. **המאגר רק קורא.** לא מזיז, לא משנה, לא מעתיק ולא מוחק קבצים של המשתמש.
3. **השרת עונה רק למחשב עצמו** (127.0.0.1, אותו שומר `is_local_request` של כל השרת). דף אינטרנט של אתר אחר מקבל 403.
4. **כלי נפתח רק מתוך הרשימה הרשומה** (`tools.json`). אף בקשה לא יכולה להפעיל נתיב שלא נרשם בהגדרות.
5. **פורמטים יציבים.** כל שינוי שובר בקבצים או בממשק מעלה את `hub_api` / `format` / `SCHEMA_VERSION`. הוספת שדה מותרת; כלי חייב להתעלם משדות שאינו מכיר.

## איפה הכול נמצא

תיקייה אחת לכל משתמש Windows, **לא ב-OneDrive** (האינדקס מכיל טקסט ממסמכי לקוחות):

```
%LOCALAPPDATA%\ClaimsWizard\hub\
  hub.json         איפה האשף רץ ואיפה הקבצים (נכתב בכל הפעלה של האשף)
  office.json      הגדרות משותפות
  tools.json       מדף הכלים
  library.sqlite   המאגר + אינדקס החיפוש (SQLite, FTS5)
```

משתנה הסביבה `CLAIMS_WIZARD_HUB_DIR` מחליף את התיקייה (בדיקות, פיתוח).

### hub.json
```json
{"hub_api": 1, "app": "claims-wizard", "app_version": "0.20.1", "url": "http://127.0.0.1:8765",
 "hub_dir": "...", "files": {"settings": "...office.json", "tools": "...tools.json", "library": "...library.sqlite"},
 "cases_dir": "...\\Documents\\אשף התביעות\\תיקים", "pid": 1234, "written_at": "2026-12-16T15:30:00"}
```
`url` נכון רק כשהאשף פתוח: לפני שימוש בודקים `GET {url}/health`.

### office.json — הגדרות משותפות
```json
{"format": 1,
 "office": {"name": "", "address": "", "phone": "", "fax": "", "email": "", "lawyers": [{"name": "", "license": ""}]},
 "documents": {"font": "David", "font_size": 12, "line_spacing": 1.5, "align": "justify", "headings_bold": true},
 "wording_rules": ["..."]}
```
- ערכים מותרים: `font` ∈ David, Frank Ruehl, Arial, Times New Roman, Miriam, Narkisim; `font_size` ∈ 10–14; `line_spacing` ∈ 1, 1.15, 1.5, 2; `align` ∈ justify, right.
- ערך חסר או לא חוקי = ברירת המחדל. כל מפתח קיים תמיד בתשובת `GET /hub/settings`.
- נערך ב: הגדרות › משרד. כלי אחר **קורא** את הקובץ; כותב רק דרך `PUT /hub/settings`.
- הערה: כתב התביעה של האשף עדיין משתמש בתבנית שלו (David). חיבור הייצוא להגדרות המשותפות = שלב הבא, באישור המשתמש.

### tools.json — מדף הכלים
```json
{"format": 1, "tools": [{"id": "affidavits", "name": "מחולל תצהירים", "command": "C:\\...\\Affidavits.exe", "args": [], "kind": "program"}]}
```
- `kind`: `program` (exe / bat / cmd / py / lnk) או `address` (רק `http(s)://127.0.0.1` או `localhost`).
- נערך ב: הגדרות › כלים. מופיע במסך הבית מתחת לכפתורים הראשיים.

### library.sqlite — המאגר
טבלאות (קריאה בלבד לכלים אחרים: `sqlite3.connect("file:...?mode=ro", uri=True)`):

| טבלה | תוכן |
|---|---|
| `clients` | `case_id, case_name, worker_name, defendant_name, matter_id, matter_name, last_modified, has_results` |
| `documents` | `id, path, root, folder, name, ext, size, mtime_ns, modified, has_text, client_id, indexed_at` |
| `roots` | התיקיות שהמשתמש בחר (`path, label, added_at`) |
| `documents_fts` | FTS5 `(name, folder, body)`, `rowid = documents.id` |
| `clients_fts` | FTS5 `(case_id, text)` |
| `meta` | `schema_version`, `tokenizer`, `last_indexed` |

- טוקנייזר `trigram` (מוצא "טייח" בתוך "כטייח"); בלי תמיכה — `unicode61`. מילה של פחות מ-3 אותיות נחפשת ב-LIKE.
- טקסט נקרא מ-docx, xlsx, txt, md, csv. PDF, doc, תמונות, דוא"ל — לפי שם ותיקייה בלבד (קריאת PDF/סריקות = שלב הבא, מקומית בלבד).
- `client_id`: מסמך משויך ללקוח כששם העובד המלא (5 תווים ומעלה) מופיע בנתיב התיקייה.
- עדכון: בכל הפעלה של האשף ברקע, ובלחיצה "עדכון המאגר". קובץ נקרא מחדש רק אם גודלו או זמן השינוי השתנו. תיקייה שאינה זמינה כרגע (כונן מנותק) שומרת את המסמכים שלה.
- מחיקת `library.sqlite` בטוחה תמיד: נבנה מחדש.

## הממשק המקומי (`/hub`)

| בקשה | מה עושה |
|---|---|
| `GET /hub/info` | כמו hub.json |
| `GET /hub/settings` / `PUT /hub/settings` | הגדרות משותפות (עדכון חלקי לפי קטע: office / documents / wording_rules) |
| `GET /hub/tools` / `PUT /hub/tools` | מדף הכלים |
| `POST /hub/tools/{id}/open` `{"client_id"?}` | פתיחת כלי רשום |
| `GET /hub/search?q=&kind=clients\|documents\|folders&limit=` | חיפוש (`folders` = רק שמות תיקיות, תיק אחד לכל תוצאה); קטע ההתאמה מסומן `[[ ]]` (`marks` בתשובה) |
| `GET /hub/industries`, `GET /hub/search/industry?industry=` | תיקים לפי ענף: לקוחות האשף עם אותו `industry` + תיקיות תיק (התיקייה הראשונה מתחת לשורש שאינה תיקיית שנה) שיש בהן מסמכים עם מילות הענף (`app/hub/industry_terms.py`, אוצר מילים בלבד, לא כללים משפטיים) |
| `GET /hub/clients` | כל הלקוחות + מספר המסמכים המשויכים |
| `GET /hub/clients/{case_id}` | הקלט השמור של הלקוח (SSOT.input) + המסמכים שלו |
| `GET /hub/library/status`, `POST /hub/library/refresh` | מצב המאגר / עדכון ברקע |
| `GET/PUT /hub/library/roots` | תיקיות המאגר |
| `POST /hub/documents/open` `{"path"}` | פתיחת מסמך — רק מסמך שקיים במאגר |
| `POST /hub/folders/open` `{"path"}` | פתיחת תיקייה בסייר הקבצים — רק בתוך תיקיות המאגר |
| `POST /hub/pick` `{"kind": "folder"\|"program"}` | תיבת בחירה של Windows |

## כשהאשף פותח כלי

תוכנה (`program`) מקבלת משתני סביבה:
- `CLAIMS_WIZARD_URL` — כתובת האשף (לקריאה ל-`/hub`)
- `CLAIMS_WIZARD_HUB` — תיקיית ה-hub
- `CLAIMS_WIZARD_CLIENT` — מזהה הלקוח, אם נבחר

כתובת (`address`) מקבלת `?wizard=<url>&client=<id>`. קיצור דרך (`.lnk`) לא מקבל משתנים: הכלי קורא את `hub.json`.

## איך כלי חדש מתחבר (לפרויקטים אחרים)

1. קורא `%LOCALAPPDATA%\ClaimsWizard\hub\hub.json`. אין קובץ = האשף לא הותקן; הכלי עובד לבד.
2. סגנון מסמכים, פרטי משרד וכללי ניסוח — מ-`office.json` (או `GET /hub/settings`). לא מחזיק עותק משלו.
3. נתוני לקוח — `GET /hub/clients/{id}` כשהאשף פתוח; אחרת קובץ ה-`.case` בתיקיית `cases_dir` (JSON, שדה `input`).
4. חיפוש מסמכים — `GET /hub/search` או קריאה ישירה ל-`library.sqlite` במצב קריאה בלבד.
5. נרשם במדף דרך הגדרות › כלים (המשתמש בוחר את קובץ התוכנה).
6. לא שולח שום מסמך או טקסט ממסמך מחוץ למחשב.

## קוד

- `backend/app/hub/`: `paths.py`, `shared_settings.py`, `tools.py`, `library.py`, `text_extract.py`, `api.py`. `launcher.py` כותב `hub.json` ומפעיל עדכון מאגר אחרי שהשרת עלה.
- `frontend/src/hub/`: `api.ts`, `LibrarySearchDialog.tsx` (מסך הבית › חיפוש במאגר), `OfficeSettings.tsx`, `LibrarySettings.tsx`, `ToolsSettings.tsx` (הגדרות › משרד / מאגר / כלים).
- בדיקות: `backend/tests/test_hub.py`.

## שלבים הבאים (לא מומשו)

- קריאת טקסט מ-PDF וסריקות (OCR מקומי בלבד).
- חיבור ייצוא כתב התביעה והנספח להגדרות המשותפות (גופן, פרטי משרד) — שינוי במסמך המופק, באישור המשתמש.
- מדף הכלים לפי ההדמיה המאושרת (שרשור "לעצב מסך בית עם מדף כלים").
- שיוך מסמכים ללקוח לפי בחירה ידנית, לא רק לפי שם תיקייה.
