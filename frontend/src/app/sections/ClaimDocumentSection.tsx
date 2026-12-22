import { Form, Input, InputNumber, Row, Col, Typography, Radio, Checkbox, Button, Select } from 'antd';
import { DeleteOutlined, PlusOutlined } from '@ant-design/icons';
import { HelpLabel } from '../../components/Help';
import { fieldHelp } from '../../helpTexts';
import { LODGING_PLACE_OPTIONS, effectiveLodgingPlace } from '../lodgingPlace';
import type { EditorSectionProps } from '../types';
import type { ClaimDocumentInput, ClaimManager } from '../../types';

export type ClaimDocumentSectionProps = Pick<EditorSectionProps, 'formData' | 'updateNestedField'>;

// Default court by the district already chosen in the form (can be changed)
const COURT_BY_DISTRICT: Record<string, string> = {
  jerusalem: 'ירושלים',
  tel_aviv: 'תל אביב',
  haifa: 'חיפה',
  south: 'באר שבע',
  galil: 'נצרת',
};

// Components the app does not calculate: the amount goes into the claim document as is
const MANUAL_ITEMS: { key: string; label: string }[] = [
  { key: 'unpaid_wages', label: 'שכר שלא שולם' },
];

// Included by the facts below, with a default amount that can be changed (as in the backend).
// The notice-law amount is the client's own: a new client starts with the amount in the settings
// (user, 21.12.2026); 15,000 is only for a client saved before that without an amount.
const DEFAULT_AMOUNT: Record<'section_26' | 'notice_law' | 'unlawful_dismissal', number> = {
  section_26: 5000,
  notice_law: 15000,
  unlawful_dismissal: 5000,
};

// Input range (user, 12.12.2026): the legal ceiling where the law sets one. Notice law §5(ב)(2):
// 15,000 ₪; Wage Protection Law §26א(ב)(3): 5,000 ₪ for each payslip, one per month of work.
const AMOUNT_FLOOR = 500;
const NOTICE_LAW_CEILING = 15000;
const SECTION_26_PER_PAYSLIP = 5000;

/** Calendar months touched by the employment periods: one payslip per month (as in the backend). */
function payslipMonths(periods: { start: string; end: string }[]): number {
  const months = new Set<string>();
  for (const p of periods) {
    if (!p.start || !p.end) continue;
    let [y, m] = p.start.split('-').map(Number);
    const [ey, em] = p.end.split('-').map(Number);
    if (!y || !m || !ey || !em) continue;
    while (y < ey || (y === ey && m <= em)) {
      months.add(`${y}-${m}`);
      if (m === 12) { y += 1; m = 1; } else m += 1;
    }
  }
  return months.size;
}

const thousands = (v: number | string | undefined) => `${v ?? ''}`.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
const parseAmount = (v: string | undefined) => Number((v ?? '').replace(/[^\d.]/g, ''));

// Free-text facts: each fills a [..] placeholder in the claim document
const FACTS: { key: 'work_conditions' | 'additional_facts' | 'termination_details'; label: string }[] = [
  { key: 'work_conditions', label: 'תנאי העבודה' },
  { key: 'additional_facts', label: 'פירוט עובדתי נוסף' },
  { key: 'termination_details', label: 'נסיבות הפסקת העבודה' },
];

