import { useRef, useState } from 'react';
import { Button, DatePicker, Form, Input, Modal, Select } from 'antd';
import { AuditOutlined, CheckOutlined, InboxOutlined } from '@ant-design/icons';

/** MOCKUP: the affidavit card's drop zone. ?affidavit=wizard|old shows the state after a drop. */
type DropState = 'idle' | 'over' | 'wizard' | 'old';

function initialState(): DropState {
  const p = new URLSearchParams(window.location.search).get('affidavit');
  return p === 'wizard' || p === 'old' || p === 'over' ? p : 'idle';
}

export default function AffidavitDrop() {
  const [state, setState] = useState<DropState>(initialState);
  const pick = useRef<HTMLInputElement>(null);

  const onFile = (name: string) => setState(name.includes('ישן') ? 'old' : 'wizard');

  if (state === 'wizard') {
    return (
      <div className="shelf-drop shelf-drop-done">
        <div className="shelf-drop-file"><CheckOutlined /> כתב תביעה - לקוח לדוגמה</div>
        <div className="shelf-drop-note">הכתב הופק באשף. פרטי הלקוח נטענו מהתיק השמור.</div>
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
        className={`shelf-drop${state === 'over' ? ' is-over' : ''}`}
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
        <div className="shelf-drop-sub">או לחץ לבחירת קובץ וורד</div>
        <input ref={pick} type="file" accept=".docx" hidden onChange={(e) => onFile(e.target.files?.[0]?.name ?? '')} />
      </div>

      <Modal
        open={state === 'old'}
        title="כתב תביעה שלא הופק באשף"
        okText="הכנת תצהיר"
        cancelText="ביטול"
        onCancel={() => setState('idle')}
        onOk={() => setState('idle')}
        width={560}
        className="affidavit-old-dialog"
      >
        <p className="affidavit-old-lead">הפרטים הבאים נקראו מהקובץ. יש להשלים את החסר ולאשר.</p>
        <Form layout="vertical" requiredMark>
          <div className="affidavit-old-grid">
            <Form.Item label="שם התובע" required><Input defaultValue="ישראל ישראלי" /></Form.Item>
            <Form.Item label="מספר זהות" required><Input defaultValue="012345678" /></Form.Item>
            <Form.Item label="שם הנתבעת" required><Input defaultValue="א.ב. בנייה בע״מ" /></Form.Item>
            <Form.Item label="ענף" required>
              <Select defaultValue="construction" options={[
                { value: 'construction', label: 'בנייה' },
                { value: 'cleaning', label: 'ניקיון' },
                { value: 'general', label: 'כללי' },
              ]} />
            </Form.Item>
            <Form.Item label="תחילת העבודה" required><DatePicker format="DD.MM.YYYY" placeholder="" style={{ width: '100%' }} /></Form.Item>
            <Form.Item label="סיום העבודה" required><DatePicker format="DD.MM.YYYY" placeholder="" style={{ width: '100%' }} /></Form.Item>
          </div>
        </Form>
      </Modal>
    </>
  );
}
