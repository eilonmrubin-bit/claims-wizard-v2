import { useState } from 'react';
import { Button, Popover, Radio, Row, Col, Select } from 'antd';
import Field from '../../components/Field';
import { DraftInput } from '../../components/DraftText';
import { PlusOutlined } from '@ant-design/icons';
import type { DefendantDetails, DefendantKind, DefendantRole } from '../../types';
import type { EditorSectionProps } from '../types';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import { detectedNote, shownKind, useDetected } from './defendantKind';
import { DeleteItemButton } from './listItemControls';
import DefendantPeriods from './DefendantPeriods';
import { withoutDefendant } from './defendantPeriodList';
import { proposalFor, useDefendantSuggestions, type SuggestedField } from './defendantSuggestions';
import { SuggestionCard } from './DefendantSuggest';

export type DefendantSectionProps = Pick<
  EditorSectionProps,
  | 'formData'
  | 'updateField'
  | 'updateNestedField'
> & {
  /** The client being edited (its own details are not suggested back to it). */
  caseId?: string | null;
};

const ROLE_OPTIONS: { value: DefendantRole; label: string }[] = [
  { value: 'employer', label: 'מעסיק' },
  { value: 'owner', label: 'בעל מניות או מנהל' },
  { value: 'manpower', label: 'חברת כוח אדם' },
  { value: 'user_company', label: 'חברת משתמש' },
];

const KIND_OPTIONS: { value: DefendantKind; label: string }[] = [
  { value: 'company', label: 'חברה' },
  { value: 'male', label: 'גבר' },
  { value: 'female', label: 'אישה' },
];

/** One defendant's fields. */
function DefendantRow({
  n, numbered, value, legacyGender, caseId, onChange, onApply, onKind, onRemove,
}: {
  n: number;
  caseId?: string | null;
  numbered: boolean;
  value: DefendantDetails;
  legacyGender?: 'male' | 'female';
  onChange: (key: keyof DefendantDetails, v: string) => void;
  /** Several fields at once (an approved suggestion). */
  onApply: (patch: Partial<DefendantDetails>) => void;
  onKind: (k: DefendantKind) => void;
  onRemove?: () => void;
}) {
  const found = useDetected(value.name, value.id_number);
  const chosen = !!value.kind || !!legacyGender;
  const kind = shownKind(value.kind, legacyGender, found, value.role);
  const note = chosen ? undefined : detectedNote(found, !!(value.name || '').trim());
  // Details of the same defendant in earlier cases: shown in yellow, applied only on "אשר"
  const typed = (value.name || '').trim();
  const items = useDefendantSuggestions(value.name, caseId);
  const [pick, setPick] = useState<{ query: string; index: number }>({ query: '', index: 0 });
  const [rejected, setRejected] = useState<string | null>(null);
  const index = pick.query === typed && pick.index < items.length ? pick.index : 0;
  const proposal = rejected === typed ? {} : proposalFor(value, items[index]);
  const pending = Object.keys(proposal).length > 0;
  const approve = () => {
    onApply(proposal as Partial<Record<SuggestedField, string>>);
    setRejected((proposal.name ?? typed).trim());
  };
  const shown = (k: 'id_number' | 'address') => ({
    value: proposal[k] ?? value[k] ?? '',
    className: proposal[k] ? 'field-suggested' : undefined,
  });
  return (
    <div className="defendant-row">
      <Row gutter={16} className="wrap-row">
        <Col span={5}>
          <Field label={numbered ? `שם הנתבע ${n}` : 'שם הנתבע'}>
            <Popover
              open={pending}
              zIndex={900} // under every window (settings, guide, dialogs: 1000), so they cover it while open
              placement="bottomRight"
              content={(
                <SuggestionCard
                  items={items}
                  chosen={index}
                  onChoose={(i) => setPick({ query: typed, index: i })}
                  onApprove={approve}
                  onReject={() => setRejected(typed)}
                />
              )}
            >
              <DraftInput
                value={value.name || ''}
                onText={(v) => onChange('name', v)}
                placeholder="שם החברה או האדם"
                className={pending && proposal.name ? 'bidi-auto field-suggested-name' : 'bidi-auto'}
              />
            </Popover>
          </Field>
        </Col>
        <Col span={4}>
          <Field label="ח.פ. / ע.מ. / ת.ז.">
            <DraftInput
              {...shown('id_number')}
              onText={(v) => onChange('id_number', v)}
              placeholder="מספר"
            />
          </Field>
        </Col>
        <Col span={4}>
          <Field label="כתובת">
            <DraftInput
              {...shown('address')}
              onText={(v) => onChange('address', v)}
              placeholder="כתובת הנתבע"
              className={['bidi-auto', shown('address').className].filter(Boolean).join(' ')}
            />
          </Field>
        </Col>
        <Col span={4}>
          <Field label={<HelpLabel text="תפקיד" help={fieldHelp.defendantRole} />}>
            <Select
              value={value.role || 'employer'}
              onChange={(v) => onChange('role', v)}
              options={ROLE_OPTIONS}
            />
          </Field>
        </Col>
        <Col span={6}>
          <Field label={<HelpLabel text="סוג הנתבע" help={fieldHelp.defendantKind} />} extra={note}>
            <Radio.Group
              value={kind}
              onChange={(e) => onKind(e.target.value)}
              optionType="button"
              options={KIND_OPTIONS}
            />
          </Field>
        </Col>
        {onRemove && (
          <Col>
            <Field label=" ">
              <DeleteItemButton
                onDelete={onRemove}
                confirm={!!(value.name?.trim() || value.id_number?.trim() || value.address?.trim())}
                ariaLabel={`מחיקת נתבע ${n}`}
              />
            </Field>
          </Col>
        )}
      </Row>
    </div>
  );
}

