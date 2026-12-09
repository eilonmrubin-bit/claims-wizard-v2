/**
 * "There is a new version" bar. Checks once on start (backend/app/updates.py);
 * offline or up to date shows nothing.
 */
import { useEffect, useState } from 'react';
import { Button, Spin } from 'antd';
import { CloudDownloadOutlined } from '@ant-design/icons';

interface UpdateInfo {
  available: boolean;
  current: string;
  latest: string | null;
  notes: string | null;
  can_install: boolean;
}

type Phase = 'offer' | 'downloading' | 'restarting' | 'failed' | 'hidden';

const RELEASES_PAGE = 'https://github.com/eilonmrubin-bit/claims-wizard-v2/releases/latest';

/** After the swap the new program serves the same address; reload once it answers with the new version. */
async function waitForVersion(version: string) {
  for (let i = 0; i < 120; i++) {
    await new Promise((r) => setTimeout(r, 1000));
    try {
      const r = await fetch('/health', { cache: 'no-store' });
      if (r.ok && (await r.json()).version === version) {
        window.location.reload();
        return;
      }
    } catch {
      /* the old program has stopped and the new one is starting */
    }
  }
}

export default function UpdateBanner() {
  const [info, setInfo] = useState<UpdateInfo | null>(null);
  const [phase, setPhase] = useState<Phase>('offer');
  const [error, setError] = useState('');

  useEffect(() => {
    fetch('/update/check')
      .then((r) => (r.ok ? r.json() : null))
      .then((d: UpdateInfo | null) => d?.available && setInfo(d))
      .catch(() => {});
  }, []);

  if (!info || phase === 'hidden') return null;

  const install = async () => {
    setPhase('downloading');
    try {
      const r = await fetch('/update/apply', { method: 'POST' });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || 'העדכון נכשל');
      setPhase('restarting');
      await waitForVersion(data.version);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'העדכון נכשל');
      setPhase('failed');
    }
  };

  return (
    <div className="update-banner" role="status">
      <CloudDownloadOutlined className="update-banner-icon" />
      {phase === 'offer' && (
        <>
          <span className="update-banner-text">
            יש גרסה חדשה של התוכנה: <b><bdi>{info.latest}</bdi></b> (אצלך <bdi>{info.current}</bdi>).
            {info.notes && <span className="update-banner-notes"> {info.notes.split('\n')[0]}</span>}
          </span>
          {info.can_install ? (
            <Button type="primary" size="small" onClick={install}>עדכן עכשיו</Button>
          ) : (
            <Button size="small" href={RELEASES_PAGE} target="_blank">להורדה</Button>
          )}
          <Button type="text" size="small" onClick={() => setPhase('hidden')}>לא עכשיו</Button>
        </>
      )}
      {phase === 'downloading' && (
        <span className="update-banner-text"><Spin size="small" /> מוריד את הגרסה החדשה… אפשר להמשיך לעבוד.</span>
      )}
      {phase === 'restarting' && (
        <span className="update-banner-text"><Spin size="small" /> מפעיל מחדש את התוכנה בגרסה החדשה…</span>
      )}
      {phase === 'failed' && (
        <>
          <span className="update-banner-text">{error}</span>
          <Button type="text" size="small" onClick={() => setPhase('hidden')}>סגור</Button>
        </>
      )}
    </div>
  );
}
