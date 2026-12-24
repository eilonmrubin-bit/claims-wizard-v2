/** API of the questionnaires folder (backend/app/questionnaire_inbox.py). */

import type { SSOTInput } from '../types';
import { NOT_DONE } from '../app/notify';

export interface InboxItem {
  file: string;
  name: string;
  id_number: string;
  filled_at: string | null;
  modified: number;
  /** handed over by the staffer to the lawyer to continue (Hebrew-speaking client) */
  handover: boolean;
  /** required questions left unanswered */
  missing: number;
  /** industry and years of work, to tell clients apart */
  brief: string;
  in_wizard: boolean;
  /** the staffer saved answers that the client made from this questionnaire has not seen yet */
  update: boolean;
  in_lawpalace: boolean;
  /** nothing missing, not handed over, no red flag: ready for preparing the claim */
  ready: boolean;
  /** red flags that block preparing the claim (e.g. employer without ID number) */
  blocking: string[];
  /** answers that are not in the agreed format, not entered in the form */
  bad_answers: string[];
  /** days since the questionnaire was completed (last saved) */
  waiting_days: number;
  /** not ready and waiting a long time */
  stale: boolean;
  /** what the staffer is waiting for, when she put the questionnaire to sleep */
  asleep: string | null;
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

/** how to enter an answer; null for a question the wizard does not know */
export interface AnswerInputSpec {
  type: 'text' | 'number' | 'yesno' | 'choice' | 'month' | 'time' | 'days';
  options: { v: string; he: string }[];
}

/** where the questionnaire of an open client stands (backend app/questionnaire_status.py) */
export interface CaseStatus {
  state: 'complete' | 'review' | 'waiting' | 'handover' | 'asleep';
  /** days since the questionnaire was last saved; null when the file has no date */
  waiting_days: number | null;
  stale: boolean;
  asleep: string | null;
  update: boolean;
  filled_at: string | null;
  /** false: the file is not in the folder, so this is the copy kept in the client */
  from_folder: boolean;
  /** question = the question id in questionnaire_format.json */
  items: { kind: 'blocking' | 'missing' | 'bad_answer'; question: string; text: string; input: AnswerInputSpec | null }[];
  /** yellow flags not marked as handled yet */
  open_flags: number;
  /** details that are not in the form as the questionnaire filled them; section = form section key */
  differences: { label: string; questionnaire: string; form: string; section: string }[];
}

export interface Change { id: string; q: string; old: string; new: string; added: boolean }

/** who the client and the defendant are, as the questionnaire says (a proposal to confirm) */
export interface ClientDetails {
  first_name: string;
  last_name: string;
  id_number: string;
  defendant_name: string;
  defendant_id: string;
  full_name: string;
}
export interface Preview { details: ClientDetails; existing_case_id: string | null }

export interface Inbox {
  path: string;
  exists: boolean;
  items: InboxItem[];
  /** files that are not in the agreed format, with the reason */
  invalid: { file: string; reason: string }[];
}

async function json<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) {
    const body = await r.json().catch(() => null);
    throw new Error(body?.detail || NOT_DONE);
  }
  return r.json();
}

const send = (method: string, body: unknown): RequestInit =>
  ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
const of = (file: string) => `file=${encodeURIComponent(file)}`;

export const questionnaireInbox = {
  list: () => json<Inbox>('/questionnaires/inbox'),
  setPath: (path: string) => json<Inbox>('/questionnaires/inbox', send('PUT', { path })),
  summary: (file: string) => json<InboxSummary>(`/questionnaires/inbox/summary?${of(file)}`),
  preview: (file: string) => json<Preview>('/questionnaires/preview', send('POST', { file })),
  changes: (file: string) => json<{ case_id: string; changes: Change[] }>(`/questionnaires/inbox/changes?${of(file)}`),
  applyUpdate: (file: string, accept: string[]) =>
    json<{ applied: number; case_id: string }>('/questionnaires/inbox/update', send('POST', { file, accept })),
  caseStatus: (input: SSOTInput) => json<CaseStatus>('/questionnaires/case-status', send('POST', { input })),
  /** the form with one more answer entered (nothing is saved on the server) */
  caseAnswer: (input: SSOTInput, question: string, value: unknown) =>
    json<{ input: SSOTInput }>('/questionnaires/case-answer', send('POST', { input, question, value })),
  caseSummary: (caseId: string) => json<InboxSummary>(`/questionnaires/case-summary?case_id=${encodeURIComponent(caseId)}`),
};
