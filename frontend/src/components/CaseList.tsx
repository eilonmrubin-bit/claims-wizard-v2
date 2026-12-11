/**
 * CaseList - Case management UI component.
 *
 * Features:
 * - List all cases with metadata
 * - Search/filter cases
 * - Create new case
 * - Delete case with confirmation
 * - Load case on click
 * - Send a case as a file, and open a received case file (app/caseTransfer.tsx)
 */

import { useState, useEffect, useRef } from 'react';
import {
  Card,
  List,
  Input,
  Button,
  Space,
  Modal,
  Empty,
  Spin,
  Tooltip,
  Typography,
  message,
} from 'antd';
import {
  PlusOutlined,
  SearchOutlined,
  DeleteOutlined,
  FileOutlined,
  UserOutlined,
  TeamOutlined,
  ClockCircleOutlined,
  SendOutlined,
  FolderOpenOutlined,
  CheckCircleFilled,
} from '@ant-design/icons';
import { pickAndImportCase, shareCase } from '../app/caseTransfer';
import { ClaimExportButton } from '../results/ClaimExportButton';
import { ExcelExportButton } from '../results/ExcelExportButton';
import { loadCaseForExport, type CaseExportSource } from './caseExportSource';
import AppLogo from './AppLogo';
import AppTitle from './AppTitle';

const { Text, Title } = Typography;
const { Search } = Input;

interface CaseListItem {
  case_id: string;
  case_name: string;
  worker_name: string | null;
  defendant_name: string | null;
  last_modified: string;
  created_at: string;
  has_results: boolean;
}

interface CaseListProps {
  onSelectCase: (caseId: string) => void;
  onNewCase: () => void;
  hasUnsavedChanges: boolean;
}

