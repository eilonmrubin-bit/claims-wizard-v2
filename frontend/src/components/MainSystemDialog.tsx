import { useRef, useState } from 'react';
import { Input, Modal, message } from 'antd';
import type { InputRef } from 'antd';

/** On a laptop: where the office's shared clients folder is, as seen from the office network.
 *  Mounted only while open, so it starts from the saved value each time.
 *  It turns on the button "העברה למערכת הראשית" in the clients list. Empty = no button. */
export default function MainSystemDialog({ open, current, onClose, onChanged }: {
  open: boolean;
  current: string;
  onClose: () => void;
  onChanged: () => void;
}) {
  const [path, setPath] = useState(current);
  const pathRef = useRef<InputRef>(null);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    const r = await fetch('/cases/sync', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: path.trim() || null }),
    }).catch(() => null);
    const data = r ? await r.json().catch(() => ({})) : {};
    if (!r?.ok) { setError(typeof data.detail === 'string' ? data.detail : 'התיקייה לא נשמרה. יש לבדוק שהמיקום נכון, ולנסות שוב.'); return; }
    message.success('נשמר');
    onChanged();
    onClose();
  };

  return (
    <Modal open={open} title="תיקיית המערכת הראשית" okText="שמור" cancelText="ביטול" onOk={submit} onCancel={onClose} destroyOnHidden
      afterOpenChange={(shown) => { if (shown) pathRef.current?.focus({ cursor: 'all' }); }}>
      <Input
        dir="ltr"
        value={path}
        onChange={(e) => setPath(e.target.value)}
        placeholder="\\שם-המחשב\תיקייה\אשף התביעות"
        aria-label="מיקום תיקיית המערכת הראשית"
        onPressEnter={submit}
        ref={pathRef}
      />
      {error && <div role="alert" style={{ marginTop: 12, color: 'var(--ant-color-error, #c0392b)' }}>{error}</div>}
    </Modal>
  );
}
