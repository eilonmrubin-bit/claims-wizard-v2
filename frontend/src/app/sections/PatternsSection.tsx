import { useState } from 'react';
import { InputNumber, Button, Select, TimePicker, Radio, Card, Divider, Row, Col, Tooltip, Popover } from 'antd';
import Field from '../../components/Field';
import { PlusOutlined, PushpinOutlined, SnippetsOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { BREAK_LAW_NOTE } from '../constants';
import type { EditorSectionProps } from '../types';
import DateInput from '../../components/DateInput';
import { endBeforeStartError } from '../formValidation';
import { weekUsesDefaults } from '../helpers';
import { DeleteItemButton } from './listItemControls';
import { PatternMenuArea, PatternMenuButton } from './PatternMenu';
import { patternMenu } from './patternMenuItems';
import { WorkBreakButton, WorkBreakDialog } from './WorkBreakDialog';
import { usePatternClip } from '../patternClipboard';
import { useClickGuard } from '../useClickGuard';
import { HelpLabel } from '../../components/Help';
import PatternTypePicker from '../../components/PatternTypePicker';
import WeekPanel from '../../components/WeekPanel';
import { fieldHelp } from '../../helpTexts';
import type { CountPeriod, NightPlacement, ShiftInputMode } from '../../types';

export type PatternsSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateField'
  | 'copiedWeek'
  | 'addWorkPattern'
  | 'updateWorkPattern'
  | 'removeWorkPattern'
  | 'copyPattern'
  | 'pastePattern'
  | 'replacePattern'
  | 'applyWorkBreak'
  | 'updateDayType'
  | 'updateNightPlacement'
  | 'updateLevelCInputMode'
  | 'switchPatternType'
  | 'updateCycleWeek'
  | 'updateWeekRepeats'
  | 'removeCycleWeek'
  | 'copyWeek'
  | 'pasteWeek'
  | 'addCycleWeek'
  | 'snapWorkPatternToMultiple'
  | 'snapWorkPatternToAll'
  | 'renderSnapContent'
>;

export default function PatternsSection({
  formData,
  updateField,
  copiedWeek,
  addWorkPattern,
  updateWorkPattern,
  removeWorkPattern,
  copyPattern,
  pastePattern,
  replacePattern,
  applyWorkBreak,
  updateDayType,
  updateNightPlacement,
  updateLevelCInputMode,
  switchPatternType,
  updateCycleWeek,
  updateWeekRepeats,
  removeCycleWeek,
  copyWeek,
  pasteWeek,
  addCycleWeek,
  snapWorkPatternToMultiple,
  snapWorkPatternToAll,
  renderSnapContent,
}: PatternsSectionProps) {
  const addGuarded = useClickGuard(addWorkPattern);
  const addWeekGuarded = useClickGuard(addCycleWeek);
  const canPaste = usePatternClip() !== null;
  const [breakOpen, setBreakOpen] = useState(false);
  return (
    <div>
      {formData.work_patterns.map((pattern, pIndex) => {
        const rangeError = endBeforeStartError(pattern.start, pattern.end);
        const hasData = !!(pattern.start || pattern.end || pattern.work_days?.length || pattern.level_b || pattern.level_c);
        const menu = patternMenu({
          number: pIndex + 1,
          hasData,
          canPaste,
          onCopy: () => copyPattern(pIndex),
          onPaste: () => pastePattern(pIndex),
          onReplace: () => replacePattern(pIndex),
          onAddBreak: () => setBreakOpen(true),
          onDelete: () => removeWorkPattern(pIndex),
        });
        return (
        <PatternMenuArea key={pattern.id} menu={menu}>
        <Card
          title={`דפוס עבודה ${pIndex + 1}`}
          extra={
            <>
              <PatternMenuButton menu={menu} number={pIndex + 1} />
              <DeleteItemButton
                onDelete={() => removeWorkPattern(pIndex)}
                confirm={hasData}
                ariaLabel={`מחיקת דפוס ${pIndex + 1}`}
              />
            </>
          }
          style={{ marginBottom: 16 }}
        >
          <Row gutter={16}>
            <Col span={11}>
              <Field label="תאריך התחלה" required>
                <DateInput
                  value={pattern.start}
                  onChange={(v) => updateWorkPattern(pIndex, 'start', v)}
                  style={{ width: '100%' }}
                />
              </Field>
            </Col>
            <Col span={11}>
              <Field label="תאריך סיום" required validateStatus={rangeError ? 'error' : undefined} help={rangeError}>
                <DateInput
                  value={pattern.end}
                  onChange={(v) => updateWorkPattern(pIndex, 'end', v)}
                  style={{ width: '100%' }}
                />
              </Field>
            </Col>
            <Col span={2} className="field-aside">
              <Popover
                content={renderSnapContent(
                  pattern.id,
                  (indices) => snapWorkPatternToMultiple(pIndex, indices),
                  () => snapWorkPatternToAll(pIndex)
                )}
                trigger="click"
                placement="bottomRight"
              >
                <Tooltip title="לחיצה מעתיקה לכאן את התאריכים של תקופת העסקה אחת או יותר.">
                  <Button
                    type="default"
                    size="small"
                    icon={<PushpinOutlined />} aria-label="העתקת תאריכים מתקופת העסקה"
                  />
                </Tooltip>
              </Popover>
            </Col>
          </Row>

          <Field group label="סוג דפוס">
            <PatternTypePicker
              value={pattern.pattern_type || 'weekly_simple'}
              onChange={(v) => switchPatternType(pIndex, v)}
            />
          </Field>

          {/* Level C (Statistical) Form */}
          {pattern.pattern_type === 'statistical' && pattern.level_c && (
            <>
              {/* Input mode selector */}
              <Field label={<HelpLabel text="אופן הזנה" help={fieldHelp.inputMode} />} style={{ marginBottom: 8 }}>
                <Radio.Group
                  value={pattern.level_c.input_mode || 'duration'}
                  onChange={(e) => updateLevelCInputMode(pIndex, e.target.value as ShiftInputMode)}
                  size="small"
                >
                  <Radio value="time_range">טווח (שעה-שעה)</Radio>
                  <Radio value="duration">אורך (שעות)</Radio>
                </Radio.Group>
              </Field>

              <Divider>סוגי משמרות</Divider>
              {pattern.level_c.day_types.map((dayType, dtIndex) => {
                const labels: Record<string, string> = {
                  regular: 'יום רגיל',
                  eve_of_rest: 'ערב מנוחה',
                  rest_day: 'יום מנוחה',
                  night: 'לילה',
                };
                const levelCMode = pattern.level_c?.input_mode || 'duration';
                return (
                  <Row key={dayType.type_id} gutter={8} align="middle" style={{ marginBottom: 8 }}>
                    <Col span={3}>
                      <span style={{ color: 'var(--c-text-2)' }}>{labels[dayType.type_id]}</span>
                    </Col>
                    <Col span={3}>
                      <InputNumber
                        aria-label={`${labels[dayType.type_id]}: ימים`}
                            value={dayType.count}
                        onChange={(v) => updateDayType(pIndex, dtIndex, 'count', v || 0)}
                        min={0}
                        max={dayType.count_period === 'weekly' ? 7 : 31}
                        precision={1}
                        step={0.5}
                        style={{ width: '100%' }}
                        addonAfter="ימים"
                      />
                    </Col>
                    <Col span={3}>
                      <Select
                        aria-label={`${labels[dayType.type_id]}: לשבוע או לחודש`}
                            value={dayType.count_period}
                        onChange={(v) => updateDayType(pIndex, dtIndex, 'count_period', v as CountPeriod)}
                        style={{ width: '100%' }}
                        size="small"
                      >
                        <Select.Option value="weekly">לשבוע</Select.Option>
                        <Select.Option value="monthly">לחודש</Select.Option>
                      </Select>
                    </Col>
                    {levelCMode === 'duration' ? (
                      <Col span={4}>
                        <InputNumber
                          aria-label={`${labels[dayType.type_id]}: שעות ביום`}
                            value={dayType.hours}
                          onChange={(v) => updateDayType(pIndex, dtIndex, 'hours', v || 0)}
                          min={0}
                          max={dayType.type_id === 'night' ? 12 : 14}
                          step={0.5}
                          style={{ width: '100%' }}
                          addonAfter="שעות"
                        />
                      </Col>
                    ) : (
                      <>
                        <Col span={3}>
                          <TimePicker
                            aria-label={`${labels[dayType.type_id]}: שעת התחלה`}
                            value={dayType.shift_start ? dayjs(dayType.shift_start, 'HH:mm:ss') : null}
                            onChange={(d) => updateDayType(pIndex, dtIndex, 'shift_start', d ? d.format('HH:mm:ss') : '')}
                            format="HH:mm"
                            size="small"
                            style={{ width: '100%' }}
                            placeholder="התחלה"
                          />
                        </Col>
                        <Col span={1} style={{ textAlign: 'center' }}>-</Col>
                        <Col span={3}>
                          <TimePicker
                            aria-label={`${labels[dayType.type_id]}: שעת סיום`}
                            value={dayType.shift_end ? dayjs(dayType.shift_end, 'HH:mm:ss') : null}
                            onChange={(d) => updateDayType(pIndex, dtIndex, 'shift_end', d ? d.format('HH:mm:ss') : '')}
                            format="HH:mm"
                            size="small"
                            style={{ width: '100%' }}
                            placeholder="סיום"
                          />
                        </Col>
                      </>
                    )}
                    <Col span={5}>
                      <Tooltip title={BREAK_LAW_NOTE}>
                      <InputNumber
                        aria-label={`${labels[dayType.type_id]}: הפסקה בדקות`}
                            value={dayType.break_minutes}
                        onChange={(v) => updateDayType(pIndex, dtIndex, 'break_minutes', v || 0)}
                        min={0}
                        max={180}
                        precision={0}
                        size="small"
                        style={{ width: '100%', minWidth: 120 }}
                        addonBefore="הפסקה"
                        addonAfter="דק'"
                      />
                      </Tooltip>
                    </Col>
                  </Row>
                );
              })}

              {/* Night placement - only show if night count > 0 */}
              {(pattern.level_c?.day_types.find(dt => dt.type_id === 'night')?.count ?? 0) > 0 && (
                <Field label={<HelpLabel text="שיבוץ לילות" help={fieldHelp.nightPlacement} />} style={{ marginTop: 16 }}>
                  <Radio.Group
                    value={pattern.level_c.night_placement}
                    onChange={(e) => updateNightPlacement(pIndex, e.target.value as NightPlacement)}
                  >
                    <Radio value="employer_favor">לטובת מעביד</Radio>
                    <Radio value="employee_favor">לטובת עובד</Radio>
                    <Radio value="average">ממוצע</Radio>
                  </Radio.Group>
                </Field>
              )}
            </>
          )}

          {/* Level A (Weekly Simple) Form - WeekPanel */}
          {(pattern.pattern_type === 'weekly_simple' || !pattern.pattern_type) && (
            <WeekPanel
              patternMenu={menu}
              workDays={pattern.work_days}
              perDay={pattern.per_day || {}}
              defaultShifts={pattern.default_shifts}
              defaultBreaks={pattern.default_breaks}
              restDay={formData.rest_day}
              inputMode={pattern.input_mode || 'time_range'}
              onInputModeChange={(mode) => updateWorkPattern(pIndex, 'input_mode', mode)}
              onChange={(workDays, perDay) => {
                const updated = [...formData.work_patterns];
                // Every work day now has its own entry with its breaks, so the default breaks are no longer used
                updated[pIndex] = { ...updated[pIndex], work_days: workDays, per_day: perDay, default_breaks: [] };
                updateField('work_patterns', updated);
              }}
            />
          )}

          {/* Level B (Cyclic) Form */}
          {pattern.pattern_type === 'cyclic' && pattern.level_b && (
            <>
              <div className="wp-cycle">
                {pattern.level_b.cycle.map((week, wIndex) => (
                  <WeekPanel
                    key={wIndex}
                    patternMenu={menu}
                    workDays={week.work_days}
                    perDay={week.per_day || {}}
                    defaultShifts={weekUsesDefaults(week.work_days, week.per_day) ? pattern.default_shifts : undefined}
                    defaultBreaks={weekUsesDefaults(week.work_days, week.per_day) ? pattern.default_breaks : undefined}
                    perDayUsesDefaultBreaks={false}
                    restDay={formData.rest_day}
                    inputMode={pattern.input_mode || 'time_range'}
                    onInputModeChange={(mode) => updateWorkPattern(pIndex, 'input_mode', mode)}
                    onChange={(wd, pd) => updateCycleWeek(pIndex, wIndex, wd, pd)}
                    weekIndex={wIndex}
                    onCopyWeek={() => copyWeek(pIndex, wIndex)}
                    onPasteWeek={() => pasteWeek(pIndex, wIndex)}
                    hasCopiedWeek={copiedWeek !== null}
                    onDeleteWeek={pattern.level_b!.cycle.length > 2 ? () => removeCycleWeek(pIndex, wIndex) : undefined}
                    showDayHeader={wIndex === 0}
                    rowLabel={
                      <div className="wp-row-title">
                        <span className="wp-row-name">שבוע {wIndex + 1}</span>
                        <span className="wp-row-repeats">
                          <span>חוזר</span>
                          <InputNumber
                            aria-label={`שבוע ${wIndex + 1}: כמה פעמים הוא חוזר`}
                            value={week.repeats || 1}
                            onChange={(v) => updateWeekRepeats(pIndex, wIndex, v || 1)}
                            min={1}
                            max={20}
                            size="small"
                            style={{ width: 52 }}
                          />
                          <span>פעמים</span>
                        </span>
                        {pattern.level_b!.cycle.length > 2 && (
                          <Tooltip title="מחק שבוע">
                            <span>
                              <DeleteItemButton
                                onDelete={() => removeCycleWeek(pIndex, wIndex)}
                                confirm={week.work_days.length > 0}
                                size="small"
                                iconOnly
                                ariaLabel={`מחק שבוע ${wIndex + 1}`}
                              />
                            </span>
                          </Tooltip>
                        )}
                      </div>
                    }
                  />
                ))}
              </div>

              <Button
                type="dashed"
                size="small"
                onClick={() => addWeekGuarded(pIndex)}
                disabled={pattern.level_b.cycle.length >= 52}
                icon={<PlusOutlined />}
                style={{ marginTop: 12 }}
              >
                הוסף שבוע
              </Button>
            </>
          )}
        </Card>
        </PatternMenuArea>
        );
      })}
      <Button type="dashed" onClick={() => addGuarded()} icon={<PlusOutlined />} block>
        הוסף דפוס עבודה
      </Button>
      <div className="list-extra-actions">
        {canPaste && (
          <Button type="dashed" onClick={() => pastePattern()} icon={<SnippetsOutlined />}>
            הדבק דפוס
          </Button>
        )}
        <WorkBreakButton onClick={() => setBreakOpen(true)} />
      </div>
      {breakOpen && <WorkBreakDialog formData={formData} onApply={applyWorkBreak} onClose={() => setBreakOpen(false)} />}
    </div>
  );
}
