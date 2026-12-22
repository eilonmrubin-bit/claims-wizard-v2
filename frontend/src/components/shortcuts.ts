/** Keyboard shortcuts shown in Settings › קיצורי מקלדת and in the guide (ShortcutTable). */
export type Combo = string[]; // keys pressed together
export interface Shortcut { action: string; combos: Combo[] } // combos are alternatives
export interface ShortcutGroup { key: string; title: string; items: Shortcut[]; help?: boolean }

export const SHORTCUT_GROUPS: ShortcutGroup[] = [
  {
    key: 'general',
    title: 'כללי',
    items: [
      { action: 'שמירה', combos: [['Ctrl', 'S']] },
      { action: 'חיפוש', combos: [['Ctrl', 'F']] },
      { action: 'בטל', combos: [['Ctrl', 'Z']] },
      { action: 'בצע שוב', combos: [['Ctrl', 'Y'], ['Ctrl', 'Shift', 'Z']] },
      { action: 'הסבר על השדה שבו עומד הסמן', combos: [['F1']] },
      { action: 'מסך מלא', combos: [['F11']] },
      { action: 'גודל תצוגה', combos: [['Ctrl', 'גלגלת העכבר']] },
    ],
  },
  {
    key: 'week',
    title: 'עורך הדפוסים: לוח השבוע',
    items: [
      { action: 'העתק יום', combos: [['Ctrl', 'C']] },
      { action: 'הדבק', combos: [['Ctrl', 'V']] },
      { action: 'נקה', combos: [['Delete']] },
      { action: 'מעבר בין ימים', combos: [['→'], ['←']] },
      { action: 'בחירת כמה ימים', combos: [['Ctrl', 'לחיצה'], ['Shift', 'לחיצה'], ['Shift', '→ ←']] },
      { action: 'סיום העתקה', combos: [['Esc']] },
    ],
  },
  {
    key: 'cycle',
    title: 'דפוס מחזורי: שבוע שלם',
    help: true,
    items: [
      { action: 'העתק שבוע', combos: [['Ctrl', 'C']] },
      { action: 'הדבק שבוע', combos: [['Ctrl', 'V']] },
    ],
  },
];

