/** The document templates (POST /export/template), opened from the last chapter of the guide. */
import { TRY_AGAIN } from '../app/notify';
import { useState } from 'react';
import { Button, Space } from 'antd';
import { FileWordOutlined } from '@ant-design/icons';
import { exportAndOpen } from '../results/exportDelivery';

const TEMPLATES = [
  { kind: 'claim', label: 'כתב תביעה', file: 'תבנית - כתב תביעה.docx' },
  { kind: 'main', label: 'תצהיר עדות ראשית', file: 'תבנית - תצהיר עדות ראשית.docx' },
  { kind: 'discovery', label: 'תצהיר גילוי מסמכים', file: 'תבנית - תצהיר גילוי מסמכים.docx' },
  { kind: 'remote_in_israel', label: 'אימות מרחוק, העובד בישראל', file: 'תבנית - תצהיר באימות מרחוק, בישראל.docx' },
  { kind: 'remote_abroad', label: 'אימות מרחוק, העובד לא בישראל', file: 'תבנית - תצהיר באימות מרחוק, לא בישראל.docx' },
] as const;

export function DocumentTemplates() {
  const [busy, setBusy] = useState<string | null>(null);
  const open = async (kind: string, file: string) => {
    setBusy(kind);
    await exportAndOpen('/export/template', { kind }, file, 'Word', `התבנית לא נפתחה. ${TRY_AGAIN}`).catch(() => null);
    setBusy(null);
  };
  return (
    <Space wrap style={{ marginBottom: 16 }}>
      {TEMPLATES.map((s) => (
        <Button key={s.kind} icon={<FileWordOutlined />} loading={busy === s.kind} disabled={!!busy} onClick={() => open(s.kind, s.file)}>
          {s.label}
        </Button>
      ))}
    </Space>
  );
}
