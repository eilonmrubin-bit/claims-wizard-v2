/**
 * A matter (תיק) in the list: its name, its clients, and its actions
 * (new client in the matter, joint statement of claim when it has two clients or more,
 * rename, ungroup).
 */
import { useState } from 'react';
import { Button, List, Space } from 'antd';
import { DisconnectOutlined, EditOutlined, FileWordOutlined, FolderOpenFilled, PlusOutlined } from '@ant-design/icons';
import ClientListItem from './ClientListItem';
import JointClaimDialog from './JointClaimDialog';
import { matterTitle, type CaseListItem, type Matter } from './clientList';
import type { CaseExportSource } from './caseExportSource';

export default function MatterCard({
  matter,
  clients,
  members,
  onOpenClient,
  onDeleteClient,
  onRemoveClient,
  onNewClient,
  onRename,
  onUngroup,
  exportSource,
}: {
  matter: Matter;
  /** The matter's clients to show (all, or those found by the search) */
  clients: CaseListItem[];
  /** All the matter's clients (for the joint claim), whatever the search shows */
  members: CaseListItem[];
  onOpenClient: (id: string) => void;
  onDeleteClient: (item: CaseListItem) => void;
  onRemoveClient: (id: string) => void;
  onNewClient: () => void;
  onRename: () => void;
  onUngroup: () => void;
  exportSource: (id: string) => Promise<CaseExportSource | null>;
}) {
  const n = matter.client_ids.length;
  const [joint, setJoint] = useState(false);
  return (
    <section className="matter-card" aria-label={`תיק ${matterTitle(matter)}`}>
      <div className="matter-head">
        <span className="matter-title">
          <FolderOpenFilled />
          <bdi className="bidi-auto">{matterTitle(matter)}</bdi>
          <span className="matter-count">{n === 1 ? 'לקוח אחד' : `${n} לקוחות`}</span>
        </span>
        <Space wrap size={4}>
          <Button size="small" icon={<PlusOutlined />} onClick={onNewClient}>לקוח חדש בתיק</Button>
          {members.length >= 2 && (
            <Button size="small" icon={<FileWordOutlined />} onClick={() => setJoint(true)}>כתב תביעה משותף</Button>
          )}
          <Button size="small" type="text" icon={<EditOutlined />} onClick={onRename}>שנה שם</Button>
          <Button size="small" type="text" icon={<DisconnectOutlined />} onClick={onUngroup}>פרק תיק</Button>
        </Space>
      </div>
      {clients.length === 0 ? (
        <p className="matter-empty">אין עדיין לקוחות בתיק. אפשר להוסיף לקוח חדש, או ללחוץ "הוסף לתיק" ליד לקוח קיים.</p>
      ) : (
        <List
          className="matter-clients"
          dataSource={clients}
          renderItem={(item) => (
            <ClientListItem
              item={item}
              inMatter
              onOpen={() => onOpenClient(item.case_id)}
              onDelete={() => onDeleteClient(item)}
              onMatter={() => onRemoveClient(item.case_id)}
              exportSource={() => exportSource(item.case_id)}
            />
          )}
        />
      )}
      {members.length >= 2 && (
        <JointClaimDialog
          open={joint}
          matter={matter}
          members={members}
          exportSource={exportSource}
          onClose={() => setJoint(false)}
        />
      )}
    </section>
  );
}
