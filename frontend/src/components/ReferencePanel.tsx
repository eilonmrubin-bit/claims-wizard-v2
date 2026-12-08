import { useEffect, useState } from 'react';
import { Alert, Drawer, Spin } from 'antd';

interface RefRow {
  value: string;
  meaning: string;
  source: string;
}

interface RefSection {
  key: string;
  title: string;
  rows: RefRow[];
}

interface RefData {
  as_of: string;
  sections: RefSection[];
  tables_note: string;
}

const SOURCE_HINT: Record<string, string> = {
  'הגדרות': 'נקבע בקובץ ההגדרות של התוכנה',
  'קוד': 'קבוע בחישוב עצמו',
  'טבלה': 'נלקח מטבלת נתונים לפי תאריך',
};

/**
 * "Values the program uses": a side panel opened from the toolbar.
 * Every number comes from the backend (/reference), which reads the same
 * settings, tables and constants the calculation uses.
 */
export default function ReferencePanel({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [data, setData] = useState<RefData | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!open || data) return;
    let alive = true;
    fetch('/reference')
      .then((r) => {
        if (!r.ok) throw new Error(String(r.status));
        return r.json();
      })
      .then((d: RefData) => { if (alive) { setData(d); setError(false); } })
      .catch(() => { if (alive) setError(true); });
    return () => { alive = false; };
  }, [open, data]);

  return (
    <Drawer
      open={open}
      onClose={onClose}
      placement="left"
      size={620}
      title="הערכים שהתוכנה משתמשת בהם"
      rootClassName="ref-drawer"
    >
      <div className="ref-page">
        <p className="ref-intro">
          אלה המספרים הקבועים שהחישוב נשען עליהם. הם נקראים ישירות מהתוכנה, כך שהדף תמיד תואם את החישוב בפועל.
        </p>
        {error && <Alert type="error" showIcon title="לא הצלחתי לטעון את הערכים. נסה לסגור ולפתוח שוב." />}
        {!data && !error && <div className="ref-loading"><Spin /></div>}
        {data?.sections.map((s) => (
          <section key={s.key} className="ref-section">
            <h3>{s.title}</h3>
            <table className="ref-table">
              <tbody>
                {s.rows.map((r, i) => (
                  <tr key={i}>
                    <td className="ref-value"><bdi>{r.value}</bdi></td>
                    <td className="ref-meaning">{r.meaning}</td>
                    <td className="ref-source" title={SOURCE_HINT[r.source] ?? ''}>{r.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        ))}
        {data && <p className="ref-note">{data.tables_note}</p>}
      </div>
    </Drawer>
  );
}