const CaseList: React.FC<CaseListProps> = ({
  onSelectCase,
  onNewCase,
  hasUnsavedChanges,
}) => {
  const [cases, setCases] = useState<CaseListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [deleteModal, setDeleteModal] = useState<{ visible: boolean; caseId: string; caseName: string }>({
    visible: false,
    caseId: '',
    caseName: '',
  });

  const [loadError, setLoadError] = useState(false);
  const requestSeq = useRef(0);
  const searchTimer = useRef<number | undefined>(undefined);
  // Results fetched for the export buttons: Word and Excel of the same case share one load
  const exportSources = useRef(new Map<string, Promise<CaseExportSource | null>>());
  const exportSource = (caseId: string) => {
    let p = exportSources.current.get(caseId);
    if (!p) {
      p = loadCaseForExport(caseId);
      exportSources.current.set(caseId, p);
      p.then(r => { if (!r) exportSources.current.delete(caseId); });
    }
    return p;
  };

  // Load cases on mount; the list always opens at the top of the page
  useEffect(() => {
    window.scrollTo(0, 0);
    loadCases();
    return () => window.clearTimeout(searchTimer.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once on mount
  }, []);

  /** Fetch the list (empty query) or search results; ignores answers to superseded requests */
  const fetchCases = async (query: string) => {
    const seq = ++requestSeq.current;
    exportSources.current.clear();
    setLoading(true);
    try {
      const url = query.trim() ? `/cases/search?q=${encodeURIComponent(query.trim())}` : '/cases/list';
      const response = await fetch(url);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      if (seq !== requestSeq.current) return;
      setCases(data.cases || []);
      setLoadError(false);
    } catch (err) {
      if (seq !== requestSeq.current) return;
      setCases([]);
      setLoadError(true);
      console.error('Error loading cases:', err);
    } finally {
      if (seq === requestSeq.current) setLoading(false);
    }
  };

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
        message.error(data.error || 'שגיאה במחיקת הלקוח');
      }
    } catch (err) {
      message.error('שגיאה במחיקת הלקוח');
      console.error('Error deleting case:', err);
    } finally {
      setDeleteModal({ visible: false, caseId: '', caseName: '' });
    }
  };

  const handleSelectCase = (caseId: string) => {
    if (hasUnsavedChanges) {
      Modal.confirm({
        title: 'שינויים לא שמורים',
        content: 'יש שינויים שלא נשמרו. האם להמשיך בכל זאת?',
        okText: 'המשך',
        cancelText: 'ביטול',
        okType: 'danger',
        onOk: () => onSelectCase(caseId),
      });
    } else {
      onSelectCase(caseId);
    }
  };

  const handleNewCase = () => {
    if (hasUnsavedChanges) {
      Modal.confirm({
        title: 'שינויים לא שמורים',
        content: 'יש שינויים שלא נשמרו. האם להמשיך בכל זאת?',
        okText: 'המשך',
        cancelText: 'ביטול',
        okType: 'danger',
        onOk: () => onNewCase(),
      });
    } else {
      onNewCase();
    }
  };

  const formatDate = (dateStr: string) => {
    if (!dateStr) return '';
    const date = new Date(dateStr);
    return date.toLocaleDateString('he-IL', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  return (
    <div className="case-list-layout">
      <Card
        className="case-list-card"
        title={
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <Title level={4} style={{ margin: 0 }}>
              <FileOutlined style={{ marginLeft: 8 }} />
              לקוחות ותיקים
            </Title>
            <Space>
              <Button
                icon={<FolderOpenOutlined />}
                onClick={() => pickAndImportCase(handleSelectCase)}
              >
                פתיחת לקוח מקובץ
              </Button>
              <Button
                type="primary"
                icon={<PlusOutlined />}
                onClick={handleNewCase}
              >
                לקוח חדש
              </Button>
            </Space>
          </div>
        }
        style={{ maxWidth: 800 }}
      >
        <Search
          placeholder="חיפוש לפי שם לקוח, שם עובד או שם נתבע..."
          allowClear
          enterButton={<SearchOutlined />}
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
          <Empty description="שגיאה בטעינת רשימת הלקוחות" image={Empty.PRESENTED_IMAGE_SIMPLE}>
            <Button onClick={() => loadCases()}>נסה שוב</Button>
          </Empty>
        ) : cases.length === 0 ? (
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
          <List
            dataSource={cases}
            renderItem={(item) => (
              <List.Item
                style={{
                  cursor: 'pointer',
                  borderRadius: 8,
                  marginBottom: 8,
                  padding: '12px 16px',
                  backgroundColor: 'rgba(154, 123, 47, 0.05)',
                  border: '1px solid rgba(154, 123, 47, 0.2)',
                }}
                className="case-list-item"
                tabIndex={0}
                role="button"
                aria-label={`פתיחת ${caseTitle(item)}`}
                onClick={() => handleSelectCase(item.case_id)}
                onKeyDown={(e) => {
                  if ((e.key === 'Enter' || e.key === ' ') && e.target === e.currentTarget) {
                    e.preventDefault();
                    handleSelectCase(item.case_id);
                  }
                }}
                actions={[
                  <Button
                    key="share"
                    type="text"
                    icon={<SendOutlined />}
                    onClick={(e) => {
                      e.stopPropagation();
                      shareCase(item.case_id);
                    }}
                  >
                    שלח
                  </Button>,
                  <Button
                    key="delete"
                    type="text"
                    danger
                    icon={<DeleteOutlined />}
                    aria-label={`מחיקת ${caseTitle(item)}`}
                    onKeyDown={(e) => e.stopPropagation()}
                    onClick={(e) => {
                      e.stopPropagation();
                      setDeleteModal({
                        visible: true,
                        caseId: item.case_id,
                        caseName: caseTitle(item),
                      });
                    }}
                  >
                    מחק
                  </Button>,
                ]}
              >
                <List.Item.Meta
                  title={
                    <Space>
                      <Text strong style={{ fontSize: 16 }} className="bidi-auto">
                        {caseTitle(item)}
                      </Text>
                      {item.has_results && (
                        <Tooltip title="הלקוח חושב.">
                          <CheckCircleFilled className="case-calculated" aria-label="הלקוח חושב" />
                        </Tooltip>
                      )}
                    </Space>
                  }
                  description={
                    <Space direction="vertical" size={4} style={{ width: '100%' }}>
                      <Space wrap>
                        {item.worker_name && (
                          <span>
                            <UserOutlined style={{ marginLeft: 4 }} />
                            <bdi>{item.worker_name}</bdi>
                          </span>
                        )}
                        {item.defendant_name && (
                          <span>
                            <TeamOutlined style={{ marginLeft: 4 }} />
                            <bdi>{item.defendant_name}</bdi>
                          </span>
                        )}
                      </Space>
                      <Text type="secondary" style={{ fontSize: 12 }}>
                        <ClockCircleOutlined style={{ marginLeft: 4 }} />
                        עודכן: {formatDate(item.last_modified)}
                      </Text>
                      {item.has_results && (
                        // The buttons act on their own: a click or a key on them does not open the case
                        <div
                          className="export-buttons case-list-exports"
                          onClick={(e) => e.stopPropagation()}
                          onKeyDown={(e) => e.stopPropagation()}
                        >
                          <ClaimExportButton
                            load={() => exportSource(item.case_id)}
                            workerName={item.worker_name}
                            defendantName={item.defendant_name}
                          />
                          <ExcelExportButton
                            load={() => exportSource(item.case_id)}
                            workerName={item.worker_name}
                            defendantName={item.defendant_name}
                          />
                        </div>
                      )}
                    </Space>
                  }
                />
              </List.Item>
            )}
          />
        )}
  
        <Modal
          title="מחיקת לקוח"
          open={deleteModal.visible}
          onOk={handleDelete}
          onCancel={() => setDeleteModal({ visible: false, caseId: '', caseName: '' })}
          okText="מחק"
          cancelText="ביטול"
          okType="danger"
          okButtonProps={{ autoFocus: true }}
        >
          <p>
            האם למחוק את הלקוח "<bdi>{deleteModal.caseName}</bdi>"?
          </p>
          <p style={{ color: 'var(--c-danger)' }}>
            פעולה זו אינה ניתנת לביטול.
          </p>
        </Modal>
      </Card>
      <div className="case-list-logo" aria-hidden="true"><div className="case-list-logo-inner"><AppLogo size={112} /><div className="case-list-title"><AppTitle idPrefix="cw-list" /></div></div></div>
    </div>
  );
};

/** Title of a case in the list: its name, or the parties when it has none */
function caseTitle(item: { case_name?: string | null; worker_name?: string | null; defendant_name?: string | null }): string {
  if (item.case_name) return item.case_name;
  if (item.worker_name) return item.defendant_name ? `${item.worker_name} נ' ${item.defendant_name}` : item.worker_name;
  return 'לקוח ללא שם';
}

export default CaseList;
