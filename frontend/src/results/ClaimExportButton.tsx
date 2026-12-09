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

interface Props {
  ssot: { input?: object } & object;
  input?: SSOTInput;
  workerName?: string | null;
  defendantName?: string | null;
}

/** File name: "כתב תביעה - X נ' Y.docx", without characters Windows forbids. */
function fileName(worker?: string | null, defendant?: string | null): string {
  const parts = [worker?.trim(), defendant?.trim()].filter(Boolean);
  const base = parts.length === 2 ? `כתב תביעה - ${parts[0]} נ' ${parts[1]}` : 'כתב תביעה';
  const safe = [...base].filter(c => c >= ' ').join('').replace(/[\\/:*?"<>|]+/g, '').replace(/\s+/g, ' ').trim();
  return `${safe.slice(0, 120)}.docx`;
}

export const ClaimExportButton: React.FC<Props> = ({ ssot, input, workerName, defendantName }) => {
  const [busy, setBusy] = useState(false);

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
      const r = await fetch('/export/claim', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ssot: merged }),
      });
      if (!r.ok) {
        const err = await r.json().catch(() => null);
        message.error(typeof err?.detail === 'string' ? err.detail : 'הפקת כתב התביעה נכשלה');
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
    } catch {
      message.error('הפקת כתב התביעה נכשלה');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Button type="primary" icon={<FileWordOutlined />} loading={busy} onClick={exportClaim}>
      הפק כתב תביעה
    </Button>
  );
};
