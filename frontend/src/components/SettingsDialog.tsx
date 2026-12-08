import { useEffect, useState } from 'react';
import { Modal, Radio, Space, Typography, message } from 'antd';

type WindowMode = 'maximized' | 'fullscreen' | 'window';

const OPTIONS: { value: WindowMode; label: string; help: string }[] = [
  { value: 'maximized', label: 'חלון מוגדל', help: 'החלון ממלא את המסך, ושורת המשימות של Windows נשארת גלויה.' },
  { value: 'fullscreen', label: 'מסך מלא', help: 'התוכנה מכסה את כל המסך. ליציאה ממסך מלא לוחצים F11.' },
  { value: 'window', label: 'חלון רגיל', help: 'חלון בגודל בינוני שאפשר להזיז ולשנות את גודלו.' },
];

/** Program settings (currently: how the window opens). Saved on the computer, applies from the next start. */
export default function SettingsDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [mode, setMode] = useState<WindowMode | null>(null);

  useEffect(() => {
    if (!open) return;
    fetch('/preferences')
      .then((r) => r.json())
      .then((p) => setMode(p.window_mode))
      .catch(() => message.error('לא הצלחתי לקרוא את ההגדרות'));
  }, [open]);

  const change = async (next: WindowMode) => {
    const prev = mode;
    setMode(next);
    try {
      const r = await fetch('/preferences', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ window_mode: next }),
      });
      if (!r.ok) throw new Error();
      message.success('נשמר. ייכנס לתוקף בפתיחה הבאה של התוכנה');
    } catch {
      setMode(prev);
      message.error('לא הצלחתי לשמור את ההגדרה');
    }
  };

  return (
    <Modal open={open} onCancel={onClose} footer={null} title="הגדרות" width={480} className="settings-dialog">
      <Typography.Title level={5} style={{ marginTop: 4 }}>כך ייפתח חלון התוכנה</Typography.Title>
      <Radio.Group value={mode ?? undefined} onChange={(e) => change(e.target.value)} disabled={mode === null}>
        <Space direction="vertical" size={10}>
          {OPTIONS.map((o) => (
            <Radio key={o.value} value={o.value}>
              <span style={{ fontWeight: 600 }}>{o.label}</span>
              <div style={{ opacity: 0.75, fontSize: 13 }}>{o.help}</div>
            </Radio>
          ))}
        </Space>
      </Radio.Group>
    </Modal>
  );
}
