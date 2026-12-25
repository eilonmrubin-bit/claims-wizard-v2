/**
 * "הדפס עם הנספחים": the final claim and the exhibits it cites, in one print job (user, 25.12.2026;
 * docs/skills/claim-export "הדפסה עם הנספחים"). Shown once the claim's file is in the exports folder.
 *
 * The server reads the claim's Word file as it was last saved and answers which exhibits it cites.
 * Documents that are not in the program (payslips and so on) are attached here, for this print only.
 */
import { useState } from 'react';
import { Alert, Button, Checkbox, Modal, Upload } from 'antd';
import { CheckOutlined, PaperClipOutlined, PrinterOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { HelpLabel } from '../components/Help';
import { fieldHelp } from '../helpTexts';
import { TRY_AGAIN, showError } from '../app/notify';
import { missingExhibits, printPdf, readFiles, type Exhibit } from './printClaim';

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
        ssot, case_id: caseId ?? undefined, file_name: fileName, duplex, files: await readFiles(files),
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

  const missing = plan ? missingExhibits(plan.exhibits, files) : [];

  return (
    <>
      <Button icon={<PrinterOutlined />} loading={busy && !plan} onClick={open}>הדפס עם הנספחים</Button>
      <Modal
        open={!!plan}
        title={<HelpLabel text="הדפסת כתב התביעה עם הנספחים" help={fieldHelp.claimPrint} />}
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
            <ol className="print-list" aria-label="סדר ההדפסה">
              <li>
                <b>כתב התביעה</b>
                <span>{`נשמר ב-${dayjs(plan.saved_at).format('DD.MM.YYYY, HH:mm')}`}</span>
                <CheckOutlined aria-label="יודפס" />
              </li>
              {plan.exhibits.map((e) => (
                <li key={e.letter}>
                  <b>{`נספח ${e.letter}`}</b>
                  <span>{e.title}</span>
                  {e.from_appendix ? <CheckOutlined aria-label="יודפס" /> : (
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
              הדפסה דו-צדדית: כל נספח מתחיל בדף חדש
            </Checkbox>
          </>
        )}
      </Modal>
    </>
  );
};
