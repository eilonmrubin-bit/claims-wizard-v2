import { useEffect, useState } from 'react';
import type { DefendantDetails } from '../../types';
import { hub, type DefendantSuggestion } from '../../hub/api';

/** Defendant suggestions: asking the hub, and what a suggestion would change in the form. */

/** Fields a suggestion may fill. */
export type SuggestedField = 'name' | 'id_number' | 'address';
export type Proposal = Partial<Record<SuggestedField, string>>;

const WAIT_MS = 700;
const MIN_LETTERS = 3;

const squash = (s?: string | null) => (s ?? '').replace(/[\s"'׳״.,-]/g, '').toLowerCase();

/**
 * Defendants found in saved clients and earlier claims for the name typed (on this computer
 * only). Asks again a moment after typing stops.
 */
export function useDefendantSuggestions(name: string | undefined, caseId: string | null | undefined) {
  const [found, setFound] = useState<{ query: string; items: DefendantSuggestion[] }>({ query: '', items: [] });
  const query = (name ?? '').trim();
  const enough = query.replace(/\s/g, '').length >= MIN_LETTERS;
  useEffect(() => {
    if (!enough) return undefined;
    let live = true;
    const t = window.setTimeout(() => {
      hub.defendants(query, caseId ?? undefined)
        .then((items) => { if (live) setFound({ query, items }); })
        .catch(() => { if (live) setFound({ query, items: [] }); });
    }, WAIT_MS);
    return () => { live = false; window.clearTimeout(t); };
  }, [query, caseId, enough]);
  return enough && found.query === query ? found.items : [];
}

/**
 * What a suggestion would change: the full name, and the id number and address only where the
 * field is empty (a detail the user typed is never replaced).
 */
export function proposalFor(value: DefendantDetails, s: DefendantSuggestion | undefined): Proposal {
  if (!s) return {};
  const out: Proposal = {};
  if (s.name && squash(s.name) !== squash(value.name)) out.name = s.name;
  if (s.id_number && !(value.id_number ?? '').trim()) out.id_number = s.id_number;
  if (s.address && !(value.address ?? '').trim()) out.address = s.address;
  return out;
}
