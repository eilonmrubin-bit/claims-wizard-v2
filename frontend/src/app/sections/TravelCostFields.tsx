import { InputNumber } from 'antd';
import Field from '../../components/Field';
import { DraftTextArea } from '../../components/DraftText';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import type { EditorSectionProps } from '../types';

/** The order refunds the fare itself; without one the general rate is used (travel/SKILL.md §Actual Fare). */
const FARE_INDUSTRIES = ['wood', 'agriculture', 'gardening'];

/** Daily travel cost and route: in the lodging box in construction, in the travel panel elsewhere. */
export default function TravelCostFields({ formData, updateField }: Pick<EditorSectionProps, 'formData' | 'updateField'>) {
  return (
    <>
      <Field label={<HelpLabel text="עלות נסיעה יומית" help={fieldHelp.travelDailyFare} />} style={{ marginBottom: 8 }}>
        <InputNumber
          min={0}
          step={0.5}
          value={formData.travel_daily_fare ?? null}
          onChange={(v) => updateField('travel_daily_fare', v ?? null)}
          addonAfter="₪"
          placeholder={FARE_INDUSTRIES.includes(formData.industry) ? 'לפי התעריף הכללי' : 'לפי התקרה שבצו'}
          style={{ width: 220 }}
        />
      </Field>
      <Field label={<HelpLabel text="מסלול הנסיעה" help={fieldHelp.travelRoute} />} style={{ marginBottom: 12 }}>
        <DraftTextArea
          value={formData.travel_route ?? ''}
          onText={(v) => updateField('travel_route', v)}
          autoSize={{ minRows: 2, maxRows: 6 }}
          placeholder="קטעי הדרך ועלות כל קטע"
          className="bidi-auto"
        />
      </Field>
    </>
  );
}
