/**
 * "ממיר תצהירים" on the home screen (a dialog): takes only a statement of claim made by the wizard (user,
 * 16.12.2026), recognized by the hidden marker in the Word file (backend /affidavit/check, the
 * file is read on this computer only). Then: the affidavit editor (עורך תצהירים, a page in the
 * user's Claude account) and the detailed calculations file for the affidavits stage.
 */
import { useRef, useState } from 'react';
import { Button, Spin } from 'antd';
import { AuditOutlined, CheckOutlined, CloseOutlined, InboxOutlined } from '@ant-design/icons';
import { DETAILED_EXCEL, ExcelExportButton } from '../../results/ExcelExportButton';
import { loadCaseForExport } from '../caseExportSource';
import { openOfficeTool } from './officeTools';

interface Checked { wizard: boolean; case_id?: string | null; client_name?: string | null; worker_name?: string | null }
type State = { kind: 'idle' | 'over' | 'checking' | 'foreign' } | { kind: 'wizard'; file: string; found: Checked };

export default function AffidavitCard() {
  const [state, setState] = useState<State>({ kind: 'idle' });
  const pick = useRef<HTMLInputElement>(null);

  const take = async (file: File | undefined) => {
    if (!file) { setState({ kind: 'idle' }); return; }
    setState({ kind: 'checking' });
    try {
      const r = await fetch(`/affidavit/check?name=${encodeURIComponent(file.name)}`, { method: 'POST', body: file });
      const found = (await r.json()) as Checked;
      setState(r.ok && found.wizard ? { kind: 'wizard', file: file.name, found } : { kind: 'foreign' });
    } catch {
      setState({ kind: 'foreign' });
    }
  };

  if (state.kind === 'wizard') {
    const { found } = state;
    const title = found.client_name ? `כתב תביעה - ${found.client_name}` : state.file.replace(/\.docx$/i, '');
    return (
      <div className="shelf-drop shelf-drop-done">
        <div className="shelf-drop-file">
          <span><CheckOutlined /> {title}</span>
          <Button type="text" size="small" className="shelf-drop-clear" icon={<CloseOutlined />} title="קובץ אחר" aria-label="קובץ אחר" onClick={() => setState({ kind: 'idle' })} />
        </div>
        <div className="shelf-drop-actions">
          <Button type="primary" icon={<AuditOutlined />} onClick={() => openOfficeTool('affidavit-editor')}>הכנת תצהיר</Button>
          {found.case_id && (
            <ExcelExportButton
              {...DETAILED_EXCEL}
              label="פירוט חישובים"
              secondary
              load={() => loadCaseForExport(found.case_id as string)}
              caseName={found.client_name}
              workerName={found.worker_name}
              caseId={found.case_id}
            />
          )}
        </div>
      </div>
    );
  }

  const cls = `shelf-drop${state.kind === 'over' ? ' is-over' : ''}${state.kind === 'foreign' ? ' is-error' : ''}`;
  return (
    <div
      className={cls}
      role="button"
      tabIndex={0}
      aria-label="גרור לכאן כתב תביעה"
      onClick={() => pick.current?.click()}
      onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick.current?.click(); } }}
      onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); if (state.kind !== 'over') setState({ kind: 'over' }); }}
      onDragLeave={() => setState({ kind: 'idle' })}
      onDrop={(e) => { e.preventDefault(); e.stopPropagation(); take(e.dataTransfer.files[0]); }}
    >
      {state.kind === 'checking' ? <Spin /> : <InboxOutlined className="shelf-drop-icon" />}
      <div className="shelf-drop-title">גרור לכאן כתב תביעה</div>
      {state.kind === 'foreign'
        ? <div className="shelf-drop-error">הקובץ לא הופק באשף התביעות.</div>
        : <div className="shelf-drop-sub">לבחירת קובץ</div>}
      <input
        ref={pick}
        type="file"
        accept=".docx"
        hidden
        onClick={(e) => e.stopPropagation()}
        onChange={(e) => { take(e.target.files?.[0]); e.target.value = ''; }}
      />
    </div>
  );
}
