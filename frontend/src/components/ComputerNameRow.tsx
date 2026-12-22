/** Settings › רשת › שם המחשב: how this computer is called in the sync, the locks and the versions. */
import { TRY_AGAIN, showError } from '../app/notify';
import { useEffect, useState } from 'react';
import { Button, Input, Space, message } from 'antd';

const NAME_MAX = 30; // backend app/case_locks.py

export default function ComputerNameRow({ Row }: {
  Row: React.FC<{ title: string; help?: React.ReactNode; children: React.ReactNode }>;
}) {
  const [saved, setSaved] = useState<{ name: string; windows_name: string } | null>(null);
  const [text, setText] = useState('');
  const show = (s: { name: string; windows_name: string }) => { setSaved(s); setText(s.name); };

  useEffect(() => {
    fetch('/cases/computer-name').then((r) => r.json()).then(show).catch(() => undefined);
  }, []);

  const changed = !!saved && text.trim() !== saved.name;
  const save = async () => {
    if (!changed) return;
    const r = await fetch('/cases/computer-name', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: text }),
    }).catch(() => null);
    if (!r?.ok) { showError(`שם המחשב לא נשמר. ${TRY_AGAIN}`); return; }
    show(await r.json());
    message.success('נשמר');
  };

  return (
    <Row
      title="שם המחשב"
      help="השם שבו המחשב הזה מופיע בתוכנה: בסנכרון, ליד לקוח שנשמרו ממנו שתי גרסאות וכשלקוח פתוח לעריכה במחשב אחר. השינוי לא משנה את שם המחשב ב-Windows. כשמוחקים את השם, חוזר השם של Windows. לקוחות שכבר נשמרו נשארים עם השם הקודם."
    >
      <Space.Compact>
        <Input
          value={text}
          onChange={(e) => setText(e.target.value)}
          onPressEnter={save}
          maxLength={NAME_MAX}
          placeholder={saved?.windows_name}
          disabled={!saved}
          aria-label="שם המחשב"
          dir="auto"
          style={{ width: 190 }}
        />
        <Button onClick={save} disabled={!changed}>שמור</Button>
      </Space.Compact>
    </Row>
  );
}
