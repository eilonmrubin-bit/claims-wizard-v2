/**
 * ExcelExportButton - ייצוא לאקסל (נספח חישובים, או קובץ התחשיבים החלופיים).
 *
 * שולח את תוצאות החישוב לשרת (POST /export/excel), שמפיק קובץ xlsx:
 * גיליון ריכוז + גיליון לכל זכות, עם נוסחאות. אין חישוב בפרונט.
 */

import { useState } from 'react';
import { Button, message } from 'antd';
import { FileExcelOutlined } from '@ant-design/icons';
import { exportAndOpen, partiesTitle, safeFileName } from './exportDelivery';
import { ShowInFolderButton } from './ShowInFolderButton';

interface Props {
  /** The results; or `load`, which fetches them on click (the saved-cases list) */
  ssot?: unknown;
  load?: () => Promise<{ ssot: unknown } | null>;
  workerName?: string | null;
  defendantName?: string | null;
  /** Default: the court appendix. The alternatives file uses /export/excel/alternatives. */
  endpoint?: string;
  label?: string;
  filePrefix?: string;
}

export const ExcelExportButton: React.FC<Props> = ({
  ssot, load, workerName, defendantName,
  endpoint = '/export/excel', label = 'נספח חישובים לאקסל', filePrefix = 'נספח חישובים',
}) => {
  const [busy, setBusy] = useState(false);

  const fileName = safeFileName(partiesTitle(filePrefix, workerName, defendantName), '.xlsx');

  const exportExcel = async () => {
    setBusy(true);
    try {
      const data = ssot ?? (await load?.())?.ssot;
      if (!data) return;
      const r = await exportAndOpen(
        endpoint,
        { ssot: data },
        fileName,
        'Excel',
        'הייצוא נכשל',
      );
      if (r && r.headers.get('X-Appendix-Mismatch') !== '0') {
        message.warning('בקובץ יש סכום שונה מהתוצאות במסך. יש לבדוק אותו לפני השימוש.');
      }
    } catch {
      message.error('הייצוא נכשל');
    } finally {
      setBusy(false);
    }
  };

  return (
    <span className="export-pair">
      <Button type="primary" icon={<FileExcelOutlined />} loading={busy} onClick={exportExcel}>
        {label}
      </Button>
      <ShowInFolderButton fileName={fileName} />
    </span>
  );
};
