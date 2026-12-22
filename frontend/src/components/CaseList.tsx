/**
 * CaseList - clients (לקוחות) and matters (תיקים).
 *
 * Features:
 * - Matters first, each with its clients; then the clients that belong to no matter
 * - Search by client name, worker or defendant (a matter whose name matches shows all its clients)
 * - New client, new matter, new client inside a matter (with the matter's defendants)
 * - Put a client in a matter / take it out, rename or ungroup a matter (clients stay)
 * - Delete a client with confirmation; open a client on click
 * - Send a client as a file, and open a received file (app/caseTransfer.tsx)
 */

import { useState, useEffect, useRef } from 'react';
import { Card, List, Input, Button, Space, Modal, Empty, Spin, Typography, message } from 'antd';
import { PlusOutlined, SearchOutlined, FileOutlined, FolderOpenOutlined, FolderAddOutlined, FileSearchOutlined } from '@ant-design/icons';
import { pickAndImportCase } from '../app/caseTransfer';
import { loadCaseForExport, type CaseExportSource } from './caseExportSource';
import ClientListItem from './ClientListItem';
import NewClaimDialog from './NewClaimDialog';
import LibrarySearchDialog from '../hub/LibrarySearchDialog';
import SyncButton from './SyncButton';
import { explainNewVersions, fetchVersionGroups, versionComputers } from './clientVersions';
import { fetchSyncSettings } from './officeSync';
import MatterCard from './MatterCard';
import { caseTitle, matterTitle, type CaseListItem, type Matter } from './clientList';
import MatterDialog, { type MatterDialogState } from './MatterDialog';
import AppLogo from './AppLogo';
import AppTitle from './AppTitle';
import { TRY_AGAIN, showError } from '../app/notify';
import { useReturnFocus } from '../hooks/useReturnFocus';

const DELETE_FAILED = `הלקוח לא נמחק. ${TRY_AGAIN}`;

const { Title } = Typography;
const { Search } = Input;

/** The shared clients folder on the office network can't be reached (its message is for the user) */
class FolderError extends Error {}

interface CaseListProps {
  onSelectCase: (caseId: string) => void;
  onNewCase: () => void;
  onNewClientInMatter: (matterId: string) => void;
  hasUnsavedChanges: boolean;
}

