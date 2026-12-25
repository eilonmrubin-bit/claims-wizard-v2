/**
 * "הדפס כתב תביעה": the final claim and the exhibits it cites, in one print job (user, 25.12.2026;
 * docs/skills/claim-export "הדפסה עם הנספחים"). Shown once the claim's file is in the exports folder.
 *
 * The server reads the claim's Word file as it was last saved and answers which exhibits it cites.
 * Every exhibit is printed unless its mark is removed in the window.
 * Documents that are not in the program (payslips and so on) are attached here, for this print only.
 */
import { useState } from 'react';
import { Alert, Button, Checkbox, Modal, Upload } from 'antd';
import { PaperClipOutlined, PrinterOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { HelpLabel } from '../components/Help';
import { fieldHelp } from '../helpTexts';
import { TRY_AGAIN, showError } from '../app/notify';
import { includedExhibits, missingExhibits, printPdf, readFiles, type Exhibit } from './printClaim';

interface Plan {
  file_name: string;
  saved_at: string;
  exhibits: Exhibit[];
  warnings: string[];
}

interface Props {
  /** The saved Word file of the claim */
  fileName: string;
  caseId?: string | null;
  /** The results with the form's current details; null when the user stopped */
  source: () => Promise<object | null>;
}

const FAILED = `ההדפסה לא הוכנה. ${TRY_AGAIN}`;

async function post(url: string, body: object): Promise<Response | null> {
  const r = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }).catch(() => null);
  if (r?.ok) return r;
  const err = await r?.json().catch(() => null);
  showError(typeof err?.detail === 'string' ? err.detail : FAILED);
  return null;
}

export const PrintClaimButton: React.FC<Props> = ({ fileName, caseId, source }) => {
  const [busy, setBusy] = useState(false);
  const [ssot, setSsot] = useState<object | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [files, setFiles] = useState<Record<string, File[]>>({});
  const [excluded, setExcluded] = useState<string[]>([]);
  const [duplex, setDuplex] = useState(false);

  const open = async () => {
    setBusy(true);
    try {
      const data = await source();
      if (!data) return;
      const r = await post('/export/print/plan', { ssot: data, case_id: caseId ?? undefined, file_name: fileName });
      if (!r) return;
      setPlan(await r.json());
      setSsot(data);
      setFiles({});
      setExcluded([]);
    } catch {
      showError(FAILED);
    } finally {
      setBusy(false);
    }
  };

  const print = async () => {
    setBusy(true);
    try {
      const r = await post('/export/print', {
        ssot, case_id: caseId ?? undefined, file_name: fileName, duplex,
        letters: included.map((e) => e.letter), files: await readFiles(files, included),
      });
      if (!r) return;
      await printPdf(await r.blob());
      setPlan(null);
    } catch {
      showError(FAILED);
    } finally {
      setBusy(false);
    }
  };

  const exhibits = plan?.exhibits ?? [];
  const included = includedExhibits(exhibits, excluded);
  const missing = missingExhibits(included, files);

  return (
    <>
      <Button icon={<PrinterOutlined />} loading={busy && !plan} onClick={open}>הדפס כתב תביעה</Button>
      <Modal
        open={!!plan}
        title={<HelpLabel text="הדפסת כתב התביעה" help={fieldHelp.claimPrint} />}
        okText="הדפס"
        cancelText="ביטול"
        confirmLoading={busy}
        onOk={print}
        onCancel={() => setPlan(null)}
        footer={(buttons) => (
          <div className="modal-footer-note">
            <span role="status">
              {missing.length > 0 && `${missing.length > 1 ? 'הנספחים' : 'נספח'} ${missing.join(', ')} ${missing.length > 1 ? 'לא יודפסו, כי לא צורף להם' : 'לא יודפס, כי לא צורף לו'} קובץ.`}
            </span>
            <span>{buttons}</span>
          </div>
        )}
        destroyOnClose
      >
        {plan && (
          <>
            {plan.warnings.map((w) => <Alert key={w} type="warning" showIcon message={w} style={{ marginBottom: 12 }} />)}
            <p>{`כתב התביעה, כפי שנשמר ב-${dayjs(plan.saved_at).format('DD.MM.YYYY, HH:mm')}`}</p>
            {exhibits.length > 1 && (
              <Checkbox
                checked={included.length === exhibits.length}
                indeterminate={included.length > 0 && included.length < exhibits.length}
                onChange={(c) => setExcluded(c.target.checked ? [] : exhibits.map((e) => e.letter))}
              >
                כל הנספחים
              </Checkbox>
            )}
            <ol className="print-list" aria-label="הנספחים להדפסה" hidden={!exhibits.length}>
              {exhibits.map((e) => (
                <li key={e.letter}>
                  <Checkbox
                    checked={!excluded.includes(e.letter)}
                    onChange={(c) => setExcluded((prev) => (c.target.checked ? prev.filter((l) => l !== e.letter) : [...prev, e.letter]))}
                  >
                    <b>{`נספח ${e.letter}`}</b>
                    <span>{e.title}</span>
                  </Checkbox>
                  {!e.from_appendix && !excluded.includes(e.letter) && (
                    <Upload
                      multiple
                      accept=".pdf,.docx,.doc,.jpg,.jpeg,.png"
                      beforeUpload={() => false}
                      fileList={(files[e.letter] ?? []).map((f, i) => ({ uid: `${i}`, name: f.name }))}
                      onChange={({ fileList }) => setFiles((prev) => ({
                        ...prev,
                        // kept files come back by their place in the list, new ones as they are
                        [e.letter]: fileList.flatMap((f) => (f.originFileObj as File | undefined) ?? prev[e.letter]?.[Number(f.uid)] ?? []),
                      }))}
                    >
                      <Button size="small" icon={<PaperClipOutlined />}>צרף קובץ</Button>
                    </Upload>
                  )}
                </li>
              ))}
            </ol>
            <Checkbox checked={duplex} onChange={(e) => setDuplex(e.target.checked)}>
              הדפסה דו-צדדית
            </Checkbox>
          </>
        )}
      </Modal>
    </>
  );
};
