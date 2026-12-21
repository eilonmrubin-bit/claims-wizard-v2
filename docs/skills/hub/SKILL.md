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
4. **מפתח והרשאות לכל כלי** (`app/hub/access.py`). כל בקשה ל-`/hub` (חוץ מ-`/hub/info`) צריכה אחד מאלה:
   מסכי האשף עצמו (דפדפן מסמן `Sec-Fetch-Site: same-origin`, ואתר אחר לא יכול לזייף זאת), או כותרת
   `X-Claims-Wizard-Key` עם המפתח של כלי רשום. בלי מפתח = 401. הרשאה חסרה = 403.
   - הרשאות כלי (`permissions` ב-`tools.json`): `clients` (רשימת לקוחות ופרטי לקוח), `library` (חיפוש, ענפים, מצב המאגר). ברירת מחדל לכלי חדש: `["clients"]`. הגדרות המשרד (`GET /hub/settings`) פתוחות לכל כלי רשום.
   - פעולות של המשתמש בלבד (עריכת הגדרות, כלים, תיקיות מאגר, פתיחת מסמכים/תיקיות, תיבות בחירה, יומן הגישה) — רק ממסכי האשף.
   - המפתחות ב-`keys.json` (מפתח אקראי לכל כלי). לא מוצגים במסך ולא מוחזרים בשום תשובה. הסרת כלי מוחקת את המפתח שלו.
   - **יומן גישה** `access-log.jsonl`: שורה לכל בקשה של כלי (מועד, משתמש Windows, כלי, פעולה, מזהה לקוח, מספר תוצאות, אושר/נחסם). לעולם לא מילות חיפוש או תוכן. נשמרות 5,000 השורות האחרונות. `GET /hub/access-log` (מסכי האשף בלבד); הגדרות › כלים › יומן גישה.
   - גבול ההגנה: מגן מפני אתרים ותוכנות לא רשומות. לא מפני נוזקה שרצה באותו משתמש Windows (היא יכולה לקרוא קבצים ישירות): נגדה — כניסה ל-Windows, BitLocker, אנטי-וירוס.
5. **כלי נפתח רק מתוך הרשימה הרשומה** (`tools.json`). אף בקשה לא יכולה להפעיל נתיב שלא נרשם בהגדרות.
6. **פורמטים יציבים.** כל שינוי שובר בקבצים או בממשק מעלה את `hub_api` / `format` / `SCHEMA_VERSION`. הוספת שדה מותרת; כלי חייב להתעלם משדות שאינו מכיר.

## איפה הכול נמצא

תיקייה אחת לכל משתמש Windows, **לא ב-OneDrive** (האינדקס מכיל טקסט ממסמכי לקוחות):

```
%LOCALAPPDATA%\ClaimsWizard\hub\
  hub.json         איפה האשף רץ ואיפה הקבצים (נכתב בכל הפעלה של האשף)
  office.json      הגדרות משותפות
  tools.json       מדף הכלים (+ הרשאות לכל כלי)
  keys.json        מפתח גישה סודי לכל כלי (לא לפתוח, לא להעתיק)
  access-log.jsonl יומן גישה של הכלים
  library.sqlite   המאגר + אינדקס החיפוש (SQLite, FTS5)
```

משתנה הסביבה `CLAIMS_WIZARD_HUB_DIR` מחליף את התיקייה (בדיקות, פיתוח).

### hub.json
```json
{"hub_api": 1, "app": "claims-wizard", "app_version": "0.20.2", "url": "http://127.0.0.1:8765",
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
{"format": 1, "tools": [{"id": "affidavits", "name": "מחולל תצהירים", "command": "C:\\...\\Affidavits.exe", "args": [], "kind": "program", "permissions": ["clients"]}]}
```
- `kind`: `program` (exe / bat / cmd / py / lnk) או `address` (רק `http(s)://127.0.0.1` או `localhost`).
- נערך ב: הגדרות › כלים. מופיע בסוף מדף הכלים שבמסך הבית.

## מדף הכלים במסך הבית (21.12.2026)

מסך הבית = מדף כרטיסים לפי סדר העבודה על תיק (ההדמיה שאושרה 16.12.2026: סמל, כותרת וכפתורים, בלי שורות הסבר).
מה כל כרטיס עושה בפועל:

