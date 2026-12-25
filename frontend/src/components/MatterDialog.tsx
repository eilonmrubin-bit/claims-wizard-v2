/**
 * Dialogs for matters (תיקים): a new matter, renaming one, and putting a client in a matter
 * (an existing one or a new one).
 */
import { useEffect, useRef, useState } from 'react';
import { Input, Modal, Radio, Space } from 'antd';
import type { InputRef } from 'antd';
import { matterTitle, type Matter } from './clientList';

export type MatterDialogState =
  | { kind: 'new' }
  | { kind: 'rename'; matter: Matter }
  | { kind: 'add'; caseId: string; clientName: string }
  | null;

const NEW = '__new__';

export default function MatterDialog({
  state,
  matters,
  onClose,
  onCreate,
  onRename,
  onAdd,
}: {
  state: MatterDialogState;
  matters: Matter[];
  onClose: () => void;
  onCreate: (name: string, clientIds: string[]) => Promise<void>;
  onRename: (matter: Matter, name: string) => Promise<void>;
  onAdd: (caseId: string, matterId: string) => Promise<void>;
}) {
  const [name, setName] = useState('');
  const [choice, setChoice] = useState<string>(NEW);
  const [busy, setBusy] = useState(false);
  const nameRef = useRef<InputRef>(null);

  useEffect(() => {
    if (!state) return;
    setName(state.kind === 'rename' ? state.matter.name : '');
    setChoice(state.kind === 'add' && matters.length > 0 ? matters[0].id : NEW);
  }, [state, matters]);

  if (!state) return null;

  const title = state.kind === 'new' ? 'תיק חדש'
    : state.kind === 'rename' ? 'שינוי שם התיק'
    : `הוספת "${state.clientName}" לתיק`;

  const ok = async () => {
    setBusy(true);
    try {
      if (state.kind === 'new') await onCreate(name, []);
      else if (state.kind === 'rename') await onRename(state.matter, name);
      else if (choice === NEW) await onCreate(name, [state.caseId]);
      else await onAdd(state.caseId, choice);
      onClose();
    } finally {
      setBusy(false);
    }
  };

  const nameField = (
    <Input
      ref={nameRef}
      value={name}
      onChange={(e) => setName(e.target.value)}
      onPressEnter={ok}
      placeholder="לדוגמא: האחים חסן נגד א.ב. בנייה"
      className="bidi-auto"
      aria-label="שם התיק"
    />
  );

  return (
    <Modal
      open
      title={title}
      okText={state.kind === 'add' ? 'הוסף' : 'שמור'}
      cancelText="ביטול"
      onOk={ok}
      onCancel={onClose}
      // autoFocus loses to the dialog, which puts the focus on its ✕
      afterOpenChange={(open) => { if (open) nameRef.current?.focus({ cursor: 'all' }); }}
      confirmLoading={busy}
      destroyOnHidden
    >
      {state.kind === 'add' && matters.length > 0 ? (
        <Radio.Group value={choice} onChange={(e) => setChoice(e.target.value)}>
          <Space direction="vertical">
            {matters.map((m) => (
              <Radio key={m.id} value={m.id}><bdi>{matterTitle(m)}</bdi></Radio>
            ))}
            <Radio value={NEW}>תיק חדש</Radio>
            {choice === NEW && nameField}
          </Space>
        </Radio.Group>
      ) : (
        <>
          <p>שם התיק:</p>
          {nameField}
        </>
      )}
    </Modal>
  );
}
