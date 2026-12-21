/** The hub (/hub API): shared settings, the local library + search, and the tool shelf. */

export interface Lawyer { name: string; license: string }
export interface SharedSettings {
  office: { name: string; address: string; phone: string; fax: string; email: string; lawyers: Lawyer[] };
  documents: { font: string; font_size: number; line_spacing: number; align: 'justify' | 'right'; headings_bold: boolean };
  wording_rules: string[];
}
export type ToolPermission = 'clients' | 'library';
export interface HubTool {
  id: string; name: string; command: string; args: string[]; kind: 'program' | 'address';
  /** What the tool may read through the hub. Missing = clients only. */
  permissions?: ToolPermission[];
}
export interface AccessLogEntry {
  time: string; user: string; tool: string; action: string; allowed: boolean; client_id?: string; results?: number;
}
export interface LibraryRoot { path: string; label: string; exists: boolean }
export interface LibraryStatus {
  clients: number; documents: number; documents_with_text: number;
  last_indexed: string | null; running: boolean; error: string | null;
  /** Folders of היכל המשפט named from its database: clients and cases. */
  lawpalace_clients?: number; lawpalace_cases?: number;
}
export interface SearchHit {
  kind: 'client' | 'document' | 'folder';
  documents?: number;
  terms?: string[];
  title: string;
  case_id?: string;
  subtitle?: string;
  path?: string;
  folder?: string;
  ext?: string;
  snippet?: string;
  modified?: string;
  client_id?: string | null;
  /** Document: the היכל המשפט client and case it is filed under. */
  case?: string;
  /** Folder: "lawpalace" when it is a folder of היכל המשפט, shown by its client's name. */
  source?: string;
}

/** A defendant found in saved clients and earlier claims (suggestion for the form). */
export interface DefendantSuggestion {
  name: string | null;
  id_number: string | null;
  address: string | null;
  other_names: string[];
  other_addresses: string[];
  count: number;
  clients: number;
  claims: number;
  last_date: string;
  sources: { kind: 'client' | 'claim'; title: string; date: string; case_id?: string; path?: string; folder?: string }[];
}

/** Fired on window when the tool list changes (the home screen shows it). */
export const TOOLS_CHANGED = 'hub-tools-changed';

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) {
    let detail = 'הפעולה נכשלה';
    try { detail = (await r.json()).detail ?? detail; } catch { /* keep the general message */ }
    throw new Error(typeof detail === 'string' ? detail : 'הפעולה נכשלה');
  }
  return r.json() as Promise<T>;
}

const json = (method: string, body: unknown): RequestInit => ({
  method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
});

export const hub = {
  settings: () => call<SharedSettings>('/hub/settings'),
  saveSettings: (changes: Partial<SharedSettings>) => call<SharedSettings>('/hub/settings', json('PUT', changes)),
  tools: () => call<{ tools: HubTool[] }>('/hub/tools').then((r) => r.tools),
  saveTools: (tools: HubTool[]) => call<{ tools: HubTool[] }>('/hub/tools', json('PUT', { tools })).then((r) => r.tools),
  openTool: (id: string, clientId?: string) => call(`/hub/tools/${encodeURIComponent(id)}/open`, json('POST', { client_id: clientId ?? null })),
  roots: () => call<{ roots: LibraryRoot[] }>('/hub/library/roots').then((r) => r.roots),
  saveRoots: (roots: { path: string; label?: string }[]) =>
    call<{ roots: LibraryRoot[] }>('/hub/library/roots', json('PUT', { roots })).then((r) => r.roots),
  status: () => call<LibraryStatus>('/hub/library/status'),
  refresh: () => call<{ started: boolean }>('/hub/library/refresh', { method: 'POST' }),
  search: (q: string, kind?: 'folders') =>
    call<{ results: SearchHit[]; marks: [string, string] }>(`/hub/search?q=${encodeURIComponent(q)}${kind ? `&kind=${kind}` : ''}`),
  industries: () => call<{ industries: { id: string; name: string; terms: string[] }[] }>('/hub/industries').then((r) => r.industries),
  searchIndustry: (industry: string) =>
    call<{ results: SearchHit[] }>(`/hub/search/industry?industry=${encodeURIComponent(industry)}`).then((r) => r.results),
  openFolder: (path: string) => call('/hub/folders/open', json('POST', { path })),
  openDocument: (path: string) => call('/hub/documents/open', json('POST', { path })),
  clients: () => call<{ clients: { case_id: string; case_name: string }[] }>('/hub/clients').then((r) => r.clients),
  accessLog: () => call<{ entries: AccessLogEntry[] }>('/hub/access-log?limit=100').then((r) => r.entries),
  lawpalace: () => call<{ path: string; exists: boolean }>('/hub/lawpalace'),
  saveLawpalace: (path: string) => call<{ path: string; exists: boolean }>('/hub/lawpalace', json('PUT', { path })),
  checkLawpalace: () => call<{ report: string; databases: number; tables: number; doc_folders: number }>('/hub/lawpalace/check', { method: 'POST' }),
  defendants: (q: string, exclude?: string) =>
    call<{ suggestions: DefendantSuggestion[] }>(
      `/hub/defendants?q=${encodeURIComponent(q)}${exclude ? `&exclude=${encodeURIComponent(exclude)}` : ''}`,
    ).then((r) => r.suggestions),
  pick: (kind: 'folder' | 'program') => call<{ path: string | null }>('/hub/pick', json('POST', { kind })).then((r) => r.path),
};

/** Split a snippet at the [[ ]] marks into plain and matched parts. */
export function snippetParts(text: string, [open, close]: [string, string]): { text: string; hit: boolean }[] {
  const parts: { text: string; hit: boolean }[] = [];
  let rest = text;
  while (rest) {
    const a = rest.indexOf(open);
    if (a < 0) { parts.push({ text: rest, hit: false }); break; }
    const b = rest.indexOf(close, a + open.length);
    if (b < 0) { parts.push({ text: rest, hit: false }); break; }
    if (a > 0) parts.push({ text: rest.slice(0, a), hit: false });
    parts.push({ text: rest.slice(a + open.length, b), hit: true });
    rest = rest.slice(b + close.length);
  }
  return parts;
}

/** ISO date-time → DD.MM.YYYY */
export function displayDate(iso?: string | null): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? '');
  return m ? `${m[3]}.${m[2]}.${m[1]}` : '';
}
