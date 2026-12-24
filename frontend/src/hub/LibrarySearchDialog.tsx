import { useEffect, useRef, useState } from 'react';
import { Button, Input, Modal, Segmented, Select, Spin } from 'antd';
import type { InputRef } from 'antd';
import { FileOutlined, FolderOutlined, ReloadOutlined, SearchOutlined, UserOutlined } from '@ant-design/icons';
import { displayDate, hub, snippetParts } from './api';
import type { LibraryRoot, LibraryStatus, SearchHit } from './api';
import './hub.css';
import { NOT_DONE, errorText, showError } from '../app/notify';

interface Props {
  open: boolean;
  onClose: () => void;
  onOpenClient: (caseId: string) => void;
}

const DEFAULT_MARKS: [string, string] = ['[[', ']]'];

/** Case names: folder names only, one result per case. Content: also the text inside documents. */
type Scope = 'folders' | 'content' | 'industry';

/** Search the local library: the wizard's clients and the documents in the folders chosen in Settings › מאגר מקומי. */
export default function LibrarySearchDialog({ open, onClose, onOpenClient }: Props) {
  const [query, setQuery] = useState('');
  const [hits, setHits] = useState<SearchHit[]>([]);
  const [marks, setMarks] = useState(DEFAULT_MARKS);
  const [busy, setBusy] = useState(false);
  const [scope, setScope] = useState<Scope>('folders');
  const [industries, setIndustries] = useState<{ id: string; name: string; terms: string[] }[]>([]);
  const [industry, setIndustry] = useState<string | undefined>(undefined);
  const [status, setStatus] = useState<LibraryStatus | null>(null);
  const [roots, setRoots] = useState<LibraryRoot[] | null>(null);
  const input = useRef<InputRef>(null);

  const loadStatus = () => hub.status().then(setStatus).catch(() => setStatus(null));

  useEffect(() => {
    if (!open) return;
    loadStatus();
    hub.roots().then(setRoots).catch(() => setRoots([]));
    hub.industries().then(setIndustries).catch(() => setIndustries([]));
    setTimeout(() => input.current?.focus(), 50);
  }, [open]);

  // While the library is being updated, show its progress
  useEffect(() => {
    if (!open || !status?.running) return;
    const t = setInterval(loadStatus, 2000);
    return () => clearInterval(t);
  }, [open, status?.running]);

  // Search 250 ms after the last key press
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const runSearch = (value: string, inScope: Scope) => {
    clearTimeout(timer.current);
    const q = value.trim();
    if (!q) { setHits([]); setBusy(false); return; }
    setBusy(true);
    timer.current = setTimeout(() => {
      hub.search(q, inScope === 'folders' ? 'folders' : undefined)
        .then((r) => { setHits(r.results); setMarks(r.marks ?? DEFAULT_MARKS); })
        .catch(() => setHits([]))
        .finally(() => setBusy(false));
    }, 250);
  };
  const onType = (value: string) => { setQuery(value); runSearch(value, scope); };
  const searchIndustry = (id: string | undefined) => {
    setIndustry(id);
    clearTimeout(timer.current);
    if (!id) { setHits([]); return; }
    setBusy(true);
    hub.searchIndustry(id).then(setHits).catch(() => setHits([])).finally(() => setBusy(false));
  };
  const onScope = (value: Scope) => {
    setScope(value);
    if (value === 'industry') searchIndustry(industry);
    else runSearch(query, value);
  };
  useEffect(() => () => clearTimeout(timer.current), []);

  const refresh = async () => {
    await hub.refresh().catch(() => null);
    loadStatus();
  };

  const openHit = async (hit: SearchHit) => {
    if (hit.kind === 'client' && hit.case_id) {
      onClose();
      onOpenClient(hit.case_id);
      return;
    }
    if (hit.path) {
      try { await (hit.kind === 'folder' ? hub.openFolder(hit.path) : hub.openDocument(hit.path)); } catch (e) { showError(errorText(e, NOT_DONE)); }
    }
  };

  const clients = hits.filter((h) => h.kind === 'client');
  const documents = hits.filter((h) => h.kind === 'document');
  const folders = hits.filter((h) => h.kind === 'folder');

  return (
    <Modal
      open={open}
      onCancel={onClose}
      closable={{ 'aria-label': 'סגור' }}
      title="חיפוש במאגר"
      width={860}
      footer={null}
      className="library-dialog"
      destroyOnHidden
    >
      {scope === 'industry' ? (
        <Select
          size="large"
          style={{ width: '100%' }}
          placeholder="בחירת ענף"
          value={industry}
          onChange={searchIndustry}
          options={industries.map((i) => ({ value: i.id, label: i.name }))}
        />
      ) : (
        <Input
        ref={input}
        size="large"
        allowClear
        prefix={<SearchOutlined />}
        placeholder={scope === 'folders' ? 'שם לקוח, שם נתבע או שם תיק' : 'שם לקוח, שם נתבע או מילה מתוך מסמך'}
        value={query}
        onChange={(e) => onType(e.target.value)}
      />
      )}
      <Segmented
        className="library-scope"
        value={scope}
        onChange={(v) => onScope(v as Scope)}
        options={[
          { value: 'folders', label: 'שם תיק' },
          { value: 'content', label: 'תוכן המסמכים' },
          { value: 'industry', label: 'ענף' },
        ]}
      />

      <div className="library-results" aria-live="polite">
        {busy && <div className="library-busy"><Spin size="small" /></div>}
        {!busy && (scope === 'industry' ? !!industry : !!query.trim()) && hits.length === 0 && <p className="library-empty">לא נמצאו תוצאות.</p>}

        {clients.length > 0 && (
          <section>
            <h4>לקוחות</h4>
            <ul>
              {clients.map((h) => (
                <li key={h.case_id}>
                  <button type="button" className="library-hit" onClick={() => openHit(h)}>
                    <UserOutlined />
                    <span className="library-hit-main">
                      <span className="library-hit-title">{h.title}</span>
                      {h.subtitle && <span className="library-hit-sub">{h.subtitle}</span>}
                    </span>
                    <span className="library-hit-date">{displayDate(h.modified)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        {folders.length > 0 && (
          <section>
            <h4>תיקים</h4>
            <ul>
              {folders.map((h) => (
                <li key={h.path}>
                  <button type="button" className="library-hit" onClick={() => openHit(h)}>
                    <FolderOutlined />
                    <span className="library-hit-main">
                      <span className="library-hit-title">{h.title}</span>
                      {h.subtitle && <span className="library-hit-sub">{h.subtitle}</span>}
                      <span className="library-hit-sub">
                        {h.source === 'lawpalace' && 'היכל המשפט · '}
                        {scope === 'industry' ? 'מסמכים תואמים' : 'מסמכים'}: {(h.documents ?? 0).toLocaleString('he-IL')}
                        {h.terms && h.terms.length > 0 && ` · ${h.terms.join(', ')}`}
                      </span>
                      <span className="library-hit-path" dir="ltr">{h.folder}</span>
                    </span>
                    <span className="library-hit-date">{displayDate(h.modified)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        {documents.length > 0 && (
          <section>
            <h4>מסמכים</h4>
            <ul>
              {documents.map((h) => (
                <li key={h.path}>
                  <button type="button" className="library-hit" onClick={() => openHit(h)}>
                    <FileOutlined />
                    <span className="library-hit-main">
                      <span className="library-hit-title">
                        {h.ext ? h.title.slice(0, -(h.ext.length + 1)) : h.title}
                        {h.ext && <span className="library-hit-ext" dir="ltr">{h.ext.toUpperCase()}</span>}
                      </span>
                      {h.case && <span className="library-hit-sub">{h.case}</span>}
                      {h.snippet && (
                        <span className="library-hit-snippet">
                          {snippetParts(h.snippet, marks).map((p, i) => (p.hit ? <mark key={i}>{p.text}</mark> : <span key={i}>{p.text}</span>))}
                        </span>
                      )}
                      <span className="library-hit-path" dir="ltr">{h.folder}</span>
                    </span>
                    <span className="library-hit-date">{displayDate(h.modified)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>

      <div className="library-status">
        {roots && roots.length === 0 ? (
          <span>לא נבחרו תיקיות למאגר. בוחרים אותן בהגדרות, בקטגוריה מאגר מקומי.</span>
        ) : status ? (
          <span>
            {status.running
              ? 'המאגר מתעדכן…'
              : `לקוחות במאגר: ${status.clients.toLocaleString('he-IL')}. מסמכים: ${status.documents.toLocaleString('he-IL')}.`
                + (status.lawpalace_clients ? ` לקוחות מהיכל המשפט: ${status.lawpalace_clients.toLocaleString('he-IL')}.` : '')}
            {!status.running && status.last_indexed && ` עודכן ב-${displayDate(status.last_indexed)}.`}
          </span>
        ) : <span />}
        <Button size="small" icon={<ReloadOutlined />} onClick={refresh} disabled={status?.running}>
          עדכן את המאגר
        </Button>
      </div>
    </Modal>
  );
}
