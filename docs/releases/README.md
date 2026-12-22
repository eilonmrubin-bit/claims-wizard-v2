# גרסאות ועדכונים

## מספור

הכללים (איזה חלק במספר עולה, איך כותבים הערות גרסה ומה נדרש לפני פרסום): `docs/skills/releases/SKILL.md`.

## הוצאת גרסה

0. בדיקה משפטית ממוקדת מול נבו של מה שהגרסה משנה, ודוח ב-`docs/legal-review/reports/vX.Y.Z.md` (הנוהל: "בדיקה משפטית מול נבו" ב-`docs/skills/claims-wizard-spec/SKILL.md`). שינוי משפטי שלא אושר ע"י המשתמש לא נכנס לגרסה.
1. מעלים את מספר הגרסה ב-`backend/app/__init__.py`, ב-`backend/pyproject.toml`, ב-`frontend/package.json` וב-`frontend/package-lock.json` (בשני מקומות).
2. עוברים על `docs/releases/vX.Y.Z.md`, שנכתב במהלך העבודה: מאחדים כפילויות ומסדרים. הטקסט מוצג למשתמשים בפס העדכון.
3. ממזגים ל-main ודוחפים תג `vX.Y.Z` על main. בלי גיט: ב-GitHub, Actions ← release ← "Run workflow" (על main). התג נוצר לפי מספר הגרסה.
4. GitHub Actions (`.github/workflows/release.yml`) מריץ את הבדיקות, בונה את `ClaimsWizard.exe` על Windows ומפרסם אותו בעמוד ה-Releases.

## מה קורה אצל המשתמשים

בכל פתיחה התוכנה שואלת את GitHub מה הגרסה האחרונה. אם יש חדשה יותר — מופיע פס "יש גרסה חדשה" עם "עדכן עכשיו".
לחיצה מורידה את הקובץ, מחליפה את התוכנה (הישנה נשמרת זמנית בשם `*.old` ונמחקת בפתיחה הבאה) ומפעילה מחדש באותו חלון.
בלי אינטרנט לא מוצג דבר. התיקים לא נוגעים בעדכון.

הורדה ראשונה: https://github.com/eilonmrubin-bit/claims-wizard-v2/releases/latest
