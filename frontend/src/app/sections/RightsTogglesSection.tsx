import { Form, InputNumber, Button, Select, Radio, Collapse, Space, Row, Col, Switch } from 'antd';
import { PlusOutlined, DeleteOutlined } from '@ant-design/icons';
import LodgingSection from './LodgingSection';
import type { EditorSectionProps } from '../types';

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
  return (
    <>
    {/* Row 1: 4 toggles */}
    <Row gutter={24} style={{ marginBottom: 16 }} className="wrap-row">
      <Col span={6}>
        <Space>
          <Switch
            checked={formData.right_toggles.overtime?.enabled !== false}
            onChange={(checked) => updateRightToggle('overtime', 'enabled', checked)}
          />
          <span style={{ fontWeight: 500 }}>שעות נוספות</span>
        </Space>
      </Col>
      <Col span={6}>
        <Space>
          <Switch
            checked={formData.right_toggles.holidays?.enabled !== false}
            onChange={(checked) => updateRightToggle('holidays', 'enabled', checked)}
          />
          <span style={{ fontWeight: 500 }}>חגים</span>
        </Space>
      </Col>
      <Col span={6}>
        <Space>
          <Switch
            checked={formData.right_toggles.severance?.enabled !== false}
            onChange={(checked) => updateRightToggle('severance', 'enabled', checked)}
          />
          <span style={{ fontWeight: 500 }}>פיצויי פיטורין</span>
        </Space>
      </Col>
      <Col span={6}>
        <Space>
          <Switch
            checked={formData.right_toggles.recreation?.enabled !== false}
            onChange={(checked) => updateRightToggle('recreation', 'enabled', checked)}
          />
          <span style={{ fontWeight: 500 }}>הבראה</span>
        </Space>
      </Col>
    </Row>
    {/* Row 2: 2 toggles */}
    <Row gutter={24} style={{ marginBottom: 16 }} className="wrap-row">
      <Col span={6}>
        <Space>
          <Switch
            checked={formData.right_toggles.vacation?.enabled !== false}
            onChange={(checked) => updateRightToggle('vacation', 'enabled', checked)}
          />
          <span style={{ fontWeight: 500 }}>חופשה</span>
        </Space>
      </Col>
      <Col span={6}>
        <Space>
          <Switch
            checked={formData.right_toggles.pension?.enabled !== false}
            onChange={(checked) => updateRightToggle('pension', 'enabled', checked)}
          />
          <span style={{ fontWeight: 500 }}>פנסיה</span>
        </Space>
      </Col>
    </Row>
    {/* Row 3: Training fund Collapse with toggle in header */}
    <Row gutter={24} style={{ marginTop: 16 }}>
      <Col span={24}>
        <Collapse
          collapsible={formData.right_toggles.training_fund?.enabled !== false ? 'header' : 'disabled'}
          activeKey={formData.right_toggles.training_fund?.enabled !== false ? undefined : []}
          items={[
            {
              key: 'training_fund_tiers',
              label: (
                <Space>
                  {/* The switch turns the right on/off; a click on the title opens/closes the panel */}
                  <span onClick={(e) => e.stopPropagation()}>
                    <Switch
                      checked={formData.right_toggles.training_fund?.enabled !== false}
                      onChange={(checked) => updateRightToggle('training_fund', 'enabled', checked)}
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
                  <div style={{ marginBottom: 12, fontSize: 12, color: 'var(--c-text-2)' }}>
                    מדרגות חוזה אישי עוקפות את ברירת המחדל הענפית לפי טווח ותק.
                    ותק שאינו מכוסה על ידי מדרגה חוזר לברירת מחדל.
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
                  {formData.right_toggles.travel?.enabled !== false && formData.industry === 'construction' && (
                    <span style={{ color: 'var(--c-text-2)', marginRight: 8 }}>
                      ({formData.travel_distance_km !== null && formData.travel_distance_km !== undefined && formData.travel_distance_km >= 40 ? '33.9' : '22.6'} ₪/יום)
                    </span>
                  )}
                </Space>
              ),
              children: (
                <div>
                  {formData.industry !== 'construction' ? (
                    <div style={{ fontSize: 12, color: 'var(--c-text-2)' }}>
                      מחושב לפי ימי עבודה × תעריף יומי (22.6 ₪)
                    </div>
                  ) : (
                    <>
                      <Row gutter={16} style={{ marginBottom: 16 }}>
                        <Col span={24}>
                          <Form.Item label="מרחק מהבית לאתר" style={{ marginBottom: 8 }}>
                            <Radio.Group
                              value={formData.travel_distance_km !== null && formData.travel_distance_km !== undefined && formData.travel_distance_km >= 40 ? 'above' : 'below'}
                              onChange={(e) => updateField('travel_distance_km', e.target.value === 'above' ? 40 : 0)}
                            >
                              <Radio.Button value="below">מתחת 40 ק״מ (22.6 ₪/יום)</Radio.Button>
                              <Radio.Button value="above">40 ק״מ ומעלה (33.9 ₪/יום)</Radio.Button>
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
              {formData.right_toggles.meal_allowance?.enabled !== false && (
                <span style={{ color: 'var(--c-text-2)', marginRight: 8 }}>
                  (143.5 ₪/לילה)
                </span>
              )}
            </Space>
            {formData.right_toggles.meal_allowance?.enabled !== false && (
              <div style={{ fontSize: 12, color: 'var(--c-text-2)', marginTop: 8 }}>
                אש״ל מחושב על פי לילות לינה באתר. הגדר תקופות לינה בסעיף להלן.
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
