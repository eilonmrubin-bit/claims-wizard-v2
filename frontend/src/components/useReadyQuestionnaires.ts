import { useEffect, useState } from 'react';
import { questionnaireInbox } from './questionnaireInbox';
import type { InboxItem } from './questionnaireInbox';

/** Ready questionnaires in the Drive folder (the home card's number). */
export function useReadyQuestionnaires() {
  const [items, setItems] = useState<InboxItem[]>([]);
  const [folder, setFolder] = useState<{ set: boolean; found: boolean }>({ set: true, found: true });
  const load = () => questionnaireInbox.list().then((r) => {
    setFolder({ set: !!r.path, found: r.exists });
    setItems(r.items);
  }).catch(() => setItems([]));
  useEffect(() => { load(); }, []);
  const fresh = items.filter((i) => !i.in_wizard && !i.in_lawpalace);
  const ready = fresh.filter((i) => i.ready && !i.asleep).sort((a, b) => b.waiting_days - a.waiting_days);
  const pending = fresh.filter((i) => !i.ready && !i.asleep);
  return { ready, pending, folder, load };
}
