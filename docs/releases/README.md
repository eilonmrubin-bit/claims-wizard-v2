# גרסאות ועדכונים

## מספור

מספר גרסה אחד לכל התוכנה, בפורמט `X.Y.Z` (ראו "גרסאות" ב-`docs/skills/claims-wizard-spec/SKILL.md`).
המספר נמצא ב-`backend/app/__init__.py` (`__version__`), ומשוכפל ב-`backend/pyproject.toml` וב-`frontend/package.json`.
כל עוד X הוא 0 — התוכנה בבטא ("גרסה 0.10.0 (בטא)"). ההשקה הרשמית: 1.0.0.

## הוצאת גרסה

0. בדיקה משפטית ממוקדת מול נבו של מה שהגרסה משנה, ודוח ב-`docs/legal-review/reports/vX.Y.Z.md` (הנוהל: "בדיקה משפטית מול נבו" ב-`docs/skills/claims-wizard-spec/SKILL.md`). שינוי משפטי שלא אושר ע"י המשתמש לא נכנס לגרסה.
1. מעלים את מספר הגרסה בשלושת הקבצים.
2. כותבים את `docs/releases/vX.Y.Z.md`: מה השתנה, בעברית פשוטה. הטקסט מוצג למשתמשים בפס העדכון.
3. ממזגים ל-main ודוחפים תג `vX.Y.Z` על main. בלי גיט: ב-GitHub, Actions ← release ← "Run workflow" (על main). התג נוצר לפי מספר הגרסה.
4. GitHub Actions (`.github/workflows/release.yml`) מריץ את הבדיקות, בונה את `ClaimsWizard.exe` על Windows ומפרסם אותו בעמוד ה-Releases.

## מה קורה אצל המשתמשים

בכל פתיחה התוכנה שואלת את GitHub מה הגרסה האחרונה. אם יש חדשה יותר — מופיע פס "יש גרסה חדשה" עם "עדכן עכשיו".
לחיצה מורידה את הקובץ, מחליפה את התוכנה (הישנה נשמרת זמנית בשם `*.old` ונמחקת בפתיחה הבאה) ומפעילה מחדש באותו חלון.
בלי אינטרנט לא מוצג דבר. התיקים לא נוגעים בעדכון.

הורדה ראשונה: https://github.com/eilonmrubin-bit/claims-wizard-v2/releases/latest
