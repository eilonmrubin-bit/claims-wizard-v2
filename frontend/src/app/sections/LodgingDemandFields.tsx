import { Input, Radio, Switch } from 'antd';
import Field from '../../components/Field';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import type { EditorSectionProps } from '../types';

/**
 * Who demanded that the worker sleep away from home (construction, meal-allowance SKILL §3.2; user,
 * 25.12.2026). The employer's demand is enough. Otherwise three circumstances together: no transport,
 * work that ended after 17:00 and a home 40 km away or more, or the lawyer's own choice to claim.
 */
export default function LodgingDemandFields({ formData, updateNestedField }: Pick<EditorSectionProps, 'formData' | 'updateNestedField'>) {
  const claim = formData.claim_document ?? {};
  const set = (field: string, value: unknown) => updateNestedField('claim_document', field, value);
  const demand = claim.lodging_demand;
  const byCircumstances = demand !== 'employer' && demand !== 'own_choice';
  return (
    <>
      <Field label={<HelpLabel text="מי דרש ללון" help={fieldHelp.lodgingDemand} />} style={{ marginBottom: 12 }}>
        <Radio.Group
          value={demand}
          onChange={(e) => set('lodging_demand', e.target.value)}
          optionType="button"
          options={[
            { value: 'employer', label: 'הנתבעת דרשה' },
            { value: 'no_way_home', label: 'לא הייתה דרך סבירה לחזור הביתה' },
            { value: 'own_choice', label: 'העובד בחר' },
          ]}
        />
      </Field>
      {byCircumstances && (
        <>
          <Field label={<HelpLabel text="הסעה הביתה מטעם הנתבעת" help={fieldHelp.lodgingDemand} />} style={{ marginBottom: 12 }}>
            <Radio.Group
              value={claim.employer_transport}
              onChange={(e) => set('employer_transport', e.target.value)}
              optionType="button"
              options={[{ value: true, label: 'הייתה' }, { value: false, label: 'לא הייתה' }]}
            />
          </Field>
          <label className="inline-switch" style={{ marginBottom: 12 }}>
            <Switch checked={!!claim.lodging_claim_anyway} onChange={(checked) => set('lodging_claim_anyway', checked)} />
            <HelpLabel text="לתבוע אש״ל גם כשאחד התנאים חסר" help={fieldHelp.lodgingClaimAnyway} />
          </label>
        </>
      )}
      {demand !== 'own_choice' && (
        <Field label={<HelpLabel text="נסיבות הדרישה ללון" help={fieldHelp.lodgingDemandDetails} />} style={{ marginBottom: 12 }}>
          <Input.TextArea
            value={claim.lodging_demand_details ?? ''}
            onChange={(e) => set('lodging_demand_details', e.target.value || undefined)}
            autoSize={{ minRows: 2 }}
            placeholder={demand === 'employer' ? 'מי דרש, מתי ומה אמר' : 'מדוע לא יכול היה לחזור הביתה'}
          />
        </Field>
      )}
    </>
  );
}
