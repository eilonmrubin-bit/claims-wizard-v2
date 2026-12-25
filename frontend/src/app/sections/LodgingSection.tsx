import { InputNumber, Button, Radio, Space, Row, Col, message, Tooltip, Dropdown } from 'antd';
import type { MenuProps } from 'antd';
import Field from '../../components/Field';
import { PlusOutlined, DeleteOutlined } from '@ant-design/icons';
import { DeleteItemButton } from './listItemControls';
import dayjs from 'dayjs';
import { generateId } from '../helpers';
import type { EditorSectionProps } from '../types';
import { attachedDates } from '../snapDates';
import { snapPin } from './snapPin';
import DateInput from '../../components/DateInput';
import { dateRangeError, endBeforeStartError } from '../formValidation';
import { countText } from '../../results/format';
import type { LodgingPatternType, VisitGroup } from '../../types';
import TravelCostFields from './TravelCostFields';
import LodgingDemandFields from './LodgingDemandFields';
import WorkSitesFields from './WorkSitesFields';
import DistanceEstimateButton from './DistanceEstimate';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import { LODGING_PLACE_OPTIONS, effectiveLodgingPlace } from '../lodgingPlace';

export type LodgingSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateField'
  | 'addLodgingPeriod'
  | 'updateLodgingPeriod'
  | 'removeLodgingPeriod'
  | 'snapLodgingPeriod'
  | 'detachLodgingPeriod'
  | 'addVisitGroup'
  | 'updateVisitGroup'
  | 'removeVisitGroup'
  | 'computeLodgingTotals'
  | 'lodgingOverlapsCyclicPattern'
  | 'updateNestedField'
>;

