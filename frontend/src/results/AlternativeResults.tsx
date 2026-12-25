import { useEffect, useState } from 'react';
import { Alert, Button, Checkbox, Drawer, Form, InputNumber, Radio, Space, Typography } from 'antd';
import Field from '../components/Field';
import { SwapOutlined } from '@ant-design/icons';
import ResultsView from '../ResultsView';
import type { AlternativeOptions, SSOTInput } from '../types';
import { buildCalculateRequest } from '../app/calcRequest';
import { HelpLabel } from '../components/Help';
import { fieldHelp, sectionHelp } from '../helpTexts';

// The alternative calculation (user, 13.12.2026): a button on the results page opens a side
// panel on the right with every option. "הצג תחשיב חלופי" computes the whole case again with
// them and shows an alternative results page, exported to Excel only. Nothing here is saved
// or reaches the claim.

const AMENDMENT_24_CAP = 60;
const DEFAULTS: AlternativeOptions = { net_as_gross: false, employee_pension: 'auto', hourly_basis: 'legal', claim_scope: 'legal', monthly_ot_cap: null,
  daily_threshold: 'legal', gardening_general_law: false };

type Props = React.ComponentProps<typeof ResultsView> & { input: SSOTInput };

const isRegular = (o: AlternativeOptions) =>
  !o.net_as_gross && o.employee_pension === 'auto' && o.hourly_basis === 'legal' && o.claim_scope === 'legal' && o.monthly_ot_cap == null
  && o.daily_threshold === 'legal' && !o.gardening_general_law;

