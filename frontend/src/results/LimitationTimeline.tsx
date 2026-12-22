import { useState } from 'react';
import { Button, Card, Tooltip, Typography, Space, Tag } from 'antd';
import { usePreferences } from '../preferences';
import { StopOutlined, HourglassOutlined, DownOutlined, UpOutlined } from '@ant-design/icons';
import type { ClaimSummaryRight, LimitationResults, PartialMonth } from './types';
import { DualBarTimeline } from './limitation/DualBarTimeline';
import { usePresentation } from './presentationContext';
import { LimitationByRight } from './limitation/LimitationByRight';
import { dayToDisplay, mergeWorkPeriods, toDay, type Span } from './limitation/timeline';
import './limitation/limitation.css';
import { countText, formatCurrency, formatMonth } from './format';
import { LegalSourceTip } from '../legal/LegalSourceTip';
import { BackgroundLink } from '../legal/background/BackgroundLink';

const { Title, Text } = Typography;

// ============================================================================
// התיישנות: ציר זמן כפול לכל סוג התיישנות + השפעה לפי זכות
// ============================================================================

/** איך מחושב החלון, לסוגים המובנים (limitation/SKILL.md). סוג חדש מוצג בלי שורת הסבר זו. */
const WINDOW_RULE: Record<string, string> = {
  general: 'נתבעות שבע השנים שלפני יום ההגשה',
  vacation: 'נתבעות שלוש השנים הקלנדריות שלפני שנת סיום העבודה, ושנת הסיום עצמה',
};

