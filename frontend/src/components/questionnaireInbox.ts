/** API of the questionnaires folder (backend/app/questionnaire_inbox.py). */

export interface InboxItem {
  file: string;
  name: string;
  id_number: string;
  filled_at: string | null;
  modified: number;
  staff: boolean;
  /** handed over by the staffer to the lawyer to continue (Hebrew-speaking client) */
  handover: boolean;
  /** required questions left unanswered */
  missing: number;
  /** industry and years of work, to tell clients apart */
  brief: string;
  in_wizard: boolean;
  /** the saved client this questionnaire belongs to (by ID number, else name) */
  case_id: string | null;
  /** the staffer uploaded answers that client has not seen yet */
  update: boolean;
  /** the client was made from a questionnaire (it can be updated and asked about) */
  from_questionnaire: boolean;
  /** questions the lawyer asked the staffer to complete */
  asked: number;
  in_lawpalace: boolean;
  /** nothing missing, not handed over, no red flag: ready for preparing the claim */
  ready: boolean;
  /** red flags that block preparing the claim (e.g. employer without ID number) */
  blocking: string[];
  /** days since the questionnaire was completed (last saved) */
  waiting_days: number;
  /** not ready and waiting a long time */
  stale: boolean;
  /** put to sleep until the client brings what is missing (by the lawyer or the staffer) */
  asleep: { at: string; reason: string; by: 'wizard' | 'staff' } | null;
  /** was asleep, and new answers arrived since */
  woke: boolean;
}

export interface InboxSummary {
  name: string;
  filled_at: string | null;
  lang: string;
  staff: boolean;
  sections: { id?: string; title: string; rows: { q: string; a: string; arabic: boolean; open?: boolean; mixed?: boolean }[] }[];
  to_translate: number;
  missing: number;
  handover: boolean;
}

export interface Change { id: string; q: string; old: string; new: string; added: boolean }
export interface AskInfo {
  case_id: string;
  note: string;
  sections: { title: string; items: { id: string; q: string; answer: string; marked: boolean }[] }[];
}

/** who the client and the defendant are, as the questionnaire says (a proposal to confirm) */
export interface ClientDetails {
  first_name: string;
  last_name: string;
  id_number: string;
  defendant_name: string;
  defendant_id: string;
  full_name: string;
}
export interface Preview { details: ClientDetails; content: string; existing_case_id: string | null }

export interface Inbox {
  path: string;
  exists: boolean;
  items: InboxItem[];
}

export interface SendSettings {
  /** office WhatsApp numbers the client sends the answers to (international form) + name in Arabic */
  send: { to: string; ar: string; he?: string }[];
  /** web address of the client questionnaire, when it is published; empty = send the file */
  page_url: string;
}

async function json<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) {
    const body = await r.json().catch(() => null);
    throw new Error(body?.detail || 'הפעולה נכשלה');
  }
  return r.json();
}

async function call(init?: RequestInit): Promise<Inbox> {
  const r = await fetch('/questionnaires/inbox', init);
  if (!r.ok) {
    const body = await r.json().catch(() => null);
    throw new Error(body?.detail || 'פעולת תיקיית השאלונים נכשלה');
  }
  return r.json();
}

export const questionnaireInbox = {
  list: () => call(),
  summary: async (file: string): Promise<InboxSummary> => {
    const r = await fetch(`/questionnaires/inbox/summary?file=${encodeURIComponent(file)}`);
    if (!r.ok) {
      const body = await r.json().catch(() => null);
      throw new Error(body?.detail || 'לא ניתן לקרוא את השאלון');
    }
    return r.json();
  },
  /** text of one questionnaire file, to continue it in the wizard's questionnaire */
  fileText: async (file: string): Promise<string> => {
    const r = await fetch(`/questionnaires/inbox/file?file=${encodeURIComponent(file)}`);
    if (!r.ok) {
      const body = await r.json().catch(() => null);
      throw new Error(body?.detail || 'לא ניתן לקרוא את השאלון');
    }
    return (await r.json()).text;
  },
  /** the office questionnaire page, to show inside the wizard */
  page: async (): Promise<string> => {
    const r = await fetch('/questionnaires/page');
    if (!r.ok) throw new Error('דף השאלון לא נמצא');
    return (await r.json()).html;
  },
  sendSettings: () => json<SendSettings>('/questionnaires/send-settings'),
  saveSendSettings: (body: SendSettings) => json<SendSettings>('/questionnaires/send-settings', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }),
  /** opens WhatsApp with the client (and, without a web address, shows the questionnaire file) */
  send: (phone: string) => json<{ chat: string; file: string; link: string }>('/questionnaires/send', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ phone }),
  }),
  changes: (file: string) => json<{ case_id: string; changes: Change[] }>(`/questionnaires/inbox/changes?file=${encodeURIComponent(file)}`),
  applyUpdate: (file: string, accept: string[]) => json<{ applied: number; case_id: string }>('/questionnaires/inbox/update', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ file, accept }),
  }),
  askInfo: (caseId: string) => json<AskInfo>(`/questionnaires/ask-info?case_id=${encodeURIComponent(caseId)}`),
  ask: (body: { case_id: string; ids: string[]; note: string; to: string }) => json<{ text: string; chat: string }>('/questionnaires/ask', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }),
  sleep: (file: string, reason: string) => json<{ asleep: unknown }>('/questionnaires/inbox/sleep', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ file, reason }),
  }),
  wake: (file: string) => json<{ asleep: null }>('/questionnaires/inbox/sleep', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ file, wake: true }),
  }),
  preview: (source: { file: string } | { content: string }) => json<Preview>('/questionnaires/preview', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(source),
  }),
  caseSummary: (caseId: string) => json<InboxSummary>(`/questionnaires/case-summary?case_id=${encodeURIComponent(caseId)}`),
  setPath: (path: string) => call({ method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path }) }),
};
