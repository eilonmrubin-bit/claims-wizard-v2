/** Settings › כלים: the office's other programs, opened from the home screen (מדף הכלים). */
import { useEffect, useState } from 'react';
import { Button, Input, message } from 'antd';
import { AppstoreAddOutlined, FileSearchOutlined, PlayCircleOutlined } from '@ant-design/icons';
import { DeleteItemButton } from '../app/sections/listItemControls';
import { TOOLS_CHANGED, hub } from './api';
import type { HubTool } from './api';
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
  const tryOpen = async (id: string) => {
    try { await hub.openTool(id); } catch (e) { message.error((e as Error).message); }
  };

  return (
    <>
      <h3>כלים</h3>
      <Row
        title="מדף הכלים"
        help="כל כלי שנרשם כאן מופיע במסך הבית ונפתח בלחיצה."
        stacked
      >
        {tools.length > 0 && (
          <ul className="hub-list">
            {tools.map((t) => (
              <li key={t.id}>
                <span className="hub-list-main">
                  <b>{t.name}</b>
                  <span className="hub-list-path" dir="ltr">{t.command}</span>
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
    </>
  );
}
