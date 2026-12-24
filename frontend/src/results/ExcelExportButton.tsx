/**
 * ExcelExportButton - ייצוא לאקסל (נספח חישובים, או קובץ התחשיבים החלופיים).
 *
 * שולח את תוצאות החישוב לשרת (POST /export/excel), שמפיק קובץ xlsx:
 * גיליון סיכום + תחשיב שכר + גיליון לכל זכות, עם נוסחאות. אין חישוב בפרונט.
 * שמות ופרטים תיאוריים נלקחים מהטופס כפי שהוא עכשיו (כמו בכתב התביעה).
 */

import { useState } from 'react';
import { Button } from 'antd';
import { FileExcelOutlined } from '@ant-design/icons';
import type { SSOTInput } from '../types';
import { exportAndOpen, partiesTitle, safeFileName, withCurrentDetails, formNames } from './exportDelivery';
import { confirmOpenQuestionnaire } from './openQuestionnaire';
import { ShowInFolderButton } from './ShowInFolderButton';
import { showError } from '../app/notify';

const FAILED = 'קובץ האקסל לא הופק. אם הוא פתוח באקסל, יש לסגור אותו ולנסות שוב.';

interface Props {
  /** The results; or `load`, which fetches them on click (the saved-cases list) */
  ssot?: { input?: object } & object;
  /** The form as it is now: names and details may have changed after the calculation */
  input?: SSOTInput;
  load?: () => Promise<{ ssot: { input?: object } & object; input?: SSOTInput } | null>;
  workerName?: string | null;
  /** For the file name when no party name was entered */
  caseName?: string | null;
  /** The client: its earlier file of this kind is replaced by the new one */
  caseId?: string | null;
  defendantName?: string | null;
  /** Default: the court appendix. The alternatives file uses /export/excel/alternatives. */
  endpoint?: string;
  label?: string;
  filePrefix?: string;
  /** The home screen's affidavit card shows it beside its main button */
  secondary?: boolean;
}

export const ExcelExportButton: React.FC<Props> = ({
  ssot, input, load, workerName, defendantName, caseName, caseId,
  endpoint = '/export/excel', label = 'נספח חישובים לאקסל', filePrefix = 'נספח חישובים', secondary,
}) => {
  const [busy, setBusy] = useState(false);

  // Names as in the form now (the results keep the names of the last calculation)
  const names = formNames(input);
  // The client's name, as in the saved-clients list (user, 11.12.2026); the parties when it has none
  const ssotCaseName = (ssot?.input as { case_metadata?: { case_name?: string } } | undefined)?.case_metadata?.case_name?.trim();
  const clientName = names.caseName || caseName?.trim() || ssotCaseName;
  const fileName = safeFileName(
    clientName ? `${filePrefix} - ${clientName}` : partiesTitle(filePrefix, names.worker || workerName, names.defendant || defendantName),
    '.xlsx',
  );

  const exportExcel = async () => {
    setBusy(true);
    try {
      const source = ssot ? { ssot, input } : await load?.();
      if (!source) return;
      if (!await confirmOpenQuestionnaire(source.input)) return;
      const data = withCurrentDetails(source.ssot, source.input);
      await exportAndOpen(
        endpoint,
        { ssot: data, case_id: caseId ?? undefined },
        fileName,
        'Excel',
        FAILED,
      );
    } catch {
      showError(FAILED);
    } finally {
      setBusy(false);
    }
  };

  return (
    <span className="export-pair">
      <Button type={secondary ? 'default' : 'primary'} icon={<FileExcelOutlined />} loading={busy} onClick={exportExcel}>
        {label}
      </Button>
      <ShowInFolderButton fileName={fileName} caseId={caseId} />
    </span>
  );
};

/** The detailed file for the affidavits stage: overtime shift by shift (user, 11.12.2026). */
export const DETAILED_EXCEL = {
  endpoint: '/export/excel/detailed',
  label: 'פירוט חישובים לתצהיר',
  filePrefix: 'פירוט חישובים לתצהיר',
} as const;
