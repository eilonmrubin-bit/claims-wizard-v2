/**
 * AffidavitExportButton - הפקת תצהיר בוורד (docs/skills/affidavit).
 *
 * חלון הבחירות של ההפקה: סוג התצהיר, האימות, תאריך החתימה, עורך הדין המאמת, ושפת העובד.
 * הבחירות לא נשמרות בלקוח; השפה מתחילה ממה שנבחר בטופס.
 */

import { useState } from 'react';
import { Alert, Button, DatePicker, Form, Modal, Radio, Select } from 'antd';
import { FileProtectOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import type { Dayjs } from 'dayjs';
import type { SSOTInput } from '../types';
import Field from '../components/Field';
import { HelpLabel } from '../components/Help';
import { fieldHelp } from '../helpTexts';
import { TRY_AGAIN, showError } from '../app/notify';
import { hub } from '../hub/api';
import { confirmOpenQuestionnaire } from './openQuestionnaire';
import { ShowInFolderButton } from './ShowInFolderButton';
import { exportAndOpen, formNames, partiesTitle, safeFileName, withCurrentDetails } from './exportDelivery';

type Source = { ssot: { input?: object } & object; input?: SSOTInput };

interface Props {
  /** The results and the form; or `load`, which fetches both on click (the saved-cases list) */
  ssot?: Source['ssot'];
  input?: SSOTInput;
  load?: () => Promise<Source | null>;
  workerName?: string | null;
  caseName?: string | null;
  caseId?: string | null;
  defendantName?: string | null;
}

interface Choices {
  document: 'main' | 'discovery';
  verification: 'physical' | 'remote';
  dateKind: 'today' | 'other' | 'blank';
  date: Dayjs | null;
  language?: 'arabic' | 'hebrew';
  inIsrael?: boolean;
  lawyer?: string;
}

const FAILED = `התצהיר לא הופק. ${TRY_AGAIN}`;

const TITLES = { main: 'תצהיר עדות ראשית', discovery: 'תצהיר גילוי מסמכים' } as const;

const joinAnd = (parts: string[]) =>
  parts.length > 1 ? `${parts.slice(0, -1).join(', ')} ו${parts[parts.length - 1]}` : parts[0];

export const AffidavitExportButton: React.FC<Props> = (props) => {
  const { ssot: givenSsot, input: givenInput, load, workerName, defendantName, caseName, caseId } = props;
  const [busy, setBusy] = useState(false);
  const [source, setSource] = useState<Source | null>(null);
  const [lawyers, setLawyers] = useState<string[]>([]);
  const [c, setC] = useState<Choices | null>(null);
  const [made, setMade] = useState<string | null>(null);
  const set = (x: Partial<Choices>) => setC((prev) => (prev ? { ...prev, ...x } : prev));

  const open = async () => {
    setBusy(true);
    try {
      const src = givenSsot ? { ssot: givenSsot, input: givenInput } : await load?.();
      if (!src) return;
      if (!await confirmOpenQuestionnaire(src.input)) return;
      const names = await hub.settings()
        .then((s) => s.office.lawyers.map((l) => l.name).filter(Boolean))
        .catch(() => [] as string[]);
      const doc = (src.input ?? (src.ssot.input as SSOTInput | undefined))?.claim_document;
      setLawyers(names);
      setSource(src);
      setC({
        document: 'main', verification: 'physical', dateKind: 'today', date: null,
        language: doc?.deponent_language ?? undefined, lawyer: names[0],
      });
    } catch {
      showError(FAILED);
    } finally {
      setBusy(false);
    }
  };

  // What is still to be chosen, said beside the disabled button
  const missing = !c ? [] : [
    ...(c.verification === 'remote' && c.inIsrael === undefined ? ['אם העובד יימצא בישראל בזמן החתימה'] : []),
    ...(c.dateKind === 'other' && !c.date ? ['את תאריך החתימה'] : []),
    ...(!c.language ? ['את שפת העובד'] : []),
  ];

  const produce = async () => {
    if (!c || !source) return;
    setBusy(true);
    try {
      const { ssot, input } = source;
      const names = formNames(input);
      const saved = (ssot.input as { case_metadata?: { case_name?: string } } | undefined)?.case_metadata?.case_name?.trim();
      const client = names.caseName || caseName?.trim() || saved;
      const title = TITLES[c.document];
      const fileName = safeFileName(client ? `${title} - ${client}`
        : partiesTitle(title, names.worker || workerName, names.defendant || defendantName), '.docx');
      const done = await exportAndOpen(
        '/export/affidavit',
        {
          ssot: withCurrentDetails(ssot, input),
          case_id: caseId ?? undefined,
          options: {
            document: c.document,
            verification: c.verification,
            signed_on: c.dateKind === 'blank' ? null : (c.dateKind === 'today' ? dayjs() : c.date)?.format('YYYY-MM-DD'),
            language: c.language,
            in_israel: c.verification === 'remote' ? c.inIsrael : null,
            lawyer: c.lawyer,
          },
        },
        fileName,
        'Word',
        FAILED,
      );
      if (done) {
        setMade(fileName);
        setC(null);
      }
    } catch {
      showError(FAILED);
    } finally {
      setBusy(false);
    }
  };

  return (
    <span className="export-pair">
      <Button icon={<FileProtectOutlined />} loading={busy && !c} onClick={open}>ייצא תצהיר</Button>
      {made && <ShowInFolderButton fileName={made} />}
      <Modal
        open={!!c}
        title={<HelpLabel text="ייצוא תצהיר" help={fieldHelp.affidavitExport} />}
        okText="הפק תצהיר"
        cancelText="ביטול"
        okButtonProps={{ disabled: missing.length > 0 }}
        footer={(buttons) => (
          <div className="modal-footer-note">
            <span role="status">{missing.length > 0 && `כדי להפיק, יש לבחור ${joinAnd(missing)}.`}</span>
            <span>{buttons}</span>
          </div>
        )}
        confirmLoading={busy}
        onOk={produce}
        onCancel={() => setC(null)}
        destroyOnClose
      >
        {c && (
          <Form layout="vertical">
            <Field label="סוג התצהיר">
              <Radio.Group
                optionType="button"
                value={c.document}
                onChange={(e) => set({ document: e.target.value })}
                options={[{ value: 'main', label: 'עדות ראשית' }, { value: 'discovery', label: 'גילוי מסמכים' }]}
              />
            </Field>
            <Field label="אימות החתימה">
              <Radio.Group
                optionType="button"
                value={c.verification}
                onChange={(e) => set({ verification: e.target.value })}
                options={[{ value: 'physical', label: 'בפני עורך הדין' }, { value: 'remote', label: 'מרחוק, בשיחת וידאו' }]}
              />
            </Field>
            {c.verification === 'remote' && (
              <Field label="העובד יימצא בישראל בזמן החתימה">
                <Radio.Group
                  optionType="button"
                  value={c.inIsrael}
                  onChange={(e) => set({ inIsrael: e.target.value })}
                  options={[{ value: true, label: 'כן' }, { value: false, label: 'לא' }]}
                />
              </Field>
            )}
            {c.verification === 'remote' && c.inIsrael === false && (
              <Alert
                type="warning"
                showIcon
                style={{ marginBottom: 16 }}
                message="בית הדין עלול לפסול תצהיר שאומת מרחוק כשהעובד אינו בישראל. התצהיר יופק בלי השורות על הימצאות העובד בישראל ועל הזיהוי הממשלתי."
              />
            )}
            <Field label="תאריך החתימה">
              <Radio.Group
                optionType="button"
                value={c.dateKind}
                onChange={(e) => set({ dateKind: e.target.value })}
                options={[{ value: 'today', label: 'היום' }, { value: 'other', label: 'תאריך אחר' }, { value: 'blank', label: 'קו ריק' }]}
              />
              {c.dateKind === 'other' && (
                <DatePicker
                  value={c.date}
                  onChange={(d) => set({ date: d })}
                  format="DD.MM.YYYY"
                  placeholder="בחירת תאריך"
                  style={{ marginInlineStart: 12 }}
                />
              )}
            </Field>
            <Field label="שפת העובד">
              <Radio.Group
                optionType="button"
                value={c.language}
                onChange={(e) => set({ language: e.target.value })}
                options={[{ value: 'arabic', label: 'ערבית' }, { value: 'hebrew', label: 'עברית' }]}
              />
            </Field>
            {lawyers.length > 1 && (
              <Field label="עורך הדין המאמת">
                <Select value={c.lawyer} onChange={(v) => set({ lawyer: v })} options={lawyers.map((n) => ({ value: n, label: n }))} />
              </Field>
            )}
          </Form>
        )}
      </Modal>
    </span>
  );
};
