/**
 * "אומדן מרחק": the distance and the travel time between two localities, estimated on this computer
 * from a local table (POST /distance-estimate; no address leaves the computer). A name that fits
 * more than one locality shows them all to choose from.
 */
import { useRef, useState } from 'react';
import { Button, Input, Modal, Radio, Space } from 'antd';
import { CompassOutlined } from '@ant-design/icons';
import Field from '../../components/Field';

interface Place { id: number; name: string; other_name: string }
interface Estimate {
  origins: Place[];
  destinations: Place[];
  origin_id: number | null;
  destination_id: number | null;
  km: number | null;
  minutes: number | null;
}

interface Props {
  origin: string;
  destination: string;
  originLabel?: string;
  /** Accessible name when the form has more than one such button */
  ariaLabel?: string;
  onUse: (found: { km: number; minutes: number; destination: string }) => void;
}

function Choice({ label, typed, places, value, onChange }: {
  label: string; typed: string; places: Place[]; value: number | null; onChange: (id: number) => void;
}) {
  if (places.length === 0) {
    return <div role="alert" style={{ color: 'var(--c-danger)', fontSize: 14 }}>היישוב "{typed}" לא נמצא. אפשר לנסות כתיב אחר או יישוב סמוך.</div>;
  }
  return (
    <Radio.Group value={value} onChange={(e) => onChange(e.target.value)} aria-label={label}>
      <Space direction="vertical" size={2}>
        {places.map((p) => (
          <Radio key={p.id} value={p.id}>{p.name}{p.other_name && <bdi style={{ color: 'var(--c-text-2)' }}> ({p.other_name})</bdi>}</Radio>
        ))}
      </Space>
    </Radio.Group>
  );
}

function EstimateDialog({ origin, destination, originLabel = 'מקום המגורים', onUse, onClose }: Props & { onClose: () => void }) {
  const [from, setFrom] = useState(origin);
  const [to, setTo] = useState(destination);
  const [found, setFound] = useState<Estimate | null>(null);
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState(false);
  const latest = useRef(0);

  const ask = async (ids: { origin_id?: number | null; destination_id?: number | null } = {}) => {
    if (!from.trim() || !to.trim()) return;
    const mine = ++latest.current;
    setBusy(true);
    setError(false);
    try {
      const r = await fetch('/distance-estimate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ origin: from, destination: to, ...ids }),
      });
      if (!r.ok) throw new Error(String(r.status));
      const result: Estimate = await r.json();
      if (mine === latest.current) setFound(result);
    } catch {
      if (mine === latest.current) { setFound(null); setError(true); }
    } finally {
      if (mine === latest.current) setBusy(false);
    }
  };
  // Another name: the shown estimate is no longer of these places
  const edit = (set: (v: string) => void) => (e: { target: { value: string } }) => {
    latest.current += 1;
    setBusy(false);
    setFound(null);
    set(e.target.value);
  };
  const choose = (ids: { origin_id?: number; destination_id?: number }) =>
    ask({ origin_id: found?.origin_id, destination_id: found?.destination_id, ...ids });
  const known = found && found.km !== null && found.minutes !== null;

  return (
    <Modal
      open
      title="אומדן מרחק"
      okText="השתמש באומדן"
      cancelText="ביטול"
      okButtonProps={{ disabled: !known || busy }}
      onOk={() => {
        if (found?.km == null || found.minutes == null) return;
        onUse({ km: found.km, minutes: found.minutes, destination: to.trim() });
        onClose();
      }}
      onCancel={onClose}
      afterOpenChange={(open) => { if (open) void ask(); }}
    >
      <Field label={originLabel} style={{ marginBottom: 8 }}>
        <Input value={from} onChange={edit(setFrom)} onPressEnter={() => ask()} className="bidi-auto" />
      </Field>
      <Field label="מקום העבודה" style={{ marginBottom: 12 }}>
        <Input value={to} onChange={edit(setTo)} onPressEnter={() => ask()} className="bidi-auto" />
      </Field>
      <Button onClick={() => ask()} loading={busy} disabled={!from.trim() || !to.trim()}>חשב אומדן</Button>
      {error && <div role="alert" style={{ color: 'var(--c-danger)', marginTop: 12 }}>האומדן לא חושב. אפשר לנסות שוב.</div>}
      {found && (
        <Space direction="vertical" size={12} style={{ marginTop: 16, width: '100%' }}>
          {(found.origins.length !== 1) && (
            <Choice label={originLabel} typed={from} places={found.origins} value={found.origin_id} onChange={(id) => choose({ origin_id: id })} />
          )}
          {(found.destinations.length !== 1) && (
            <Choice label="מקום העבודה" typed={to} places={found.destinations} value={found.destination_id} onChange={(id) => choose({ destination_id: id })} />
          )}
          {known && (
            <div aria-live="polite">
              <div style={{ fontWeight: 600 }}>כ-{found.km} ק״מ לכל כיוון, כ-{found.minutes} דקות נסיעה</div>
              <div style={{ fontSize: 14, color: 'var(--c-text-2)' }}>
                האומדן לפי הקו האווירי בין היישובים בתוספת 30%, בלי מחסומים ועומסי תנועה. לפני ההגשה יש לבדוק את המרחק ואת זמן הנסיעה במפה.
              </div>
            </div>
          )}
        </Space>
      )}
    </Modal>
  );
}

export default function DistanceEstimateButton(props: Props) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button icon={<CompassOutlined />} onClick={() => setOpen(true)} aria-label={props.ariaLabel}>אומדן מרחק</Button>
      {open && <EstimateDialog {...props} onClose={() => setOpen(false)} />}
    </>
  );
}
