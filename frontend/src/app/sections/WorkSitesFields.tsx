/**
 * The work sites of a renovation worker (construction order 2015 §66, travel/SKILL.md §Travel Time):
 * travel time beyond 50 km each way is paid as work time, by each site's distance, time and days.
 */
import { Button, Checkbox, Col, InputNumber, Radio, Row, Select, Space } from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import Field from '../../components/Field';
import DateInput from '../../components/DateInput';
import { DraftInput } from '../../components/DraftText';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import type { WorkSite } from '../../types';
import { endBeforeStartError } from '../formValidation';
import { generateId } from '../helpers';
import { newSiteOrigin } from '../lodgingPlace';
import type { EditorSectionProps } from '../types';
import DistanceEstimateButton from './DistanceEstimate';
import { DeleteItemButton } from './listItemControls';

type Origin = NonNullable<WorkSite['origin']>;

/** Where the trip to the site began. The apartments are named as in "היכן לן העובד" */
const ORIGINS: { value: Origin; label: string }[] = [
  { value: 'home', label: 'מביתו' },
  { value: 'employer_apartment', label: 'מדירה שסיפקה הנתבעת' },
  { value: 'own_apartment', label: 'מדירה ששכר' },
  { value: 'pickup', label: 'ממקום איסוף של הנתבעת' },
];

/** The first field of the distance estimate; home = its own name, filled with the plaintiff's residence */
const ESTIMATE_FROM: Partial<Record<Origin, string>> = {
  employer_apartment: 'מקום הדירה',
  own_apartment: 'מקום הדירה',
  pickup: 'מקום האיסוף',
};

const hasData = (s: WorkSite) => !!(s.place || s.start || s.end || s.days || s.distance_km || s.travel_minutes);

export default function WorkSitesFields({ formData, updateField }: Pick<EditorSectionProps, 'formData' | 'updateField'>) {
  const sites = formData.work_sites ?? [];
  const change = (idx: number, patch: Partial<WorkSite>) =>
    updateField('work_sites', sites.map((s, i) => (i === idx ? { ...s, ...patch } : s)));
  const add = () => updateField('work_sites', [...sites, { id: generateId(), place: '', days_unit: 'week', origin: newSiteOrigin(formData.claim_document?.lodging_place) }]);
  return (
    <div style={{ marginBottom: 12 }}>
      <Row justify="space-between" align="middle" style={{ marginBottom: 12 }}>
        <Col><span style={{ fontWeight: 500 }}><HelpLabel text="אתרי עבודה וזמן נסיעה" help={fieldHelp.workSites} /></span></Col>
        <Col><Button type="dashed" size="small" icon={<PlusOutlined />} onClick={add}>הוסף אתר עבודה</Button></Col>
      </Row>
      {sites.map((site, idx) => {
        const rangeError = endBeforeStartError(site.start ?? undefined, site.end ?? undefined);
        return (
          <div key={site.id} role="group" aria-label={`אתר עבודה ${idx + 1}`} style={{ background: 'var(--c-surface)', border: '1px solid var(--c-border)', padding: 12, borderRadius: 6, marginBottom: 8 }}>
            <Row justify="space-between" align="middle" style={{ marginBottom: 8 }}>
              <Col><span style={{ fontWeight: 500, color: 'var(--c-accent)' }}>אתר עבודה {idx + 1}</span></Col>
              <Col>
                <DeleteItemButton onDelete={() => updateField('work_sites', sites.filter((_, i) => i !== idx))} confirm={hasData(site)} ariaLabel={`מחיקת אתר עבודה ${idx + 1}`} />
              </Col>
            </Row>
            <Row gutter={12} style={{ rowGap: 8 }}>
              <Col>
                <Field label="יישוב" style={{ marginBottom: 0 }}>
                  <DraftInput value={site.place ?? ''} onText={(v) => change(idx, { place: v })} className="bidi-auto" style={{ width: 200 }} />
                </Field>
              </Col>
              <Col>
                <Field label="מתאריך" style={{ marginBottom: 0 }}>
                  <DateInput value={site.start || ''} onChange={(v) => change(idx, { start: v || null })} placeholder="תחילת העבודה" />
                </Field>
              </Col>
              <Col>
                <Field label="עד תאריך" style={{ marginBottom: 0 }} validateStatus={rangeError ? 'error' : undefined} help={rangeError}>
                  <DateInput value={site.end || ''} onChange={(v) => change(idx, { end: v || null })} placeholder="סיום העבודה" />
                </Field>
              </Col>
              <Col>
                <Field label="ימי עבודה באתר" group style={{ marginBottom: 0 }}>
                  <Space.Compact>
                    <InputNumber
                      aria-label={`אתר עבודה ${idx + 1}: ימי עבודה באתר`}
                      value={site.days ?? null}
                      onChange={(v) => change(idx, { days: v })}
                      min={1}
                      max={site.days_unit === 'month' ? 31 : 7}
                      precision={0}
                      placeholder="כל יום"
                      style={{ width: 90 }}
                    />
                    <Select
                      aria-label={`אתר עבודה ${idx + 1}: ימים בשבוע או בחודש`}
                      value={site.days_unit ?? 'week'}
                      onChange={(v) => change(idx, { days_unit: v, ...(v === 'week' && (site.days ?? 0) > 7 ? { days: 7 } : {}) })}
                      options={[{ value: 'week', label: 'בשבוע' }, { value: 'month', label: 'בחודש' }]}
                      style={{ width: 95 }}
                    />
                  </Space.Compact>
                </Field>
              </Col>
            </Row>
            <Field label="מאיפה נסע" style={{ margin: '8px 0' }}>
              <Radio.Group
                value={site.origin ?? 'home'}
                onChange={(e) => change(idx, { origin: e.target.value })}
                optionType="button"
                options={ORIGINS}
              />
            </Field>
            <Row gutter={12} align="bottom" style={{ rowGap: 8 }}>
              <Col>
                <Field label="מרחק לכל כיוון" style={{ marginBottom: 0 }}>
                  <InputNumber value={site.distance_km ?? null} onChange={(v) => change(idx, { distance_km: v, estimated: false })} min={1} max={600} addonAfter="ק״מ" style={{ width: 150 }} />
                </Field>
              </Col>
              <Col>
                <Field label="זמן נסיעה לכל כיוון" style={{ marginBottom: 0 }}>
                  <InputNumber value={site.travel_minutes ?? null} onChange={(v) => change(idx, { travel_minutes: v, estimated: false })} min={1} max={600} addonAfter="דקות" style={{ width: 160 }} />
                </Field>
              </Col>
              <Col>
                <DistanceEstimateButton
                  origin={site.origin && site.origin !== 'home' ? '' : formData.claim_document?.plaintiff_residence ?? ''}
                  originLabel={ESTIMATE_FROM[site.origin ?? 'home']}
                  destination={site.place ?? ''}
                  ariaLabel={`אומדן מרחק לאתר עבודה ${idx + 1}`}
                  onUse={({ km, minutes, destination }) => change(idx, { place: site.place || destination, distance_km: km, travel_minutes: minutes, estimated: true })}
                />
              </Col>
              {site.estimated && (
                <Col style={{ paddingBottom: 5 }}>
                  <Checkbox checked onChange={() => change(idx, { estimated: false })}>אומדן שעוד לא נבדק</Checkbox>
                </Col>
              )}
            </Row>
          </div>
        );
      })}
    </div>
  );
}
