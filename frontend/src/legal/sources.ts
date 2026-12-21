/**
 * Legal sources for every legal rule the results screen applies: one central map.
 *
 * The results screen shows them in the "?" next to each section's title (legal/LegalSourceTip.tsx).
 * Rule: a source goes in only after it was checked against the order or statute itself
 * (official Yalkut HaPirsumim scan, statute text) or approved by the user. No source → leave the
 * rule out and list it in docs/skills/legal-sources/SKILL.md §Open.
 *
 * Adding an industry or a rule: add the order to ORDERS, then an entry under the topic's
 * `byIndustry`. An industry entry with the same `key` as a general entry replaces it; a new key
 * is added after the general ones. A general rule that does not hold in an industry must be
 * replaced there by that industry's own rule and source.
 */

export interface LegalSource {
  /** Stable id inside the topic: an industry entry with the same key replaces the general one */
  key: string;
  /** The rule, as a short full sentence */
  rule: string;
  /** Statute / extension order / ruling, with section and Yalkut HaPirsumim number when known */
  source: string;
}

export interface LegalTopic {
  title: string;
  general: LegalSource[];
  byIndustry?: Record<string, LegalSource[]>;
}

// ---------------------------------------------------------------- statutes
export const LAWS = {
  hours: 'חוק שעות עבודה ומנוחה, התשי"א-1951',
  vacation: 'חוק חופשה שנתית, התשי"א-1951',
  severance: 'חוק פיצויי פיטורים, התשכ"ג-1963',
  severanceRegs: 'תקנות פיצויי פיטורים (חישוב הפיצויים והתפטרות שרואים אותה כפיטורים), התשכ"ד-1964',
  minWage: 'חוק שכר מינימום, התשמ"ז-1987',
  limitation: 'חוק ההתיישנות, התשי"ח-1958',
} as const;

// ---------------------------------------------------------------- general extension orders
export const GENERAL_ORDERS = {
  pension: 'צו ההרחבה לביטוח פנסיוני מקיף במשק, התשס"ח-2008 (י"פ 5772, עמ\' 1736)',
  pension2016: 'צו ההרחבה בדבר הגדלת ההפרשות לביטוח פנסיוני במשק, התשע"ו-2016 (י"פ 7287, עמ\' 7974)',
  recreation: 'צו ההרחבה בדבר השתתפות המעביד בהוצאות הבראה ונופש',
  recreation2026: 'הסכם קיבוצי כללי מיום 22.6.2026 וצו ההרחבה לפיו',
  travel: 'צו הרחבה בדבר השתתפות מעסיק בהוצאות נסיעה לעבודה וממנה, 2016 (י"פ 7319, עמ\' 8993)',
  holidays: 'צו הרחבה – הסכם מסגרת 2000 (י"פ 4895, עמ\' 4002)',
  shortWeek: 'צו הרחבה בדבר קיצור שבוע העבודה במשק 2018 (י"פ 7732, עמ\' 6284), בתוקף מ-1.4.2018',
} as const;

// ---------------------------------------------------------------- industry extension orders
export const ORDERS = {
  construction: 'צווי ההרחבה בענף הבנייה ועבודות ציבוריות',
  construction2015: 'צו ההרחבה בענף הבנייה 2015 (י"פ 7134, עמ\' 730)',
  construction2018: 'צו ההרחבה בענף הבנייה 2018 (י"פ 7834, עמ\' 8681)',
  construction2025: 'צו ההרחבה בענף הבנייה 2025 (י"פ 13286, עמ\' 5260), בתוקף מ-1.4.2025',
  cleaning: 'צו ההרחבה בענף הניקיון 2014 (י"פ 6759, עמ\' 3942)',
  agriculture: 'צו ההרחבה בענף החקלאות 2001 (י"פ 4965, עמ\' 1759)',
  metal: 'צו ההרחבה בענף תעשיית המתכת, החשמל והאלקטרוניקה 2004 (י"פ 5332, עמ\' 86)',
  wood: 'צו ההרחבה בענף העץ, נגרות בנין ורהיטים עד 20 עובדים, 1985 (י"פ 3292, עמ\' 1201)',
  wood_large: 'צו ההרחבה בענף העץ, מעל 20 עובדים, 1985 (י"פ 3292, עמ\' 1201)',
  metal_large: 'צו ההרחבה בענף תעשיית המתכת, החשמל והאלקטרוניקה 1979 (הסכם קיבוצי 7052/78, י"פ 1640)',
  metal_pension2006: 'צו ההרחבה לביטוח פנסיוני בענף המתכת, החשמל והאלקטרוניקה 2006 (הסכם קיבוצי 7035/2005, י"פ 5525, עמ\' 3105)',
  garages: 'צו ההרחבה בענף המוסכים 1995 (י"פ 4364, עמ\' 1005)',
  halls: 'צו ההרחבה בענף האולמות וגני האירועים 2008 (להסכם הקיבוצי הכללי 7014/2006)',
} as const;


