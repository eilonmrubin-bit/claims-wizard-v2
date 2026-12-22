import { useEffect, useState } from 'react';
import { questionnaireInbox } from './questionnaireInbox';
import type { Inbox } from './questionnaireInbox';

const EMPTY: Inbox = { path: '', exists: false, items: [], invalid: [] };

/** The questionnaires in the Drive folder, as "לקוח חדש" shows them. */
export function useReadyQuestionnaires() {
  const [inbox, setInbox] = useState<Inbox | null>(null);
  const load = () => questionnaireInbox.list().then(setInbox).catch(() => setInbox(EMPTY));
  useEffect(() => { load(); }, []);
  const { path, exists, items, invalid } = inbox ?? EMPTY;
  const fresh = items.filter((i) => !i.in_wizard && !i.in_lawpalace);
  return {
    ready: fresh.filter((i) => i.ready).sort((a, b) => b.waiting_days - a.waiting_days),
    pending: fresh.filter((i) => !i.ready),
    updates: items.filter((i) => i.in_wizard && i.update),
    inLawPalace: items.filter((i) => !i.in_wizard && i.in_lawpalace).length,
    invalid,
    /** until the list arrives the folder counts as fine, so no warning flashes */
    folder: { set: !inbox || !!path, found: !inbox || exists },
    load,
  };
}
