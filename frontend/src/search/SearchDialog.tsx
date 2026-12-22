/** The search window: query box, similar terms, results by place, and a preview of the chosen one. */
import { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { CloseOutlined, SearchOutlined } from '@ant-design/icons';
import { HelpTip } from '../components/Help';
import { sectionHelp } from '../helpTexts';
import { prepare, search, markWords, snippet } from './engine';
import type { Hit } from './engine';
import Marked from './Marked';
import { staticEntries } from './staticIndex';
import { liveEntries, mergeEntries } from './liveIndex';
import { goToTarget, reachable } from './navigate';
import type { SearchNav } from './navigate';
import type { SearchGroup } from './types';
import SearchPreview from './SearchPreview';
import './search.css';
import { useReturnFocus } from '../hooks/useReturnFocus';

const GROUP_TITLE: Record<SearchGroup, string> = { form: 'בטופס', results: 'בתוצאות', guide: 'במדריך' };
const PER_GROUP = 7;
const EXAMPLES = ['יום מנוחה', 'שעות נוספות', 'התיישנות', 'פיצויי פיטורין', 'שכר נטו', 'אש"ל', 'ותק', 'כתב תביעה'];

/** The query stays for the next opening. */
let lastQuery = '';

let staticPrepared: ReturnType<typeof prepare> | null = null;

interface Props {
  initial: string;
  nav: SearchNav;
  screen: SearchGroup;
  onClose: () => void;
}

export default function SearchDialog({ initial, nav, screen, onClose }: Props) {
  const [query, setQuery] = useState(initial || lastQuery);
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  useReturnFocus(true);
  useEffect(() => { inputRef.current?.focus(); inputRef.current?.select(); }, []);
  useEffect(() => { lastQuery = query; }, [query]);

  // Index: built once for the static part, the screen's own fields on every opening
  const index = useMemo(() => {
    staticPrepared ??= prepare(staticEntries());
    const all = mergeEntries(staticEntries(), liveEntries());
    const stat = new Set(staticEntries());
    return [...staticPrepared.filter((p) => all.includes(p.entry)), ...prepare(all.filter((e) => !stat.has(e)))];
  }, []);

  const { hits, related } = useMemo(() => search(index, query), [index, query]);

  // Groups in order: the screen in view first; results only after a calculation
  const groups = useMemo(() => {
    const order: SearchGroup[] = screen === 'results' ? ['results', 'form', 'guide']
      : screen === 'form' ? ['form', 'results', 'guide'] : ['guide', 'form', 'results'];
    return order
      .filter((g) => g !== 'results' || nav.hasResult)
      .map((g) => ({ g, items: hits.filter((h) => h.entry.group === g).slice(0, PER_GROUP) }))
      .filter((x) => x.items.length);
  }, [hits, screen, nav.hasResult]);
  const flat: Hit[] = useMemo(() => groups.flatMap((x) => x.items), [groups]);
  const current = flat[Math.min(active, flat.length - 1)];

  useEffect(() => {
    listRef.current?.querySelector('.search-item.is-active')?.scrollIntoView({ block: 'nearest' });
  }, [active, flat]);

  const choose = (hit: Hit | undefined) => {
    if (!hit) return;
    if (!reachable(hit.entry.target, nav)) return;
    onClose();
    // After the window closes, so focus and scrolling land on the page
    window.setTimeout(() => goToTarget(hit.entry.target, nav), 0);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); onClose(); return; }
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, flat.length - 1)); }
    if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
    if (e.key === 'Enter' && e.target === inputRef.current) { e.preventDefault(); choose(current); }
  };

  const setQ = (q: string) => { setQuery(q); setActive(0); inputRef.current?.focus(); };

  let n = -1;
  return createPortal(
    <div className="search-overlay" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="search-dialog" role="dialog" aria-modal="true" aria-label="חיפוש" onKeyDown={onKeyDown}>
        <div className="search-head">
          <SearchOutlined className="search-head-icon" aria-hidden="true" />
          <input
            ref={inputRef}
            className="search-input"
            type="search"
            value={query}
            placeholder="מה לחפש? שם של שדה, זכות או מונח"
            aria-label="חיפוש"
            aria-controls="search-results"
            onChange={(e) => setQ(e.target.value)}
          />
          {sectionHelp.search && <HelpTip help={sectionHelp.search} />}
          <kbd className="search-kbd" aria-hidden="true">Esc</kbd>
          <button type="button" className="search-close" aria-label="סגור את החיפוש" onClick={onClose}><CloseOutlined /></button>
        </div>

        {related.length > 0 && (
          <div className="search-related">
            <span className="search-related-label">מונחים דומים:</span>
            {related.map((r) => (
              <button type="button" key={r} className="search-chip" onClick={() => setQ(r)}>{r}</button>
            ))}
          </div>
        )}

        {!query.trim() ? (
          <div className="search-empty">
            <p>אפשר לחפש שם של שדה בטופס, זכות, חלק בתוצאות או מונח מהמדריך. אפשר לחפש גם במילים אחרות, למשל "שבת" במקום "יום מנוחה".</p>
            <div className="search-examples">
              {EXAMPLES.map((x) => <button type="button" key={x} className="search-chip" onClick={() => setQ(x)}>{x}</button>)}
            </div>
          </div>
        ) : !flat.length ? (
          <div className="search-empty">
            <p>לא נמצאו תוצאות עבור "{query.trim()}". כדאי לנסות מילה אחרת, או אחד מהחיפושים האלה:</p>
            <div className="search-examples">
              {EXAMPLES.map((x) => <button type="button" key={x} className="search-chip" onClick={() => setQ(x)}>{x}</button>)}
            </div>
          </div>
        ) : (
          <div className="search-body">
            <div className="search-list" id="search-results" role="listbox" aria-label="תוצאות החיפוש" ref={listRef}>
              {groups.map(({ g, items }) => (
                <div key={g} className="search-group" role="group" aria-label={GROUP_TITLE[g]}>
                  <div className="search-group-title">{GROUP_TITLE[g]}</div>
                  {items.map((h) => {
                    n += 1;
                    const i = n;
                    const isActive = current === h;
                    const text = h.entry.text ? snippet(h.entry.text, h.matched, 16) : [];
                    return (
                      <div
                        key={h.entry.id}
                        role="option"
                        aria-selected={isActive}
                        className={`search-item${isActive ? ' is-active' : ''}`}
                        onMouseMove={() => { if (active !== i) setActive(i); }}
                        onClick={() => choose(h)}
                      >
                        <div className="search-item-title"><Marked segments={markWords(h.entry.title, h.matched)} /></div>
                        <div className="search-item-where">{h.entry.where}</div>
                        {text.length > 0 && <div className="search-item-text"><Marked segments={text} /></div>}
                        {h.via && <div className="search-item-via">נמצא לפי המונח "{h.via}"</div>}
                      </div>
                    );
                  })}
                </div>
              ))}
            </div>
            {current && <SearchPreview hit={current} index={index} nav={nav} onChoose={() => choose(current)} onClose={onClose} />}
          </div>
        )}

        <div className="search-foot" aria-hidden="true">
          <span><kbd>↑</kbd> <kbd>↓</kbd> מעבר בין התוצאות</span>
          <span><kbd>Enter</kbd> מעבר למקום</span>
          <span><kbd>Esc</kbd> סגירה</span>
        </div>
      </div>
    </div>,
    document.body,
  );
}
