import { useState } from 'react';
import { Form, InputNumber, Button, Select, Radio, Collapse, Space, Row, Col, Switch } from 'antd';
import { PlusOutlined, DeleteOutlined } from '@ant-design/icons';
import LodgingSection from './LodgingSection';
import type { EditorSectionProps } from '../types';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import { SENIORITY_BONUS_INDUSTRIES, industryAllowances } from '../seniorityBonus';

export type RightsTogglesSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateField'
  | 'addLodgingPeriod'
  | 'updateLodgingPeriod'
  | 'removeLodgingPeriod'
  | 'snapLodgingPeriod'
  | 'addVisitGroup'
  | 'updateVisitGroup'
  | 'removeVisitGroup'
  | 'computeLodgingTotals'
  | 'lodgingOverlapsCyclicPattern'
  | 'addTrainingFundTier'
  | 'updateTrainingFundTier'
  | 'removeTrainingFundTier'
  | 'getTrainingFundTierErrors'
  | 'updateRightToggle'
>;

const SIMPLE_RIGHTS: { right: string; label: string }[] = [
  { right: 'overtime', label: 'שעות נוספות' },
  { right: 'holidays', label: 'חגים' },
  { right: 'severance', label: 'פיצויי פיטורין' },
  { right: 'recreation', label: 'הבראה' },
  { right: 'vacation', label: 'חופשה' },
  { right: 'pension', label: 'פנסיה' },
];

