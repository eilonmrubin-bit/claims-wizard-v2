/**
 * Normative background: travel, industry seniority bonuses, limitation, wage delay and proof.
 * Compiled 21.12.2026 from what was already checked: Nevo AI (11.12, 15.12, 17.12.2026), the
 * statute texts (Wage Protection Law, Limitation Law), the skills (docs/skills/limitation,
 * seniority-bonus, industry-bonuses) and backend/app/export/claim_delay.py and legal_notes.py.
 * Nothing new was researched here; what was not checked is marked <Unverified />.
 */
import type { BackgroundSection } from './types';
import { CASES } from './cases';
import { Src, Unverified } from './Cite';

export const TRAVEL_BACKGROUND: BackgroundSection[] = [
  {
    id: 'checkpoint',
    title: 'הסעה מהמחסום',
    body: (
      <p>
        כשהמעסיק מסיע עובד תושב השטחים רק מהמחסום לאתר העבודה ובחזרה, ההסעה החלקית אינה שוללת דמי נסיעה עבור הדרך
        מביתו למחסום ובחזרה, עד לתקרה היומית ובניכוי שווי ההסעה שהמעסיק הוכיח <Src>{`${CASES.abuSaftat}; ${CASES.bahari}`}</Src>.
        על העובד לפרט את מקטעי הנסיעה ואת עלותם, ועל המעסיק להוכיח את שווי ההסעה. תביעות נדחו כשלא פורטה עלות הדרך
        עד המחסום <Src>{`${CASES.sharawna}; ${CASES.maatan}`}</Src>.
      </p>
    ),
  },
];

export const SENIORITY_BONUS_BACKGROUND: BackgroundSection[] = [
  {
    id: 'garages',
    title: 'מוסכים',
    body: (
      <p>
        תוספת הוותק במוסכים היא 1% לכל שנת ותק שלמה (מהשנה השנייה, עד 30 שנים) מהשכר התעריפי של הצו (דרגה 1: 1,485 ₪,
        בלי מנגנון הצמדה), לפי היקף המשרה. העובד זכאי לה רק כשהשכר האישי אינו מכסה את שכר המינימום בתוספת התוספת,
        ונתבע רק ההפרש <Src>{CASES.issaSeder}</Src>.
      </p>
    ),
  },
  {
    id: 'metal',
    title: 'מתכת',
    body: (
      <p>
        תוספת הוותק במתכת היא 0.5% לכל שנת ותק שלמה במעסיק (עד 30 שנים) מהשכר ששולם בפועל. אין פסיקה של בית הדין
        הארצי; כך הוחלה בפסיקה האזורית <Src>{`פרק ה' ג' לצו ההרחבה בענף המתכת 2004; ${CASES.diab}`}</Src>.
      </p>
    ),
  },
  {
    id: 'agriculture',
    title: 'חקלאות וגננות',
    body: (
      <p>
        17.50 ₪ לחודש לכל שנת ותק שלמה מהשנה השנייה ועד השנה ה-14, לפי היקף המשרה, בסכום הנומינלי
        <Src>{`סעיף 21 ונספח ב' לצו ההרחבה בחקלאות 2001; ${CASES.samerHalil}; ${CASES.agriBs}`}</Src>.
      </p>
    ),
  },
];

