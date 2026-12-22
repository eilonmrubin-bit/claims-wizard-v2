/** A client kept in two versions after a sync (backend app/case_versions.py): the computer each
 *  was written on, and an explanation the first time each pair is shown on this computer. */
import { Modal } from 'antd';
import { caseTitle, type CaseListItem } from './clientList';

export interface VersionGroup {
  id: string;
  clients: { case_id: string; computer: string; saved_at: string }[];
}

const SEEN_KEY = 'cw-versions-seen';

export const fetchVersionGroups = (): Promise<VersionGroup[]> =>
  fetch('/cases/versions').then((r) => r.json()).then((d) => d.groups ?? []).catch(() => []);

/** case_id → the computer that version was written on */
export const versionComputers = (groups: VersionGroup[]) =>
  new Map(groups.flatMap((g) => g.clients.map((c) => [c.case_id, c.computer] as const)));

function seen(): string[] {
  try {
    const ids = JSON.parse(localStorage.getItem(SEEN_KEY) ?? '[]');
    return Array.isArray(ids) ? ids : [];
  } catch {
    return [];
  }
}

// A third version of the same client is something new to explain
const keyOf = (g: VersionGroup) => `${g.id}:${g.clients.length}`;

/** Explain the pairs not yet explained on this computer. They count as seen once closed. */
export function explainNewVersions(groups: VersionGroup[], cases: CaseListItem[]) {
  const known = seen();
  const fresh = groups.filter((g) => !known.includes(keyOf(g)));
  const names = fresh.flatMap((g) => cases.filter((c) => c.case_id === g.clients[0].case_id).map(caseTitle));
  if (!names.length) return;
  Modal.warning({
    title: names.length === 1 ? 'ללקוח אחד יש כמה גרסאות' : `ל-${names.length} לקוחות יש כמה גרסאות`,
    okText: 'הבנתי',
    width: 560,
    content: (
      <>
        <p>{names.map((n, i) => <span key={i}>{i > 0 && ', '}<b><bdi>{n}</bdi></b></span>)}</p>
        <p>
          {names.length === 1 ? 'הלקוח נערך' : 'הלקוחות נערכו'} ביותר ממחשב אחד בין סנכרון לסנכרון. כדי שלא יאבד מידע, כל הגרסאות נשמרו
          באותו תיק, ולצד כל אחת מופיע שם המחשב שבו נכתבה.
        </p>
        <p>יש להשוות בין הגרסאות, להשלים בגרסה הנכונה את מה שחסר בה, ולמחוק את האחרת.</p>
      </>
    ),
    onOk: () => localStorage.setItem(SEEN_KEY, JSON.stringify([...seen(), ...fresh.map(keyOf)])),
  });
}