export default function RightsTogglesSection({
  formData,
  updateField,
  addLodgingPeriod,
  updateLodgingPeriod,
  removeLodgingPeriod,
  snapLodgingPeriod,
  addVisitGroup,
  updateVisitGroup,
  removeVisitGroup,
  computeLodgingTotals,
  lodgingOverlapsCyclicPattern,
  addTrainingFundTier,
  updateTrainingFundTier,
  removeTrainingFundTier,
  getTrainingFundTierErrors,
  updateRightToggle,
}: RightsTogglesSectionProps) {
  const tfEnabled = formData.right_toggles.training_fund?.enabled !== false;
  // Drawer state is ours so that switching the right on opens it at once
  // (also open from the start while the general industry still lacks the required tiers)
  const [tfOpen, setTfOpen] = useState(
    () => tfEnabled && formData.industry === 'general' && (formData.training_fund_tiers ?? []).length === 0,
  );
  return (
    <>
    {/* Simple rights switches: one even grid (wraps to equal columns at large zoom) */}
    <div className="rights-toggle-grid">
      {[...SIMPLE_RIGHTS,
        ...(SENIORITY_BONUS_INDUSTRIES.includes(formData.industry) ? [{ right: 'seniority_bonus', label: 'תוספת ותק' }] : []),
        ...industryAllowances(formData.industry),
      ].map(({ right, label }) => (
        <label key={right} className="rights-toggle">
          <Switch
            checked={formData.right_toggles[right]?.enabled !== false}
            onChange={(checked) => updateRightToggle(right, 'enabled', checked)}
          />
          <span style={{ fontWeight: 500 }}>{label}</span>
        </label>
      ))}
    </div>
    {industryAllowances(formData.industry).some(a => a.right === 'family_allowance')
      && formData.right_toggles.family_allowance?.enabled !== false && (
      <Form.Item
        label={<HelpLabel text="בן/בת זוג" help={fieldHelp.familySpouse} />}
        style={{ marginTop: 12, marginBottom: 0 }}
      >
        <Radio.Group
          value={(formData.right_specific_inputs?.family_allowance?.spouse_status as string | undefined) ?? 'none'}
          onChange={(e) => updateField('right_specific_inputs', {
            ...formData.right_specific_inputs,
            family_allowance: { spouse_status: e.target.value === 'none' ? null : e.target.value },
          })}
        >
          <Radio.Button value="none">אין</Radio.Button>
          <Radio.Button value="not_working">לא עובד/ת</Radio.Button>
          <Radio.Button value="working">עובד/ת</Radio.Button>
        </Radio.Group>
        {formData.industry === 'halls'
          && formData.right_specific_inputs?.family_allowance?.spouse_status === 'working' && (
          <div style={{ marginTop: 6, color: 'var(--c-text-2)' }}>
            באולמות וגני אירועים תוספת המשפחה משולמת רק כשבן/בת הזוג לא עובד/ת, ולכן היא לא תיתבע.
          </div>
        )}
      </Form.Item>
    )}
    {/* Row 3: Training fund Collapse with toggle in header */}
    <Row gutter={24} style={{ marginTop: 16 }}>
      <Col span={24}>
        <Collapse
          collapsible={tfEnabled ? 'header' : 'disabled'}
          activeKey={tfEnabled && tfOpen ? ['training_fund_tiers'] : []}
          onChange={(keys) => setTfOpen((Array.isArray(keys) ? keys : [keys]).includes('training_fund_tiers'))}
          items={[
            {
              key: 'training_fund_tiers',
              label: (
                <Space>
                  {/* The switch turns the right on/off; a click on the title opens/closes the panel */}
                  <span onClick={(e) => e.stopPropagation()}>
                    <Switch
                      checked={tfEnabled}
                      onChange={(checked) => {
                        updateRightToggle('training_fund', 'enabled', checked);
                        setTfOpen(checked);
                      }}
                    />
                  </span>
                  <span style={{ fontWeight: 500 }}>קרן השתלמות</span>
                  {formData.right_toggles.training_fund?.enabled !== false && (
                    <span style={{ color: 'var(--c-text-2)', marginRight: 8 }}>
                      ({(formData.training_fund_tiers || []).length > 0
                        ? `${(formData.training_fund_tiers || []).length} מדרגות`
                        : formData.industry === 'general'
                          ? '0'
                          : 'ברירת מחדל ענפית'})
                    </span>
                  )}
                </Space>
              ),
              children: (
              <div>
                  {formData.industry === 'construction' && (
                    <label className="rights-toggle" style={{ marginBottom: 12 }}>
                      <Switch
                        checked={!!formData.is_construction_foreman}
                        onChange={(checked) => updateField('is_construction_foreman', checked)}
                      />
                      <HelpLabel text="מנהל עבודה מוסמך" help={fieldHelp.constructionForeman} />
                    </label>
                  )}
                  <div style={{ marginBottom: 12, fontSize: 12, color: 'var(--c-text-2)' }}>
                    מדרגות של חוזה אישי גוברות על השיעור הענפי בטווח הוותק שלהן.
                    ותק שאין לו מדרגה חוזר לשיעור הענפי.
                  </div>
                  {(formData.training_fund_tiers || []).map((tier, index) => (
                    <Row gutter={16} align="middle" key={index} style={{ marginBottom: 8 }} className="fields-row fields-row-4">
                      <Col span={5} className="fc-main">
                        <Form.Item label="סוג ותק" style={{ marginBottom: 0 }}>
                          <Select
                            value={tier.seniority_type}
                            onChange={(v) => updateTrainingFundTier(index, 'seniority_type', v)}
                            style={{ width: '100%' }}
                          >
                            <Select.Option value="industry">ותק ענפי</Select.Option>
                            <Select.Option value="employer">ותק אצל מעסיק</Select.Option>
                          </Select>
                        </Form.Item>
                      </Col>
                      <Col span={5} className="fc-main">
                        <Form.Item label="מ-ותק (חודשים)" style={{ marginBottom: 0 }}>
                          <InputNumber
                            value={tier.from_months}
                            onChange={(v) => updateTrainingFundTier(index, 'from_months', v ?? 0)}
                            min={0}
                            style={{ width: '100%' }}
                          />
                        </Form.Item>
                      </Col>
                      <Col span={5} className="fc-main">
                        <Form.Item label="עד ותק (חודשים)" style={{ marginBottom: 0 }}>
                          <Space.Compact style={{ width: '100%' }}>
                            <div
                              style={{ width: 'calc(100% - 32px)', cursor: tier.to_months === null ? 'pointer' : 'default' }}
                              onClick={() => tier.to_months === null && updateTrainingFundTier(index, 'to_months', 0)}
                            >
                              <InputNumber
                                value={tier.to_months === null ? undefined : tier.to_months}
                                onChange={(v) => updateTrainingFundTier(index, 'to_months', v ?? 0)}
                                min={0}
                                disabled={tier.to_months === null}
                                placeholder={tier.to_months === null ? '∞' : undefined}
                                style={{ width: '100%', pointerEvents: tier.to_months === null ? 'none' : 'auto' }}
                              />
                            </div>
                            <Button
                              type={tier.to_months === null ? 'primary' : 'default'}
                              onClick={() => updateTrainingFundTier(index, 'to_months', tier.to_months === null ? 0 : null)}
                              style={{ fontWeight: 'bold' }}
                            >
                              ∞
                            </Button>
                          </Space.Compact>
                        </Form.Item>
                      </Col>
                      <Col span={5} className="fc-main">
                        <Form.Item label="אחוז הפרשה" style={{ marginBottom: 0 }}>
                          <InputNumber
                            value={parseFloat(tier.employer_rate) * 100 || undefined}
                            onChange={(v) => updateTrainingFundTier(index, 'employer_rate', String((v || 0) / 100))}
                            min={0}
                            max={100}
                            step={0.5}
                            addonAfter="%"
                            style={{ width: '100%' }}
                          />
                        </Form.Item>
                      </Col>
                      <Col span={2} className="field-aside fc-tool">
                        <Button danger icon={<DeleteOutlined />} onClick={() => removeTrainingFundTier(index)} />
                      </Col>
                    </Row>
                  ))}
                  <Button type="dashed" onClick={addTrainingFundTier} icon={<PlusOutlined />} block>
                    הוסף מדרגה
                  </Button>
                  {getTrainingFundTierErrors().length > 0 && (
                    <div style={{ marginTop: 12, padding: 8, background: 'var(--c-danger-bg)', borderRadius: 4, border: '1px solid #ff4d4f' }}>
                      {getTrainingFundTierErrors().map((error, i) => (
                        <div key={i} style={{ color: 'var(--c-danger)', fontSize: 12 }}>⚠ {error}</div>
                      ))}
                    </div>
                  )}
                </div>
              ),
              },
            ]}
          />
      </Col>
    </Row>
    {/* Decorative divider before travel section */}
    <div style={{
      borderBottom: '1px solid rgba(154, 123, 47, 0.3)',
      margin: '24px 0 8px 0',
    }} />
    {/* Row 4: Travel Collapse */}
    <Row gutter={24} style={{ marginTop: 16 }}>
      <Col span={24}>
        <Collapse
          collapsible={formData.right_toggles.travel?.enabled !== false ? 'header' : 'disabled'}
          activeKey={formData.right_toggles.travel?.enabled !== false ? undefined : []}
          items={[
            {
              key: 'travel_settings',
              label: (
                <Space>
                  {/* The switch turns the right on/off; a click on the title opens/closes the panel */}
                  <span onClick={(e) => e.stopPropagation()}>
                    <Switch
                      checked={formData.right_toggles.travel?.enabled !== false}
                      onChange={(checked) => updateRightToggle('travel', 'enabled', checked)}
                    />
                  </span>
                  <span style={{ fontWeight: 500 }}>דמי נסיעות</span>
                </Space>
              ),
              children: (
                <div>
                  {formData.industry !== 'construction' ? (
                    <>
                      {['wood', 'agriculture', 'gardening'].includes(formData.industry) && (
                        <Form.Item
                          label={<HelpLabel text="מחיר נסיעה יומי" help={fieldHelp.travelDailyFare} />}
                          style={{ marginBottom: 8 }}
                        >
                          <InputNumber
                            min={0}
                            step={0.5}
                            value={formData.travel_daily_fare ?? null}
                            onChange={(v) => updateField('travel_daily_fare', v ?? null)}
                            addonAfter="₪"
                            placeholder="לפי התעריף הכללי"
                            style={{ width: 200 }}
                          />
                        </Form.Item>
                      )}
                      <div style={{ fontSize: 12, color: 'var(--c-text-2)' }}>
                        דמי הנסיעות מחושבים לפי ימי העבודה כפול התעריף היומי.
                      </div>
                    </>
                  ) : (
                    <>
                      <Row gutter={16} style={{ marginBottom: 16 }}>
                        <Col span={24}>
                          <Form.Item label="מרחק מהבית לאתר" style={{ marginBottom: 8 }}>
                            <Radio.Group
                              value={formData.travel_distance_km !== null && formData.travel_distance_km !== undefined && formData.travel_distance_km >= 40 ? 'above' : 'below'}
                              onChange={(e) => updateField('travel_distance_km', e.target.value === 'above' ? 40 : 0)}
                            >
                              <Radio.Button value="below">מתחת 40 ק״מ</Radio.Button>
                              <Radio.Button value="above">40 ק״מ ומעלה</Radio.Button>
                            </Radio.Group>
                          </Form.Item>
                        </Col>
                      </Row>
                      <div style={{ fontSize: 11, color: 'var(--c-text-2)', marginTop: 8 }}>
                        נוסחה: ימי נסיעה = ימי עבודה + רצפים − לילות
                      </div>
                    </>
                  )}
                </div>
              ),
            },
          ]}
        />
      </Col>
    </Row>
    {/* Row 4.5: Meal Allowance toggle (construction only) */}
    {formData.industry === 'construction' && (
      <Row gutter={24} style={{ marginTop: 16 }}>
        <Col span={24}>
          <div style={{
            background: 'rgba(154, 123, 47, 0.05)',
            padding: '12px 16px',
            borderRadius: 8,
            border: '1px solid rgba(154, 123, 47, 0.2)',
          }}>
            <Space>
              <Switch
                checked={formData.right_toggles.meal_allowance?.enabled !== false}
                onChange={(checked) => updateRightToggle('meal_allowance', 'enabled', checked)}
              />
              <span style={{ fontWeight: 500 }}>אש״ל (לינה באתר)</span>
            </Space>
            {formData.right_toggles.meal_allowance?.enabled !== false && (
              <div style={{ fontSize: 12, color: 'var(--c-text-2)', marginTop: 8 }}>
                אש״ל מחושב לפי הלילות שהעובד לן באתר. את תקופות הלינה מגדירים כאן למטה.
              </div>
            )}
          </div>
        </Col>
      </Row>
    )}
    {/* Row 4.6: Lodging section (construction only) */}
    {formData.industry === 'construction' && (
      <LodgingSection
        formData={formData}
        updateField={updateField}
        addLodgingPeriod={addLodgingPeriod}
        updateLodgingPeriod={updateLodgingPeriod}
        removeLodgingPeriod={removeLodgingPeriod}
        snapLodgingPeriod={snapLodgingPeriod}
        addVisitGroup={addVisitGroup}
        updateVisitGroup={updateVisitGroup}
        removeVisitGroup={removeVisitGroup}
        computeLodgingTotals={computeLodgingTotals}
        lodgingOverlapsCyclicPattern={lodgingOverlapsCyclicPattern}
      />
    )}
    </>
  );
}
