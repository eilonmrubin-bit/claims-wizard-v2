/** Settings › משרד: the office details and its lawyers (office.json, shared by the office's computers). */
import { useEffect, useState } from 'react';
import { Button, Input, message } from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import { DeleteItemButton } from '../app/sections/listItemControls';
import { hub } from './api';
import type { SharedSettings } from './api';
import type { SettingsRow } from './SettingsRow';
import './hub.css';

const OFFICE_FIELDS: [keyof SharedSettings['office'], string][] = [
  ['name', 'שם המשרד'], ['address', 'כתובת'], ['phone', 'טלפון'], ['fax', 'פקס'], ['email', 'דואר אלקטרוני'],
];

export default function OfficeSettings({ Row }: { Row: SettingsRow }) {
  const [s, setS] = useState<SharedSettings | null>(null);

  useEffect(() => {
    hub.settings().then(setS).catch(() => message.error('טעינת ההגדרות נכשלה'));
  }, []);

  if (!s) return <h3>משרד</h3>;

  const save = async (changes: Partial<SharedSettings>) => {
    try { setS(await hub.saveSettings(changes)); } catch { message.error('השמירה נכשלה'); }
  };
  const office = s.office;
  const setOffice = (o: SharedSettings['office']) => setS({ ...s, office: o });
  const lawyers = office.lawyers;

  return (
    <>
      <h3>משרד</h3>
      <Row title="פרטי המשרד" help="פרטי המשרד ועורכי הדין. כשהלקוחות נשמרים בתיקייה משותפת, הפרטים משותפים לכל מחשבי המשרד." stacked>
        <div className="hub-fields">
          {OFFICE_FIELDS.map(([key, label]) => (
            <label key={key}>
              {label}
              <Input
                value={office[key] as string}
                dir={key === 'email' || key === 'phone' || key === 'fax' ? 'ltr' : undefined}
                onChange={(e) => setOffice({ ...office, [key]: e.target.value })}
                onBlur={() => save({ office })}
              />
            </label>
          ))}
        </div>
      </Row>
      <Row title="עורכי הדין" stacked>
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
