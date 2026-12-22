import type { ClaimSummaryRight, LimitationWindow } from '../types';
import { usePresentation } from '../presentationContext';
import { formatCurrency } from '../format';

// ============================================================================
// השפעת ההתיישנות לפי זכות: כמה נשאר לתביעה וכמה התיישן
// ============================================================================

interface Props {
  rights: ClaimSummaryRight[];
  windows: LimitationWindow[];
}

export const LimitationByRight: React.FC<Props> = ({ rights, windows }) => {
  // SSOT layer 8: the rows in order, their shares and the totals (presentation.limitation_by_right)
  const data = usePresentation().limitation_by_right;
  const byId = new Map(rights.map(r => [r.right_id, r]));
  const rows = (data?.rows ?? []).flatMap(x => {
    const r = byId.get(x.right_id);
    return r ? [{ ...r, claimShare: x.claim_share, barShare: x.bar_share }] : [];
  });
  if (rows.length === 0 || !data) return null;

  const typeName = (id?: string) => windows.find(w => w.type_id === id)?.type_name;

  return (
    <div>
      <div className="lim-section-title" style={{ marginBottom: 6 }}>השפעת ההתיישנות על כל זכות</div>
      {rows.map(r => {
        const claimPct = r.claimShare * 100;
        const ownType = r.limitation_type && r.limitation_type !== 'general' ? typeName(r.limitation_type) : undefined;
        return (
          <div className="lim-right-row" key={r.right_id}>
            <div className="lim-right-name">
              {r.name}
              {ownType && <small>{ownType}</small>}
            </div>
            <div className="lim-money-bar">
              <div style={{ width: `${r.barShare * 100}%`, display: 'flex' }}>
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
          התיישן: <span style={{ color: 'var(--c-danger)' }}>{formatCurrency(data.total_expired)}</span>
        </div>
        <div className="lim-right-nums">
          <strong>{formatCurrency(data.total_after)}</strong> מתוך {formatCurrency(data.total_full)}
        </div>
      </div>
    </div>
  );
};
