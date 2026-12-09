/**
 * ExcelExportButton - ייצוא נספח חישובים לאקסל.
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
}

/** File name: "נספח חישובים - X נ' Y.xlsx", without characters Windows forbids. */
function fileName(worker?: string | null, defendant?: string | null): string {
  const parts = [worker?.trim(), defendant?.trim()].filter(Boolean);
  const base = parts.length === 2 ? `נספח חישובים - ${parts[0]} נ' ${parts[1]}` : 'נספח חישובים';
  const safe = [...base].filter(c => c >= ' ').join('').replace(/[\\/:*?"<>|]+/g, '').replace(/\s+/g, ' ').trim();
  return `${safe.slice(0, 120)}.xlsx`;
}

export const ExcelExportButton: React.FC<Props> = ({ ssot, workerName, defendantName }) => {
  const [busy, setBusy] = useState(false);

  const exportExcel = async () => {
    setBusy(true);
    try {
      const r = await fetch('/export/excel', {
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
      a.download = fileName(workerName, defendantName);
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
      if (r.headers.get('X-Appendix-Mismatch') !== '0') {
        message.warning('בנספח יש רכיב שהסכום שלו שונה מהתוצאות. יש לבדוק לפני הגשה.');
      }
    } catch {
      message.error('הייצוא נכשל');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Button type="primary" icon={<FileExcelOutlined />} loading={busy} onClick={exportExcel}>
      נספח חישובים לאקסל
    </Button>
  );
};
