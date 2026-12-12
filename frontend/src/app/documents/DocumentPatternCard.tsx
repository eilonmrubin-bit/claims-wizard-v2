/** A work pattern made of documented days (attendance report): shown, not edited */
import { Card } from 'antd';
import type { WorkPattern } from '../../types';
import { formatDate } from '../../results/format';
import { DeleteItemButton } from '../sections/listItemControls';

export default function DocumentPatternCard({ pattern, index, onDelete }: { pattern: WorkPattern; index: number; onDelete: () => void }) {
  const days = pattern.source?.days ?? Object.keys(pattern.daily_overrides ?? {}).length;
  return (
    <Card
      title={`דפוס עבודה ${index + 1}: מתוך דוח נוכחות`}
      extra={<DeleteItemButton onDelete={onDelete} confirm ariaLabel={`מחיקת דפוס ${index + 1}`} />}
      style={{ marginBottom: 16 }}
    >
      <p style={{ margin: 0 }}>
        <span dir="ltr">{formatDate(pattern.start)}–{formatDate(pattern.end)}</span>: {days} ימי עבודה מתועדים מהקובץ
        {' '}<b>{pattern.source?.file_name}</b>. כל יום נכנס לחישוב בשעות שתועדו בו, וימים שאינם בדוח נחשבים ימים שלא עבד בהם.
        {' '}כדי לשנות את הנתונים מחילים שוב את הדוח בלשונית מסמכים.
      </p>
    </Card>
  );
}