const TOPICS = {
  limitation: {
    title: 'התיישנות',
    general: [
      { key: 'general', rule: 'תביעה כספית מתיישנת בתוך 7 שנים.', source: `סעיף 5(1) ל${LAWS.limitation}` },
      { key: 'vacation', rule: 'בחופשה שנתית נתבעות שלוש השנים הקלנדריות שלפני שנת סיום העבודה, בצירוף שנת הסיום.', source: `סעיפים 7 ו-31 ל${LAWS.vacation}; ע"ע (ארצי) 547/06 כהן נ' אנויה (8.10.2007)` },
      { key: 'freeze', rule: 'התקופה מ-7.10.2023 עד 6.4.2024 אינה באה במניין ההתיישנות.', source: `סעיף 15א ל${LAWS.limitation} (תיקון מס' 8 – חרבות ברזל, התשפ"ד-2024)` },
    ],
  },
  salary: {
    title: 'שכר',
    general: [
      { key: 'min_wage', rule: 'השכר לא יפחת משכר המינימום, והפער נתבע כהשלמת שכר.', source: LAWS.minWage },
    ],
    byIndustry: {
      construction: [
        { key: 'tariff', rule: 'השכר לא יפחת מהשכר התעריפי לפי הדרגה, והפער נתבע כהשלמת שכר. העובד מקודם בדרגה כל 3 שנות ותק בענף, עד דרגה 3.', source: `סעיף 16 ל${ORDERS.construction2015}` },
        { key: 'tariff_2025', rule: 'מ-1.4.2025 הדרגות מוזגו לארבע, וחלות טבלאות השכר והקידום של הצו החדש.', source: `סעיפים 8–10 ו-16 ל${ORDERS.construction2025}` },
      ],
      cleaning: [
        { key: 'cleaning_min', rule: 'השכר לא יפחת משכר המינימום הענפי בענף הניקיון כשהוא גבוה משכר המינימום הכללי, והפער נתבע כהשלמת שכר. מ-1.1.2026 הוא שכר המינימום הכללי בתוספת 675 ₪ לחודש למשרה מלאה (אחראי ניקיון: 683 ₪). בשנים 2017–2025 הוא היה שווה לשכר המינימום הכללי.', source: `סעיף 5 ל${ORDERS.cleaning}; סעיף 2 לצו העסקת עובדים על ידי קבלני שירות בתחומי השמירה והניקיון בגופים ציבוריים, התשע"ג-2013; חוזר הממונה על יחסי עבודה מיום 24.12.2025` },
      ],
    },
  },
  net_gross: {
    title: 'גילום נטו לברוטו',
    general: [
      { key: 'real_time', rule: 'שכר נטו מומר לשכר ברוטו "בזמן אמת", לפי שיעורי המס וניכויי החובה שחלו בכל תקופה.', source: 'ע"ע (ארצי) 3393-02-17 יונתן גב נ\' ג.מ. מעיין אלפיים (07) בע"מ (24.6.2018)' },
      { key: 'net_agreement', rule: 'הסכם שכר נטו חוקי. בשכר נטו סכום הנטו קבוע, והברוטו משתנה לפי שיעורי המס ונתוניו האישיים של העובד. המעסיק נושא בנטל הכלכלי של המס.', source: 'ע"ע (ארצי) 47662-06-25 חואגרה (31.5.2026); ע"ע (ארצי) 272/06 משה אוחנון נ\' קליניק שיווק מזון (1986) בע"מ (23.7.2007); בג"ץ 1631/08 ניצנים ניהול והשמה (2003) בע"מ נ\' רשות המסים בישראל (23.11.2011)' },
      { key: 'monthly_tax', rule: 'המס החודשי: משכורת החודש כפול 12, המס לפי מדרגות שנת המס, פחות נקודות הזיכוי, וחלקי 12.', source: 'תקנה 3(א) לתקנות מס הכנסה (ניכוי ממשכורת ומשכר עבודה), התשנ"ג-1993, ותוספת א\' לתקנות; סעיפים 121 ו-121ב לפקודת מס הכנסה' },
      { key: 'pension_credit', rule: 'מהמס מנוכה זיכוי של 35% מחלק העובד בהפרשות לפנסיה.', source: 'סעיף 45א לפקודת מס הכנסה' },
      // ni, health, employee_pension: added 13.12.2026 (gross-up appendix), awaiting the user's approval
      { key: 'ni', rule: 'דמי הביטוח הלאומי של העובד מנוכים בשיעור מופחת עד תקרת ההכנסה המופחתת ובשיעור מלא מעליה, לפי השיעורים שפרסם המוסד לביטוח לאומי לכל שנה. לעובד תושב חוץ חלים שיעורים מופחתים.', source: 'פרק ט"ו לחוק הביטוח הלאומי [נוסח משולב], התשנ"ה-1995' },
      { key: 'health', rule: 'דמי ביטוח בריאות מנוכים מתושב ישראל בשיעור מופחת עד תקרת ההכנסה המופחתת ובשיעור מלא מעליה.', source: 'סעיפים 14(ב) ו-15 לחוק ביטוח בריאות ממלכתי, התשנ"ד-1994' },
      { key: 'employee_pension', rule: 'חלק העובד בהפרשות לפנסיה הוא 6% מהשכר מ-1.1.2017 (5.5% עד 30.6.2016 ו-5.75% מ-1.7.2016).', source: `${GENERAL_ORDERS.pension}; סעיף 3 ל${GENERAL_ORDERS.pension2016}` },
      { key: 'credit_points', rule: 'נקודות הזיכוי הבסיסיות: עובד זר בענף הסיעוד 2.25 (אישה 2.75); עובד זר בענף אחר 0 בשנים 2015–2016, 0.5 ב-2017 ו-1 מ-2018 (אישה: תוספת חצי נקודה); תושב האזור המועסק בהיתר 2.25 (אישה 2.75); לעובד ששוהה בישראל שלא כדין אין נקודות זיכוי.', source: 'תקנות 1–3 לתקנות מס הכנסה (זיכויים לעובד זר), התשע"ה-2014; סעיף 1 לצו מס הכנסה (זיכויים לתושבי האזור), התשנ"ה-1995; סעיפים 34, 36 ו-36א לפקודת מס הכנסה' },
      { key: 'brackets', rule: 'כשהגילום מעביר את השכר למדרגת מס נוספת, המס מחושב בנפרד לכל מדרגה.', source: 'נ\' רטנר וי\' רטנר מיסוי שכר – מס הכנסה וביטוח לאומי (2026), פרק 15: גילום מס' },
    ],
  },
  job_scope: {
    title: 'היקף משרה',
    general: [
      { key: 'full_time', rule: 'משרה מלאה היא 42 שעות בשבוע.', source: `סעיף 2.1 ל${GENERAL_ORDERS.shortWeek}` },
    ],
  },
  overtime: {
    title: 'שעות נוספות',
    general: [
      { key: 'week', rule: 'שבוע העבודה הוא 42 שעות. בשבוע של 5 ימים יום העבודה הוא 8.4 שעות, ובשבוע של 6 ימים 8 שעות.', source: `סעיף 2.1 ל${GENERAL_ORDERS.shortWeek}; סעיף 2(א) ל${LAWS.hours}` },
      { key: 'short_day', rule: 'בעבודת לילה ובערב המנוחה השבועית יום העבודה הוא 7 שעות.', source: `סעיף 2(ב) ל${LAWS.hours}` },
      { key: 'rates', rule: 'בעד שעתיים נוספות ראשונות ביום משולם 125%, ובעד כל שעה נוספת מעבר להן 150%.', source: `סעיף 16(א) ל${LAWS.hours}` },
      { key: 'rest', rule: 'בעד עבודה במנוחה השבועית משולם 150%.', source: `סעיף 17(א)(1) ל${LAWS.hours}` },
      { key: 'rest_ot', rule: 'שעה נוספת במנוחה השבועית משולמת במצטבר: 175% לשתי השעות הראשונות ו-200% לשאר.', source: `סעיפים 16 ו-17 ל${LAWS.hours}; סע"ש (אזורי נצ') 5601-03-18 כעביה נ' ש.א.ש צפון ועמקים (5.5.2021)` },
      { key: 'rest_window', rule: 'המנוחה השבועית היא 36 שעות רצופות לפחות, ולעובד יהודי היא כוללת את השבת.', source: `סעיף 7 ל${LAWS.hours}` },
    ],
    byIndustry: {
      halls: [
        { key: 'short_day', rule: 'בעבודת לילה יום העבודה הוא 6 שעות, ובערב המנוחה השבועית 7 שעות.', source: `סעיף 16 ל${ORDERS.halls}; סעיף 2(ב) ל${LAWS.hours}` },
      ],
    },
  },
  holidays: {
    title: 'דמי חגים',
    general: [
      { key: 'days', rule: 'עובד שאינו עובד חודשי זכאי, לאחר שלושה חודשי עבודה, לתשלום עבור 9 ימי חג בשנה, ובלבד שלא חלו ביום המנוחה השבועית שלו.', source: `סעיף 7 ל${GENERAL_ORDERS.holidays}` },
    ],
    byIndustry: {
      construction: [
        { key: 'days', rule: 'עובד זכאי ל-9 ימי חג בשנה, ובלבד שלא חלו ביום המנוחה השבועית שלו, וליום בחירה נוסף בשנה.', source: `סעיף 41 ל${ORDERS.construction2015}` },
        { key: 'gate', rule: 'שלושת חודשי הוותק הנדרשים נמנים בענף הבנייה כולו, גם אצל מעסיקים קודמים.', source: `סעיף 41(ב) ל${ORDERS.construction2015}` },
      ],
      metal: [
        { key: 'days', rule: 'עובד שאינו עובד חודשי זכאי, לאחר שלושה חודשי עבודה, לתשלום עבור 9 ימי חג ויום בחירה אחד בשנה, ובלבד שלא חלו ביום המנוחה השבועית שלו.', source: `פרק ו' ג' ל${ORDERS.metal}` },
      ],
      metal_large: [
        { key: 'days', rule: 'עובד שעבד במפעל שלושה חודשים לפחות זכאי לתשלום עבור 10 ימי חג בשנה (9 ימי חג ויום לבחירת העובדים), גם כשהם חלים בשבת.', source: `סעיף 16 להסכם הענפי 1973, כפי שהורחב; ${ORDERS.metal_large}` },
      ],
      garages: [
        { key: 'days', rule: 'עובד שעבד שלושה חודשים לפחות זכאי לתשלום עבור 10 ימי חג בשנה (9 ימי חג ויום לבחירת העובד), גם כשהם חלים בשבת.', source: `פרק 10 ל${ORDERS.garages}` },
      ],
      wood: [
        { key: 'days', rule: 'עובד שעבד 75 ימי עבודה בפועל זכאי, למפרע מתחילת עבודתו, לתשלום עבור 9 ימי חג ועבור 1 במאי, ובלבד שלא חלו בשבת.', source: `סעיף 13 ל${ORDERS.wood}` },
      ],
      wood_large: [
        { key: 'days', rule: 'עובד זכאי מיום עבודתו הראשון לתשלום עבור 10 ימי חג בשנה (9 ימי חג ויום בחירה), גם כשהם חלים בשבת.', source: ORDERS.wood_large },
      ],
      halls: [
        { key: 'days', rule: 'עובד שאינו עובד חודשי זכאי, לאחר שלושה חודשי עבודה, לתשלום עבור 9 ימי חג בשנה, ובלבד שלא חלו ביום המנוחה השבועית שלו.', source: `סעיפים 30–33 ל${ORDERS.halls}` },
      ],
      agriculture: [
        { key: 'days', rule: 'עובד קבוע זכאי לשכר בעד 10 ימי חג בשנה, גם כשהם חלים בשבת.', source: `סעיף 28(א) ל${ORDERS.agriculture}` },
        { key: 'temp', rule: 'בששת החודשים הראשונים (עובד זמני) משולמים 2% מהשכר הרגיל במקום ימי החג.', source: `סעיף 28(ג) ל${ORDERS.agriculture}` },
      ],
      gardening: [
        { key: 'days', rule: 'עובד קבוע זכאי לשכר בעד 10 ימי חג בשנה, גם כשהם חלים בשבת.', source: `סעיף 28(א) ל${ORDERS.agriculture}` },
        { key: 'temp', rule: 'בששת החודשים הראשונים (עובד זמני) משולמים 2% מהשכר הרגיל במקום ימי החג.', source: `סעיף 28(ג) ל${ORDERS.agriculture}` },
      ],
    },
  },
  severance: {
    title: 'פיצויי פיטורין',
    general: [
      { key: 'law', rule: 'עובד שפוטר זכאי לפיצויים לפי שכרו האחרון, משכורת חודש לכל שנת עבודה.', source: `${LAWS.severance}; תקנה 4(1) ל${LAWS.severanceRegs}` },
      { key: 'as_fired', rule: 'התפטרות בנסיבות שבהן אין לדרוש מהעובד להמשיך בעבודתו רואים אותה כפיטורים.', source: `סעיף 11(א) ל${LAWS.severance}` },
      { key: 's14', rule: 'כשהמעסיק הפקיד את כל ההפרשות הנדרשות, ההפרשות באות במקום הפיצויים, ונתבע רק מה שלא הופקד.', source: `סעיף 14 ל${LAWS.severance}` },
      { key: 'required', rule: 'המעסיק חייב להפריש לרכיב הפיצויים 6% מהשכר.', source: `${GENERAL_ORDERS.pension}; סעיף 3 ל${GENERAL_ORDERS.pension2016}` },
      { key: 'short', rule: 'עובד שעבד פחות משנה אינו זכאי לפיצויים לפי החוק, אבל זכאי להפרשות לרכיב הפיצויים מתום 6 חודשי עבודה, או מהיום הראשון אם היה מבוטח כשהתחיל לעבוד.', source: `סעיף 1 ל${LAWS.severance}; סעיפים 6(ה) ו-8 ל${GENERAL_ORDERS.pension}` },
    ],
    byIndustry: {
      construction: [
        { key: 'required', rule: 'המעסיק חייב להפריש לרכיב הפיצויים 8.33% מהשכר מיום העבודה הראשון.', source: `סעיפים 24–25, 29 ו-31 ל${ORDERS.construction2015}` },
      ],
      cleaning: [
        { key: 'required', rule: 'המעסיק חייב להפריש לרכיב הפיצויים 8.33% מהשכר מיום העבודה הראשון, וכן 6% מהתשלום בעד שעות נוספות ו-8.33% מדמי ההבראה.', source: ORDERS.cleaning },
      ],
    },
  },
  recreation: {
    title: 'דמי הבראה',
    general: [
      { key: 'days', rule: 'מספר ימי ההבראה נקבע לפי הוותק אצל המעסיק, החל מתום שנת העבודה הראשונה.', source: GENERAL_ORDERS.recreation },
      { key: 'value', rule: 'ערך יום הבראה מ-1.7.2026 הוא 451.50 ₪.', source: GENERAL_ORDERS.recreation2026 },
    ],
    byIndustry: {
      construction: [
        { key: 'days', rule: 'מספר ימי ההבראה נקבע לפי הוותק הענפי.', source: `סעיף 40 ל${ORDERS.construction2015}` },
      ],
      cleaning: [
        { key: 'days', rule: 'העובד זכאי לדמי הבראה מיום עבודתו הראשון, ללא תקופת המתנה.', source: ORDERS.cleaning },
        { key: 'value', rule: 'ערך יום הבראה בענף צמוד למדד ומתעדכן ב-1.7 בכל שנה.', source: ORDERS.cleaning },
      ],
      agriculture: [
        { key: 'days', rule: 'מספר ימי ההבראה נקבע לפי הטבלה שבצו.', source: `סעיף 32 ל${ORDERS.agriculture}` },
      ],
      gardening: [
        { key: 'days', rule: 'מספר ימי ההבראה נקבע לפי הטבלה שבצו.', source: `סעיף 32 ל${ORDERS.agriculture}` },
      ],
      metal_large: [
        { key: 'days', rule: 'מספר ימי ההבראה לפי הוותק במפעל: 5 ימים בשנתיים הראשונות ועד 10 ימים מהשנה ה-12, וערך היום לפי הצו הכללי.', source: `סעיף 18 להסכם הענפי 1973, כפי שהורחב; ${ORDERS.metal_large}; ${GENERAL_ORDERS.recreation}` },
      ],
      metal: [
        { key: 'days', rule: 'מספר ימי ההבראה נקבע לפי הטבלה שבצו, ולא פחות מהצו הכללי.', source: `פרק ו' ה' ל${ORDERS.metal}; ${GENERAL_ORDERS.recreation}` },
      ],
      garages: [
        { key: 'days', rule: 'מספר ימי ההבראה נקבע לפי הטבלה שבצו, ולא פחות מהצו הכללי.', source: `פרק 12 ל${ORDERS.garages}; ${GENERAL_ORDERS.recreation}` },
      ],
      wood: [
        { key: 'days', rule: 'מספר ימי ההבראה נקבע לפי הטבלה שבצו, ולא פחות מהצו הכללי.', source: `סעיף 15 ל${ORDERS.wood}; ${GENERAL_ORDERS.recreation}` },
      ],
      halls: [
        { key: 'days', rule: 'מספר ימי ההבראה נקבע לפי הטבלה שבצו. ערך היום לפי הצו הכללי.', source: `סעיפים 42–43 ל${ORDERS.halls}` },
      ],
    },
  },
  vacation: {
    title: 'חופשה שנתית',
    general: [
      { key: 'days', rule: 'מספר ימי החופשה נקבע לפי הוותק אצל המעסיק ולפי מספר ימי העבודה בשבוע. הוותק נספר בשנות לוח: שנת תחילת העבודה, גם אם חלקית, היא השנה הראשונה.', source: `סעיפים 1 ו-3(א) ל${LAWS.vacation}` },
    ],
    byIndustry: {
      construction: [
        { key: 'days', rule: 'מספר ימי החופשה נקבע לפי הוותק הענפי, ולא פחות מהקבוע בחוק.', source: `סעיף 38 ל${ORDERS.construction2015}; ${LAWS.vacation}` },
      ],
      cleaning: [
        { key: 'days', rule: 'מספר ימי החופשה נקבע לפי הוותק אצל המעסיק או במקום העבודה ולפי הטבלה שבצו, ולא פחות מהקבוע בחוק.', source: `סעיף 15 ל${ORDERS.cleaning}; ${LAWS.vacation}` },
      ],
      agriculture: [
        { key: 'days', rule: 'מספר ימי החופשה נקבע לפי הטבלה שבצו, ולא פחות מהקבוע בחוק.', source: `סעיפים 24–25 ל${ORDERS.agriculture}; ${LAWS.vacation}` },
      ],
      gardening: [
        { key: 'days', rule: 'מספר ימי החופשה נקבע לפי הטבלה שבצו, ולא פחות מהקבוע בחוק.', source: `סעיפים 24–25 ל${ORDERS.agriculture}; ${LAWS.vacation}` },
      ],
      metal_large: [
        { key: 'days', rule: 'ימי עבודה לפי הוותק במפעל: 12 בשנתיים הראשונות, 13, 14, 19, ומהשנה התשיעית 26; ולא פחות מהקבוע בחוק.', source: `סעיף 3 ל${ORDERS.metal_large}; ${LAWS.vacation}` },
      ],
      metal: [
        { key: 'days', rule: 'מספר ימי החופשה נקבע לפי הוותק במפעל, ולא פחות מהקבוע בחוק.', source: `פרק ו' ד' ל${ORDERS.metal}; ${LAWS.vacation}` },
      ],
      garages: [
        { key: 'days', rule: 'מספר ימי החופשה נקבע לפי הוותק במוסך, ולא פחות מהקבוע בחוק.', source: `פרק 11 ל${ORDERS.garages}; ${LAWS.vacation}` },
      ],
      wood: [
        { key: 'days', rule: 'מספר ימי החופשה נקבע לפי הטבלה שבצו, ולא פחות מהקבוע בחוק.', source: `סעיף 14 ל${ORDERS.wood}; ${LAWS.vacation}` },
      ],
      halls: [
        { key: 'days', rule: 'מספר ימי החופשה נקבע לפי הוותק אצל המעסיק ולפי הטבלה שבצו, ולא פחות מהקבוע בחוק.', source: `סעיף 36 ל${ORDERS.halls}; ${LAWS.vacation}` },
      ],
      wood_large: [
        { key: 'days', rule: 'מספר ימי החופשה נקבע לפי הטבלה שבצו, ולא פחות מהקבוע בחוק.', source: `${ORDERS.wood_large}; ${LAWS.vacation}` },
      ],
    },
  },
  pension: {
    title: 'פנסיה',
    general: [
      { key: 'rate', rule: 'המעסיק חייב להפריש לתגמולים 6.5% מהשכר.', source: `סעיף 3 ל${GENERAL_ORDERS.pension2016}` },
    ],
    byIndustry: {
      construction: [
        { key: 'rate', rule: 'מ-1.7.2018 המעסיק חייב להפריש לתגמולים 7.1% מהשכר. קודם לכן חל שיעור הצו הכללי.', source: `${ORDERS.construction2018}; ${GENERAL_ORDERS.pension}` },
      ],
      metal_large: [
        { key: 'rate', rule: 'הפרשות מהחודש הראשון לעבודה ומגיל 18, ללא תקופת המתנה. שיעור המעסיק לפי הצו הענפי 6%, ושיעור הצו הכללי (6.5%) גבוה ממנו ולכן הוא החל. תקרת השכר: פעמיים השכר הממוצע במשק.', source: `סעיפים 2(ט), 4 ו-12 ל${ORDERS.metal_pension2006}; ${GENERAL_ORDERS.pension2016}` },
      ],
      cleaning: [
        { key: 'rate', rule: 'המעסיק חייב להפריש לתגמולים 7.5% מהשכר מיום העבודה הראשון.', source: ORDERS.cleaning },
        { key: 'additions', rule: 'בנוסף לשכר, המעסיק מפריש לפנסיה גם מדמי ההבראה, מהתשלום בעד שעות נוספות ועבודה במנוחה, מדמי הנסיעות ומתוספת הוותק, בשיעורים שבצו.', source: `סעיף 9(ב) ל${ORDERS.cleaning}` },
      ],
    },
  },
  training_fund: {
    title: 'קרן השתלמות',
    general: [
      { key: 'contract', rule: 'אין חובה בחוק או בצו הכללי. הזכות נתבעת רק לפי הסכם אישי.', source: 'הסכם העבודה האישי' },
    ],
    byIndustry: {
      construction: [
        { key: 'contract', rule: 'עובד זכאי להפרשה על חשבון המעסיק של 2.5% אחרי 3 שנות ותק בענף ושל 5% אחרי 6 שנות ותק. מנהל עבודה מוסמך זכאי ל-7.5% מהיום הראשון.', source: `סעיף 35 ל${ORDERS.construction2015}` },
      ],
      cleaning: [
        { key: 'contract', rule: 'העובד זכאי להפרשה של 7.5% על חשבון המעסיק, משכרו בתוספת דמי ההבראה.', source: `סעיף 10 ל${ORDERS.cleaning}` },
      ],
      agriculture: [
        { key: 'contract', rule: 'המעסיק חייב להפריש 1% מהשכר לקרן השתלמות.', source: `סעיף 38 ל${ORDERS.agriculture}` },
      ],
      gardening: [
        { key: 'contract', rule: 'המעסיק חייב להפריש 1% מהשכר לקרן השתלמות.', source: `סעיף 38 ל${ORDERS.agriculture}` },
      ],
    },
  },
  travel: {
    title: 'דמי נסיעות',
    general: [
      { key: 'rate', rule: 'העובד זכאי להחזר הוצאות נסיעה לכל יום עבודה, עד התקרה היומית שבצו.', source: GENERAL_ORDERS.travel },
    ],
    byIndustry: {
      construction: [
        { key: 'far', rule: 'עובד שמקום עבודתו מרוחק יותר מ-40 ק"מ ממקום מגוריו זכאי לתעריף מוגדל.', source: ORDERS.construction },
      ],
      halls: [
        { key: 'split', rule: 'ביום עבודה מפוצל (שתי משמרות) דמי הנסיעות משולמים פעמיים.', source: `סעיף 60 ל${ORDERS.halls}` },
      ],
      wood: [
        { key: 'rate', rule: 'העובד זכאי להחזר הוצאות נסיעה במחירי התחבורה הציבורית, עד ארבע נסיעות ביום.', source: `סעיף 16 ל${ORDERS.wood}` },
      ],
      agriculture: [
        { key: 'rate', rule: 'העובד זכאי להחזר הוצאות נסיעה מלאות לפי תעריף התחבורה הציבורית.', source: `סעיף 39 ל${ORDERS.agriculture}` },
      ],
      gardening: [
        { key: 'rate', rule: 'העובד זכאי להחזר הוצאות נסיעה מלאות לפי תעריף התחבורה הציבורית.', source: `סעיף 39 ל${ORDERS.agriculture}` },
      ],
    },
  },
  seniority_bonus: {
    title: 'תוספת ותק',
    general: [],
    byIndustry: {
      cleaning: [
        { key: 'rate', rule: 'העובד זכאי ל-0.35 ₪ לכל שעת עבודה מהשנה השנייה, ול-0.46 ₪ מהשנה השישית, לפי הוותק אצל המעסיק או אצל מקבל השירות.', source: `סעיף 7 ל${ORDERS.cleaning}` },
      ],
      metal: [
        { key: 'rate', rule: '0.5% מהשכר לכל שנת ותק אצל המעסיק, עד 30 שנה.', source: `פרק ה' ג' ל${ORDERS.metal}` },
        { key: 'base', rule: 'התוספת מחושבת מהשכר ששולם בפועל.', source: 'סע"ש (חי\') 10590-10-18 דיאב (30.4.2022)' },
      ],
      garages: [
        { key: 'rate', rule: '1% משכר התעריף של דרגה 1 (1,485 ₪) לכל שנת ותק מהשנה השנייה, עד 30%.', source: `פרק 8 ג' ל${ORDERS.garages}` },
        { key: 'base', rule: 'משווים את השכר ששולם לשכר המינימום בתוספת התוספת, ותובעים רק את ההפרש.', source: 'ע"ע 11521-02-22 עיסה סדר (27.8.2023)' },
      ],
      agriculture: [
        { key: 'rate', rule: '17.50 ₪ לחודש לכל שנת ותק מהשנה השנייה ועד השנה ה-14, לפי היקף המשרה, בסכום הנומינלי.', source: `סעיף 21 ונספח ב' ל${ORDERS.agriculture}; סע"ש (נצ') 33820-09-18 סאמר חליל` },
      ],
      gardening: [
        { key: 'rate', rule: '17.50 ₪ לחודש לכל שנת ותק מהשנה השנייה ועד השנה ה-14, לפי היקף המשרה, בסכום הנומינלי.', source: `סעיף 21 ונספח ב' ל${ORDERS.agriculture}; סע"ש (נצ') 33820-09-18 סאמר חליל` },
      ],
    },
  },
  annual_grant: {
    title: 'מענק שנתי',
    general: [],
    byIndustry: {
      agriculture: [{ key: 'rate', rule: '4 ₪ לכל יום עבודה; עובד בשכר חודשי: מחצית השכר בשנה.', source: `סעיף 36 ונספח ב' ל${ORDERS.agriculture}` }],
      gardening: [{ key: 'rate', rule: '4 ₪ לכל יום עבודה; עובד בשכר חודשי: מחצית השכר בשנה.', source: `סעיף 36 ונספח ב' ל${ORDERS.agriculture}` }],
    },
  },
  meal_money: {
    title: 'דמי כלכלה',
    general: [],
    byIndustry: {
      agriculture: [{ key: 'rate', rule: '4 ₪ לכל יום עבודה.', source: `סעיף 37 ונספח ב' ל${ORDERS.agriculture}` }],
      gardening: [{ key: 'rate', rule: '4 ₪ לכל יום עבודה.', source: `סעיף 37 ונספח ב' ל${ORDERS.agriculture}` }],
    },
  },
  family_allowance: {
    title: 'תוספת משפחה',
    general: [],
    byIndustry: {
      agriculture: [{ key: 'rate', rule: 'עובד נשוי שבן/בת הזוג לא עובד/ת: 29 ₪ לחודש או 1.16 ₪ ליום עבודה; בן/בת הזוג עובד/ת: מחצית מזה.', source: `סעיף 29 ונספח ב' ל${ORDERS.agriculture}` }],
      gardening: [{ key: 'rate', rule: 'עובד נשוי שבן/בת הזוג לא עובד/ת: 29 ₪ לחודש או 1.16 ₪ ליום עבודה; בן/בת הזוג עובד/ת: מחצית מזה.', source: `סעיף 29 ונספח ב' ל${ORDERS.agriculture}` }],
      halls: [{ key: 'rate', rule: 'עובד נשוי שבן/בת הזוג לא עובד/ת: 30 ₪ לחודש, לפי היקף המשרה.', source: ORDERS.halls }],
    },
  },
  meal_allowance: {
    title: 'אש"ל',
    general: [],
    byIndustry: {
      construction: [
        { key: 'rate', rule: 'עובד שנדרש ללון מחוץ לביתו זכאי לארוחות או לתמורתן, לפי שיעורי קצובת הכלכלה שבתקשי"ר.', source: ORDERS.construction },
        { key: 'takshir', rule: 'תעריפי קצובת הכלכלה מתעדכנים ומתפרסמים מעת לעת על ידי הממונה על השכר והסכמי עבודה במשרד האוצר. האש"ל ללילה הוא סכום ארבע הארוחות: בוקר, צהריים, ערב ולילה.', source: 'פסקה 26.231 לתקשי"ר; חוזרי הממונה על השכר 2017-1-34, 2021-3-13, 2023-1-3 ו-2024-1-29' },
        { key: 'receipts', rule: 'מ-1.4.2025 התשלום מותנה בקבלות ובדרישה בכתב בתוך 6 חודשים.', source: `סעיף 16 ל${ORDERS.construction2025}` },
      ],
    },
  },
} satisfies Record<string, LegalTopic>;

export type LegalTopicId = keyof typeof TOPICS;
export const LEGAL_TOPICS: Record<LegalTopicId, LegalTopic> = TOPICS;

/** The topic's sources for an industry: industry entries replace general entries with the same key. */
export function sourcesFor(topic: LegalTopicId, industry?: string): LegalSource[] {
  const t: LegalTopic = LEGAL_TOPICS[topic];
  const extra = (industry && t.byIndustry?.[industry]) || [];
  const replaced = new Set(extra.map((s) => s.key));
  return [...t.general.filter((s) => !replaced.has(s.key)), ...extra];
}
