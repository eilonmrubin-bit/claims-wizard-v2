/**
 * Intake data (קליטה) attached to a case by an external intake tool (e.g. a WhatsApp bot):
 * evidence the client sent, claims not yet proven, and flags to check.
 * Saved with the case, shown in the "קליטה" tab, never used by the calculation.
 * The data comes from outside, so every part is read defensively.
 */
import type { WorkPattern } from '../../types';


export type IntakeTopic =
  | 'employer' | 'employment_period' | 'work_hours' | 'salary' | 'salary_change' | 'termination';

export interface IntakeEvidence {
  topic?: IntakeTopic | string;
  description?: string;
  file_name?: string;
  covers_from?: string | null;
  covers_to?: string | null;
}

export interface IntakeUnprovenClaim {
  topic?: IntakeTopic | string;
  claim?: string;
  reason?: string;
}

export interface IntakeFlag {
  /** red: blocks the claim; yellow: to clarify with the client */
  severity?: 'red' | 'yellow' | string;
  type?: string;
  text?: string;
  /** yellow, in a client opened from the questionnaire: the user marked it as seen to */
  handled?: boolean;
}

export interface IntakeData {
  source?: string;
  collected_at?: string;
  evidence?: IntakeEvidence[];
  unproven_claims?: IntakeUnprovenClaim[];
  flags?: IntakeFlag[];
  transcript_he_url?: string | null;
  /** the questionnaire the client was opened from (backend app/questionnaire_sync.snapshot) */
  questionnaire?: Record<string, unknown>;
}

export const TOPIC_LABELS: Record<string, string> = {
  employer: 'מעסיק',
  employment_period: 'תקופת העבודה',
  work_hours: 'שעות עבודה',
  salary: 'שכר',
  salary_change: 'שינוי שכר',
  termination: 'סיום העבודה',
};

export const SOURCE_LABELS: Record<string, string> = {
  whatsapp_bot: 'בוט ווטסאפ',
  questionnaire: 'שאלון קליטה',
};

export const topicLabel = (topic: unknown): string =>
  typeof topic === 'string' ? TOPIC_LABELS[topic] ?? topic : '';

const isObject = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);

const str = (v: unknown): string | undefined =>
  typeof v === 'string' && v.trim() ? v.trim() : undefined;

const list = <T,>(v: unknown, pick: (o: Record<string, unknown>) => T): T[] =>
  Array.isArray(v) ? v.filter(isObject).map(pick) : [];

/** Intake data read safely from a case input; null when there is none to show */
export function readIntake(raw: unknown): Required<Pick<IntakeData, 'evidence' | 'unproven_claims' | 'flags'>> & IntakeData | null {
  if (!isObject(raw)) return null;
  const evidence = list(raw.evidence, (o) => ({
    topic: str(o.topic),
    description: str(o.description),
    file_name: str(o.file_name),
    covers_from: str(o.covers_from),
    covers_to: str(o.covers_to),
  }));
  const unproven_claims = list(raw.unproven_claims, (o) => ({
    topic: str(o.topic), claim: str(o.claim), reason: str(o.reason),
  }));
  // Red flags first, then yellow, then any other; order within each kept
  const rank = (s?: string) => (s === 'red' ? 0 : s === 'yellow' ? 1 : 2);
  const flags = list(raw.flags, (o) => ({ severity: str(o.severity), type: str(o.type), text: str(o.text), ...(o.handled === true ? { handled: true } : {}) }))
    .map((f, i) => ({ f, i }))
    .sort((a, b) => rank(a.f.severity) - rank(b.f.severity) || a.i - b.i)
    .map(({ f }) => f);
  const source = str(raw.source);
  const collected_at = str(raw.collected_at);
  const transcript_he_url = str(raw.transcript_he_url) ?? null;
  if (!evidence.length && !unproven_claims.length && !flags.length && !source && !collected_at && !transcript_he_url) {
    return null;
  }
  return { source, collected_at, evidence, unproven_claims, flags, transcript_he_url };
}

/** The client was opened from the intake questionnaire */
export const hasQuestionnaire = (raw: unknown): boolean => isObject(raw) && isObject(raw.questionnaire);

/** Red flags of the questionnaire not yet settled in the form (same rule as backend questionnaire_status) */
export function openRedFlags(input: {
  intake?: unknown;
  defendant_details?: { id_number?: string | null } | null;
  employment_periods?: { start?: string | null; end?: string | null }[] | null;
  work_patterns?: WorkPattern[] | null;
}): number {
  const periods = input.employment_periods ?? [];
  const patterns = input.work_patterns ?? [];
  const settled: Record<string, boolean> = {
    employer_id: !!input.defendant_details?.id_number?.trim(),
    employment_period: periods.length > 0 && periods.every((p) => !!p.start && !!p.end),
    hours_periods: patterns.length > 0 && patterns.every((p) => (p.pattern_type ?? 'weekly_simple') !== 'weekly_simple' || !!p.work_days?.length),
  };
  return readIntake(input.intake)?.flags.filter((f) => f.severity === 'red' && !settled[f.type ?? '']).length ?? 0;
}

/** Yellow flags of the questionnaire the user has not marked as handled (only a client opened from one) */
export const openYellowFlags = (raw: unknown): number =>
  hasQuestionnaire(raw) ? readIntake(raw)?.flags.filter((f) => f.severity === 'yellow' && !f.handled).length ?? 0 : 0;

/** The intake with one flag marked as handled, or opened again */
export function withFlagHandled(raw: unknown, flag: IntakeFlag, handled: boolean): unknown {
  if (!isObject(raw) || !Array.isArray(raw.flags)) return raw;
  return {
    ...raw,
    flags: raw.flags.map((f) => {
      if (!isObject(f) || f.type !== flag.type || f.text !== flag.text) return f;
      const { handled: _, ...rest } = f;
      return handled ? { ...rest, handled: true } : rest;
    }),
  };
}

/** How many red flags (shown on the tab label) */
export const redFlagCount = (raw: unknown): number =>
  readIntake(raw)?.flags.filter((f) => f.severity === 'red').length ?? 0;
