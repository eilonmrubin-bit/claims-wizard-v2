/**
 * Glossary entries ("מונחים" chapter of the guide).
 * Definitions follow docs/skills/overtime-calculation/SKILL.md (stages 4, 7, 8); values that
 * are settings are not repeated here, the base data shows them.
 */
import type { ReactNode } from 'react';
import { guideAnchor } from './anchors';

export interface Term { id: string; title: string; body: ReactNode; aliases: string[] }

export const TERMS: Term[] = [
  {
    id: 'rest-day',
    title: 'יום מנוחה',
    aliases: ['יום המנוחה', 'יום מנוחה'],
    body: <>היום השבועי שבו העובד אינו עובד: שבת, שישי או ראשון. נבחר ב<b>הגדרות כלליות</b>.</>,
  },
  {
    id: 'rest-window',
    title: 'חלון מנוחה',
    aliases: ['חלון המנוחה', 'חלון מנוחה'],
    body: (
      <>
        36 שעות רצופות בכל שבוע, שכוללות את יום המנוחה כולו. כשיום המנוחה הוא שבת: מכניסת השבת ועד צאתה, לפי המחוז.
        מתוך המיקומים האפשריים נבחר זה שכולל הכי מעט שעות עבודה. כל חג הוא חלון מנוחה נוסף, מכניסתו ועד צאתו.
        שעות עבודה בתוך החלון משולמות בתעריף מנוחה.
      </>
    ),
  },
  {
    id: 'rest-eve',
    title: 'ערב מנוחה',
    aliases: ['ערב יום מנוחה', 'ערב יום המנוחה', 'ערב מנוחה'],
    body: (
      <>
        24 השעות שלפני כניסת יום המנוחה. כשיום המנוחה הוא שבת: 24 השעות שלפני כניסת השבת. כשהוא שישי או ראשון: היום שלפניו.
        גם ערב חג הוא ערב מנוחה. במשמרת של ערב מנוחה הסף היומי מופחת.
      </>
    ),
  },
  {
    id: 'night-shift',
    title: 'משמרת לילה',
    aliases: ['משמרת לילה', 'משמרת של לילה'],
    body: <>משמרת שלפחות 2 שעות ממנה בין 22:00 ל-06:00. הסף היומי בה מופחת.</>,
  },
  {
    id: 'daily-threshold',
    title: 'סף יומי',
    aliases: ['הסף היומי'],
    body: (
      <>
        מספר השעות במשמרת שמעליו כל שעה היא שעה נוספת. תלוי בשבוע העבודה (5 או 6 ימים), ומופחת בערב מנוחה ובמשמרת לילה.
        בערב מנוחה שהוא גם משמרת לילה הסף אינו מופחת פעמיים.
      </>
    ),
  },
  {
    id: 'weekly-threshold',
    title: 'סף שבועי',
    aliases: ['הסף השבועי'],
    body: <>מספר השעות בשבוע שמעליו שעות נוספות, גם אם אף משמרת לא עברה את הסף היומי.</>,
  },
  {
    id: 'rest-rate',
    title: 'תעריף מנוחה',
    aliases: ['תעריף מנוחה'],
    body: <>התעריף לשעות שבתוך חלון המנוחה: שעה רגילה, שעה נוספת ראשונה ושעה נוספת נוספת, כל אחת בשיעור משלה.</>,
  },
];

export const termAnchor = (id: string) => guideAnchor(`term-${id}`);