| כרטיס | פעולה |
|---|---|
| מנהל התיקים | לקוח חדש, תיקים שמורים |
| קליטת לקוחות | שאלונים חדשים (מקומי, מתיקיית הדרייב), צ'אט הקליטה (פרויקט Claude) |
| כתב תביעה / נספח חישובים | בחירת לקוח ← הפקה, כמו ברשימת הלקוחות |
| הכנה לתצהיר | רק כתב תביעה שהופק באשף (סימון נסתר, למטה). הכנת תצהיר = פתיחת עמוד עורך התצהירים בחשבון Claude (הקובץ לא נשלח מהאשף; המשתמש גורר אותו לשם). פירוט חישובים = האקסל המפורט לתצהיר |
| ניתוח תיק, מחולל כתבי טענות | פתיחת הפרויקט / העמוד בחשבון Claude |
| חיפוש במאגר, רקע נורמטיבי, מדריך | כמו בסרגל העליון |

- כלי Claude (עמודים ופרויקטים ב-claude.ai) אינם תוכנות במחשב: הכתובות קבועות בקוד ב-`app/hub/office_tools.py`,
  ו-`POST /hub/office-tools/{id}/open` (מסכי האשף בלבד) פותח רק כתובת מהרשימה, בדפדפן ברירת המחדל. הקישורים נפתחים רק
  למשתמש המחובר לחשבון. לפרויקטים "ניתוח תיק" ו"צ'אט קליטת לקוחות" עדיין אין כתובת ישירה: נפתחת רשימת הפרויקטים.
- **סימון נסתר בכתב התביעה** (`app/export/claim_marker.py`): מאפייני מסמך מותאמים (`docProps/custom.xml`):
  `ClaimsWizardDocument=claim`, `ClaimsWizardVersion`, `ClaimsWizardCaseId`. לא נראה במסמך, ו-Word שומר אותו בעריכה.
  `POST /affidavit/check?name=` (גוף = הקובץ) מחזיר `{wizard, case_id, client_name, worker_name}`; הקובץ נקרא בזיכרון בלבד.
  כתבי תביעה מלפני הסימון (עד 0.20.7) מזוהים לפי שם הקובץ ברשימת הייצוא (`exports.json`).
- כרטיסים ב-`frontend/src/components/home/` (`ShelfTool`, `AffidavitCard`, `ClientPicker`, `officeTools.ts`, `shelf.css`).

### library.sqlite — המאגר
טבלאות (לשימוש האשף; כלים אחרים ניגשים דרך `/hub` בלבד):

| טבלה | תוכן |
|---|---|
| `clients` | `case_id, case_name, worker_name, defendant_name, matter_id, matter_name, last_modified, has_results` |
| `documents` | `id, path, root, folder, name, ext, size, mtime_ns, modified, has_text, client_id, indexed_at` |
| `roots` | התיקיות שהמשתמש בחר (`path, label, added_at`) |
| `documents_fts` | FTS5 `(name, folder, body)`, `rowid = documents.id` |
| `clients_fts` | FTS5 `(case_id, text)` |
| `lp_folders` | שמות תיקיות היכל המשפט: `path, client, client_number, case_name, case_type, court_case` (תיקיית לקוח: `case_name` ריק) |
| `meta` | `schema_version` (3), `tokenizer`, `last_indexed`, `text_suffixes`, `lp_root_added` |

