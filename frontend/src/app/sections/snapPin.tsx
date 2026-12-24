/** The pin next to the dates: filled while a date is attached, and its hint says to what. */
import { PushpinFilled, PushpinOutlined } from '@ant-design/icons';

export function snapPin(on: { start: boolean; end: boolean }, target: string) {
  const attached = on.start || on.end;
  const what = on.start && on.end ? 'התאריכים מוצמדים' : on.start ? 'רק תאריך ההתחלה מוצמד' : 'רק תאריך הסיום מוצמד';
  const status = attached ? `${what} ל${target}` : null;
  return {
    attached,
    status,
    tip: status ? `${status}, וכל שינוי שם יעבור גם לכאן.` : 'הצמדת התאריכים לתקופת העסקה.',
    button: {
      size: 'small' as const,
      icon: attached ? <PushpinFilled /> : <PushpinOutlined />,
      className: attached ? 'snap-pin is-on' : 'snap-pin',
      'aria-label': status ?? 'הצמדת התאריכים לתקופת העסקה',
    },
  };
}
