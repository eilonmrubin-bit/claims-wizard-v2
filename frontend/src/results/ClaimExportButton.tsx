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
import { ShowInFolderButton } from './ShowInFolderButton';
import { showError } from '../app/notify';
import { endedOverSevenYearsAgo, SEVEN_YEARS_WARNING } from './claimWarnings';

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
      // Work that ended more than 7 years before filing: warn, then export as asked (user, 12.12.2026)
      if (endedOverSevenYearsAgo((input ?? ssot.input) as Parameters<typeof endedOverSevenYearsAgo>[0])) {
        const go = await new Promise<boolean>(resolve => Modal.confirm({
          title: 'העבודה הסתיימה לפני יותר מ-7 שנים',
          content: SEVEN_YEARS_WARNING,
          okText: 'הפק בכל זאת',
          cancelText: 'ביטול',
          onOk: () => resolve(true),
          onCancel: () => resolve(false),
        }));
        if (!go) return;
      }
      const merged = withCurrentDetails(ssot, input);
      const answer = await exportAndOpen(
        '/export/claim',
        { ssot: merged, case_id: caseId ?? undefined },
        fileName,
        'Word',
        FAILED,
      );
      if (answer?.headers.get('X-Wording') === 'not-applied') {
        showError('כתב התביעה הופק בנוסח הרגיל של התוכנה, כי הנוסחים שנטענו לא התאימו לתיק הזה. הסכומים תקינים.');
      }
    } catch {
      showError(FAILED);
    } finally {
      setBusy(false);
    }
  };

  return (
    <span className="export-pair">
      <Button type="primary" icon={<FileWordOutlined />} loading={busy} onClick={exportClaim}>
        הפק כתב תביעה
      </Button>
      <ShowInFolderButton fileName={fileName} caseId={caseId} />
    </span>
  );
};
