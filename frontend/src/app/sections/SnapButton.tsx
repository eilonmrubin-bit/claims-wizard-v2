/** Pin button of a pattern, a salary tier or a period of severance deposits: which employment periods its dates follow. */
import { Button, Checkbox, Divider, Popover, Tooltip } from 'antd';
import { attachedDates, type Followers } from '../snapDates';
import { displayIso } from '../formValidation';
import { snapPin } from './snapPin';
import type { SSOTInput } from '../../types';

export default function SnapButton({ formData, item, onSnap }: {
  formData: SSOTInput;
  item: Followers;
  /** The periods to follow. Empty = detach */
  onSnap: (ids: string[]) => void;
}) {
  const periods = formData.employment_periods;
  const ids = item.snap_ids ?? [];
  const dated = periods.filter((p) => p.start && p.end);
  const numbers = periods.flatMap((p, i) => (ids.includes(p.id) ? [i + 1] : []));
  const target = numbers.length > 1 ? `תקופות העסקה ${numbers.join(', ')}` : `תקופת העסקה ${numbers[0]}`;
  const on = attachedDates(item, formData);
  const pin = snapPin(on, target);

  const content = dated.length === 0 ? <div className="snap-status">יש להזין קודם תאריכים בתקופות העסקה.</div> : (
    <div className="snap-list">
      <div className="snap-title">הצמדת התאריכים לתקופת העסקה</div>
      {periods.map((p, i) => (p.start && p.end ? (
        <Checkbox
          key={p.id}
          checked={pin.attached && ids.includes(p.id)}
          onChange={(e) => onSnap(e.target.checked ? [...(pin.attached ? ids : []), p.id] : ids.filter((id) => id !== p.id))}
        >
          תקופה {i + 1}: {displayIso(p.start)} - {displayIso(p.end)}
        </Checkbox>
      ) : null))}
      {dated.length > 1 && (
        <Button size="small" onClick={() => onSnap(dated.map((p) => p.id))}>הצמד לכל התקופות</Button>
      )}
      {pin.attached && (
        <>
          <Divider style={{ margin: '4px 0' }} />
          {on.start !== on.end && <div className="snap-status">{pin.status}.</div>}
          <Button size="small" onClick={() => onSnap([])}>בטל הצמדה</Button>
        </>
      )}
    </div>
  );
  return (
    <Popover content={content} trigger="click" placement="bottomRight">
      <Tooltip title={pin.tip}>
        <Button type="default" {...pin.button} />
      </Tooltip>
    </Popover>
  );
}