export default function AlternativeResults(props: Props) {
  const { ssot, input } = props;
  const [open, setOpen] = useState(false);
  const [chosen, setOptions] = useState<AlternativeOptions>(DEFAULTS);
  const [shown, setShown] = useState<{ ssot: Props['ssot']; options: AlternativeOptions } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // A new regular calculation: the alternative page belonged to the previous one
  useEffect(() => { setShown(null); }, [ssot]);

  const hasNet = (input.salary_tiers ?? []).some((t) => t.net_or_gross === 'net');
  const hasOvertime = !!(ssot as { rights_results?: { overtime?: unknown } }).rights_results?.overtime;
  // The threshold option matters only when some shift was measured by the 8.4-hour day
  const hasFiveDayThreshold = ((ssot as { shifts?: { threshold?: number | string | null }[] }).shifts ?? [])
    .some((sh) => Number(sh.threshold) === 8.4);
  const isGardening = input.industry === 'gardening';
  // A choice made before the form changed does not count where its option is no longer offered
  const options: AlternativeOptions = {
    ...chosen,
    daily_threshold: hasFiveDayThreshold ? chosen.daily_threshold : 'legal',
    gardening_general_law: isGardening && chosen.gardening_general_law,
  };
  const set = (patch: Partial<AlternativeOptions>) => setOptions((o) => ({ ...o, ...patch }));
  const regularTotal = Number((ssot as { claim_summary?: { total_after_deductions?: number } }).claim_summary?.total_after_deductions ?? 0);

  const calculate = async () => {
    setLoading(true);
    setError(null);
    try {
      const body = { ...buildCalculateRequest(input), alternative: options };
      const response = await fetch('/calculate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const data = await response.json();
      if (!response.ok) {
        setError(data?.detail?.errors?.[0]?.message ?? 'החישוב החלופי לא בוצע.');
        return;
      }
      setShown({ ssot: data.ssot, options });
      setOpen(false);
      window.scrollTo({ top: 0 });
    } catch {
      setError('אין חיבור לשרת החישוב. יש לנסות שוב.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <Button
        className="alternative-tab"
        type={shown ? 'primary' : 'default'}
        icon={<SwapOutlined />}
        onClick={() => setOpen(true)}
      >
        תחשיב חלופי
      </Button>
      <Drawer
        title={<HelpLabel text="תחשיב חלופי" help={sectionHelp.alternatives} />}
        placement="right"
        width={380}
        mask={false}
        open={open}
        onClose={() => setOpen(false)}
        className="alternative-panel"
      >
        <Form layout="vertical">
          {isGardening && (
            <>
              <Typography.Title level={5} style={{ marginTop: 0 }}>ענף</Typography.Title>
              <Field>
                <Checkbox
                  checked={options.gardening_general_law}
                  onChange={(e) => set({ gardening_general_law: e.target.checked })}
                >
                  <HelpLabel text="גננות לפי הדין הכללי (בלי צו החקלאות)" help={fieldHelp.altGardening} />
                </Checkbox>
              </Field>
            </>
          )}
          <Typography.Title level={5} style={{ marginTop: 0 }}>שכר</Typography.Title>
          <Field>
            <Checkbox
              checked={options.net_as_gross}
              disabled={!hasNet}
              onChange={(e) => set({ net_as_gross: e.target.checked })}
            >
              <HelpLabel text="שכר נטו כברוטו (בלי גילום)" help={fieldHelp.netAsGross} />
            </Checkbox>
            {!hasNet && <Typography.Paragraph type="secondary" style={{ marginTop: 4 }}>כל השכר הוזן כברוטו.</Typography.Paragraph>}
          </Field>
          <Field label={<HelpLabel text="חלק העובד בפנסיה בגילום" help={fieldHelp.altEmployeePension} />}>
            <Radio.Group
              disabled={!hasNet || options.net_as_gross}
              value={options.employee_pension}
              onChange={(e) => set({ employee_pension: e.target.value })}
            >
              <Space direction="vertical">
                <Radio value="auto">לפי התלושים</Radio>
                <Radio value="with">לכלול</Radio>
                <Radio value="without">לא לכלול</Radio>
              </Space>
            </Radio.Group>
          </Field>
          <Typography.Title level={5}>שעות נוספות</Typography.Title>
          {!hasOvertime && <Typography.Paragraph type="secondary">אין שעות נוספות בחישוב.</Typography.Paragraph>}
          <Field label={<HelpLabel text="סף יומי בשבוע של חמישה ימים" help={fieldHelp.altDailyThreshold} />}>
            <Radio.Group
              disabled={!hasFiveDayThreshold}
              value={options.daily_threshold}
              onChange={(e) => set({ daily_threshold: e.target.value })}
            >
              <Space direction="vertical">
                <Radio value="legal">8.4 שעות</Radio>
                <Radio value="nine">9 שעות</Radio>
              </Space>
            </Radio.Group>
          </Field>
          <Field label={<HelpLabel text="ערך שעתי" help={fieldHelp.altHourlyBasis} />}>
            <Radio.Group
              disabled={!hasOvertime}
              value={options.hourly_basis}
              onChange={(e) => set({ hourly_basis: e.target.value })}
            >
              <Space direction="vertical">
                <Radio value="legal">לפי החוק</Radio>
                <Radio value="actual_hours">לפי השעות בפועל</Radio>
              </Space>
            </Radio.Group>
          </Field>
          <Field label={<HelpLabel text="מה נתבע" help={fieldHelp.altClaimScope} />}>
            <Radio.Group
              disabled={!hasOvertime}
              value={options.claim_scope}
              onChange={(e) => set({ claim_scope: e.target.value })}
            >
              <Space direction="vertical">
                <Radio value="legal">לפי החוק</Radio>
                <Radio value="premium_only">תוספות בלבד</Radio>
              </Space>
            </Radio.Group>
          </Field>
          <Field label={<HelpLabel text="שעות נוספות בחודש" help={fieldHelp.altCap} />}>
            <Radio.Group
              disabled={!hasOvertime}
              value={options.monthly_ot_cap == null ? 'all' : 'cap'}
              onChange={(e) => set({ monthly_ot_cap: e.target.value === 'all' ? null : AMENDMENT_24_CAP })}
            >
              <Space direction="vertical">
                <Radio value="all">כל השעות</Radio>
                <Radio value="cap">
                  <Space>
                    <span>עד</span>
                    <InputNumber
                      min={1}
                      max={AMENDMENT_24_CAP}
                      value={options.monthly_ot_cap ?? AMENDMENT_24_CAP}
                      disabled={!hasOvertime || options.monthly_ot_cap == null}
                      onChange={(v) => set({ monthly_ot_cap: v == null ? AMENDMENT_24_CAP : Math.min(Number(v), AMENDMENT_24_CAP) })}
                      style={{ width: 80 }}
                    />
                    <span>שעות (תיקון 24)</span>
                  </Space>
                </Radio>
              </Space>
            </Radio.Group>
          </Field>
          {error && <Alert type="error" showIcon message={error} style={{ marginBottom: 12 }} />}
          <Space>
            <Button type="primary" loading={loading} disabled={isRegular(options)} onClick={calculate}>
              הצג תחשיב חלופי
            </Button>
            {shown && <Button onClick={() => { setShown(null); setOpen(false); }}>חזרה לחישוב הרגיל</Button>}
          </Space>
          {isRegular(options) && (
            <Typography.Paragraph type="secondary" style={{ marginTop: 8 }}>
              יש לבחור לפחות אפשרות אחת שונה מהחישוב הרגיל.
            </Typography.Paragraph>
          )}
        </Form>
      </Drawer>
      {shown ? (
        <ResultsView
          ssot={shown.ssot}
          input={input}
          caseId={props.caseId}
          alternative={{ options: shown.options, regularTotal, onBack: () => setShown(null) }}
        />
      ) : (
        <ResultsView {...props} />
      )}
    </>
  );
}
