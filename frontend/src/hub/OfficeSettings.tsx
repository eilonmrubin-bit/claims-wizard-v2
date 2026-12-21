/** Settings › משרד: the shared settings every office tool reads (office details, document style, wording rules). */
import { useEffect, useState } from 'react';
import { Button, Input, Segmented, Select, Switch, message } from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import { DeleteItemButton } from '../app/sections/listItemControls';
import { hub } from './api';
import type { SharedSettings } from './api';
import type { SettingsRow } from './SettingsRow';
import './hub.css';

const FONTS = ['David', 'Frank Ruehl', 'Arial', 'Times New Roman', 'Miriam', 'Narkisim'];
const OFFICE_FIELDS: [keyof SharedSettings['office'], string][] = [
  ['name', 'שם המשרד'], ['address', 'כתובת'], ['phone', 'טלפון'], ['fax', 'פקס'], ['email', 'דואר אלקטרוני'],
];

export default function OfficeSettings({ Row }: { Row: SettingsRow }) {
  const [s, setS] = useState<SharedSettings | null>(null);
  const [rules, setRules] = useState('');

  useEffect(() => {
    hub.settings().then((v) => { setS(v); setRules(v.wording_rules.join('\n')); }).catch(() => message.error('טעינת ההגדרות נכשלה'));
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
      <Row title="פרטי המשרד" help="הפרטים משותפים לכל כלי המשרד: אשף התביעות, מחולל התצהירים וכל כלי שיתווסף." stacked>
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
      <Row title="גופן המסמכים">
        <Select
          value={s.documents.font}
          style={{ width: 190 }}
          onChange={(font) => save({ documents: { ...s.documents, font } })}
          options={FONTS.map((f) => ({ value: f, label: <span style={{ fontFamily: f }}>{f}</span> }))}
        />
      </Row>
      <Row title="גודל גופן">
        <Segmented
          value={s.documents.font_size}
          onChange={(v) => save({ documents: { ...s.documents, font_size: v as number } })}
          options={[10, 11, 12, 13, 14]}
        />
      </Row>
      <Row title="מרווח בין שורות">
        <Segmented
          value={s.documents.line_spacing}
          onChange={(v) => save({ documents: { ...s.documents, line_spacing: v as number } })}
          options={[1, 1.15, 1.5, 2].map((v) => ({ value: v, label: String(v) }))}
        />
      </Row>
      <Row title="יישור">
        <Segmented
          value={s.documents.align}
          onChange={(v) => save({ documents: { ...s.documents, align: v as 'justify' | 'right' } })}
          options={[{ value: 'justify', label: 'לשני הצדדים' }, { value: 'right', label: 'לימין' }]}
        />
      </Row>
      <Row title="כותרות מודגשות">
        <Switch checked={s.documents.headings_bold} onChange={(on) => save({ documents: { ...s.documents, headings_bold: on } })} />
      </Row>
      <Row title="כללי ניסוח" help="כלל בכל שורה. כל כלי משרד שכותב מסמכים פועל לפיהם." stacked>
        <Input.TextArea
          className="hub-rules"
          autoSize={{ minRows: 4, maxRows: 12 }}
          value={rules}
          onChange={(e) => setRules(e.target.value)}
          onBlur={() => save({ wording_rules: rules.split('\n').map((r) => r.trim()).filter(Boolean) })}
        />
      </Row>
    </>
  );
}
