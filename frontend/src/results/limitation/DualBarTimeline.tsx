import { usePreferences } from '../../preferences';
import { Tooltip } from 'antd';
import type { FreezePeriodApplied, LimitationWindow } from '../types';
import { formatCurrency } from '../format';
import { usePresentation } from '../presentationContext';
import {
  DAY_MS,
  dayToDisplay,
  labelTransform,
  leftPct,
  placeRange,
  toDay,
  yearTicks,
  type Span,
} from './timeline';

// ============================================================================
// ציר זמן כפול לסוג התיישנות אחד (limitation/SKILL.md §Timeline Layout)
// פס 1: התיישנות. פס 2: עבודה בפועל. ימין = ישן, שמאל = חדש.
// ============================================================================

interface Props {
  span: Span;
  window: LimitationWindow;
  subtitle: string;
  filingDay: number;
  work: Array<[number, number]>;
  freezes: FreezePeriodApplied[];
  /** סכום שהוחרג מהתביעה בזכויות שמשתמשות בסוג ההתיישנות הזה */
  excludedAmount: number;
  /** משך העבודה שהתיישנה (תצוגה מהבקאנד) */
  excludedDurationDisplay?: string;
}

const Seg: React.FC<{
  span: Span; s: number; e: number; className: string; tip?: React.ReactNode; children?: React.ReactNode;
}> = ({ span, s, e, className, tip, children }) => {
  const pos = placeRange(span, s, e);
  if (!pos) return null;
  const el = (
    <div className={`lim-seg ${className}`} style={pos}>
      {children && <span className="lim-seg-text">{children}</span>}
    </div>
  );
  return tip ? <Tooltip title={tip}>{el}</Tooltip> : el;
};

const Marker: React.FC<{
  span: Span; day: number; kind: 'solid' | 'dashed' | 'filing'; place: 'above' | 'below'; label: React.ReactNode;
}> = ({ span, day, kind, place, label }) => {
  const pct = leftPct(span, day);
  return (
    <>
      <div className={`lim-marker lim-marker-${kind}`} style={{ left: `${pct}%` }} />
      <div
        className={`lim-mlabel lim-mlabel-${place}${kind === 'filing' ? ' lim-mlabel-filing' : ''}`}
        style={{ left: `${pct}%`, transform: labelTransform(pct) }}
      >
        {label}
      </div>
    </>
  );
};

const range = (s: number, e: number) => (
  <span><bdi>{dayToDisplay(s)}</bdi> עד <bdi>{dayToDisplay(e)}</bdi></span>
);

export const DualBarTimeline: React.FC<Props> = ({
  span, window: w, subtitle, filingDay, work, freezes, excludedAmount, excludedDurationDisplay,
}) => {
  const eff = toDay(w.effective_window_start);
  const base = toDay(w.base_window_start);
  const showBase = usePreferences().prefs.show_base_limitation;
  const extensionDays = usePresentation().limitation_by_right?.extension_days?.[w.type_id] ?? 0;
  const claimDisplay = w.claimable_duration?.display;

  const ticks = yearTicks(span);
  const relevantFreezes = freezes.filter(f => toDay(f.end_date) >= eff && toDay(f.start_date) <= filingDay);

  return (
    <div>
      <div className="lim-section-title">{w.type_name}</div>
      <div className="lim-section-sub">{subtitle}</div>

      {/* ציר שנים */}
      <div className="lim-row" style={{ height: 24, marginTop: 6 }}>
        <div className="lim-row-label" />
        <div className="lim-axis">
          {ticks.map(t => {
            const pct = leftPct(span, t);
            return (
              <div key={t}>
                <div className="lim-tick" style={{ left: `${pct}%` }} />
                <div className="lim-tick-label" style={{ left: `${pct}%` }}>{new Date(t).getUTCFullYear()}</div>
              </div>
            );
          })}
        </div>
      </div>

      {/* פס 1: התיישנות */}
      <div className="lim-row" style={{ marginTop: 40 }}>
        <div className="lim-row-label">התיישנות</div>
        <div className="lim-track">
          <Seg
            span={span} s={span.start} e={eff - DAY_MS} className="lim-seg-expired"
            tip={<>{excludedDurationDisplay ? `תקופה שהתיישנה: ${excludedDurationDisplay}` : 'תקופה שהתיישנה'}<br />{formatCurrency(excludedAmount)} הוחרגו מהתביעה</>}
          >
            התיישן
          </Seg>
          <Seg
            span={span} s={eff} e={filingDay} className="lim-seg-claim"
            tip={<>{claimDisplay ? `תקופת התביעה: ${claimDisplay}` : 'תקופת התביעה'}<br />{range(eff, filingDay)}</>}
          >
            ניתן לתבוע
          </Seg>
          {extensionDays > 0 && (() => {
            const pos = placeRange(span, eff, base - DAY_MS);
            return pos && (
              <Tooltip title={`הארכה בשל הקפאות — ${extensionDays} ימים`}>
                <div className="lim-extension" style={pos} />
              </Tooltip>
            );
          })()}
          {relevantFreezes.map(f => {
            const pos = placeRange(span, toDay(f.start_date), toDay(f.end_date));
            return pos && (
              <Tooltip key={f.start_date} title={<>{f.name} — {range(toDay(f.start_date), toDay(f.end_date))} ({f.days} ימים)</>}>
                <div className="lim-seg lim-hatch" style={pos} />
              </Tooltip>
            );
          })}
          {extensionDays > 0 && showBase && (
            <Marker
              span={span} day={base} kind="dashed" place="below"
              label={<><bdi>{dayToDisplay(base)}</bdi><br />ללא הקפאה</>}
            />
          )}
          <Marker
            span={span} day={eff} kind="solid" place="above"
            label={<><strong><bdi>{dayToDisplay(eff)}</bdi></strong><br />תחילת התקופה הנתבעת</>}
          />
          <Marker
            span={span} day={filingDay + DAY_MS} kind="filing" place="above"
            label={<><strong><bdi>{dayToDisplay(filingDay)}</bdi></strong><br />הגשה</>}
          />
        </div>
      </div>

      {/* פס 2: עבודה בפועל */}
      <div className="lim-row" style={{ marginTop: extensionDays > 0 ? 46 : 14 }}>
        <div className="lim-row-label">עבודה בפועל</div>
        <div className="lim-track">
          {work.map(([s, e]) => {
            const label = range(s, e);
            if (e < eff) {
              return <Seg key={s} span={span} s={s} e={e} className="lim-seg-expired" tip={<>עבד, התיישן: {label}</>}>{label}</Seg>;
            }
            if (s >= eff) {
              return <Seg key={s} span={span} s={s} e={e} className="lim-seg-worked" tip={<>עבד: {label}</>}>{label}</Seg>;
            }
            return (
              <div key={s}>
                <Seg span={span} s={s} e={eff - DAY_MS} className="lim-seg-expired" tip={<>עבד, התיישן: {range(s, eff - DAY_MS)}</>} />
                <Seg span={span} s={eff} e={e} className="lim-seg-worked" tip={<>עבד: {label}</>}>{label}</Seg>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
