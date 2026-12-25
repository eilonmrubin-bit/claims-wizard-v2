import { Button, Card, Typography } from 'antd';
import { ArrowRightOutlined } from '@ant-design/icons';
import type { AlternativeOptions } from '../types';
import { formatCurrency } from './format';

// The top of the alternative results page: the options it was computed with and the totals
// beside the regular calculation. Neutral wording only: it may be shown to the court or the
// parties (user, 13.12.2026), so nothing says what it is for.

function describeOptions(o: AlternativeOptions): string[] {
  const lines: string[] = [];
  if (o.gardening_general_law) lines.push('גננות: לפי הדין הכללי, בלי צו ההרחבה בחקלאות.');
  if (o.net_as_gross) lines.push('שכר שהוזן כנטו נחשב כברוטו, בלי גילום לברוטו.');
  else if (o.employee_pension === 'with') lines.push('הגילום לברוטו כולל את חלק העובד בהפרשות לפנסיה.');
  else if (o.employee_pension === 'without') lines.push('הגילום לברוטו אינו כולל את חלק העובד בהפרשות לפנסיה.');
  if (o.daily_threshold === 'nine') lines.push('שעות נוספות: בשבוע של חמישה ימים, מעבר ל-9 שעות ביום.');
  if (o.hourly_basis === 'actual_hours') lines.push('שעות נוספות: הערך השעתי לפי כל השעות שעבד העובד בחודש.');
  if (o.claim_scope === 'premium_only') lines.push('שעות נוספות: נתבעת התוספת בלבד.');
  if (o.monthly_ot_cap != null) lines.push(`שעות נוספות: עד ${o.monthly_ot_cap} שעות נוספות בחודש.`);
  return lines;
}

const ltr = (text: string) => <span dir="ltr" style={{ display: 'inline-block', whiteSpace: 'nowrap' }}>{text}</span>;

export const AlternativeHeader: React.FC<{
  options: AlternativeOptions;
  regularTotal: number;
  total: number;
  onBack: () => void;
}> = ({ options, regularTotal, total, onBack }) => (
  <Card className="results-card alternative-header" style={{ marginBottom: 24 }}>
    <Typography.Paragraph strong style={{ marginBottom: 4 }}>הנחות החישוב</Typography.Paragraph>
    <ul style={{ marginTop: 0 }}>
      {describeOptions(options).map((t) => <li key={t}>{t}</li>)}
    </ul>
    <Typography.Paragraph style={{ marginBottom: 12 }}>
      סך התביעה בחישוב הרגיל: {ltr(formatCurrency(regularTotal))}. בתחשיב זה: {ltr(formatCurrency(total))}.
      ההפרש: {ltr(formatCurrency(total - regularTotal))}.
    </Typography.Paragraph>
    <Button icon={<ArrowRightOutlined />} onClick={onBack}>חזרה לחישוב הרגיל</Button>
  </Card>
);
