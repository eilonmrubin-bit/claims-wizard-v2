/**
 * "בחירת לקוח" on the home screen's כתב תביעה / נספח חישובים cards: the saved clients, each with
 * the same export button as in the saved-clients list. The results are loaded (or recalculated)
 * only when the button is pressed.
 */
import { useEffect, useMemo, useRef, useState } from 'react';
import { Empty, Input, Modal } from 'antd';
import { SearchOutlined } from '@ant-design/icons';
import { ClaimExportButton } from '../../results/ClaimExportButton';
import { ExcelExportButton } from '../../results/ExcelExportButton';
import { loadCaseForExport, type CaseExportSource } from '../caseExportSource';
import { formatDate } from '../../results/format';

export type PickerKind = 'claim' | 'appendix';

interface ClientRow {
  case_id: string;
  case_name: string;
  worker_name: string | null;
  defendant_name: string | null;
  last_modified: string;
}

const TITLES: Record<PickerKind, string> = { claim: 'כתב תביעה', appendix: 'נספח חישובים' };

export default function ClientPicker({ kind, onClose }: { kind: PickerKind | null; onClose: () => void }) {
  const [rows, setRows] = useState<ClientRow[] | null>(null);
  const [query, setQuery] = useState('');
  const sources = useRef(new Map<string, Promise<CaseExportSource | null>>());

  // Mounted anew for each opening (HomeScreen keys it by kind): the search starts empty
  useEffect(() => {
    if (!kind) return;
    fetch('/cases/list').then(r => r.json()).then(d => setRows(d.cases ?? [])).catch(() => setRows([]));
  }, [kind]);

  const shown = useMemo(() => {
    const q = query.trim();
    if (!rows || !q) return rows ?? [];
    return rows.filter(r => [r.case_name, r.worker_name, r.defendant_name].some(v => v?.includes(q)));
  }, [rows, query]);

  const source = (caseId: string) => {
    let p = sources.current.get(caseId);
    if (!p) {
      p = loadCaseForExport(caseId);
      sources.current.set(caseId, p);
      p.then(r => { if (!r) sources.current.delete(caseId); });
    }
    return p;
  };

  return (
    <Modal
      open={kind !== null}
      title={kind ? `${TITLES[kind]}: בחירת לקוח` : ''}
      footer={null}
      onCancel={onClose}
      width={720}
      className="client-picker"
    >
      <Input
        allowClear
        autoFocus
        size="large"
        prefix={<SearchOutlined />}
        placeholder="שם הלקוח, העובד או הנתבע"
        value={query}
        onChange={e => setQuery(e.target.value)}
      />
      {rows !== null && shown.length === 0 ? (
        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={rows.length ? 'לא נמצא לקוח בשם הזה.' : 'אין לקוחות שמורים.'} />
      ) : (
        <ul className="client-picker-list">
          {shown.map(r => {
            const props = {
              load: () => source(r.case_id),
              workerName: r.worker_name,
              defendantName: r.defendant_name,
              caseName: r.case_name,
              caseId: r.case_id,
            };
            return (
              <li key={r.case_id} className="client-picker-row">
                <div className="client-picker-names">
                  <span className="client-picker-name">{r.case_name || r.worker_name || 'ללא שם'}</span>
                  <span className="client-picker-sub">
                    {[r.defendant_name, r.last_modified ? formatDate(r.last_modified.slice(0, 10)) : null].filter(Boolean).join(' · ')}
                  </span>
                </div>
                {kind === 'claim' ? <ClaimExportButton {...props} /> : <ExcelExportButton {...props} />}
              </li>
            );
          })}
        </ul>
      )}
    </Modal>
  );
}
