/**
 * One client (לקוח) in the list: name, worker, defendants, last change, export buttons,
 * and its actions (file to send, matter, delete). Used on its own and inside a matter (MatterCard).
 */
import { Button, List, Space, Tooltip, Typography } from 'antd';
import {
  CalculatorOutlined,
  CheckCircleFilled,
  ClockCircleOutlined,
  DeleteOutlined,
  ExportOutlined,
  FolderAddOutlined,
  LaptopOutlined,
  LogoutOutlined,
  TeamOutlined,
  UserOutlined,
} from '@ant-design/icons';
import { shareCase } from '../app/caseTransfer';
import { AffidavitExportButton } from '../results/AffidavitExportButton';
import { ClaimExportButton } from '../results/ClaimExportButton';
import { DETAILED_EXCEL, ExcelExportButton } from '../results/ExcelExportButton';
import type { CaseExportSource } from './caseExportSource';
import { caseTitle, type CaseListItem } from './clientList';

const { Text } = Typography;

const formatDate = (dateStr: string) => {
  if (!dateStr) return '';
  return new Date(dateStr).toLocaleDateString('he-IL', {
    day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit',
  });
};

const stop = (e: React.SyntheticEvent) => e.stopPropagation();

export default function ClientListItem({
  item,
  inMatter,
  onOpen,
  onDelete,
  onMatter,
  exportSource,
  computer,
}: {
  item: CaseListItem;
  /** Shown inside a matter: the matter button takes the client out of it */
  inMatter: boolean;
  onOpen: () => void;
  onDelete: () => void;
  /** Not in a matter: "הוסף לתיק"; in a matter: "הוצא מהתיק" */
  onMatter: () => void;
  exportSource: () => Promise<CaseExportSource | null>;
  /** Kept in two versions after a sync: the computer this one was written on */
  computer?: string;
}) {
  const title = caseTitle(item);
  return (
    <List.Item
      className={`case-list-item${inMatter ? ' case-list-item-nested' : ''}`}
      tabIndex={0}
      role="button"
      aria-label={`פתיחת ${title}${computer ? `, נכתב במחשב ${computer}` : ''}`}
      onClick={onOpen}
      onKeyDown={(e) => {
        if ((e.key === 'Enter' || e.key === ' ') && e.target === e.currentTarget) {
          e.preventDefault();
          onOpen();
        }
      }}
      // The export buttons get a row of their own, under the details and the actions
      extra={item.has_results && (
        // They act on their own: a click or a key on them does not open the client
        <div className="export-buttons case-list-exports" onClick={stop} onKeyDown={stop}>
          <ClaimExportButton load={exportSource} workerName={item.worker_name} defendantName={item.defendant_name} caseName={item.case_name} caseId={item.case_id} />
          <AffidavitExportButton load={exportSource} workerName={item.worker_name} defendantName={item.defendant_name} caseName={item.case_name} caseId={item.case_id} />
          <ExcelExportButton load={exportSource} workerName={item.worker_name} defendantName={item.defendant_name} caseName={item.case_name} caseId={item.case_id} />
          <ExcelExportButton {...DETAILED_EXCEL} load={exportSource} workerName={item.worker_name} defendantName={item.defendant_name} caseName={item.case_name} caseId={item.case_id} />
        </div>
      )}
      actions={[
        <Button key="share" type="text" icon={<ExportOutlined />} onKeyDown={stop}
          onClick={(e) => { e.stopPropagation(); shareCase(item.case_id); }}>
          שמור קובץ לשליחה
        </Button>,
        <Button key="matter" type="text" icon={inMatter ? <LogoutOutlined /> : <FolderAddOutlined />} onKeyDown={stop}
          onClick={(e) => { e.stopPropagation(); onMatter(); }}>
          {inMatter ? 'הוצא מהתיק' : 'הוסף לתיק'}
        </Button>,
        <Button key="delete" type="text" danger icon={<DeleteOutlined />} aria-label={`מחיקת ${title}`} onKeyDown={stop}
          onClick={(e) => { e.stopPropagation(); onDelete(); }}>
          מחק
        </Button>,
      ]}
    >
      <List.Item.Meta
        title={
          <Space>
            <Text strong style={{ fontSize: 16 }} className="bidi-auto">{title}</Text>
            {computer && <span className="version-tag"><LaptopOutlined /> נכתב במחשב <bdi>{computer}</bdi></span>}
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
                <span><UserOutlined style={{ marginLeft: 4 }} /><bdi>{item.worker_name}</bdi></span>
              )}
              {item.defendant_name && (
                <span><TeamOutlined style={{ marginLeft: 4 }} /><bdi>{item.defendant_name}</bdi></span>
              )}
            </Space>
            <Text type="secondary" style={{ fontSize: 12 }}>
              <ClockCircleOutlined style={{ marginLeft: 4 }} />
              עודכן: {formatDate(item.last_modified)}
            </Text>
            {!item.has_results && (
              <Text type="secondary" style={{ fontSize: 13 }}>
                <CalculatorOutlined style={{ marginLeft: 4 }} />
                אין תוצאות מעודכנות, ולכן אי אפשר להפיק מסמכים. יש לפתוח את הלקוח ולחשב אותו.
              </Text>
            )}
          </Space>
        }
      />
    </List.Item>
  );
}
