/** Laptop → office sync: what the settings and the clients list both show (backend app/case_sync.py). */

export interface SyncSettings {
  main: string | null;
  last_sync: string | null;
  last_result: { uploaded: number; left: number } | null;
  /** false: this computer itself saves its clients in the shared folder */
  available: boolean;
}

export type ConnectionStatus = 'not_set' | 'connected' | 'read_only' | 'disconnected' | 'direct';

export const CONNECTION_TEXT: Record<ConnectionStatus, string> = {
  not_set: 'לא הוגדרה תיקיית משרד',
  connected: 'מחובר',
  read_only: 'מחובר, אבל אין הרשאה לשמור בתיקייה',
  disconnected: 'לא מחובר',
  direct: 'מחובר. המחשב הזה עובד ישירות בתיקיית המשרד, ואין צורך בסנכרון.',
};

export const fetchSyncSettings = (): Promise<SyncSettings> => fetch('/cases/sync').then((r) => r.json());

export function formatWhen(iso?: string | null): string {
  const d = new Date(iso ?? '');
  if (Number.isNaN(d.getTime())) return '';
  const p = (n: number) => String(n).padStart(2, '0');
  return `${p(d.getDate())}.${p(d.getMonth() + 1)}.${d.getFullYear()} בשעה ${p(d.getHours())}:${p(d.getMinutes())}`;
}

/** "סונכרן לאחרונה ב-...": the last sync and its result */
export function lastSyncText(s: SyncSettings): string {
  if (!s.last_sync) return 'עדיין לא סונכרן';
  const n = s.last_result?.uploaded;
  const result = n === undefined ? '' : n === 0 ? ' לא היו לקוחות להעלות.' : n === 1 ? ' הועלה לקוח אחד.' : ` הועלו ${n} לקוחות.`;
  return `סונכרן לאחרונה ב-${formatWhen(s.last_sync)}.${result}`;
}
