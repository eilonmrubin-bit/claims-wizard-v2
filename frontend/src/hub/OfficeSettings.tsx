/** Settings › משרד: the office's lawyers (office.json, shared by the office's computers), for the affidavit. */
import { useEffect, useState } from 'react';
import { Button, Input } from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import { DeleteItemButton } from '../app/sections/listItemControls';
import { hub } from './api';
import type { SharedSettings } from './api';
import type { SettingsRow } from './SettingsRow';
import './hub.css';
import { TRY_AGAIN, showError } from '../app/notify';

export default function OfficeSettings({ Row }: { Row: SettingsRow }) {
  const [s, setS] = useState<SharedSettings | null>(null);

  useEffect(() => {
    hub.settings().then(setS).catch(() => showError('רשימת עורכי הדין לא נטענה. יש לסגור את ההגדרות ולפתוח אותן שוב.'));
  }, []);

  if (!s) return <h3>משרד</h3>;

  const save = async (changes: Partial<SharedSettings>) => {
    try { setS(await hub.saveSettings(changes)); } catch { showError(`השינוי לא נשמר. ${TRY_AGAIN}`); }
  };
  const office = s.office;
  const setOffice = (o: SharedSettings['office']) => setS({ ...s, office: o });
  const lawyers = office.lawyers;

  return (
    <>
      <h3>משרד</h3>
      <Row title="עורכי הדין" help="עורכי הדין של המשרד. מכאן ייבחר עורך הדין המאמת בתצהיר. כשהלקוחות נשמרים בתיקייה משותפת, הרשימה משותפת לכל מחשבי המשרד." stacked>
        <ul className="hub-list">
          {lawyers.map((l, i) => (
            <li key={i}>
              <Input
                placeholder="שם"
                value={l.name}
                onChange={(e) => setOffice({ ...office, lawyers: lawyers.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)) })}
                onBlur={() => save({ office })}
              />
              <Input
                placeholder="מספר רישיון"
                style={{ width: 150 }}
                value={l.license}
                onChange={(e) => setOffice({ ...office, lawyers: lawyers.map((x, j) => (j === i ? { ...x, license: e.target.value } : x)) })}
                onBlur={() => save({ office })}
              />
              <DeleteItemButton
                confirm={!!l.name}
                ariaLabel={`מחיקת ${l.name || 'עורך דין'}`}
                onDelete={() => save({ office: { ...office, lawyers: lawyers.filter((_, j) => j !== i) } })}
              />
            </li>
          ))}
        </ul>
        <Button icon={<PlusOutlined />} onClick={() => setOffice({ ...office, lawyers: [...lawyers, { name: '', license: '' }] })}>
          הוספת עורך דין
        </Button>
      </Row>
    </>
  );
}
