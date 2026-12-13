/**
 * Entries read from the screen when the search opens: every field label of the form
 * (also fields without a "?"), and the sections of the results screen as they are now.
 */
import { fieldHelp, sectionHelp } from '../helpTexts';
import type { HelpContent } from '../components/Help';
import { FORM_SECTIONS } from '../app/constants';
import { guideAnchor } from '../guide/anchors';
import { normalize } from './normalize';
import { FORM_WHERE, RESULTS_WHERE, helpText } from './staticIndex';
import type { SearchEntry } from './types';

const helpByTitle = (() => {
  let map: Map<string, HelpContent> | null = null;
  return (title: string) => {
    if (!map) map = new Map(Object.values({ ...sectionHelp, ...fieldHelp }).map((h) => [h.title, h]));
    return map.get(title);
  };
})();

const sectionOf = (el: Element): string | null =>
  el.closest('[class*="form-section-"]')?.className.match(/form-section-([a-z_]+)/)?.[1] ?? null;

const labelText = (el: Element) => (el.textContent ?? '').replace(/\s+/g, ' ').replace(/[:：]\s*$/, '').trim();

export function liveEntries(): SearchEntry[] {
  const out: SearchEntry[] = [];
  const seen = new Set<string>();
  const labels = document.querySelectorAll(
    '.app-content .doc-form .ant-form-item-label > label, .app-content .doc-form .ant-checkbox-wrapper, .app-content .results-view .ant-form-item-label > label',
  );
  for (const el of labels) {
    const title = labelText(el);
    if (!title || title.length > 60) continue;
    const inResults = !!el.closest('.results-view');
    const section = inResults ? null : sectionOf(el);
    if (!inResults && !section) continue;
    const key = `${section ?? 'results'}:${normalize(title)}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const tip = el.querySelector<HTMLElement>('[data-help-title]');
    const help = tip ? helpByTitle(tip.dataset.helpTitle ?? '') : undefined;
    // A field without a "?" is explained by its step's guide topic
    const guideId = help?.guide ?? (section ? sectionHelp[section]?.guide : undefined);
    const sectionName = FORM_SECTIONS.find((s) => s.key === section)?.title ?? '';
    out.push({
      id: `live:${key}`,
      group: inResults ? 'results' : 'form',
      title,
      where: inResults ? RESULTS_WHERE : `${FORM_WHERE} › ${sectionName}`,
      text: help ? helpText(help) : undefined,
      help,
      guide: guideId ? guideAnchor(guideId) : undefined,
      target: { type: 'field', section, label: help?.title ?? title },
      boost: 1.1,
    });
  }
  return out;
}

/**
 * Static and live entries together: a field on the screen replaces the static entry of the
 * same "?", so it is listed once, by the name shown on the screen.
 */
export function mergeEntries(stat: SearchEntry[], live: SearchEntry[]): SearchEntry[] {
  const liveHelp = new Set(live.filter((e) => e.help).map((e) => e.help!.title));
  const kept = stat.filter((e) => !(e.id.startsWith('field:') && e.help && liveHelp.has(e.help.title)));
  // A label with the same name as a form step is that step already
  const steps = new Set(kept.filter((e) => e.id.startsWith('section:')).map((e) => normalize(e.title)));
  return [...kept, ...live.filter((e) => !(e.group === 'form' && steps.has(normalize(e.title))))];
}
