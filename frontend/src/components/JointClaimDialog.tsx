/**
 * כתב תביעה משותף: one statement of claim for several clients of a matter (תיק).
 *
 * Opened from the matter's card, which shows the button only when the matter has two clients
 * or more. The user ticks the clients to include (all of them at first); the order of the list
 * is the order of the plaintiffs. Each client keeps its own calculation: the results of each
 * are loaded (or recalculated) as for its own export, and the server joins them (POST
 * /export/claim/joint).
 */
import { useEffect, useState } from 'react';
import { Button, Checkbox, Modal, message } from 'antd';
import { FileWordOutlined } from '@ant-design/icons';
import { caseTitle, matterTitle, type CaseListItem, type Matter } from './clientList';
import type { CaseExportSource } from './caseExportSource';
import { exportAndOpen, partiesTitle, safeFileName, withCurrentDetails } from '../results/exportDelivery';

export default function JointClaimDialog({
  open,
  matter,
  members,
  exportSource,
  onClose,
}: {
  open: boolean;
  matter: Matter;
  /** All the matter's clients, in the matter's order */
  members: CaseListItem[];
  exportSource: (id: string) => Promise<CaseExportSource | null>;
  onClose: () => void;
}) {
  const [chosen, setChosen] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (open) setChosen(members.map((c) => c.case_id));
  }, [open, members]);

  const picked = members.filter((c) => chosen.includes(c.case_id));
  const defendant = picked.find((c) => c.defendant_name)?.defendant_name;
  const fileName = safeFileName(partiesTitle('כתב תביעה משותף', matterTitle(matter), defendant), '.docx');

  const run = async () => {
    setBusy(true);
    try {
      const ssots = [];
      for (const c of picked) {
        const source = await exportSource(c.case_id);
        if (!source) return; // the error was shown
        ssots.push(withCurrentDetails(source.ssot, source.input));
      }
      const r = await exportAndOpen(
        '/export/claim/joint',
        { ssots, case_id: `matter:${matter.id}` },
        fileName,
        'Word',
        'הפקת כתב התביעה המשותף נכשלה',
      );
      if (r) onClose();
    } catch {
      message.error('הפקת כתב התביעה המשותף נכשלה');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      title="כתב תביעה משותף"
      onCancel={onClose}
      footer={[
        <Button key="cancel" onClick={onClose}>ביטול</Button>,
        <Button key="go" type="primary" icon={<FileWordOutlined />} loading={busy}
          disabled={picked.length < 2} onClick={run}>
          הפק כתב תביעה משותף
        </Button>,
      ]}
    >
      <p>יש לסמן את הלקוחות שיופיעו ככתב תביעה אחד. כל תובע מקבל פרק משלו עם החישוב שלו, לפי הסדר שברשימה.</p>
      <Checkbox.Group
        className="joint-claim-list"
        value={chosen}
        onChange={(v) => setChosen(v as string[])}
        options={members.map((c) => ({
          value: c.case_id,
          label: <bdi className="bidi-auto">{caseTitle(c)}</bdi>,
        }))}
      />
      {picked.length < 2 && <p className="joint-claim-hint">יש לסמן לפחות שני לקוחות.</p>}
    </Modal>
  );
}
