import { useRef, useState } from 'react';
import { Button } from 'antd';
import { AuditOutlined, CheckOutlined, InboxOutlined } from '@ant-design/icons';

/** MOCKUP: the affidavit card's drop zone (wizard claims only). ?affidavit=wizard|foreign shows the state after a drop. */
type DropState = 'idle' | 'over' | 'wizard' | 'foreign';

function initialState(): DropState {
  const p = new URLSearchParams(window.location.search).get('affidavit');
  return p === 'wizard' || p === 'foreign' || p === 'over' ? p : 'idle';
}

export default function AffidavitDrop() {
  const [state, setState] = useState<DropState>(initialState);
  const pick = useRef<HTMLInputElement>(null);

  const onFile = (name: string) => setState(name.includes('ישן') ? 'foreign' : 'wizard');

  if (state === 'wizard') {
    return (
      <div className="shelf-drop shelf-drop-done">
        <div className="shelf-drop-file"><CheckOutlined /> כתב תביעה - לקוח לדוגמה</div>
        <div className="shelf-drop-actions">
          <Button type="primary" icon={<AuditOutlined />}>הכנת תצהיר</Button>
          <Button onClick={() => setState('idle')}>קובץ אחר</Button>
        </div>
      </div>
    );
  }

  return (
    <>
      <div
        className={`shelf-drop${state === 'over' ? ' is-over' : ''}${state === 'foreign' ? ' is-error' : ''}`}
        role="button"
        tabIndex={0}
        onClick={() => pick.current?.click()}
        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') pick.current?.click(); }}
        onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); setState('over'); }}
        onDragLeave={() => setState('idle')}
        onDrop={(e) => { e.preventDefault(); e.stopPropagation(); onFile(e.dataTransfer.files[0]?.name ?? ''); }}
      >
        <InboxOutlined className="shelf-drop-icon" />
        <div className="shelf-drop-title">גרור לכאן כתב תביעה</div>
        {state === 'foreign'
          ? <div className="shelf-drop-error">הקובץ לא הופק באשף התביעות.</div>
          : <div className="shelf-drop-sub">לבחירת קובץ</div>}
        <input ref={pick} type="file" accept=".docx" hidden onChange={(e) => onFile(e.target.files?.[0]?.name ?? '')} />
      </div>

    </>
  );
}
