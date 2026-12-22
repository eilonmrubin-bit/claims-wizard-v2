/**
 * Delivery of an exported Word/Excel file.
 *
 * In the Windows program the server saves the file in Documents\אשף התביעות and opens it
 * in Word/Excel itself: no download bar, no "Protected View", no searching in Downloads.
 * When a file of the same name was made from the same data, that file is opened as is; when the
 * data changed, it is replaced (if it is open in Word/Excel, the server asks to close it).
 * Elsewhere (development in a browser) the server answers the file and the browser downloads it.
 */
import { Modal, message } from 'antd';
import type { SSOTInput } from '../types';
import { showError } from '../app/notify';

/** Window event after an export was saved in the exports folder: { requested, saved } file names */
export const EXPORT_SAVED = 'claims-wizard:export-saved';

/** File name without characters Windows forbids, at most 120 characters plus the extension. */
export function safeFileName(base: string, ext: string): string {
  const safe = [...base].filter(c => c >= ' ').join('').replace(/[\\/:*?"<>|]+/g, '').replace(/\s+/g, ' ').trim();
  return `${safe.slice(0, 120)}${ext}`;
}

/**
 * The results with the descriptive details (names, ids, addresses, further defendants, claim
 * wording) taken from the form as it is now: they do not affect the calculation, so they can be
 * changed after it without recalculating. Every export must use them, not the copy saved in the
 * results (that copy is from the last calculation and may still be empty).
 */
export function withCurrentDetails<T extends { input?: object }>(ssot: T, input?: SSOTInput | null): T {
  if (!input || !ssot.input) return ssot;
  return {
    ...ssot,
    input: {
      ...ssot.input,
      case_metadata: input.case_metadata,
      personal_details: input.personal_details,
      defendant_details: input.defendant_details,
      additional_defendants: input.additional_defendants,
      claim_document: input.claim_document,
    },
  };
}

/** Plaintiff and defendant names from the form ("" when not filled). */
export function formNames(input?: SSOTInput | null): { worker: string; defendant: string; caseName: string } {
  const pd = input?.personal_details;
  const worker = [pd?.first_name, pd?.last_name].map(x => x?.trim()).filter(Boolean).join(' ');
  return {
    worker,
    defendant: input?.defendant_details?.name?.trim() || '',
    caseName: input?.case_metadata?.case_name?.trim() || '',
  };
}

/**
 * "<prefix> - X נ' Y" when both names exist, "<prefix> - X" with one of them, otherwise
 * "<prefix> - <case name>". Every client gets its own file name: with one shared name ("נספח
 * חישובים.xlsx" for every client without a defendant) a file of another client that was still
 * open in Excel/Word was shown instead of the new one.
 */
export function partiesTitle(prefix: string, worker?: string | null, defendant?: string | null, caseName?: string | null): string {
  const parts = [worker?.trim(), defendant?.trim()].filter(Boolean);
  if (parts.length === 2) return `${prefix} - ${parts[0]} נ' ${parts[1]}`;
  const one = parts[0] || caseName?.trim();
  return one ? `${prefix} - ${one}` : prefix;
}

/**
 * POST the export request and deliver the result. Answers the Response (for headers),
 * or null on failure (an error message was already shown).
 */
export async function exportAndOpen(
  endpoint: string,
  body: Record<string, unknown>,
  fileName: string,
  program: 'Word' | 'Excel',
  failText: string,
): Promise<Response | null> {
  const r = await fetch(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...body, open: true, file_name: fileName }),
  });
  if (!r.ok) {
    const err = await r.json().catch(() => null);
    const detail = typeof err?.detail === 'string' ? err.detail : failText;
    // A document that does not match the calculation is a bug in the program: it is not produced,
    // and the message stays until it is read (user, 21.12.2026)
    if (r.status === 500 && detail.startsWith('תקלה פנימית')) {
      Modal.error({ title: 'המסמך לא הופק', content: detail, okText: 'הבנתי' });
    } else {
      showError(detail);
    }
    return null;
  }
  if ((r.headers.get('Content-Type') || '').includes('application/json')) {
    const info = await r.clone().json().catch(() => null);
    if (info?.opened) {
      message.success(
        info.status === 'existing'
          ? `הקובץ הקיים נפתח ב-${program}, כי הנתונים לא השתנו מאז שנוצר.`
          : info.status === 'replaced'
            ? `הנתונים השתנו, ולכן הקובץ הישן הוחלף בחדש. הוא נפתח ב-${program}.`
            : `הקובץ נפתח ב-${program}. הוא נשמר בתיקייה מסמכים › אשף התביעות.`,
      );
      window.dispatchEvent(new CustomEvent(EXPORT_SAVED, { detail: { requested: fileName, saved: info.file_name } }));
      return r;
    }
  }
  const blob = await r.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = fileName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
  return r;
}