export const LIMITATION_BACKGROUND: BackgroundSection[] = [
  {
    id: 'freeze',
    title: 'הקפאת "חרבות ברזל"',
    body: (
      <p>
        התקופה מ-7.10.2023 עד 6.4.2024 אינה באה במניין תקופת ההתיישנות <Src>סעיף 15א לחוק ההתיישנות (תיקון מס' 8, התשפ"ד-2024)</Src>.
        ההקפאה חלה גם על התיישנות פיצויי ההלנה ועל התיישנות החופשה.
      </p>
    ),
  },
  {
    id: 'vacation',
    title: 'חופשה',
    body: (
      <p>
        לחופשה התיישנות מיוחדת: שלוש השנים הקלנדריות שלפני שנת סיום העבודה, בצירוף שנת הסיום <Src>{`סעיפים 7 ו-31 לחוק חופשה שנתית; ${CASES.cohen547}`}</Src>.
        הפירוט בלשונית <b>חופשה</b>.
      </p>
    ),
  },
];

export const WAGE_DELAY_BACKGROUND: BackgroundSection[] = [
  {
    id: 'components',
    title: 'רכיבים שנושאים הלנה',
    body: (
      <>
        <p>
          פיצויי הלנת שכר חלים על שכר עבודה ועל תשלומים בעד עבודה: שכר שלא שולם, השלמה לשכר מינימום, שעות נוספות
          ומנוחה שבועית, דמי חגים ותוספות שכר (תוספת ותק, תוספת משפחה) <Src>{`סעיפים 1 ו-17 לחוק הגנת השכר; ${CASES.ibrahim}`}</Src>.
          לפיצויי פיטורים מסלול משלהם, הלנת פיצויי פיטורים <Src>סעיף 20 לחוק הגנת השכר</Src>.
        </p>
        <p>לא נושאים הלנה:</p>
        <ul>
          <li>פדיון חופשה <Src>{CASES.efiAvtacha}</Src>.</li>
          <li>דמי הבראה <Src>{CASES.recreationDelay}</Src>; לא נמצאה הכרעה מפורשת של בית הדין הארצי.</li>
          <li>פיצוי בגין אי-הפרשה לפנסיה ולקרן השתלמות <Src>{CASES.pensionDelay}</Src>.</li>
          <li>דמי נסיעות ואש"ל, שהם החזר הוצאות; חלף הודעה מוקדמת; פיצויים לדוגמה ופיצויים על פיטורים שלא כדין.</li>
        </ul>
      </>
    ),
  },
  {
    id: 'limitation',
    title: 'התיישנות ההלנה',
    body: (
      <>
        <p>
          שכר החודש מולן מה-10 בחודש שאחריו. פיצויי הלנה על שכר שלא שולם כלל מתיישנים שנה מהיום שבו הולן, לכל חודש
          בנפרד, גם כשאי-התשלום חזר חודש אחר חודש <Src>{`סעיפים 1, 9 ו-17א(א) לחוק הגנת השכר; ${CASES.nitzanimDelay}; ${CASES.bitonDelay}`}</Src>.
        </p>
        <p>
          ההארכה לשלוש שנים חלה רק על שכר ששולם באיחור שלוש פעמים לפחות בתוך 12 חודשים, ולעולם לא על שכר שלא שולם כלל
          <Src>{`סעיף 17א(ב) ו-(ג) לחוק הגנת השכר; ${CASES.nitzanimDelay}`}</Src>. לכן כתב התביעה אינו נשען עליה.
        </p>
        <p>
          על החלק שהתיישן נפסקים הפרשי הצמדה וריבית, ולכן כל שורה בכתב התביעה מסתיימת ב"בתוספת ריבית והצמדה כדין"
          <Src>סעיף 18א לחוק הגנת השכר</Src>.
        </p>
      </>
    ),
  },
];

export const PROOF_BACKGROUND: BackgroundSection[] = [
  {
    id: 'hours',
    title: 'רישום שעות העבודה',
    body: (
      <p>
        כשהמעסיק לא הציג רישום של שעות העבודה, קמה חזקה לטובת העובד, עד 60 שעות נוספות בחודש <Src>סעיף 26ב לחוק הגנת השכר (תיקון מס' 24)</Src>.
        הפירוט בלשונית <b>שעות נוספות</b>.
      </p>
    ),
  },
  {
    id: 'payslips',
    title: 'תלושי שכר',
    body: (
      <>
        <p>
          על הפרת החובות בעניין תלוש השכר רשאי בית הדין לפסוק פיצויים לדוגמה, עד
          5,000 ₪ לכל תלוש <Src>סעיף 26א(ב)(3) לחוק הגנת השכר</Src>. תלוש השכר הוא ראיה לכאורה בלבד לאמור בו
          <Src>{CASES.hawagra}</Src>.
        </p>
        <p>
          פסיקה על העברת נטל ההוכחה כשהתלושים פיקטיביים לא נאספה עדיין <Unverified note="טרם נבדק בנבו" />.
        </p>
      </>
    ),
  },
];
