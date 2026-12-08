/**
 * Content of the "מדריך" part of the guide drawer.
 * Each chapter: a stable id, a title for the side index, and the body.
 * Link to the "נתוני יסוד" part with <RefLink to="hours">…</RefLink>
 * (keys: hours, overtime, rights, limitation, current).
 */
import type { ReactNode } from 'react';
import { RefLink } from './RefLink';

export interface GuideChapter {
  id: string;
  title: string;
  body: ReactNode;
}

export const GUIDE_CHAPTERS: GuideChapter[] = [
  {
    id: 'start',
    title: 'פתיחת תיק',
    body: (
      <p>
        במסך הבית: <b>תיק חדש</b> פותח תיק ריק, <b>פתיחת תיק</b> מציג את התיקים השמורים.
      </p>
    ),
  },
  {
    id: 'form',
    title: 'מילוי הטופס',
    body: (
      <p>
        סרגל הצד מציג את שלבי הטופס ואת שדות החובה החסרים. לחיצה על שלב פותחת אותו.
      </p>
    ),
  },
  {
    id: 'scope',
    title: 'היקף משרה ושכר',
    body: (
      <p>
        היקף המשרה מחושב לפי שעות השבוע בדפוס העבודה. הבסיסים והמקדמים מפורטים
        ב<RefLink to="hours">שעות, משרה ושכר</RefLink>, והתעריפים העדכניים
        ב<RefLink to="current">ערכים בתוקף היום</RefLink>.
      </p>
    ),
  },
  {
    id: 'overtime',
    title: 'שעות נוספות',
    body: (
      <p>
        המדרגות, שעות הלילה וחלון המנוחה מפורטים ב<RefLink to="overtime">שעות נוספות ומנוחה</RefLink>.
      </p>
    ),
  },
  {
    id: 'results',
    title: 'חישוב ותוצאות',
    body: (
      <p>
        <b>חשב זכויות</b> בסרגל העליון מריץ את החישוב. תקופות ההתיישנות מפורטות
        ב<RefLink to="limitation">התיישנות ומשכים</RefLink>, ושיעורים לפי ענף
        ב<RefLink to="rights">זכויות לפי ענף</RefLink>.
      </p>
    ),
  },
];
