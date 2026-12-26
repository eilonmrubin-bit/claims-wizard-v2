/**
 * Dates that follow the period they were taken from ("הצמדה", user decision 24.12.2026).
 * A pattern and a salary tier follow employment periods (`snap_ids`: first start to last end);
 * and so does a period of severance deposits, whose start can follow the age of the pension order instead
 * (depositDates.ts); a lodging period follows one employment period or one pattern (`snap_to`, `snap_ref_id`).
 * Each date stands alone: it is attached while it equals the source's date, so typing another
 * date detaches it and leaves the other one attached. Nothing moves when a client is opened.
 */
import type { EmploymentPeriod, LodgingPeriod, SSOTInput } from '../types';
import { depositPeriodsOf, pensionAgeDate, type DepositPeriod } from './depositDates';

interface Dated { id: string; start: string | null; end: string | null }
interface Span { start: string; end: string }
type Edges = { start: boolean; end: boolean };

/** First start to last end of the sources with these ids. null = none of them exists */
export function spanOf(ids: string[], sources: Dated[]): Span | null {
  const found = sources.filter((s) => ids.includes(s.id));
  if (found.length === 0) return null;
  return {
    start: found.map((s) => s.start).filter(Boolean).sort()[0] ?? '',
    end: found.map((s) => s.end).filter(Boolean).sort().at(-1) ?? '',
  };
}

const edges = (item: Dated, span: Span | null): Edges => ({
  start: !!span && (item.start ?? '') === span.start,
  end: !!span && (item.end ?? '') === span.end,
});

const lodgingSource = (p: LodgingPeriod, input: SSOTInput): [ids: string[], sources: Dated[]] => [
  p.snap_to && p.snap_ref_id ? [p.snap_ref_id] : [],
  p.snap_to === 'work_pattern' ? input.work_patterns : input.employment_periods,
];

/** Moves the attached dates of `item` from the source's old dates to its new ones */
function follow<T extends Dated>(item: T, ids: string[], before: Dated[], after: Dated[]): T {
  const from = spanOf(ids, before);
  const to = spanOf(ids, after);
  if (!from || !to) return item;
  const attached = edges(item, from);
  const start = attached.start ? to.start : item.start;
  const end = attached.end ? to.end : item.end;
  return (start ?? '') === (item.start ?? '') && (end ?? '') === (item.end ?? '') ? item : { ...item, start, end };
}

export type Followers = { id: string; start: string; end: string; snap_ids?: string[] };

/** Drops links to deleted periods, and a link that no date follows any more */
function prune<T extends Followers>(item: T, periods: EmploymentPeriod[]): T {
  if (!item.snap_ids) return item;
  const ids = item.snap_ids.filter((id) => periods.some((p) => p.id === id));
  const on = edges(item, spanOf(ids, periods));
  if (!on.start && !on.end) {
    const { snap_ids: _gone, ...rest } = item;
    return rest as T;
  }
  return ids.length === item.snap_ids.length ? item : { ...item, snap_ids: ids };
}

/** The form after an edit, with every attached date moved along */
export function settleSnaps(prev: SSOTInput, next: SSOTInput): SSOTInput {
  return settleDeposits(prev, settlePeriods(prev, next));
}

/** The severance deposit periods, by the employment periods and by the age */
function settleDeposits(prev: SSOTInput, next: SSOTInput): SSOTInput {
  const rows = depositPeriodsOf(next);
  if (!rows.some((r) => r.from_age || r.snap_ids)) return next;
  const [was, is] = [pensionAgeDate(prev), pensionAgeDate(next)];
  const moved = keep(rows, (row) => {
    const item = { ...row, id: '' };
    const followed = prune(follow(item, item.snap_ids ?? [], prev.employment_periods, next.employment_periods), next.employment_periods);
    let out: DepositPeriod = followed;
    if (row.from_age) {
      // attached while the start is that birthday (a birth year being typed gives none for a moment);
      // a start typed by hand detaches it
      const byAge = !was || row.start === was || row.start === is;
      out = { ...followed, start: byAge && is ? is : row.start, from_age: byAge || undefined };
    }
    const same = out.start === row.start && out.end === row.end && out.snap_ids === row.snap_ids && out.from_age === row.from_age;
    return same ? row : { start: out.start, end: out.end, snap_ids: out.snap_ids, from_age: out.from_age };
  });
  if (moved === rows) return next;
  const rsi = next.right_specific_inputs;
  return { ...next, right_specific_inputs: { ...rsi, severance: { ...rsi.severance, deposit_periods: moved } } };
}

/** The patterns, the salary tiers and the lodging periods */
function settlePeriods(prev: SSOTInput, next: SSOTInput): SSOTInput {
  const before = prev.employment_periods;
  const after = next.employment_periods;
  if (before === after && prev.work_patterns === next.work_patterns
    && prev.salary_tiers === next.salary_tiers && prev.lodging_input === next.lodging_input) return next;
  const move = <T extends Followers>(items: T[]): T[] => keep(items, (i) => prune(follow(i, i.snap_ids ?? [], before, after), after));
  const settled = { ...next, work_patterns: move(next.work_patterns), salary_tiers: move(next.salary_tiers) };
  if (settled.lodging_input) {
    const periods = keep(settled.lodging_input.periods, (p) => {
      const [ids, sources] = lodgingSource(p, prev);
      const moved = follow(p, ids, sources, lodgingSource(p, settled)[1]);
      const on = attachedDates(moved, settled);
      return moved.snap_to && !on.start && !on.end ? { ...moved, snap_to: null, snap_ref_id: null } : moved;
    });
    if (periods !== settled.lodging_input.periods) settled.lodging_input = { ...settled.lodging_input, periods };
  }
  return settled;
}

/** The same array when nothing changed, so an unrelated edit does not touch these fields */
function keep<T>(items: T[], change: (item: T) => T): T[] {
  const changed = items.map(change);
  return changed.some((item, i) => item !== items[i]) ? changed : items;
}

/** Which dates of a pattern, a tier or a lodging period are attached now */
export function attachedDates(item: Followers | LodgingPeriod, input: SSOTInput): Edges {
  const [ids, sources] = 'visit_groups' in item
    ? lodgingSource(item, input)
    : [item.snap_ids ?? [], input.employment_periods];
  return edges(item, spanOf(ids, sources));
}
