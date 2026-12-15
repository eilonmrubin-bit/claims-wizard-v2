import { useEffect, useState } from 'react';
import type { DefendantKind, DefendantRole } from '../../types';

/** What the server detected from the name and id: company / male / female / person (gender unknown) */
export type Detected = DefendantKind | 'person' | null;

export function useDetected(name?: string, idNumber?: string): Detected {
  const [found, setFound] = useState<Detected>(null);
  const empty = !(name || '').trim() && !(idNumber || '').trim();
  useEffect(() => {
    if (empty) return undefined;
    const ctrl = new AbortController();
    const timer = window.setTimeout(() => {
      fetch('/defendant/detect', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: name || '', id_number: idNumber || '' }),
        signal: ctrl.signal,
      })
        .then((r) => r.json())
        .then((d) => setFound(d.kind ?? null))
        .catch(() => undefined);
    }, 300);
    return () => {
      window.clearTimeout(timer);
      ctrl.abort();
    };
  }, [name, idNumber, empty]);
  return empty ? null : found;
}

/** The type the claim will use, as the server decides it at export (defendant_type.resolve). */
export function shownKind(
  kind: DefendantKind | undefined,
  legacyGender: 'male' | 'female' | undefined,
  found: Detected,
  role: DefendantRole | undefined,
): DefendantKind {
  if (kind) return kind;
  if (legacyGender === 'male') return 'male';
  if (legacyGender === 'female') {
    return found === 'male' || found === 'female' || found === 'person' || role === 'owner' ? 'female' : 'company';
  }
  if (found === 'company' || found === 'male' || found === 'female') return found;
  if (found === 'person' || role === 'owner') return 'male';
  return 'company';
}

/** The note under the choice, while it was not made by hand. */
export function detectedNote(found: Detected, hasName: boolean): string | undefined {
  if (found === 'company') return 'זוהתה חברה לפי השם או המספר.';
  if (found === 'male' || found === 'female') return 'זוהה לפי השם הפרטי.';
  if (found === 'person') return 'זוהה אדם פרטי. יש לבחור גבר או אישה.';
  return hasName ? 'לא זוהה אם זו חברה או אדם. יש לבחור.' : undefined;
}

