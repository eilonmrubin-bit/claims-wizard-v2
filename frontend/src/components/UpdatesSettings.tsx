/** Settings › עדכונים: program version and a manual update check. */
import { useState } from 'react';
import { Button, Spin } from 'antd';
import { CheckCircleOutlined, CloudDownloadOutlined, SyncOutlined, WarningOutlined } from '@ant-design/icons';
import { legalReviewHelp } from '../helpTexts';
import { nextReviewText } from '../legal/legalReview';
import { RELEASES_PAGE, UPDATE_FAILED, checkForUpdate, installUpdate } from './updateInstall';
import type { UpdateInfo } from './updateInstall';

type Phase = 'idle' | 'checking' | 'done' | 'downloading' | 'restarting' | 'failed';

export default function UpdatesSettings({ version, Row }: {
  version?: string;
  Row: React.FC<{ title: string; help?: React.ReactNode; children: React.ReactNode }>;
}) {
  const [phase, setPhase] = useState<Phase>('idle');
  const [result, setResult] = useState<UpdateInfo | null>(null);
  const [error, setError] = useState('');

  const check = async () => {
    setPhase('checking');
    setResult(await checkForUpdate());
    setPhase('done');
  };

  const install = async () => {
    setPhase('downloading');
    try {
      await installUpdate(() => setPhase('restarting'));
    } catch (e) {
      setError(e instanceof Error ? e.message : UPDATE_FAILED);
      setPhase('failed');
    }
  };

  let status: React.ReactNode = null;
  if (phase === 'checking') status = <span><Spin size="small" /> בודק…</span>;
  else if (phase === 'downloading') status = <span><Spin size="small" /> מוריד את גרסה <bdi>{result?.latest}</bdi>…</span>;
  else if (phase === 'restarting') status = <span><Spin size="small" /> מפעיל מחדש…</span>;
  else if (phase === 'failed') status = <span className="upd-status upd-warn"><WarningOutlined /> {error}</span>;
  else if (phase === 'done') {
    if (!result || result.reachable === false) {
      status = <span className="upd-status upd-warn"><WarningOutlined /> אין חיבור לאינטרנט, ולכן לא ניתן לבדוק אם יש עדכון.</span>;
    } else if (result.available) {
      status = (
        <span className="upd-status">
          <CloudDownloadOutlined /> גרסה <b><bdi>{result.latest}</bdi></b> זמינה{' '}
          {result.can_install
            ? <Button type="primary" size="small" onClick={install}>עדכן</Button>
            : <Button type="primary" size="small" href={RELEASES_PAGE} target="_blank">הורדה</Button>}
        </span>
      );
    } else {
      status = <span className="upd-status upd-ok"><CheckCircleOutlined /> הגרסה עדכנית</span>;
    }
  }

  const busy = phase === 'checking' || phase === 'downloading' || phase === 'restarting';
  return (
    <>
      <h3>עדכונים</h3>
      <Row title="גרסה">
        <span className="set-value">
          <span dir="ltr">{version ?? '…'}</span>
          {version?.startsWith('0.') && ' (בטא)'}
        </span>
      </Row>
      <Row title="בדיקת עדכונים" help="התוכנה בודקת אם יש עדכון גם בכל הפעלה.">
        <Button icon={<SyncOutlined />} onClick={check} disabled={busy}>בדוק עדכונים</Button>
      </Row>
      <Row title="הבדיקה הבאה מול נבו" help={legalReviewHelp.body}>
        <span className="set-value"><bdi>{nextReviewText}</bdi></span>
      </Row>
      {status && <div className="upd-result" role="status">{status}</div>}
    </>
  );
}
