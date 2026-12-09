# אשף התביעות

מחשבון זכויות עובדים לפי דיני העבודה בישראל, ומחולל כתבי תביעה.
מזינים תקופות העסקה, דפוסי עבודה ושכר; התוכנה מחשבת שעות נוספות, דמי חגים, חופשה, הבראה, פיצויים, פנסיה,
קרן השתלמות, נסיעות, אש"ל והשלמת שכר מינימום, מחילה התיישנות וניכויים, ומציגה סיכום תביעה.
החישוב דטרמיניסטי: אותו קלט נותן תמיד אותה תוצאה.

גרסת בטא (0.x). תוכנת Windows שנפתחת בלחיצה כפולה, בלי התקנה ובלי אתר.

## למשתמשים

- הורדה: [Releases — הגרסה האחרונה](https://github.com/eilonmrubin-bit/claims-wizard-v2/releases/latest), הקובץ `ClaimsWizard.exe`.
- מכאן והלאה התוכנה מתעדכנת בעצמה (פס "יש גרסה חדשה" בפתיחה).
- מדריך שימוש: בתוך התוכנה, כפתור **מדריך** בסרגל העליון.
- התיקים נשמרים בתיקייה `תיקים` ליד קובץ התוכנה. שליחת תיק לאדם אחר: כפתור **שליחה** בתיקים השמורים (קובץ `.ashaf`).

## למפתחים

| חלק | טכנולוגיה | תיקייה |
|---|---|---|
| חישוב ו-API | Python 3.12, FastAPI, Poetry | `backend/` |
| ממשק | React, Vite, Ant Design, TypeScript | `frontend/` |
| מפרט (מקור האמת) | Markdown | `docs/skills/` |
| הערות גרסה | Markdown | `docs/releases/` |

הרצה בפיתוח (Windows): `run_dev.bat`. ידנית:

```
cd backend  && poetry install && poetry run uvicorn app.main:app --reload --port 8000
cd frontend && npm install    && npm run dev        # http://localhost:5173
```

בדיקות:

```
cd backend  && poetry run pytest
cd frontend && npx tsc -b && npm run lint
```

בניית קובץ הפעלה מקומי: `build_exe.bat`. גרסה רשמית נבנית ב-GitHub Actions (`.github/workflows/release.yml`) עם דחיפת תג `vX.Y.Z`; ראו `docs/releases/README.md`.

לפני כל שינוי: `CLAUDE.md` והסקיל של המודול ב-`docs/skills/`. הסקיל גובר על הקוד.
