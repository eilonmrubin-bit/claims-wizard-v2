/** Going to a search result: switch screen, open the form step, scroll, and mark the spot. */
import { openGuide } from '../guide/navigation';
import { scrollBehavior } from '../guide/anchors';
import type { SearchTarget } from './types';

export interface SearchNav {
  /** A case is open (the form and results exist). */
  inEditor: boolean;
  hasResult: boolean;
  /** Form screen, form tab, step opened and scrolled to. */
  goToSection: (key: string) => void;
  showResults: () => void;
  closeGuide: () => void;
}

const FLASH_MS = 2200;

function flash(el: Element) {
  el.classList.remove('search-flash');
  // Restart the animation when the same spot is chosen twice
  void (el as HTMLElement).offsetWidth;
  el.classList.add('search-flash');
  window.setTimeout(() => el.classList.remove('search-flash'), FLASH_MS);
}

function scrollTo(el: Element, where: 'center' | 'top') {
  if (where === 'center') { el.scrollIntoView({ behavior: scrollBehavior(), block: 'center' }); return; }
  const chrome = document.querySelector('.app-chrome')?.getBoundingClientRect().bottom ?? 0;
  const top = el.getBoundingClientRect().top + window.scrollY - chrome - 16;
  window.scrollTo({ top, behavior: scrollBehavior() });
}

/** Look for the element a few times while the screen changes. */
function whenFound(find: () => Element | null, then: (el: Element) => void, tries = 12) {
  const el = find();
  if (el) { then(el); return; }
  if (tries > 0) window.setTimeout(() => whenFound(find, then, tries - 1), 80);
}

const norm = (s: string | null) => (s ?? '').replace(/\s+/g, ' ').replace(/[:：]\s*$/, '').trim();

function findField(label: string, section: string | null): Element | null {
  const scope = document.querySelector(section ? `.app-content .form-section-${section}` : '.app-content .results-view');
  if (!scope) return null;
  const tip = scope.querySelector(`[data-help-title="${CSS.escape(label)}"]`);
  const byLabel = tip ?? Array.from(scope.querySelectorAll('.ant-form-item-label > label, .ant-checkbox-wrapper'))
    .find((l) => norm(l.textContent) === label) ?? null;
  return byLabel?.closest('.ant-form-item, .ant-checkbox-wrapper, .alternative-panel, .right-section') ?? byLabel;
}

export function goToTarget(target: SearchTarget, nav: SearchNav) {
  if (target.type === 'guide') {
    openGuide({ target: target.anchor });
    return;
  }
  if (!nav.inEditor) return;
  nav.closeGuide();
  if (target.type === 'section') {
    nav.goToSection(target.section);
    whenFound(() => document.querySelector(`.app-content .form-section-${target.section} > .ant-collapse-header`), (el) => {
      window.setTimeout(() => flash(el), 120);
    });
    return;
  }
  if (target.type === 'result' || target.section === null) {
    if (!nav.hasResult) return;
    nav.showResults();
    const find = target.type === 'result'
      ? () => document.querySelector(`.app-content .results-view [data-nav-label="${CSS.escape(target.label)}"]`)
      : () => findField(target.label, null);
    whenFound(find, (el) => { scrollTo(el, target.type === 'result' ? 'top' : 'center'); flash(el); });
    return;
  }
  const { label, section } = target;
  nav.goToSection(section);
  window.setTimeout(() => {
    whenFound(() => findField(label, section), (el) => { scrollTo(el, 'center'); flash(el); });
  }, 160);
}

/** Can this target be reached from the screen in view? */
export function reachable(target: SearchTarget, nav: Pick<SearchNav, 'inEditor' | 'hasResult'>): boolean {
  if (target.type === 'guide') return true;
  if (!nav.inEditor) return false;
  if (target.type === 'result' || (target.type === 'field' && target.section === null)) return nav.hasResult;
  return true;
}
