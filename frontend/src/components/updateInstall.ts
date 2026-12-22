/** Program update: check and install (backend/app/updates.py). Shared by the banner and Settings › עדכונים. */

export interface UpdateInfo {
  available: boolean;
  current: string;
  latest: string | null;
  notes: string | null;
  can_install: boolean;
  /** false: no connection to the update server, so "up to date" is unknown */
  reachable?: boolean;
}

export const RELEASES_PAGE = 'https://github.com/eilonmrubin-bit/claims-wizard-v2/releases/latest';

export const UPDATE_FAILED = 'העדכון לא הותקן, והתוכנה ממשיכה לפעול בגרסה הנוכחית. יש לבדוק את החיבור לאינטרנט ולנסות שוב.';

export async function checkForUpdate(): Promise<UpdateInfo | null> {
  try {
    const r = await fetch('/update/check', { cache: 'no-store' });
    return r.ok ? ((await r.json()) as UpdateInfo) : null;
  } catch {
    return null;
  }
}

/** After the swap the new program serves the same address; reload once it answers with the new version. */
async function waitForVersion(version: string) {
  for (let i = 0; i < 120; i++) {
    await new Promise((r) => setTimeout(r, 1000));
    try {
      const r = await fetch('/health', { cache: 'no-store' });
      if (r.ok && (await r.json()).version === version) {
        window.location.reload();
        return;
      }
    } catch {
      /* the old program has stopped and the new one is starting */
    }
  }
}

/**
 * Download and install. onRestarting is called once the download is done and the program restarts.
 * Throws an Error with a Hebrew message on failure.
 */
export async function installUpdate(onRestarting: () => void): Promise<void> {
  const r = await fetch('/update/apply', { method: 'POST' });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || UPDATE_FAILED);
  onRestarting();
  await waitForVersion(data.version);
}
