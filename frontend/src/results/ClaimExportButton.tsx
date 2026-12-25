/**
 * ClaimExportButton - הפקת כתב תביעה בוורד.
 *
 * שולח את תוצאות החישוב לשרת (POST /export/claim), שממלא את תבנית כתב התביעה.
 * פרטים תיאוריים (שמות, כתובות, פרטי כתב התביעה) נלקחים מהטופס כפי שהוא עכשיו,
 * כי הם לא משפיעים על החישוב ואפשר לעדכן אותם בלי לחשב מחדש.
 */

import { useState } from 'react';
import { Button, Modal } from 'antd';
import { FileWordOutlined } from '@ant-design/icons';
import type { SSOTInput } from '../types';
import { exportAndOpen, partiesTitle, safeFileName, withCurrentDetails, formNames } from './exportDelivery';
import { PrintClaimButton } from './PrintClaimButton';
import { ShowInFolderButton } from './ShowInFolderButton';
import { showError } from '../app/notify';
import { confirmOpenQuestionnaire } from './openQuestionnaire';
import { claimWarnings, type ClaimInput } from './claimWarnings';

type ClaimSource = { ssot: { input?: object } & object; input?: SSOTInput };

const FAILED = 'כתב התביעה לא הופק. אם הוא פתוח בוורד, יש לסגור אותו ולנסות שוב.';

interface Props {
  /** The results and the form; or `load`, which fetches both on click (the saved-cases list) */
  ssot?: ClaimSource['ssot'];
  input?: SSOTInput;
  load?: () => Promise<ClaimSource | null>;
  workerName?: string | null;
  /** For the file name when no party name was entered */
  caseName?: string | null;
  /** The client: its earlier file of this kind is replaced by the new one */
  caseId?: string | null;
  defendantName?: string | null;
}

export const ClaimExportButton: React.FC<Props> = ({ ssot: givenSsot, input: givenInput, load, workerName, defendantName, caseName, caseId }) => {
  const [busy, setBusy] = useState(false);

  // Names as in the form now (the results keep the names of the last calculation)
  const names = formNames(givenInput);
  // Named by the client, as the Excel files and the saved-clients list (user, 12.12.2026); the
  // parties when the client has no name
  const ssotCaseName = (givenSsot?.input as { case_metadata?: { case_name?: string } } | undefined)?.case_metadata?.case_name?.trim();
  const clientName = names.caseName || caseName?.trim() || ssotCaseName;
  const fileName = safeFileName(
    clientName ? `כתב תביעה - ${clientName}` : partiesTitle('כתב תביעה', names.worker || workerName, names.defendant || defendantName),
    '.docx',
  );

  const exportClaim = async () => {
    setBusy(true);
    try {
      const source = givenSsot ? { ssot: givenSsot, input: givenInput } : await load?.();
      if (!source) return;
      const { ssot, input } = source;
      if (!await confirmOpenQuestionnaire(input)) return;
      // Causes that may be time-barred: warn, then export as asked (user, 12.12.2026 and 24.12.2026)
      for (const warning of claimWarnings((input ?? ssot.input) as ClaimInput | undefined)) {
        const go = await new Promise<boolean>(resolve => Modal.confirm({
          title: warning.title,
          content: warning.text,
          okText: 'הפק בכל זאת',
          cancelText: 'ביטול',
          onOk: () => resolve(true),
          onCancel: () => resolve(false),
        }));
        if (!go) return;
      }
      const merged = withCurrentDetails(ssot, input);
      await exportAndOpen(
        '/export/claim',
        { ssot: merged, case_id: caseId ?? undefined },
        fileName,
        'Word',
        FAILED,
      );
    } catch {
      showError(FAILED);
    } finally {
      setBusy(false);
    }
  };

  const printSource = async () => {
    const source = givenSsot ? { ssot: givenSsot, input: givenInput } : await load?.();
    return source ? withCurrentDetails(source.ssot, source.input) : null;
  };

  return (
    <span className="export-pair">
      <Button type="primary" icon={<FileWordOutlined />} loading={busy} onClick={exportClaim}>
        הפק כתב תביעה
      </Button>
      <ShowInFolderButton
        fileName={fileName}
        caseId={caseId}
        extra={(saved) => <PrintClaimButton fileName={saved} caseId={caseId} source={printSource} />}
      />
    </span>
  );
};