export default function DefendantSection({ formData, updateField, updateNestedField, caseId }: DefendantSectionProps) {
  const first = formData.defendant_details;
  const more = formData.additional_defendants ?? [];
  const setMore = (next: DefendantDetails[]) => updateField('additional_defendants', next);
  const setOne = (i: number, key: keyof DefendantDetails, v: string) =>
    setMore(more.map((d, k) => (k === i ? { ...d, [key]: v } : d)));
  const periods = formData.claim_document?.defendant_periods ?? [];
  const setPeriods = (next: typeof periods) => updateNestedField('claim_document', 'defendant_periods', next);
  const remove = (i: number) => {
    setMore(more.filter((_, k) => k !== i));
    if (periods.length) setPeriods(more.length > 1 ? withoutDefendant(periods, i + 1) : []);
  };

  return (
    <>
      <DefendantRow
        n={1}
        numbered={more.length > 0}
        value={first}
        legacyGender={first.kind ? undefined : formData.claim_document?.defendant_gender}
        caseId={caseId}
        onChange={(key, v) => updateNestedField('defendant_details', key, v)}
        onApply={(patch) => updateField('defendant_details', { ...first, ...patch })}
        onKind={(k) => updateNestedField('defendant_details', 'kind', k)}
      />
      {more.map((d, i) => (
        <DefendantRow
          key={i}
          n={i + 2}
          numbered
          value={d}
          legacyGender={d.kind ? undefined : d.gender}
          caseId={caseId}
          onChange={(key, v) => setOne(i, key, v)}
          onApply={(patch) => setMore(more.map((x, k) => (k === i ? { ...x, ...patch } : x)))}
          onKind={(k) => setOne(i, 'kind', k)}
          onRemove={() => remove(i)}
        />
      ))}
      <Button
        icon={<PlusOutlined />}
        onClick={() => setMore([...more, { role: 'owner' }])}
      >
        הוסף נתבע
      </Button>
      {more.length > 0 && (
        <DefendantPeriods all={[first, ...more]} periods={periods} onChange={setPeriods} />
      )}
    </>
  );
}
