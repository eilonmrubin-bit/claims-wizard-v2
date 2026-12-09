import type { ClaimSummaryRight, LimitationWindow } from '../types';
import { formatCurrency } from '../format';

// ============================================================================
// השפעת ההתיישנות לפי זכות: כמה נשאר לתביעה וכמה התיישן
// ============================================================================

interface Props {
  rights: ClaimSummaryRight[];
  windows: LimitationWindow[];
}

export const LimitationByRight: React.FC<Props> = ({ rights, windows }) => {
  const rows = rights
    .filter(r => r.show && r.full_amount > 0)
    .sort((a, b) => b.full_amount - a.full_amount);
  if (rows.length === 0) return null;

  const max = rows[0].full_amount;
  const totalFull = rows.reduce((sum, r) => sum + r.full_amount, 0);
  const totalAfter = rows.reduce((sum, r) => sum + r.after_limitation, 0);
  const typeName = (id?: string) => windows.find(w => w.type_id === id)?.type_name;

  return (
    <div>
      <div className="lim-section-title" style={{ marginBottom: 6 }}>השפעת ההתיישנות על כל זכות</div>
      {rows.map(r => {
        const claimPct = (r.after_limitation / r.full_amount) * 100;
        const ownType = r.limitation_type && r.limitation_type !== 'general' ? typeName(r.limitation_type) : undefined;
        return (
          <div className="lim-right-row" key={r.right_id}>
            <div className="lim-right-name">
              {r.name}
              {ownType && <small>{ownType}</small>}
            </div>
            <div className="lim-money-bar">
              <div style={{ width: `${(r.full_amount / max) * 100}%`, display: 'flex' }}>
                <div className="lim-money-claim" style={{ width: `${claimPct}%` }} />
                <div className="lim-money-expired" style={{ width: `${100 - claimPct}%` }} />
              </div>
            </div>
            <div className="lim-right-nums">
              <strong>{formatCurrency(r.after_limitation)}</strong> מתוך {formatCurrency(r.full_amount)}
            </div>
          </div>
        );
      })}
      <div className="lim-right-row lim-right-total">
        <div>סה״כ</div>
        <div className="lim-right-nums" style={{ textAlign: 'right', fontWeight: 400 }}>
          התיישן: <span style={{ color: 'var(--c-danger)' }}>{formatCurrency(totalFull - totalAfter)}</span>
        </div>
        <div className="lim-right-nums">
          <strong>{formatCurrency(totalAfter)}</strong> מתוך {formatCurrency(totalFull)}
        </div>
      </div>
    </div>
  );
};
