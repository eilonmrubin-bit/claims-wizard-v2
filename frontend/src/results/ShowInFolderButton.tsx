/**
 * "הצג בתיקייה": shown once the exported file exists in Documents\אשף התביעות (Windows program),
 * opens Explorer with the file selected. Next to it, "שמור בדרייב" (DriveSaveButton) for a saved client.
 */
import { useEffect, useState } from 'react';
import { Button } from 'antd';
import { FolderOpenOutlined } from '@ant-design/icons';
import { EXPORT_SAVED } from './exportDelivery';
import { showError } from '../app/notify';
import { DriveSaveButton } from './DriveSaveButton';

interface Props {
  fileName: string;
  caseId?: string | null;
  /** More buttons for a file that exists, by its saved name (the claim: print with the exhibits) */
  extra?: (saved: string) => React.ReactNode;
}

export const ShowInFolderButton: React.FC<Props> = ({ fileName, caseId, extra }) => {
  const [saved, setSaved] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    fetch(`/export/saved?name=${encodeURIComponent(fileName)}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (live) setSaved(d?.exists ? fileName : null); })
      .catch(() => {});
    const onSaved = (e: Event) => {
      const { requested, saved: name } = (e as CustomEvent<{ requested: string; saved: string }>).detail;
      if (requested === fileName) setSaved(name);
    };
    window.addEventListener(EXPORT_SAVED, onSaved);
    return () => { live = false; window.removeEventListener(EXPORT_SAVED, onSaved); };
  }, [fileName]);

  if (!saved) return null;

  const show = async () => {
    const r = await fetch('/export/show', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ file_name: saved }),
    }).catch(() => null);
    if (!r?.ok) {
      const err = await r?.json().catch(() => null);
      showError(typeof err?.detail === 'string' ? err.detail : 'התיקייה לא נפתחה. אפשר למצוא את הקובץ בתיקייה מסמכים › אשף התביעות.');
      if (r?.status === 404) setSaved(null);
    }
  };

  return (
    <>
      <Button icon={<FolderOpenOutlined />} onClick={show}>הצג בתיקייה</Button>
      {caseId && <DriveSaveButton fileName={saved} caseId={caseId} />}
      {extra?.(saved)}
    </>
  );
};