export default function LodgingSection({
  formData,
  updateField,
  addLodgingPeriod,
  updateLodgingPeriod,
  removeLodgingPeriod,
  snapLodgingPeriod,
  detachLodgingPeriod,
  addVisitGroup,
  updateVisitGroup,
  removeVisitGroup,
  computeLodgingTotals,
  lodgingOverlapsCyclicPattern,
  updateNestedField,
}: LodgingSectionProps) {
  const place = effectiveLodgingPlace(formData);
  // Outside construction only travel depends on the lodging (no אש"ל, no far tier)
  const construction = formData.industry === 'construction';
  const hasPeriods = (formData.lodging_input?.periods || []).length > 0;
  return (
    <Row gutter={24} style={{ marginTop: 16 }}>
      <Col span={24}>
        <div style={{
          background: 'rgba(154, 123, 47, 0.05)',  // same tint as the אש״ל box; keeps gold text ≥ 4.5:1
          padding: 12,
          borderRadius: 8,
          border: '1px solid rgba(154, 123, 47, 0.2)',
        }}>
          <div style={{ fontWeight: 500, marginBottom: 8 }}>לינה ונסיעות</div>
          {construction && (
          <>
          <Field
            label={<HelpLabel text="מרחק מהבית לאתר" help={fieldHelp.travelDistance} />}
            style={{ marginBottom: 12 }}
          >
            <Space wrap>
            <Radio.Group
              value={formData.travel_distance_km != null && formData.travel_distance_km >= 40 ? 'above' : 'below'}
              onChange={(e) => updateField('travel_distance_km', e.target.value === 'above' ? 40 : 0)}
              optionType="button"
              options={[
                { value: 'below', label: 'מתחת 40 ק״מ' },
                { value: 'above', label: '40 ק״מ ומעלה' },
              ]}
            />
            <DistanceEstimateButton
              origin={formData.claim_document?.plaintiff_residence ?? ''}
              destination={formData.work_sites?.[0]?.place ?? ''}
              ariaLabel="אומדן מרחק מהבית לאתר"
              onUse={({ km }) => updateField('travel_distance_km', km >= 40 ? 40 : 0)}
            />
            </Space>
          </Field>
          <TravelCostFields formData={formData} updateField={updateField} />
          {formData.is_renovation_worker && formData.right_toggles.travel_time?.enabled !== false && (
            <WorkSitesFields formData={formData} updateField={updateField} />
          )}
          </>
          )}
          <Field
            label={<HelpLabel text="היכן לן העובד" help={fieldHelp.lodgingPlace} />}
            style={{ marginBottom: place === 'home' ? 0 : 12 }}
          >
            <Radio.Group
              value={place}
              onChange={(e) => updateNestedField('claim_document', 'lodging_place', e.target.value)}
              optionType="button"
              options={LODGING_PLACE_OPTIONS}
            />
          </Field>
          {place === 'home' ? (
            <div style={{ fontSize: 12, color: 'var(--c-text-2)' }}>
              {construction
                ? 'העובד לן בביתו: דמי נסיעות לכל יום עבודה, ואין אש״ל.'
                : 'העובד לן בביתו: דמי נסיעות לכל יום עבודה.'}
              {hasPeriods && ' תקופות הלינה שהוזנו נשמרות, אבל אינן נכנסות לחישוב.'}
            </div>
          ) : (
          <>
          {place && place !== 'sites' && (
            <div style={{ fontSize: 12, color: 'var(--c-text-2)', marginBottom: 12 }}>
              {!construction
                ? 'בדירה: דמי נסיעות לכל יום עבודה. תקופות הלינה קובעות רק כל כמה זמן חזר הביתה.'
                : place === 'own_apartment'
                ? 'בדירה ששכר העובד: דמי נסיעות לכל יום עבודה, ואין אש״ל. תקופות הלינה קובעות רק כל כמה זמן חזר הביתה.'
                : 'בדירה שסיפקה הנתבעת: דמי נסיעות לכל יום עבודה, ואש״ל לפי תקופות הלינה.'}
            </div>
          )}
          {place === 'sites' && !hasPeriods && (
            <div role="alert" style={{ fontSize: 14, color: 'var(--c-danger)', marginBottom: 12 }}>
              בלי תקופות לינה, דמי הנסיעות מחושבים לכל יום עבודה. יש להזין את תקופות הלינה.
            </div>
          )}
          {construction && place !== 'own_apartment' && (
            <LodgingDemandFields formData={formData} updateNestedField={updateNestedField} />
          )}
          <Row justify="space-between" align="middle" style={{ marginBottom: 12 }}>
            <Col>
              <span style={{ fontWeight: 500 }}>תקופות לינה</span>
            </Col>
            <Col>
              <Button
                type="dashed"
                size="small"
                icon={<PlusOutlined />}
                onClick={addLodgingPeriod}
              >
                הוסף תקופת לינה
              </Button>
            </Col>
          </Row>
          {(formData.lodging_input?.periods || []).map((period, idx) => {
            const formatDate = (d: string | null) => d ? dayjs(d).format('DD.MM.YYYY') : '';
            const snapMenuItems = [
              ...formData.employment_periods.map((ep, n) => ({ ep, n })).filter(({ ep }) => ep.start && ep.end).map(({ ep, n }) => ({
                key: `ep_${ep.id}`,
                label: `תקופת העסקה ${n + 1} (${formatDate(ep.start)}–${formatDate(ep.end)})`,
                onClick: () => snapLodgingPeriod(idx, 'employment_period', ep.id, ep.start, ep.end),
              })),
              ...formData.work_patterns.map((wp, n) => ({ wp, n })).filter(({ wp }) => wp.start && wp.end).map(({ wp, n }) => ({
                key: `wp_${wp.id}`,
                label: `דפוס עבודה ${n + 1} (${formatDate(wp.start)}–${formatDate(wp.end)})`,
                onClick: () => snapLodgingPeriod(idx, 'work_pattern', wp.id, wp.start, wp.end),
              })),
            ];
            const byPattern = period.snap_to === 'work_pattern';
            const refIndex = (byPattern ? formData.work_patterns : formData.employment_periods).findIndex((x) => x.id === period.snap_ref_id);
            const pin = snapPin(attachedDates(period, formData), `${byPattern ? 'דפוס עבודה' : 'תקופת העסקה'} ${refIndex + 1}`);
            const snapMenu: MenuProps = {
              items: pin.attached
                ? [...snapMenuItems, { type: 'divider' }, { key: 'detach', label: 'בטל הצמדה', onClick: () => detachLodgingPeriod(idx) }]
                : snapMenuItems,
              selectedKeys: pin.attached ? [`${byPattern ? 'wp' : 'ep'}_${period.snap_ref_id}`] : [],
            };
            const rangeError = endBeforeStartError(period.start ?? undefined, period.end ?? undefined);
            const { totalNights, totalVisits } = computeLodgingTotals(period.visit_groups);
            const cw = period.pattern_type === 'weekly' ? (period.cycle_weeks ?? 1) : 1;
            const unitLabel = period.pattern_type === 'weekly'
              ? (cw > 1 ? `${cw} שבועות` : 'שבוע')
              : 'חודש';
            const maxNights = period.pattern_type === 'weekly' ? 7 * cw : 28;
            const isOverLimit = totalNights > maxNights;
            // Lodging periods must not overlap (the calculation rejects it)
            const overlaps = (formData.lodging_input?.periods || [])
              .map((other, j) => ({ other, j }))
              .filter(({ other, j }) => j !== idx && period.start && period.end && other.start && other.end
                && other.start <= period.end && other.end >= period.start);
            // Weekly lodging: no more nights per cycle than work days in a simple weekly pattern
            const patternDays = period.pattern_type === 'weekly' && period.start && period.end
              ? formData.work_patterns
                .filter(wp => (wp.pattern_type ?? 'weekly_simple') === 'weekly_simple' && wp.start && wp.end
                  && wp.start <= period.end! && wp.end >= period.start! && (wp.work_days?.length ?? 0) > 0)
                .map(wp => new Set(wp.work_days).size * cw)
              : [];
            const maxWorkNights = patternDays.length > 0 ? Math.min(...patternDays) : null;
            return (
              <div
                key={period.id}
                style={{
                  background: 'var(--c-surface)',
                  border: '1px solid var(--c-border)',
                  padding: 12,
                  borderRadius: 6,
                  marginBottom: 8,
                }}
              >
                <Row justify="space-between" align="middle" style={{ marginBottom: 8 }}>
                  <Col>
                    <span style={{ fontWeight: 500, color: 'var(--c-accent)' }}>
                      תקופת לינה {idx + 1}
                    </span>
                  </Col>
                  <Col>
                    <DeleteItemButton onDelete={() => removeLodgingPeriod(idx)} confirm={!!(period.start || period.end)} ariaLabel={`מחיקת תקופת לינה ${idx + 1}`} />
                  </Col>
                </Row>
                <Row gutter={8} align="middle" style={{ marginBottom: 8 }}>
                  <Col>
                    <Field label="תאריך התחלה" required style={{ marginBottom: 0 }}>
                      <DateInput
                        value={period.start || ''}
                        onChange={(v) => updateLodgingPeriod(idx, 'start', v || null)}
                      />
                    </Field>
                  </Col>
                  <Col>
                    <Field label="תאריך סיום" required style={{ marginBottom: 0 }} validateStatus={rangeError ? 'error' : undefined} help={rangeError}>
                      <DateInput
                        value={period.end || ''}
                        onChange={(v) => updateLodgingPeriod(idx, 'end', v || null)}
                      />
                    </Field>
                  </Col>
                  <Col>
                    <Field label=" " style={{ marginBottom: 0 }}>
                      <Tooltip title={pin.attached ? pin.tip : 'הצמדת התאריכים לתקופת העסקה או לדפוס עבודה.'}>
                        <Dropdown
                          menu={snapMenu}
                          trigger={['click']}
                          disabled={snapMenuItems.length === 0}
                        >
                          <Button {...pin.button} />
                        </Dropdown>
                      </Tooltip>
                    </Field>
                  </Col>
                </Row>
                {(!period.start || !period.end) && (
                  <div role="alert" style={{ color: 'var(--c-danger)', fontSize: 14, marginBottom: 8 }}>
                    {dateRangeError(period.start ?? undefined, period.end ?? undefined)}
                  </div>
                )}
                {overlaps.map(({ other, j }) => (
                  <div key={other.id} role="alert" style={{ color: 'var(--c-danger)', fontSize: 14, marginBottom: 8 }}>
                    חופפת לתקופת לינה {j + 1} ({formatDate(other.start)}–{formatDate(other.end)})
                  </div>
                ))}
                <Row gutter={16} align="middle" style={{ marginBottom: 8 }}>
                  <Col span={24}>
                    {(() => {
                      const isCyclicOverlap = lodgingOverlapsCyclicPattern(period);
                      return (
                        <Radio.Group
                          value={period.pattern_type}
                          onChange={(e) => {
                            const newType = e.target.value as LodgingPatternType;
                            // Block monthly selection for cyclic patterns
                            if (newType === 'monthly' && isCyclicOverlap) {
                              message.warning('בדפוס עבודה מחזורי אפשר להגדיר רק לינה שבועית.', 4);
                              return;
                            }
                            const currentPeriods = formData.lodging_input?.periods || [];
                            const updated = [...currentPeriods];
                            if (newType === 'none') {
                              updated[idx] = { ...updated[idx], pattern_type: newType, cycle_weeks: 1, visit_groups: [] };
                            } else if (period.visit_groups.length === 0) {
                              // Add default visit group when switching from none
                              const defaultGroup: VisitGroup = {
                                id: generateId(),
                                nights_per_visit: newType === 'weekly' ? 4 : 15,
                                count: 1,
                              };
                              updated[idx] = { ...updated[idx], pattern_type: newType, cycle_weeks: newType === 'weekly' ? (period.cycle_weeks ?? 1) : 1, visit_groups: [defaultGroup] };
                            } else {
                              // Reset cycle_weeks to 1 when switching to non-weekly
                              const newCycleWeeks = newType === 'weekly' ? (period.cycle_weeks ?? 1) : 1;
                              updated[idx] = { ...updated[idx], pattern_type: newType, cycle_weeks: newCycleWeeks };
                            }
                            updateField('lodging_input', { periods: updated });
                          }}
                        >
                          <Radio.Button value="weekly">שבועי</Radio.Button>
                          {!isCyclicOverlap && <Radio.Button value="monthly">חודשי</Radio.Button>}
                          <Radio.Button value="none">ללא לינה</Radio.Button>
                        </Radio.Group>
                      );
                    })()}
                  </Col>
                </Row>
                {period.pattern_type === 'weekly' && (
                  <Row gutter={8} align="middle" style={{ marginBottom: 8 }}>
                    <Col>
                      <Field label="שבועות במחזור" style={{ marginBottom: 0 }}>
                        <InputNumber
                          min={1}
                          max={8}
                          value={period.cycle_weeks ?? 1}
                          onChange={(v) => {
                            const newCycleWeeks = v ?? 1;
                            const oldCycleWeeks = period.cycle_weeks ?? 1;
                            if (newCycleWeeks === oldCycleWeeks) return;

                            // Scale nights_per_visit proportionally for all visit groups
                            const scale = newCycleWeeks / oldCycleWeeks;
                            const scaledVisitGroups = period.visit_groups.map(vg => ({
                              ...vg,
                              nights_per_visit: Math.max(1, Math.round(vg.nights_per_visit * scale)),
                            }));

                            const currentPeriods = formData.lodging_input?.periods || [];
                            const updated = [...currentPeriods];
                            updated[idx] = {
                              ...updated[idx],
                              cycle_weeks: newCycleWeeks,
                              visit_groups: scaledVisitGroups,
                            };
                            updateField('lodging_input', { periods: updated });
                          }}
                          style={{ width: 80 }}
                        />
                      </Field>
                    </Col>
                    <Col style={{ paddingTop: 22, color: 'var(--c-text-2)', fontSize: 12 }}>
                      {(period.cycle_weeks ?? 1) === 1
                        ? 'דפוס רגיל: הנסיעות מחושבות לכל שבוע בנפרד.'
                        : `דפוס ${period.cycle_weeks} שבועות עבודה רצופים: לילות הלינה נספרים למחזור כולו.`
                      }
                    </Col>
                  </Row>
                )}
                {period.pattern_type !== 'none' && (
                  <>
                    {/* Visit Groups */}
                    {period.visit_groups.map((vg, vgIdx) => {
                      // Calculate nights from other groups (excluding current)
                      const otherGroupsNights = period.visit_groups
                        .filter((_, i) => i !== vgIdx)
                        .reduce((sum, g) => sum + g.nights_per_visit * g.count, 0);
                      const availableNights = maxNights - otherGroupsNights;

                      return (
                        <Row key={vg.id} gutter={8} align="middle" style={{ marginBottom: 8 }}>
                          <Col>
                            <Space size={4}>
                              <InputNumber
                                aria-label={`תקופת לינה ${idx + 1}, רצף ${vgIdx + 1}: לילות לרצף`}
                                value={vg.nights_per_visit}
                                onChange={(v) => {
                                  const newNights = v ?? 1;
                                  // Limit so total doesn't exceed max
                                  const maxAllowed = Math.floor(availableNights / vg.count);
                                  const limitedNights = Math.min(Math.max(1, newNights), Math.max(1, maxAllowed));
                                  updateVisitGroup(idx, vgIdx, 'nights_per_visit', limitedNights);
                                }}
                                min={1}
                                max={Math.max(1, Math.floor(availableNights / vg.count))}
                                style={{ width: 50 }}
                              />
                              <span style={{ fontSize: 12 }}>לילות לרצף</span>
                            </Space>
                          </Col>
                          <Col style={{ padding: '0 4px' }}>×</Col>
                          <Col>
                            <Space size={4}>
                              <InputNumber
                                aria-label={`תקופת לינה ${idx + 1}, רצף ${vgIdx + 1}: מספר הרצפים ל${unitLabel}`}
                                value={vg.count}
                                onChange={(v) => {
                                  const newCount = v ?? 1;
                                  // Limit so total doesn't exceed max
                                  const maxAllowed = Math.floor(availableNights / vg.nights_per_visit);
                                  const limitedCount = Math.min(Math.max(1, newCount), Math.max(1, maxAllowed));
                                  updateVisitGroup(idx, vgIdx, 'count', limitedCount);
                                }}
                                min={1}
                                max={Math.max(1, Math.floor(availableNights / vg.nights_per_visit))}
                                style={{ width: 50 }}
                              />
                              <span style={{ fontSize: 12 }}>רצפים ל{unitLabel}</span>
                            </Space>
                          </Col>
                          <Col>
                            <Button
                              type="text"
                              danger
                              size="small"
                              icon={<DeleteOutlined />}
                              aria-label={`מחיקת רצף ${vgIdx + 1} בתקופת לינה ${idx + 1}`}
                              onClick={() => removeVisitGroup(idx, vgIdx)}
                              disabled={period.visit_groups.length <= 1}
                            />
                          </Col>
                        </Row>
                      );
                    })}
                    <Row style={{ marginBottom: 8 }}>
                      <Col>
                        <Button
                          type="dashed"
                          size="small"
                          icon={<PlusOutlined />}
                          onClick={() => addVisitGroup(idx)}
                          disabled={totalNights >= maxNights}
                        >
                          הוסף רצף לינות
                        </Button>
                      </Col>
                    </Row>
                    <div style={{ fontSize: 12, color: isOverLimit ? 'var(--c-danger)' : 'var(--c-text-2)' }}>
                      סה״כ: {countText(totalNights, 'לילה אחד', 'לילות')}, {countText(totalVisits, 'רצף אחד', 'רצפים')} ל{unitLabel}
                      {isOverLimit && ` (מקסימום ${maxNights} לילות ל${unitLabel})`}
                    </div>
                    {maxWorkNights !== null && totalNights > maxWorkNights && (
                      <div role="alert" style={{ fontSize: 14, color: 'var(--c-danger)', marginTop: 4 }}>
                        יש יותר לילות מימי העבודה בדפוס ({maxWorkNights} ל{unitLabel}).
                      </div>
                    )}
                    {(place === 'sites' || place === undefined) && (
                      <div style={{ fontSize: 12, color: 'var(--c-text-2)', marginTop: 4 }}>
                        ימי נסיעה = ימי עבודה + {totalVisits} − {totalNights}
                      </div>
                    )}
                  </>
                )}
              </div>
            );
          })}
          {(formData.lodging_input?.periods || []).length === 0 && (
            <div style={{ fontSize: 12, color: 'var(--c-text-2)', textAlign: 'center', padding: 8 }}>
              עדיין לא הוגדרו תקופות לינה. כדי להוסיף, לוחצים "הוסף תקופת לינה".
            </div>
          )}
          </>
          )}
        </div>
      </Col>
    </Row>
  );
}