export default function ClaimDocumentSection({ formData, updateNestedField }: ClaimDocumentSectionProps) {
  const defaultAmount = (key: keyof typeof DEFAULT_AMOUNT) => DEFAULT_AMOUNT[key];
  const doc: ClaimDocumentInput = formData.claim_document || {};
  const lodgingPlace = effectiveLodgingPlace(formData);
  const items = doc.manual_items || {};
  const setText = (key: keyof ClaimDocumentInput) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    updateNestedField('claim_document', key, e.target.value);
  const setItem = (key: string, value: number | null) => {
    const next = { ...items };
    if (value && value > 0) next[key] = value;
    else delete next[key];
    updateNestedField('claim_document', 'manual_items', next);
  };

  // At least one row, so there is a place to fill even before "הוסף מנהל"
  const managers: ClaimManager[] = doc.managers?.length ? doc.managers : [{ role: '', name: '' }];
  const setManagers = (next: ClaimManager[]) => updateNestedField('claim_document', 'managers', next);
  const setManager = (i: number, key: keyof ClaimManager, value: string) =>
    setManagers(managers.map((m, k) => (k === i ? { ...m, [key]: value } : m)));
  const addManager = () => setManagers([...managers, { role: '', name: '' }]);
  const removeManager = (i: number) => setManagers(managers.filter((_, k) => k !== i));

  // Without a work permit there are by definition no payslips (user, 12.12.2026)
  const noPermit = doc.work_permit === 'without';
  const payslips = noPermit ? 'none' : doc.payslips;
  const damagesOn = (key: 'section_26' | 'notice_law') =>
    key === 'section_26'
      ? payslips === 'none' || payslips === 'fictitious'
      : doc.no_employment_notice === true || doc.contract_hebrew_only === true;
  const months = payslipMonths(formData.employment_periods || []);
  const ceiling = (key: 'section_26' | 'notice_law') =>
    key === 'notice_law' ? NOTICE_LAW_CEILING : SECTION_26_PER_PAYSLIP * Math.max(1, months);
  // An empty field means the default amount. The range is shown under the field; at the floor
  // or the ceiling the arrow greys out (index.css), and a typed amount outside it is clamped.
  const amountInput = (key: 'section_26' | 'notice_law' | 'unlawful_dismissal') => {
    if (key === 'unlawful_dismissal') {
      return (
        <InputNumber
          value={items[key] || defaultAmount(key)}
          onChange={(v) => setItem(key, typeof v === 'number' ? v : null)}
          min={0}
          style={{ width: '100%' }}
          addonAfter="₪"
        />
      );
    }
    const max = ceiling(key);
    const value = Math.min(Math.max(items[key] || defaultAmount(key), AMOUNT_FLOOR), max);
    return (
      <InputNumber
        value={value}
        onChange={(v) => setItem(key, typeof v === 'number' ? Math.min(Math.max(v, AMOUNT_FLOOR), max) : null)}
        min={AMOUNT_FLOOR}
        max={max}
        step={500}
        formatter={thousands}
        parser={parseAmount}
        style={{ width: '100%' }}
        addonAfter="₪"
      />
    );
  };
  const rangeNote = (key: 'section_26' | 'notice_law') =>
    key === 'notice_law'
      ? `בין ${thousands(AMOUNT_FLOOR)} ל-${thousands(NOTICE_LAW_CEILING)} ₪`
      : `בין ${thousands(AMOUNT_FLOOR)} ל-${thousands(ceiling(key))} ₪ (${thousands(SECTION_26_PER_PAYSLIP)} ₪ לכל חודש עבודה)`;

  return (
    <>
      <Row gutter={16} className="wrap-row">
        <Col span={6}>
          <Form.Item label="בית הדין (עיר)">
            <Input
              value={doc.court_city || ''}
              onChange={setText('court_city')}
              placeholder={COURT_BY_DISTRICT[formData.district] || 'עיר'}
              className="bidi-auto"
            />
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label="מספר תיק">
            <Input value={doc.case_number || ''} onChange={setText('case_number')} placeholder="ריק עד הגשה" className="bidi-auto" />
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label="תפקיד העובד">
            <Input value={doc.job_title || ''} onChange={setText('job_title')} placeholder="למשל: מאבטח" className="bidi-auto" />
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label="מקום מגורים של העובד">
            <Input value={doc.plaintiff_residence || ''} onChange={setText('plaintiff_residence')} placeholder="יישוב" className="bidi-auto" />
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label={<HelpLabel text="תושב ישראל" help={fieldHelp.claimResidentInIsrael} />}>
            <Radio.Group
              value={doc.resident_in_israel}
              onChange={(e) => updateNestedField('claim_document', 'resident_in_israel', e.target.value)}
              optionType="button"
              options={[{ value: true, label: 'כן' }, { value: false, label: 'לא' }]}
            />
          </Form.Item>
        </Col>
        <Col span={6}>
          <Form.Item label={<HelpLabel text="שפת העובד" help={fieldHelp.claimDeponentLanguage} />}>
            <Radio.Group
              value={doc.deponent_language}
              onChange={(e) => updateNestedField('claim_document', 'deponent_language', e.target.value)}
              optionType="button"
              options={[{ value: 'arabic', label: 'ערבית' }, { value: 'hebrew', label: 'עברית' }]}
            />
          </Form.Item>
        </Col>
      </Row>
      <Typography.Text strong>
        <HelpLabel text="עובדות" help={{ title: 'עובדות', body: 'העובדות נכנסות לכתב התביעה לפי הסדר שכאן. עובדה שלא מולאה מסומנת בכתב התביעה בצהוב.', guide: 'claim-facts' }} />
      </Typography.Text>
      <Row gutter={16} className="wrap-row" style={{ marginTop: 8 }}>
        <Col span={10}>
          <Form.Item label={<HelpLabel text="אישור עבודה" help={fieldHelp.claimWorkPermit} />}>
            <Radio.Group
              value={doc.work_permit}
              onChange={(e) => updateNestedField('claim_document', 'work_permit', e.target.value)}
              optionType="button"
              options={[
                { value: 'with', label: 'עבד באישור הנתבעת' },
                { value: 'bought', label: 'עבד באישור שקנה' },
                { value: 'without', label: 'עבד ללא אישור' },
              ]}
            />
          </Form.Item>
        </Col>
        <Col span={7}>
          <Form.Item
            label={<HelpLabel text="תלושי שכר" help={fieldHelp.claimPayslips} />}
          >
            <Radio.Group
              value={payslips}
              disabled={noPermit}
              onChange={(e) => updateNestedField('claim_document', 'payslips', e.target.value)}
              optionType="button"
              options={[
                { value: 'received', label: 'נמסרו' },
                { value: 'none', label: 'לא נמסרו' },
                { value: 'fictitious', label: 'פיקטיביים' },
              ]}
            />
          </Form.Item>
        </Col>
        {damagesOn('section_26') && (
          <Col span={7}>
            <Form.Item label="פיצויים לדוגמה לפי סעיף 26 לחוק הגנת השכר" extra={rangeNote('section_26')}>
              {amountInput('section_26')}
            </Form.Item>
          </Col>
        )}
      </Row>
      {!noPermit && doc.work_permit !== 'bought' && (
        <Row gutter={16} className="wrap-row">
          <Col span={10}>
            <Form.Item>
              <Checkbox
                checked={!!doc.permit_deduction}
                onChange={(e) =>
                  updateNestedField('claim_document', 'permit_deduction',
                    e.target.checked ? { monthly_amount: 0, start: '', end: '' } : null)}
              >
                <HelpLabel text="הנתבעת ניכתה מהשכר את עלות אישורי העבודה" help={fieldHelp.claimPermitDeduction} />
              </Checkbox>
            </Form.Item>
          </Col>
          {doc.permit_deduction && (
            <>
              <Col span={5}>
                <Form.Item label="סכום הניכוי לחודש">
                  <InputNumber
                    min={0}
                    value={doc.permit_deduction.monthly_amount || undefined}
                    onChange={(v) => updateNestedField('claim_document', 'permit_deduction',
                      { ...doc.permit_deduction!, monthly_amount: Number(v) || 0 })}
                    addonAfter="₪"
                    style={{ width: '100%' }}
                  />
                </Form.Item>
              </Col>
              <Col span={4}>
                <Form.Item label="מחודש">
                  <Input
                    type="month"
                    value={doc.permit_deduction.start}
                    onChange={(e) => updateNestedField('claim_document', 'permit_deduction',
                      { ...doc.permit_deduction!, start: e.target.value })}
                  />
                </Form.Item>
              </Col>
              <Col span={4}>
                <Form.Item label="עד חודש">
                  <Input
                    type="month"
                    value={doc.permit_deduction.end}
                    onChange={(e) => updateNestedField('claim_document', 'permit_deduction',
                      { ...doc.permit_deduction!, end: e.target.value })}
                  />
                </Form.Item>
              </Col>
            </>
          )}
        </Row>
      )}
      <Form.Item label={<HelpLabel text="מי ניהל את העובד בשוטף" help={fieldHelp.claimManagers} />} style={{ marginBottom: 8 }}>
        {managers.map((m, i) => (
          <Row gutter={16} className="wrap-row" key={i} style={{ marginBottom: 8 }}>
            <Col span={8}>
              <Input
                value={m.role}
                onChange={(e) => setManager(i, 'role', e.target.value)}
                placeholder="תפקיד, למשל: מנהל המחסן"
                className="bidi-auto"
              />
            </Col>
            <Col span={8}>
              <Input
                value={m.name}
                onChange={(e) => setManager(i, 'name', e.target.value)}
                placeholder="שם, למשל: מר ישראל ישראלי"
                className="bidi-auto"
              />
            </Col>
            {managers.length > 1 && (
              <Col>
                <Button type="text" icon={<DeleteOutlined />} onClick={() => removeManager(i)} aria-label="הסר מנהל" />
              </Col>
            )}
          </Row>
        ))}
        <Button icon={<PlusOutlined />} onClick={addManager}>
          הוסף מנהל
        </Button>
      </Form.Item>
      <Row gutter={16} className="wrap-row">
        <Col span={16}>
          <Form.Item>
            <Checkbox
              checked={doc.no_employment_notice === true}
              onChange={(e) => updateNestedField('claim_document', 'no_employment_notice', e.target.checked)}
            >
              <HelpLabel
                text="העובד לא קיבל בכלל הסכם עבודה ו/או הודעה לעובד ו/או לא חתם"
                help={fieldHelp.claimNotice}
              />
            </Checkbox>
          </Form.Item>
        </Col>
        <Col span={16}>
          <Form.Item>
            <Checkbox
              checked={doc.contract_hebrew_only === true}
              onChange={(e) => updateNestedField('claim_document', 'contract_hebrew_only', e.target.checked)}
            >
              <HelpLabel
                text="העובד חתם על הסכם בעברית בלבד, שהוא אינו קורא"
                help={fieldHelp.claimHebrewContract}
              />
            </Checkbox>
          </Form.Item>
        </Col>
        {damagesOn('notice_law') && (
          <Col span={8}>
            <Form.Item label="פיצויים לפי חוק הודעה לעובד" extra={rangeNote('notice_law')}>
              {amountInput('notice_law')}
            </Form.Item>
          </Col>
        )}
      </Row>
      {formData.termination_reason === 'resigned_as_fired' && (
        <Row gutter={16} className="wrap-row">
          <Col span={16}>
            <Form.Item label={<HelpLabel text="סיבת ההתפטרות" help={fieldHelp.claimResignationReason} />}>
              <Select
                allowClear
                value={doc.resignation_reason}
                onChange={(v) => updateNestedField('claim_document', 'resignation_reason', v ?? null)}
                placeholder="בחר סיבה"
                options={[
                  { value: 'wage_withholding', label: 'הלנת שכר' },
                  { value: 'pay_cut', label: 'הורדת שכר או הרעה בתנאים' },
                  { value: 'no_payslips', label: 'סירוב להנפיק תלושי שכר' },
                  { value: 'humiliation', label: 'יחס מבזה' },
                ]}
              />
            </Form.Item>
          </Col>
        </Row>
      )}
      {formData.termination_reason === 'fired' && (
        <>
          <Row gutter={16} className="wrap-row">
            <Col span={16}>
              <Form.Item>
                <Checkbox
                  checked={doc.no_prior_notice !== false}
                  onChange={(e) => updateNestedField('claim_document', 'no_prior_notice', e.target.checked)}
                >
                  <HelpLabel text="העובד פוטר ללא הודעה מוקדמת" help={fieldHelp.claimPriorNotice} />
                </Checkbox>
              </Form.Item>
            </Col>
            {doc.no_prior_notice !== false && (
              <Col span={8}>
                <Form.Item label="דמי הודעה מוקדמת">
                  <InputNumber
                    value={items.prior_notice || undefined}
                    onChange={(v) => setItem('prior_notice', typeof v === 'number' ? v : null)}
                    min={0}
                    style={{ width: '100%' }}
                    placeholder="לפי החוק"
                    addonAfter="₪"
                  />
                </Form.Item>
              </Col>
            )}
          </Row>
          <Row gutter={16} className="wrap-row">
            <Col span={16}>
              <Form.Item>
                <Checkbox
                  checked={doc.no_hearing !== false}
                  onChange={(e) => updateNestedField('claim_document', 'no_hearing', e.target.checked)}
                >
                  <HelpLabel text="העובד פוטר בלי שימוע" help={fieldHelp.claimHearing} />
                </Checkbox>
              </Form.Item>
            </Col>
            {doc.no_hearing !== false && (
              <Col span={8}>
                <Form.Item label="פיצויים בגין פיטורים שלא כדין">{amountInput('unlawful_dismissal')}</Form.Item>
              </Col>
            )}
          </Row>
        </>
      )}
      <Row gutter={16} className="wrap-row">
        <Col span={12}>
          <Form.Item label={<HelpLabel text="היכן לן העובד" help={fieldHelp.claimLodging} />}>
            <Radio.Group
              value={lodgingPlace}
              onChange={(e) => updateNestedField('claim_document', 'lodging_place', e.target.value)}
              optionType="button"
              options={LODGING_PLACE_OPTIONS}
            />
          </Form.Item>
        </Col>
        {lodgingPlace !== 'home' && (
        <Col span={8}>
          <Form.Item label="עלות נסיעה הביתה, הלוך ושוב">
            <InputNumber
              value={doc.home_travel_cost || undefined}
              onChange={(v) => updateNestedField('claim_document', 'home_travel_cost', typeof v === 'number' && v > 0 ? v : undefined)}
              min={0}
              style={{ width: '100%' }}
              placeholder="סכום בש״ח"
              addonAfter="₪"
            />
          </Form.Item>
        </Col>
        )}
      </Row>
      <Row gutter={16} className="wrap-row">
        {FACTS.map((f) => (
          <Col span={8} key={f.key}>
            <Form.Item label={f.label}>
              <Input.TextArea
                value={(doc[f.key] as string | undefined) || ''}
                onChange={setText(f.key)}
                autoSize={{ minRows: 3, maxRows: 10 }}
                className="bidi-auto"
              />
            </Form.Item>
          </Col>
        ))}
      </Row>
      <Row gutter={16} className="wrap-row">
        <Col span={16}>
          <Form.Item label={<HelpLabel text="גרסת התובע המלאה לשעות העבודה" help={fieldHelp.claimHoursFullVersion} />}>
            <Input.TextArea
              value={doc.hours_full_version || ''}
              onChange={setText('hours_full_version')}
              autoSize={{ minRows: 2, maxRows: 6 }}
              className="bidi-auto"
            />
          </Form.Item>
        </Col>
      </Row>
      <Typography.Text strong>
        <HelpLabel text="רכיבים נוספים" help={{ title: 'רכיבים נוספים', body: 'התוכנה אינה מחשבת רכיבים אלה. סכום שמוזן נכנס לכתב התביעה ולסכום התביעה.' }} />
      </Typography.Text>
      <Row gutter={16} className="wrap-row" style={{ marginTop: 8 }}>
        {MANUAL_ITEMS.map((m) => (
          <Col span={8} key={m.key}>
            <Form.Item label={m.label}>
              <InputNumber
                value={items[m.key] || undefined}
                onChange={(v) => setItem(m.key, typeof v === 'number' ? v : null)}
                min={0}
                style={{ width: '100%' }}
                placeholder="סכום בש״ח"
                addonAfter="₪"
              />
            </Form.Item>
          </Col>
        ))}
      </Row>
    </>
  );
}