- טוקנייזר `trigram` (מוצא "טייח" בתוך "כטייח"); בלי תמיכה — `unicode61`. מילה של פחות מ-3 אותיות נחפשת ב-LIKE.
- טקסט נקרא מ-docx, doc (Word 97-2003, טבלת החלקים לפי [MS-DOC], `olefile`), pdf (שכבת הטקסט, עד 200 עמודים, `pypdf`; שורה שהעברית בה בסדר חזותי — רוב המילים מתחילות באות סופית — נהפכת), xlsx, txt, md, csv. סריקות ותמונות, rtf, דוא"ל — לפי שם ותיקייה בלבד (OCR = שלב הבא, מקומית בלבד). קובץ מוצפן או פגום = שם בלבד.
- סוג קובץ שנוסף לקריאה: מסמכים שלו שנרשמו בעבר בלי טקסט נקראים מחדש בהפעלה הבאה (`meta.text_suffixes`). שדרוג מגרסה 2 מוסיף את `lp_folders` בלבד; התיקיות שנבחרו והמסמכים נשמרים.
- תיקיות שלא נקראות: שמתחילות ב-`.`, `$`, `~`, ו-`node_modules`, `__pycache__`, `System Volume Information`, `סל מחזור` (המסמכים שנמחקו בהיכל המשפט).
- `client_id`: מסמך משויך ללקוח כששם העובד המלא (5 תווים ומעלה) מופיע בנתיב התיקייה, או כשהמסמך בתיקיית לקוח של היכל המשפט ששמו אותן מילים (בכל סדר) כשם העובד.
- תוצאות: תיקייה של היכל המשפט מוצגת בשם הלקוח (`title`), עם `subtitle` (סוג התיק · שם התיק · מספר בבית הדין, או "לקוח מספר N") ו-`source: "lawpalace"`. מסמך מקבל `case` = הלקוח והתיק שאליהם הוא שייך.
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
| `GET /hub/access-log?limit=` | יומן הגישה, החדש ראשון (מסכי האשף בלבד) |
| `GET /hub/library/status`, `POST /hub/library/refresh` | מצב המאגר / עדכון ברקע |
| `GET/PUT /hub/library/roots` | תיקיות המאגר |
| `POST /hub/documents/open` `{"path"}` | פתיחת מסמך — רק מסמך שקיים במאגר |
| `POST /hub/folders/open` `{"path"}` | פתיחת תיקייה בסייר הקבצים — רק בתוך תיקיות המאגר |
| `GET/PUT /hub/lawpalace` | תיקיית היכל המשפט (ברירת מחדל `C:\lp`, נשמר ב-`lawpalace.json`) |
| `POST /hub/lawpalace/check` | בדיקת מבנה היכל המשפט: דוח "בדיקת היכל המשפט.txt" בשולחן העבודה (מסכי האשף בלבד) |
| `POST /hub/pick` `{"kind": "folder"\|"program"}` | תיבת בחירה של Windows |

## כשהאשף פותח כלי

תוכנה (`program`) מקבלת משתני סביבה:
- `CLAIMS_WIZARD_URL` — כתובת האשף (לקריאה ל-`/hub`)
- `CLAIMS_WIZARD_HUB` — תיקיית ה-hub
- `CLAIMS_WIZARD_CLIENT` — מזהה הלקוח, אם נבחר
- `CLAIMS_WIZARD_KEY` — מפתח הגישה של הכלי. שולחים אותו בכל בקשה בכותרת `X-Claims-Wizard-Key`. לא שומרים אותו בקובץ ולא כותבים אותו ליומן.

כתובת (`address`) מקבלת `?wizard=<url>&client=<id>#key=<key>` (אחרי `#`: הדפדפן לא שולח אותו לשום מקום). קיצור דרך (`.lnk`) לא מקבל משתנים ולכן גם לא מפתח: הכלי קורא רק את `hub.json` ואת `office.json`. כדי לקבל נתוני לקוחות — לרשום את קובץ התוכנה עצמו.

## איך כלי חדש מתחבר (לפרויקטים אחרים)

1. קורא `%LOCALAPPDATA%\ClaimsWizard\hub\hub.json`. אין קובץ = האשף לא הותקן; הכלי עובד לבד.
2. סגנון מסמכים, פרטי משרד וכללי ניסוח — מ-`office.json` (או `GET /hub/settings`). לא מחזיק עותק משלו.
3. נתוני לקוח — רק `GET /hub/clients/{id}` עם המפתח, כשהכלי נפתח מהאשף. לא קוראים את קבצי ה-`.case` ישירות (עוקף את ההרשאות והיומן).
4. חיפוש מסמכים — רק `GET /hub/search` עם המפתח ועם הרשאת `library`. לא קוראים את `library.sqlite` ישירות.
5. נרשם במדף דרך הגדרות › כלים (המשתמש בוחר את קובץ התוכנה).
6. לא שולח שום מסמך או טקסט ממסמך מחוץ למחשב.

## קוד

- `backend/app/hub/`: `paths.py`, `shared_settings.py`, `tools.py`, `access.py`, `library.py`, `text_extract.py`, `api.py`. `launcher.py` כותב `hub.json` ומפעיל עדכון מאגר אחרי שהשרת עלה.
- `frontend/src/hub/`: `api.ts`, `LibrarySearchDialog.tsx` (מסך הבית › חיפוש במאגר), `OfficeSettings.tsx`, `LibrarySettings.tsx`, `ToolsSettings.tsx` + `AccessLog.tsx` (הגדרות › משרד / מאגר / כלים).
- בדיקות: `backend/tests/test_hub.py`, `backend/tests/test_hub_access.py`, `backend/tests/test_hub_lawpalace.py`; קבצים לדוגמה (doc, pdf) ב-`backend/tests/data/hub/`.

## היכל המשפט (`app/hub/lawpalace.py`)

