/** API of the questionnaires folder (backend/app/questionnaire_inbox.py). */

export interface InboxItem {
  file: string;
  name: string;
  id_number: string;
  filled_at: string | null;
  modified: number;
  staff: boolean;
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
}

export interface Inbox {
  path: string;
  exists: boolean;
  items: InboxItem[];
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
  setPath: (path: string) => call({ method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path }) }),
};
