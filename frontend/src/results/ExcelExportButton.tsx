/**
 * ExcelExportButton - ייצוא לאקסל (נספח חישובים, או קובץ התחשיבים החלופיים).
 *
 * שולח את תוצאות החישוב לשרת (POST /export/excel), שמפיק קובץ xlsx:
 * גיליון ריכוז + גיליון לכל זכות, עם נוסחאות. אין חישוב בפרונט.
 */

import { useState } from 'react';
import { Button, message } from 'antd';
import { FileExcelOutlined } from '@ant-design/icons';

interface Props {
  ssot: unknown;
  workerName?: string | null;
  defendantName?: string | null;
  /** Default: the court appendix. The alternatives file uses /export/excel/alternatives. */
  endpoint?: string;
  label?: string;
  filePrefix?: string;
}

/** File name: "נספח חישובים - X נ' Y.xlsx", without characters Windows forbids. */
function fileName(prefix: string, worker?: string | null, defendant?: string | null): string {
  const parts = [worker?.trim(), defendant?.trim()].filter(Boolean);
  const base = parts.length === 2 ? `${prefix} - ${parts[0]} נ' ${parts[1]}` : prefix;
  const safe = [...base].filter(c => c >= ' ').join('').replace(/[\\/:*?"<>|]+/g, '').replace(/\s+/g, ' ').trim();
  return `${safe.slice(0, 120)}.xlsx`;
}

export const ExcelExportButton: React.FC<Props> = ({
  ssot, workerName, defendantName,
  endpoint = '/export/excel', label = 'נספח חישובים לאקסל', filePrefix = 'נספח חישובים',
}) => {
  const [busy, setBusy] = useState(false);

  const exportExcel = async () => {
    setBusy(true);
    try {
      const r = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ssot }),
      });
      if (!r.ok) {
        const err = await r.json().catch(() => null);
        message.error(typeof err?.detail === 'string' ? err.detail : 'הייצוא נכשל');
        return;
      }
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = fileName(filePrefix, workerName, defendantName);
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
      if (r.headers.get('X-Appendix-Mismatch') !== '0') {
        message.warning('בקובץ יש סכום שונה מהתוצאות. יש לבדוק לפני שימוש.');
      }
    } catch {
      message.error('הייצוא נכשל');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Button type="primary" icon={<FileExcelOutlined />} loading={busy} onClick={exportExcel}>
      {label}
    </Button>
  );
};