- המסמכים: `C:\lp\Docs\DOC<מספר לקוח 5 ספרות>\<קוד סוג>\<תת-תיק>`. השמות במסדי Access (`OFFICE.MDB`: טבלת `CLIENT`, `TIK26..TIK32`; `MDOCS.MDB`: `DOCS`). מקור: סקיל החשבון `affidavit-editor-case-repository`.
- **בדיקת מבנה** (שלב 1): כל MDB שבתיקייה עצמה (לא BakMDB) מועתק לתיקייה זמנית `hub\lp-check`, נקרא מהעותק ב-PowerShell (OleDb: ACE ב-64 ביט, אחרת Jet 4.0 ב-32 ביט) ונמחק מיד. **שום דבר לא נכתב לתיקיית היכל המשפט** (פתיחת המקור הייתה יוצרת קובץ נעילה .ldb שם). זה החריג היחיד לכלל "המאגר לא מעתיק": עותק זמני מקומי, נמחק בסוף.
- הדוח: שמות טבלאות ועמודות, סוג, מספר שורות, אורך מרבי של טקסט, ולכל עמודה מספרית — כמה מספרי תיקיות DOC היא מכילה. **אף ערך משורה לא יוצא מהסקריפט.**
- **לקוחות** (`clients()`, לשאלונים חדשים): OFFICE.MDB מועתק ל-`hub\lp-clients`, נקראת טבלת CLIENT (1,544 שורות במשרד,
  כמספר תיקיות ה-DOC), ורק העמודות ID (מספר זהות, טקסט עד 10 תווים), F_NAME ו-L_NAME. שמות העמודות אומתו בדוח המבנה של
  המשרד ב-20.12.2026; גם הקוד בפייתון מסנן שוב. מספר זהות = 7-10 ספרות. הערכים נשארים בזיכרון (מטמון עד שהקובץ משתנה),
  לא נכתבים ולא נשלחים; העותק נמחק. מחוץ ל-Windows או בלי OFFICE.MDB: רשימה ריקה.
- **שמות התיקיות** (`folder_labels()` → `build_labels()`, שלב 2, נבנה 21.12.2026 באישור המשתמש): לפי דוח המבנה של המשרד (20.12.2026):
  `CLIENT.ClientID` = מספר תיקיית ה-DOC (1,519 מתוך 1,545 תיקיות), `F_NAME` + `L_NAME` = שם הלקוח, `NUM` = מספר הלקוח בהיכל המשפט.
  `TIK26..TIK32` = התיקים, טבלה לכל סוג: `ClientID`, `NUM` (תת-התיק), `F_NAME` + `L_NAME` (שם התיק), `DOCSDIR` (תיקיית התיק),
  `CaseDisplayIdentifier` (מספר בבית הדין). `MTIK`: `ID` (קוד הסוג = מספר הטבלה ותיקיית הסוג) ו-`TEUR` (שם הסוג).
  תיקיית תיק = `DOCSDIR` אם יש בו `DOC<מספר>\<סוג>\<תת-תיק>`, אחרת `DOC<ClientID>\<מספר הטבלה>\<NUM>`. רק תיקיות שקיימות בדיסק נרשמות.
  נקראות רק העמודות האלה, לפי טבלה (`_LABEL_SPECS`): **לא מספר זהות** (`ID` נקרא רק ב-MTIK), לא כתובת, טלפון או הערות.
  עותק זמני `hub\lp-labels`, נמחק מיד. השמות נשמרים ב-`library.sqlite` (`lp_folders`) לחיפוש, במחשב בלבד. קריאה שנכשלה (קובץ נעול) — השמות הקודמים נשארים.
- **תיקיית המסמכים במאגר**: בעדכון המאגר הראשון שבו `<תיקיית היכל המשפט>\Docs` נמצאת, היא נוספת לתיקיות המאגר בשם "היכל המשפט" (`add_lawpalace_root`), פעם אחת. משתמש שהסיר אותה בהגדרות — היא לא חוזרת.

## שלבים הבאים (לא מומשו)

- קריאת טקסט מסריקות ותמונות (OCR מקומי בלבד), ומ-rtf.
- חיבור ייצוא כתב התביעה והנספח להגדרות המשותפות (גופן, פרטי משרד) — שינוי במסמך המופק, באישור המשתמש.
- כתובות ישירות לפרויקטים "ניתוח תיק" ו"צ'אט קליטת לקוחות" (מהמשתמש).
- שיוך מסמכים ללקוח לפי בחירה ידנית, לא רק לפי שם תיקייה.
