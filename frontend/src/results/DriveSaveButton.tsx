/**
 * "שמור בדרייב": copies the exported file (with the edits made in it) to the client's folder in
 * Google Drive, sub-folder "כתב תביעה" or "תחשיב" (backend app/drive_clients.py, hub/SKILL.md).
 * Shown only when the Drive client folders are on this computer.
 */
import { TRY_AGAIN, showError } from '../app/notify';
import { useEffect, useState } from 'react';
import { Button, message } from 'antd';
import { CloudUploadOutlined } from '@ant-design/icons';

let available: Promise<boolean> | null = null;

function driveAvailable(): Promise<boolean> {
  available ??= fetch('/export/drive')
    .then((r) => (r.ok ? r.json() : null))
    .then((d) => Boolean(d?.available))
    .catch(() => false);
  return available;
}

export const DriveSaveButton: React.FC<{ fileName: string; caseId: string }> = ({ fileName, caseId }) => {
  const [shown, setShown] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let live = true;
    driveAvailable().then((ok) => { if (live) setShown(ok); });
    return () => { live = false; };
  }, []);

  if (!shown) return null;

  const save = async () => {
    setBusy(true);
    const r = await fetch('/export/drive', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ file_name: fileName, case_id: caseId }),
    }).catch(() => null);
    setBusy(false);
    const d = await r?.json().catch(() => null);
    if (!r?.ok) {
      showError(typeof d?.detail === 'string' ? d.detail : `הקובץ לא נשמר בדרייב. ${TRY_AGAIN}`);
      return;
    }
    message.success(d?.status === 'same'
      ? 'הקובץ כבר שמור בתיקיית הלקוח בדרייב.'
      : d?.status === 'replaced'
        ? 'הקובץ נשמר בתיקיית הלקוח בדרייב. הקובץ הקודם הועבר לתיקייה "גרסאות קודמות".'
        : 'הקובץ נשמר בתיקיית הלקוח בדרייב.');
  };

  return <Button icon={<CloudUploadOutlined />} loading={busy} onClick={save}>שמור בדרייב</Button>;
};
