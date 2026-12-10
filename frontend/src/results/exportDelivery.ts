/**
 * Delivery of an exported Word/Excel file.
 *
 * In the Windows program the server saves the file in Documents\אשף התביעות and opens it
 * in Word/Excel itself: no download bar, no "Protected View", no searching in Downloads.
 * When a file of the same name was made from the same data, that file is opened as is; when the
 * data changed, it is replaced (if it is open in Word/Excel, the server asks to close it).
 * Elsewhere (development in a browser) the server answers the file and the browser downloads it.
 */
import { message } from 'antd';

/** Window event after an export was saved in the exports folder: { requested, saved } file names */
export const EXPORT_SAVED = 'claims-wizard:export-saved';

/** File name without characters Windows forbids, at most 120 characters plus the extension. */
export function safeFileName(base: string, ext: string): string {
  const safe = [...base].filter(c => c >= ' ').join('').replace(/[\\/:*?"<>|]+/g, '').replace(/\s+/g, ' ').trim();
  return `${safe.slice(0, 120)}${ext}`;
}

/** "<prefix> - X נ' Y" when both names exist, otherwise the prefix alone. */
export function partiesTitle(prefix: string, worker?: string | null, defendant?: string | null): string {
  const parts = [worker?.trim(), defendant?.trim()].filter(Boolean);
  return parts.length === 2 ? `${prefix} - ${parts[0]} נ' ${parts[1]}` : prefix;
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
    message.error(typeof err?.detail === 'string' ? err.detail : failText);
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
