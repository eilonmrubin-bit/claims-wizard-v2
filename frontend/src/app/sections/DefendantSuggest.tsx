import { useMemo } from 'react';
import { Button, Radio, Space } from 'antd';
import { displayDate, hub, type DefendantSuggestion } from '../../hub/api';

function sourcesLine(s: DefendantSuggestion): string {
  const parts: string[] = [];
  if (s.claims) parts.push(s.claims === 1 ? 'בכתב תביעה אחד' : `ב-${s.claims} כתבי תביעה`);
  if (s.clients) parts.push(s.clients === 1 ? 'בלקוח שמור אחד' : `ב-${s.clients} לקוחות שמורים`);
  const last = displayDate(s.last_date);
  return `נמצא ${parts.join(' ו')}.${last ? ` האחרון מ-${last}.` : ''}`;
}

/** The card next to the defendant's name: what was found, where, and approve / reject. */
export function SuggestionCard({
  items, chosen, onChoose, onApprove, onReject,
}: {
  items: DefendantSuggestion[];
  chosen: number;
  onChoose: (i: number) => void;
  onApprove: () => void;
  onReject: () => void;
}) {
  const s = items[chosen];
  const several = items.length > 1;
  const details = (x: DefendantSuggestion) =>
    [x.name, x.id_number && `מספר ${x.id_number}`, x.address].filter(Boolean).join(' · ');
  const sources = useMemo(() => (s ? s.sources.slice(0, 4) : []), [s]);
  if (!s) return null;
  return (
    <div className="defendant-suggest">
      <div className="defendant-suggest-title">
        {several ? 'נמצאו כמה נתבעים בשם הזה. בחרו את הנכון:' : 'נמצאו פרטי הנתבע בתיקים קודמים:'}
      </div>
      {several ? (
        <Radio.Group value={chosen} onChange={(e) => onChoose(e.target.value)} className="defendant-suggest-list">
          <Space direction="vertical">
            {items.map((x, i) => (
              <Radio key={i} value={i}>{details(x)}</Radio>
            ))}
          </Space>
        </Radio.Group>
      ) : (
        <div className="defendant-suggest-details">{details(s)}</div>
      )}
      <div className="defendant-suggest-sources">{sourcesLine(s)}</div>
      <ul className="defendant-suggest-files">
        {sources.map((x, i) => (
          <li key={i}>
            {x.kind === 'claim' && x.path ? (
              <Button type="link" size="small" onClick={() => { hub.openDocument(x.path!).catch(() => undefined); }}>
                {x.title}
              </Button>
            ) : (
              <span>לקוח שמור: {x.title}</span>
            )}
            {x.date && <span className="defendant-suggest-date"> {displayDate(x.date)}</span>}
          </li>
        ))}
      </ul>
      {(s.other_addresses.length > 0 || s.other_names.length > 0) && (
        <div className="defendant-suggest-other">
          {s.other_names.length > 0 && <div>שמות נוספים שנמצאו: {s.other_names.join('; ')}</div>}
          {s.other_addresses.length > 0 && <div>כתובות נוספות שנמצאו: {s.other_addresses.join('; ')}</div>}
        </div>
      )}
      <Space className="defendant-suggest-actions">
        <Button type="primary" size="small" onClick={onApprove}>אשר</Button>
        <Button size="small" onClick={onReject}>דחה</Button>
      </Space>
    </div>
  );
}
