/**
 * "There is a new version" bar. Checks once on start (backend/app/updates.py);
 * offline or up to date shows nothing. ✕ hides it until the program is opened again (user, 22.12.2026);
 * the update stays available in Settings › עדכונים.
 */
import { useEffect, useState } from 'react';
import { Button, Spin } from 'antd';
import { CloseOutlined, CloudDownloadOutlined } from '@ant-design/icons';
import { RELEASES_PAGE, UPDATE_FAILED, checkForUpdate, installUpdate } from './updateInstall';
import type { UpdateInfo } from './updateInstall';

type Phase = 'offer' | 'downloading' | 'restarting' | 'failed';

export default function UpdateBanner() {
  const [info, setInfo] = useState<UpdateInfo | null>(null);
  const [phase, setPhase] = useState<Phase>('offer');
  const [error, setError] = useState('');
  const [closed, setClosed] = useState(false);

  useEffect(() => {
    checkForUpdate().then((d) => { if (d?.available) setInfo(d); });
  }, []);

  if (!info || closed) return null;

  const install = async () => {
    setPhase('downloading');
    try {
      await installUpdate(() => setPhase('restarting'));
    } catch (e) {
      setError(e instanceof Error ? e.message : UPDATE_FAILED);
      setPhase('failed');
    }
  };

  return (
    <div className="update-banner" role="status">
      <CloudDownloadOutlined className="update-banner-icon" />
      {phase === 'offer' && (
        <>
          <span className="update-banner-text">גרסה <b><bdi>{info.latest}</bdi></b> זמינה</span>
          {info.can_install ? (
            <Button type="primary" size="small" onClick={install}>עדכן</Button>
          ) : (
            <Button type="primary" size="small" href={RELEASES_PAGE} target="_blank">הורד</Button>
          )}
        </>
      )}
      {phase === 'downloading' && (
        <span className="update-banner-text"><Spin size="small" /> מוריד את גרסה <bdi>{info.latest}</bdi>…</span>
      )}
      {phase === 'restarting' && (
        <span className="update-banner-text"><Spin size="small" /> מפעיל מחדש…</span>
      )}
      {phase === 'failed' && (
        <>
          <span className="update-banner-text">{error}</span>
          <Button type="primary" size="small" onClick={install}>נסה שוב</Button>
        </>
      )}
      {(phase === 'offer' || phase === 'failed') && (
        <button type="button" className="update-banner-close" aria-label="סגור את הודעת העדכון" onClick={() => setClosed(true)}><CloseOutlined /></button>
      )}
    </div>
  );
}