async function send(url: string, method: string, body?: unknown): Promise<boolean> {
  try {
    const r = await fetch(url, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
    return r.ok;
  } catch {
    return false;
  }
}

const CaseList: React.FC<CaseListProps> = ({
  onSelectCase,
  onNewCase,
  onNewClientInMatter,
  hasUnsavedChanges,
}) => {
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [matters, setMatters] = useState<Matter[]>([]);
  const [computers, setComputers] = useState<Map<string, string>>(new Map());
  const [syncOn, setSyncOn] = useState(false);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [librarySearch, setLibrarySearch] = useState(false);
  const [deleteModal, setDeleteModal] = useState<{ visible: boolean; caseId: string; caseName: string }>({
    visible: false,
    caseId: '',
    caseName: '',
  });
  const [dialog, setDialog] = useState<MatterDialogState>(null);

  // The reason the list couldn't be loaded (e.g. the shared office folder is unreachable)
  const [loadError, setLoadError] = useState<string | null>(null);
  const requestSeq = useRef(0);
  const searchTimer = useRef<number | undefined>(undefined);
  // Results fetched for the export buttons: Word and Excel of the same client share one load
  const exportSources = useRef(new Map<string, Promise<CaseExportSource | null>>());
  const exportSource = (caseId: string) => {
    let p = exportSources.current.get(caseId);
    if (!p) {
      p = loadCaseForExport(caseId, () => handleSelectCase(caseId));
      exportSources.current.set(caseId, p);
      p.then(r => { if (!r) exportSources.current.delete(caseId); });
    }
    return p;
  };

  // Load on mount; the list always opens at the top of the page
  useEffect(() => {
    window.scrollTo(0, 0);
    loadCases();
    fetchSyncSettings().then((s) => setSyncOn(!!s.main && s.available)).catch(() => undefined);
    return () => window.clearTimeout(searchTimer.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once on mount
  }, []);

  /** Fetch the clients (all, or the search results) and the matters; ignores superseded answers */
  const fetchCases = async (query: string) => {
    const seq = ++requestSeq.current;
    exportSources.current.clear();
    setLoading(true);
    try {
      const url = query.trim() ? `/cases/search?q=${encodeURIComponent(query.trim())}` : '/cases/list';
      const [response, mattersResponse, versions] = await Promise.all([fetch(url), fetch('/matters'), fetchVersionGroups()]);
      if (response.status === 503) {
        const detail = (await response.json().catch(() => ({}))).detail;
        throw new FolderError(typeof detail === 'string' ? detail : 'תיקיית הלקוחות לא זמינה.');
      }
      if (!response.ok || !mattersResponse.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      const mattersData = await mattersResponse.json();
      if (seq !== requestSeq.current) return;
      setCases(data.cases || []);
      setMatters(mattersData.matters || []);
      setComputers(versionComputers(versions));
      explainNewVersions(versions, data.cases || []);
      setLoadError(null);
    } catch (err) {
      if (seq !== requestSeq.current) return;
      setCases([]);
      setMatters([]);
      setLoadError(err instanceof FolderError ? err.message : 'רשימת הלקוחות לא נטענה. יש לנסות שוב.');
      console.error('Error loading cases:', err);
    } finally {
      if (seq === requestSeq.current) setLoading(false);
    }
  };

  useReturnFocus(deleteModal.visible, '.case-list-card input');

  const loadCases = () => fetchCases(searchQuery);

  // Search while typing (debounced); Enter / the search button search at once
  const handleQueryChange = (query: string) => {
    setSearchQuery(query);
    window.clearTimeout(searchTimer.current);
    searchTimer.current = window.setTimeout(() => fetchCases(query), 300);
  };

  const handleSearch = (query: string) => {
    window.clearTimeout(searchTimer.current);
    setSearchQuery(query);
    fetchCases(query);
  };

  const handleDelete = async () => {
    try {
      const response = await fetch(`/cases/${deleteModal.caseId}`, {
        method: 'DELETE',
      });
      const data = await response.json();

      if (data.success) {
        message.success('הלקוח נמחק');
        loadCases();
      } else {
        showError(data.error || DELETE_FAILED);
      }
    } catch (err) {
      showError(DELETE_FAILED);
      console.error('Error deleting case:', err);
    } finally {
      setDeleteModal({ visible: false, caseId: '', caseName: '' });
    }
  };

  /** Leaving the open client: ask first when it has unsaved changes */
  const guarded = (go: () => void) => {
    if (hasUnsavedChanges) {
      Modal.confirm({
        title: 'שינויים לא שמורים',
        content: 'יש שינויים שלא נשמרו. האם להמשיך בכל זאת?',
        okText: 'המשך',
        cancelText: 'ביטול',
        okType: 'danger',
        onOk: go,
      });
    } else {
      go();
    }
  };

  const handleSelectCase = (caseId: string) => guarded(() => onSelectCase(caseId));
  // "לקוח חדש" opens from a questionnaire in the Drive folder, or empty (same as the home screen)
  const [newClaim, setNewClaim] = useState(false);
  const handleNewCase = () => setNewClaim(true);

  // ---------- matters ----------
  const failed = () => showError(`השינוי בתיק לא נשמר. ${TRY_AGAIN}`);

  const createMatter = async (name: string, clientIds: string[]) => {
    if (await send('/matters', 'POST', { name, client_ids: clientIds })) loadCases();
    else failed();
  };
  const renameMatter = async (m: Matter, name: string) => {
    if (await send(`/matters/${m.id}`, 'PUT', { name })) loadCases();
    else failed();
  };
  const addToMatter = async (caseId: string, matterId: string) => {
    if (await send(`/matters/${matterId}/clients/${encodeURIComponent(caseId)}`, 'POST')) loadCases();
    else failed();
  };
  const removeFromMatter = async (caseId: string) => {
    if (await send(`/matters/clients/${encodeURIComponent(caseId)}`, 'DELETE')) loadCases();
    else failed();
  };
  const ungroup = (m: Matter) => {
    Modal.confirm({
      title: 'פירוק תיק',
      content: `לפרק את התיק "${matterTitle(m)}"? הלקוחות שבו לא יימחקו, והם יופיעו ברשימה כל אחד בנפרד.`,
      okText: 'פרק',
      cancelText: 'ביטול',
      onOk: async () => {
        if (await send(`/matters/${m.id}`, 'DELETE')) loadCases();
        else failed();
      },
    });
  };

  const byId = new Map(cases.map((c) => [c.case_id, c]));
  const grouped = new Set(matters.flatMap((m) => m.client_ids));
  const q = searchQuery.trim().toLowerCase();
  // While searching, a matter shows when its name matches (all its clients) or a client of it was found
  const shownMatters = matters
    .map((m) => {
      const nameHit = !!q && m.name.toLowerCase().includes(q);
      const clients = m.client_ids.map((id) => byId.get(id)).filter((c): c is CaseListItem => !!c);
      return { m, clients, nameHit };
    })
    .filter(({ clients, nameHit }) => !q || nameHit || clients.length > 0);
  const loose = cases.filter((c) => !grouped.has(c.case_id));
  const nothing = shownMatters.length === 0 && loose.length === 0;

  // A matter whose name matched the search shows all its clients, also those the search missed
  const [allCases, setAllCases] = useState<CaseListItem[]>([]);
  useEffect(() => {
    if (!q || !shownMatters.some((x) => x.nameHit)) return;
    fetch('/cases/list').then((r) => r.json()).then((d) => setAllCases(d.cases || [])).catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- refetch per search
  }, [q, matters]);
  const allById = new Map(allCases.map((c) => [c.case_id, c]));

  // Two versions of one client have the same name: say which one is being deleted
  const askDelete = (item: CaseListItem) => {
    const computer = computers.get(item.case_id);
    const name = caseTitle(item);
    setDeleteModal({ visible: true, caseId: item.case_id, caseName: computer ? `${name} (נכתב במחשב ${computer})` : name });
  };

  const renderClient = (item: CaseListItem) => (
    <ClientListItem
      item={item}
      inMatter={false}
      computer={computers.get(item.case_id)}
      onOpen={() => handleSelectCase(item.case_id)}
      onDelete={() => askDelete(item)}
      onMatter={() => setDialog({ kind: 'add', caseId: item.case_id, clientName: caseTitle(item) })}
      exportSource={() => exportSource(item.case_id)}
    />
  );

  return (
    <div className="case-list-layout">
      <Card
        className="case-list-card"
        title={
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' }}>
            <Title level={4} style={{ margin: 0 }}>
              <FileOutlined style={{ marginLeft: 8 }} />
              מנהל התיקים
            </Title>
            <Space wrap>
              <Button icon={<FolderOpenOutlined />} onClick={() => pickAndImportCase(handleSelectCase)}>
                פתיחת לקוח מקובץ
              </Button>
              <Button icon={<FileSearchOutlined />} onClick={() => setLibrarySearch(true)}>חיפוש במאגר</Button>
              {syncOn && <SyncButton onDone={() => loadCases()} />}
              <Button icon={<FolderAddOutlined />} onClick={() => setDialog({ kind: 'new' })}>
                תיק חדש
              </Button>
              <Button type="primary" icon={<PlusOutlined />} onClick={handleNewCase}>
                לקוח חדש
              </Button>
            </Space>
          </div>
        }
        style={{ maxWidth: 800 }}
      >
        <Search
          placeholder="חיפוש לפי שם לקוח, שם תיק, שם עובד או שם נתבע..."
          allowClear
          enterButton={<Button type="default" icon={<SearchOutlined />} aria-label="חיפוש" />}
          size="large"
          value={searchQuery}
          onSearch={handleSearch}
          onChange={(e) => handleQueryChange(e.target.value)}
          aria-label="חיפוש לקוחות"
          style={{ marginBottom: 16 }}
        />

        {loading ? (
          <div style={{ textAlign: 'center', padding: 40 }}>
            <Spin size="large" tip="טוען לקוחות..." />
          </div>
        ) : loadError ? (
          <Empty description={loadError} image={Empty.PRESENTED_IMAGE_SIMPLE}>
            <Button onClick={() => loadCases()}>נסה שוב</Button>
          </Empty>
        ) : nothing ? (
          <Empty
            description={searchQuery ? 'לא נמצאו תוצאות' : 'אין לקוחות עדיין'}
            image={Empty.PRESENTED_IMAGE_SIMPLE}
          >
            {!searchQuery && (
              <Button type="primary" icon={<PlusOutlined />} onClick={handleNewCase}>
                לקוח חדש
              </Button>
            )}
          </Empty>
        ) : (
          <>
            {shownMatters.map(({ m, clients, nameHit }) => (
              <MatterCard
                key={m.id}
                matter={m}
                clients={nameHit
                  ? m.client_ids.map((id) => byId.get(id) ?? allById.get(id)).filter((c): c is CaseListItem => !!c)
                  : clients}
                onOpenClient={handleSelectCase}
                onDeleteClient={(item) => askDelete(item)}
                onRemoveClient={removeFromMatter}
                onNewClient={() => guarded(() => onNewClientInMatter(m.id))}
                onRename={() => setDialog({ kind: 'rename', matter: m })}
                onUngroup={() => ungroup(m)}
                exportSource={exportSource}
                computers={computers}
              />
            ))}
            {loose.length > 0 && <List dataSource={loose} renderItem={renderClient} />}
          </>
        )}

        <Modal
          title="מחיקת לקוח"
          open={deleteModal.visible}
          onOk={handleDelete}
          onCancel={() => setDeleteModal({ visible: false, caseId: '', caseName: '' })}
          okText="מחק"
          cancelText="ביטול"
          okType="danger"
          // Enter must not delete: the safe button has the focus
          cancelButtonProps={{ autoFocus: true }}
        >
          <p>
            האם למחוק את הלקוח "<bdi>{deleteModal.caseName}</bdi>"?
          </p>
          <p style={{ color: 'var(--c-danger)' }}>
            פעולה זו אינה ניתנת לביטול.
          </p>
        </Modal>
        <MatterDialog
          state={dialog}
          matters={matters}
          onClose={() => setDialog(null)}
          onCreate={createMatter}
          onRename={renameMatter}
          onAdd={addToMatter}
        />
        <NewClaimDialog
          open={newClaim}
          onClose={() => setNewClaim(false)}
          onOpenClient={handleSelectCase}
          onNewEmpty={() => guarded(onNewCase)}
        />
        <LibrarySearchDialog open={librarySearch} onClose={() => setLibrarySearch(false)} onOpenClient={handleSelectCase} />
      </Card>
      <div className="case-list-logo" aria-hidden="true"><div className="case-list-logo-inner"><AppLogo size={112} /><div className="case-list-title"><AppTitle idPrefix="cw-list" /></div></div></div>
    </div>
  );
};

export default CaseList;
