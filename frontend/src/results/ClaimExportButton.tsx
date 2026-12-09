/**
 * ClaimExportButton - הפקת כתב תביעה בוורד.
 *
 * שולח את תוצאות החישוב לשרת (POST /export/claim), שממלא את תבנית כתב התביעה.
 * פרטים תיאוריים (שמות, כתובות, פרטי כתב התביעה) נלקחים מהטופס כפי שהוא עכשיו,
 * כי הם לא משפיעים על החישוב ואפשר לעדכן אותם בלי לחשב מחדש.
 */

import { useState } from 'react';
import { Button, message } from 'antd';
import { FileWordOutlined } from '@ant-design/icons';
import type { SSOTInput } from '../types';
import { exportAndOpen, partiesTitle, safeFileName } from './exportDelivery';
import { ShowInFolderButton } from './ShowInFolderButton';

interface Props {
  ssot: { input?: object } & object;
  input?: SSOTInput;
  workerName?: string | null;
  defendantName?: string | null;
}

export const ClaimExportButton: React.FC<Props> = ({ ssot, input, workerName, defendantName }) => {
  const [busy, setBusy] = useState(false);

  const fileName = safeFileName(partiesTitle('כתב תביעה', workerName, defendantName), '.docx');

  const exportClaim = async () => {
    setBusy(true);
    try {
      const merged = input && ssot.input
        ? {
          ...ssot,
          input: {
            ...ssot.input,
            personal_details: input.personal_details,
            defendant_details: input.defendant_details,
            claim_document: input.claim_document,
          },
        }
        : ssot;
      await exportAndOpen(
        '/export/claim',
        { ssot: merged },
        fileName,
        'Word',
        'הפקת כתב התביעה נכשלה',
      );
    } catch {
      message.error('הפקת כתב התביעה נכשלה');
    } finally {
      setBusy(false);
    }
  };

  return (
    <span className="export-pair">
      <Button type="primary" icon={<FileWordOutlined />} loading={busy} onClick={exportClaim}>
        הפק כתב תביעה
      </Button>
      <ShowInFolderButton fileName={fileName} />
    </span>
  );
};
