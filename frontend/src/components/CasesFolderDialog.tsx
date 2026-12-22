import { useEffect, useState } from 'react';
import { Checkbox, Input, Modal, Radio, Space, message } from 'antd';

const FOLDER_FAILED = 'התיקייה לא הוחלפה. יש לבדוק שהמיקום נכון ושהמחשב מחובר לרשת, ולנסות שוב.';

/** Where the clients are saved: this computer, or a shared folder on the office network that
 *  several computers use together (each computer chooses it once). */
export default function CasesFolderDialog({
  open,
  currentPath,
  shared,
  onClose,
  onChanged,
}: {
  open: boolean;
  currentPath: string;
  shared: boolean;
  onClose: () => void;
  onChanged: () => void;
}) {
  const [where, setWhere] = useState<'local' | 'shared'>(shared ? 'shared' : 'local');
  const [path, setPath] = useState(shared ? currentPath : '');
  const [copy, setCopy] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setWhere(shared ? 'shared' : 'local');
    setPath(shared ? currentPath : '');
    setCopy(true);
    setError(null);
  }, [open, shared, currentPath]);

  const submit = async () => {
    if (where === 'shared' && !path.trim()) { setError('יש להקליד את מיקום התיקייה המשותפת.'); return; }
    setBusy(true);
    setError(null);
    try {
      const r = await fetch('/cases/folder', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: where === 'shared' ? path.trim() : null, copy_existing: copy }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) { setError(typeof data.detail === 'string' ? data.detail : FOLDER_FAILED); return; }
      const copied = copy && data.copied ? ` הועתקו ${data.copied} לקוחות.` : '';
      message.success(`תיקיית הלקוחות הוחלפה.${copied}`);
      onChanged();
      onClose();
    } catch {
      setError(FOLDER_FAILED);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      title="תיקיית הלקוחות"
      okText="שמור"
      cancelText="ביטול"
      onOk={submit}
      onCancel={onClose}
      confirmLoading={busy}
      destroyOnHidden
    >
      <Radio.Group value={where} onChange={(e) => setWhere(e.target.value)}>
        <Space direction="vertical">
          <Radio value="local">במחשב הזה</Radio>
          <Radio value="shared">תיקייה משותפת ברשת המשרד</Radio>
        </Space>
      </Radio.Group>
      {where === 'shared' && (
        <Input
          style={{ marginTop: 12 }}
          dir="ltr"
          value={path}
          onChange={(e) => setPath(e.target.value)}
          placeholder="\\שם-המחשב\תיקייה\אשף התביעות"
          aria-label="מיקום התיקייה המשותפת"
          onPressEnter={submit}
          autoFocus
        />
      )}
      <div style={{ marginTop: 12 }}>
        <Checkbox checked={copy} onChange={(e) => setCopy(e.target.checked)}>
          להעתיק לשם את הלקוחות מהתיקייה הנוכחית
        </Checkbox>
      </div>
      {error && <div role="alert" style={{ marginTop: 12, color: 'var(--ant-color-error, #c0392b)' }}>{error}</div>}
    </Modal>
  );
}