export const LimitationTimeline: React.FC<{
  limitation: LimitationResults;
  rights?: ClaimSummaryRight[];
  /** Header action (the slim card's "הסתר גרף") */
  extra?: React.ReactNode;
}> = ({ limitation, rights = [], extra }) => {
  const showBase = usePreferences().prefs.show_base_limitation;
  const byRight = usePresentation().limitation_by_right;
  const { timeline_data: td, per_right } = limitation;
  const windows = (td?.limitation_windows?.length ? td.limitation_windows : limitation.windows) ?? [];
  if (!td?.filing_date || windows.length === 0) return null;

  const filingDay = toDay(td.filing_date);
  const work = mergeWorkPeriods(td.work_periods ?? []);
  const freezes = td.freeze_periods?.length ? td.freeze_periods : windows[0].freeze_periods_applied ?? [];

  // Show a window only if some right uses it (or when rights are unknown)
  const shown = windows.filter(w => rights.length === 0 || rights.some(r => r.show && r.limitation_type === w.type_id));
  if (shown.length === 0) return null;

  const firstWork = work.length ? work[0][0] : filingDay;
  const span: Span = {
    start: Math.min(firstWork, ...shown.map(w => toDay(w.effective_window_start))),
    end: filingDay,
  };

  const general = shown.find(w => w.type_id === 'general') ?? shown[0];
  const otherTypes = shown.filter(w => w !== general);
  const generalEff = toDay(general.effective_window_start);
  const expiredWork = work.some(([s]) => s < generalEff);

  const subtitle = (typeId: string) => {
    const rule = WINDOW_RULE[typeId];
    let appliesTo: string;
    if (typeId === general.type_id) {
      appliesTo = otherTypes.length ? 'כך לגבי כל הזכויות האחרות' : 'כך לגבי כל הזכויות';
    } else {
      const names = rights.filter(r => r.show && r.limitation_type === typeId).map(r => r.name);
      appliesTo = names.length ? `כך לגבי ${names.join(', ')}` : '';
    }
    return [rule, appliesTo].filter(Boolean).map(t => `${t}.`).join(' ');
  };

  const excludedFor = (typeId: string) => byRight?.excluded_by_type?.[typeId] ?? 0;
  const excludedDurationFor = (typeId: string) =>
    Object.values(per_right ?? {}).find(p => p.limitation_type_id === typeId && p.excluded_duration)?.excluded_duration?.display;

  const freezeDays = byRight?.freeze_days?.[general.type_id] ?? 0;

  return (
    <Card
      title={<Space><StopOutlined /><span>התיישנות</span><LegalSourceTip topic="limitation" /></Space>}
      className="results-card lim"
      extra={<Space size="middle">{extra}<BackgroundLink topic="limitation" /></Space>}
    >
      <p className="lim-lead">
        ניתן לתבוע מ-<strong><bdi>{dayToDisplay(generalEff)}</bdi></strong> עד יום ההגשה <bdi>{dayToDisplay(filingDay)}</bdi>.
        {expiredWork && <> העבודה שלפני כן התיישנה.</>}
        {freezeDays > 0 && <> ההקפאה הוסיפה <strong>{countText(freezeDays, 'יום אחד', 'ימים')}</strong>.</>}
        {otherTypes.map(w => (
          // Vacation filed over three years after the work ended: its window starts after the work
          w.type_id === 'vacation' && work.length > 0 && toDay(w.effective_window_start) > work[work.length - 1][1]
            ? <span key={w.type_id}> {w.type_name}: התביעה התיישנה.</span>
            : <span key={w.type_id}> {w.type_name}: מ-<strong><bdi>{dayToDisplay(toDay(w.effective_window_start))}</bdi></strong>.</span>
        ))}
      </p>

      {shown.map((w, i) => (
        <div key={w.type_id}>
          {i > 0 && <div className="lim-divider" />}
          <DualBarTimeline
            span={span}
            window={w}
            subtitle={subtitle(w.type_id)}
            filingDay={filingDay}
            work={work}
            freezes={freezes}
            excludedAmount={excludedFor(w.type_id)}
            excludedDurationDisplay={excludedDurationFor(w.type_id)}
          />
        </div>
      ))}

      <div className="lim-legend">
        <span><i className="lim-swatch lim-seg-claim" />ניתן לתבוע</span>
        <span><i className="lim-swatch lim-seg-expired" />התיישן</span>
        {freezes.length > 0 && <span><i className="lim-swatch lim-hatch" />הקפאת התיישנות</span>}
        <span><i className="lim-swatch lim-seg-worked" />עבד בתקופה הנתבעת</span>
        {freezeDays > 0 && showBase && (
          <span><i className="lim-swatch" style={{ width: 0, borderLeft: '2px dashed var(--c-text-2)', borderRadius: 0 }} />מועד ההתיישנות ללא הקפאה</span>
        )}
      </div>

      {rights.length > 0 && (
        <>
          <div className="lim-divider" />
          <LimitationByRight rights={rights} windows={windows} />
        </>
      )}

      {/* חודשים שחלקם נכלל בתקופה שהתיישנה */}
      {per_right && Object.values(per_right).some(r => (r.partial_months?.length ?? 0) > 0) && (
        <div style={{ marginTop: 24 }}>
          <Title level={5} style={{ marginBottom: 12 }}>
            <HourglassOutlined style={{ marginLeft: 8, color: 'var(--c-warn)' }} />
            חודשים שהתיישנו בחלקם
          </Title>
          <Text type="secondary" style={{ display: 'block', marginBottom: 12 }}>
            חודש שחלקו קודם לתחילת תקופת התביעה נתבע רק בחלק שבתוך התקופה, לפי ימי ההעסקה.
          </Text>
          {Object.entries(per_right).map(([rightId, rightData]) => {
            if (!rightData.partial_months?.length) return null;
            const name = rights.find(r => r.right_id === rightId)?.name ?? (rightId === 'general' ? 'כללי' : rightId);
            return (
              <div key={rightId} style={{ marginBottom: 16 }}>
                {Object.keys(per_right).length > 1 && <Text strong style={{ display: 'block', marginBottom: 8 }}>{name}</Text>}
                {rightData.partial_months.map((pm: PartialMonth, idx: number) => (
                  <Tooltip
                    key={idx}
                    title={
                      <div>
                        <div>הסכום לכל החודש: {formatCurrency(pm.full_amount)}</div>
                        <div>הסכום שנתבע: {formatCurrency(pm.claimable_amount)}</div>
                        <div>{(pm.fraction * 100).toFixed(0)}% מימי ההעסקה בחודש נמצאים בתקופת התביעה</div>
                      </div>
                    }
                  >
                    <Tag color="default" style={{ marginBottom: 4, cursor: 'help' }} icon={<HourglassOutlined />}>
                      {formatMonth(pm.month)}: {formatCurrency(pm.claimable_amount)} מתוך {formatCurrency(pm.full_amount)} ({(pm.fraction * 100).toFixed(0)}%)
                    </Tag>
                  </Tooltip>
                ))}
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
};

/** Limitation cut nothing: the card shows only why, and opens to the full timeline on request
 *  (always open: Settings › תוצאות) */
export const LimitationNoteCard: React.FC<{ reason: string; limitation?: LimitationResults; rights?: ClaimSummaryRight[] }> = ({
  reason, limitation, rights,
}) => {
  const [open, setOpen] = useState(false);
  const canOpen = !!limitation?.windows?.length;
  const toggle = (label: string, icon: React.ReactNode) => (
    <Button type="link" size="small" icon={icon} onClick={() => setOpen(!open)}>{label}</Button>
  );
  if (open && limitation) {
    return <LimitationTimeline limitation={limitation} rights={rights} extra={toggle('הסתר גרף', <UpOutlined />)} />;
  }
  return (
    <Card
      title={<Space><StopOutlined /><span>התיישנות</span><LegalSourceTip topic="limitation" /></Space>}
      className="results-card lim"
      size="small"
      extra={<Space size="middle">{canOpen && toggle('הצג גרף', <DownOutlined />)}<BackgroundLink topic="limitation" /></Space>}
    >
      <p className="lim-lead" style={{ margin: 0 }}>לא חלה התיישנות: {reason}.</p>
    </Card>
  );
};
