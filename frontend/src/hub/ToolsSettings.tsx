/** Settings › כלים: the office's other programs, opened from the home screen (מדף הכלים). */
import { useEffect, useState } from 'react';
import { Button, Checkbox, Input, message } from 'antd';
import { AppstoreAddOutlined, FileSearchOutlined, PlayCircleOutlined } from '@ant-design/icons';
import { DeleteItemButton } from '../app/sections/listItemControls';
import { TOOLS_CHANGED, hub } from './api';
import type { HubTool, ToolPermission } from './api';
import AccessLog from './AccessLog';
import type { SettingsRow } from './SettingsRow';
import './hub.css';

const newId = () => `tool-${Date.now().toString(36)}`;

export default function ToolsSettings({ Row }: { Row: SettingsRow }) {
  const [tools, setTools] = useState<HubTool[]>([]);
  const [name, setName] = useState('');
  const [command, setCommand] = useState('');

  useEffect(() => { hub.tools().then(setTools).catch(() => message.error('טעינת הכלים נכשלה')); }, []);

  const save = async (next: HubTool[]) => {
    try {
      setTools(await hub.saveTools(next));
      window.dispatchEvent(new Event(TOOLS_CHANGED));
      return true;
    } catch (e) {
      message.error((e as Error).message);
      return false;
    }
  };
  const add = async () => {
    const c = command.trim();
    const kind = /^https?:\/\//i.test(c) ? 'address' : 'program';
    if (await save([...tools, { id: newId(), name: name.trim(), command: c, args: [], kind }])) {
      setName('');
      setCommand('');
    }
  };
  const pick = async () => {
    try {
      const path = await hub.pick('program');
      if (path) setCommand(path);
    } catch (e) { message.error((e as Error).message); }
  };
  const permsOf = (t: HubTool): ToolPermission[] => t.permissions ?? ['clients'];
  const setPerm = (t: HubTool, perm: ToolPermission, on: boolean) => {
    const perms = permsOf(t).filter((p) => p !== perm);
    save(tools.map((x) => (x.id === t.id ? { ...x, permissions: on ? [...perms, perm] : perms } : x)));
  };
  const tryOpen = async (id: string) => {
    try { await hub.openTool(id); } catch (e) { message.error((e as Error).message); }
  };

  return (
    <>
      <h3>כלים</h3>
      <Row
        title="מדף הכלים"
        help={(
          <>
            כל כלי שנרשם כאן מופיע במסך הבית ונפתח בלחיצה. כלי מקבל מהאשף רק את מה שסומן לו:
            <br />פרטי לקוחות: הנתונים שהוזנו באשף.
            <br />חיפוש במאגר: חיפוש במסמכי המשרד.
            <br />הגדרות המשרד פתוחות לכל כלי רשום.
          </>
        )}
        stacked
      >
        {tools.length > 0 && (
          <ul className="hub-list">
            {tools.map((t) => (
              <li key={t.id}>
                <span className="hub-list-main">
                  <b>{t.name}</b>
                  <span className="hub-list-path" dir="ltr">{t.command}</span>
                  <span className="hub-perms">
                    <Checkbox checked={permsOf(t).includes('clients')} onChange={(e) => setPerm(t, 'clients', e.target.checked)}>
                      פרטי לקוחות
                    </Checkbox>
                    <Checkbox checked={permsOf(t).includes('library')} onChange={(e) => setPerm(t, 'library', e.target.checked)}>
                      חיפוש במאגר
                    </Checkbox>
                  </span>
                </span>
                <Button icon={<PlayCircleOutlined />} onClick={() => tryOpen(t.id)}>פתח</Button>
                <DeleteItemButton confirm ariaLabel={`הסרת ${t.name}`} onDelete={() => save(tools.filter((x) => x.id !== t.id))}>
                  הסר
                </DeleteItemButton>
              </li>
            ))}
          </ul>
        )}
        <div className="hub-add">
          <Input placeholder="שם הכלי" style={{ flex: '0 1 180px', minWidth: 140 }} value={name} onChange={(e) => setName(e.target.value)} />
          <Input dir="ltr" placeholder="מיקום התוכנה" value={command} onChange={(e) => setCommand(e.target.value)} />
          <Button icon={<FileSearchOutlined />} onClick={pick}>בחירה</Button>
          <Button type="primary" icon={<AppstoreAddOutlined />} disabled={!name.trim() || !command.trim()} onClick={add}>
            הוסף
          </Button>
        </div>
      </Row>
      <Row
        title="יומן גישה"
        help="מה קראו הכלים מהאשף ומתי. נרשמים הכלי, הפעולה והלקוח, בלי תוכן מסמכים ובלי מילות חיפוש."
        stacked
      >
        <AccessLog />
      </Row>
    </>
  );
}
