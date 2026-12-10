import type { FormSection } from '../components/formSections';

/** דברי הסבר: הפסקות לפי חוק שעות עבודה ומנוחה (סעיף 20) */
export const BREAK_LAW_NOTE =
  'הזינו את ההפסקה שהעובד קיבל בפועל. לפי חוק שעות עבודה ומנוחה, ביום עבודה של 6 שעות ומעלה מגיעה הפסקה של 45 דקות, מתוכן לפחות 30 ברציפות. ' +
  'ההפסקה אינה חלק משעות העבודה, אלא אם העובד נדרש להישאר במקום העבודה בזמנה. אם העובד לא קיבל הפסקה, או נדרש להישאר זמין – הזינו 0. ' +
  'התוכנה אינה מוסיפה הפסקה מעצמה.';

export const FORM_SECTIONS: FormSection[] = [
  { key: 'case', title: 'פרטי תיק' },
  { key: 'personal', title: 'פרטי עובד' },
  { key: 'defendant', title: 'פרטי נתבע' },
  { key: 'employment', title: 'תקופות העסקה' },
  { key: 'patterns', title: 'דפוסי עבודה' },
  { key: 'salary', title: 'מדרגות שכר' },
  { key: 'settings', title: 'הגדרות כלליות' },
  { key: 'seniority', title: 'ותק ענפי' },
  { key: 'toggles', title: 'זכויות נתבעות' },
  { key: 'deductions', title: 'הפרשות מעסיק' },
  { key: 'alternatives', title: 'תחשיבים חלופיים' },
  { key: 'claim_document', title: 'כתב תביעה' },
];

// Plausible gross ranges per salary type; outside them the amount was likely entered with the wrong type
export const SALARY_PLAUSIBLE_RANGE: Record<string, { min: number; max: number; label: string }> = {
  hourly: { min: 15, max: 300, label: 'לשעה' },
  daily: { min: 100, max: 3000, label: 'ליום' },
  per_shift: { min: 100, max: 3000, label: 'למשמרת' },
  monthly: { min: 2000, max: 60000, label: 'לחודש' },
};
