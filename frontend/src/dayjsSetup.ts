/**
 * Hebrew date locale for the whole app (dayjs and the Ant Design pickers).
 * Month names are always written in full ("דצמבר", not "דצמ").
 */
import dayjs from 'dayjs';
import 'dayjs/locale/he';
import updateLocale from 'dayjs/plugin/updateLocale';

dayjs.extend(updateLocale);

const HEBREW_MONTHS = [
  'ינואר', 'פברואר', 'מרץ', 'אפריל', 'מאי', 'יוני',
  'יולי', 'אוגוסט', 'ספטמבר', 'אוקטובר', 'נובמבר', 'דצמבר',
];

dayjs.updateLocale('he', {
  monthsShort: HEBREW_MONTHS,
  // The bundled locale has "ו" without the geresh
  weekdaysMin: ['א׳', 'ב׳', 'ג׳', 'ד׳', 'ה׳', 'ו׳', 'ש׳'],
});
dayjs.locale('he');
