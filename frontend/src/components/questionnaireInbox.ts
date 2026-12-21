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
  in_wizard: boolean;
  in_lawpalace: boolean;
}

export interface InboxSummary {
  name: string;
  filled_at: string | null;
  lang: string;
  staff: boolean;
  sections: { title: string; rows: { q: string; a: string; arabic: boolean }[] }[];
  to_translate: number;
  missing: number;
  handover: boolean;
}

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
  setPath: (path: string) => call({ method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path }) }),
};
