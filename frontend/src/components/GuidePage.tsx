import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { withTermLinks } from '../guide/termLinks';
import { Alert, Spin } from 'antd';
import { ArrowLeftOutlined, ArrowRightOutlined, BankOutlined, HomeOutlined } from '@ant-design/icons';
import { GUIDE_CHAPTERS } from '../guide/guideContent';
import { GUIDE_GROUPS } from '../guide/chapters/types';
import { guideAnchor, refAnchor, scrollBehavior } from '../guide/anchors';
import { GuideNavContext, InGuideContext } from '../guide/navigation';
import { BACKGROUND_GROUP } from '../legal/background/topics';
import { useReturnFocus } from '../hooks/useReturnFocus';

interface RefRow {
  value: string;
  meaning: string;
  source: string;
}

interface RefSection {
  key: string;
  title: string;
  rows: RefRow[];
}

interface RefData {
  as_of: string;
  sections: RefSection[];
  tables_note: string;
}

/** One page of the guide: a chapter or a base-data section. */
interface Page { id: string; title: string; group: string; section?: string; caseLaw?: boolean }

const FLASH_MS = 2400;

/**
 * Guide page (full window over the app): one chapter at a time, with a grouped index on the side.
 * Chapters come from guide/guideContent.tsx; the last group also holds the base data
 * ("נתוני יסוד", from GET /reference: the same settings, tables and constants the calculation reads).
 *
 * All pages stay in the DOM (only the current one is shown), so any link target is found by its
 * element id: links switch to the page that holds it, scroll to it and mark it for a moment.
 *
 * `backLabel` is set when a "?" help tip opened the guide: the back button names the screen it
 * returns to, and "מסך הבית" is not shown. Opened from the toolbar or the home screen: "חזרה".
 */
export default function GuidePage({ open, target, request, backLabel, onClose, onGoHome }: {
  open: boolean;
  /** Element id to open at; none = the first chapter. */
  target?: string;
  /** Changes on every request, so the same target can be opened again. */
  request: number;
  backLabel?: string;
  onClose: () => void;
  onGoHome: () => void;
}) {
  const [data, setData] = useState<RefData | null>(null);
  const [error, setError] = useState(false);
  const [active, setActive] = useState(guideAnchor(GUIDE_CHAPTERS[0].id));
  // The element to scroll to after the page switch (null = top of the page)
  const [focusId, setFocusId] = useState<string | null>(null);
  const [topics, setTopics] = useState<{ id: string; title: string; sub: boolean }[]>([]);
  const bodyRef = useRef<HTMLDivElement>(null);
  const waiting = useRef<string | null>(null);
  useReturnFocus(open);

  useEffect(() => {
    if (!open || data) return;
    let alive = true;
    fetch('/reference')
      .then((r) => {
        if (!r.ok) throw new Error(String(r.status));
        return r.json();
      })
      .then((d: RefData) => { if (alive) { setData(d); setError(false); } })
      .catch(() => { if (alive) setError(true); });
    return () => { alive = false; };
  }, [open, data]);

  const pages: Page[] = useMemo(() => [
    ...GUIDE_CHAPTERS.map((c) => ({ id: guideAnchor(c.id), title: c.title, group: c.group as string, section: c.section, caseLaw: c.caseLaw })),
    ...(data?.sections ?? []).map((s) => ({ id: refAnchor(s.key), title: s.title, group: GUIDE_GROUPS[GUIDE_GROUPS.length - 1] as string })),
  ], [data]);

  /** Go to any element id in the guide: its page opens, and it is scrolled to. */
  const go = useCallback((id: string) => {
    const el = document.getElementById(id);
    const page = el?.closest<HTMLElement>('[data-guide-page]');
    if (!page) { waiting.current = id; return; } // base data not loaded yet
    waiting.current = null;
    setActive(page.id);
    setFocusId(id === page.id ? null : id);
  }, []);

  // Every opening: the requested topic, or the first chapter
  useLayoutEffect(() => {
    if (!open) return;
    if (target) go(target);
    else { setActive(pages[0].id); setFocusId(null); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, request]);

  // A link to base data clicked before it loaded
  useEffect(() => { if (data && waiting.current) go(waiting.current); }, [data, go]);

  // After a page switch: scroll to the topic and mark it, or to the top
  useLayoutEffect(() => {
    if (!open) return;
    const body = bodyRef.current;
    const pageEl = document.getElementById(active);
    setTopics(
      Array.from(pageEl?.querySelectorAll<HTMLElement>('.guide-topic') ?? []).map((t) => ({
        id: t.id,
        title: t.querySelector(':scope > h3, :scope > h4')?.textContent ?? '',
        sub: t.classList.contains('guide-subtopic'),
      })),
    );
    document.querySelector('.guide-index-link[aria-current="page"]')?.scrollIntoView({ block: 'nearest' });
    if (!focusId) { body?.scrollTo({ top: 0 }); return; }
    const el = document.getElementById(focusId);
    if (!el) return;
    el.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
    el.classList.add('is-target');
    const t = window.setTimeout(() => el.classList.remove('is-target'), FLASH_MS);
    return () => { window.clearTimeout(t); el.classList.remove('is-target'); };
  }, [open, active, focusId, data]);

  // Esc returns, like the back button
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  // The normative background library lives in the guide page but reads as a page of its own
  // (user, 15.12.2026): its own title, index and pager; the guide's index and pager leave it out
  const inLibrary = pages.find((p) => p.id === active)?.group === BACKGROUND_GROUP;
  const pageTitle = inLibrary ? BACKGROUND_GROUP : 'מדריך';
  const shown = pages.filter((p) => (p.group === BACKGROUND_GROUP) === inLibrary);
  const groups = GUIDE_GROUPS.filter((g) => (g === BACKGROUND_GROUP) === inLibrary);
  // Library sub-tabs (user, 21.12.2026): one tab per subject; the index lists only the tab's topics
  const libraryPages = pages.filter((p) => p.group === BACKGROUND_GROUP);
  const libraryTabs = libraryPages.filter((p, i) => p.section !== libraryPages[i - 1]?.section);
  const activeTab = inLibrary ? pages.find((p) => p.id === active)?.section : undefined;
  const indexPages = inLibrary ? shown.filter((p) => p.section === activeTab) : shown;
  const index = shown.findIndex((p) => p.id === active);
  const prev = index > 0 ? shown[index - 1] : null;
  const next = index >= 0 && index < shown.length - 1 ? shown[index + 1] : null;

  const link = (id: string, title: string, className: string) => (
    <a
      href={`#${id}`}
      className={className}
      aria-current={id === active ? 'page' : undefined}
      onClick={(e) => { e.preventDefault(); go(id); }}
    >
      {title}
    </a>
  );

  return (
    <GuideNavContext.Provider value={go}>
    <InGuideContext.Provider value>
      <div className="guide-page" role="dialog" aria-modal="true" aria-label={pageTitle}>
        <header className="guide-page-head">
          {/* Same place and look as the main toolbar: home first (far right), then back */}
          <div className="toolbar-group">
            {!backLabel && (
              <button type="button" className="tb-btn" onClick={onGoHome}>
                <HomeOutlined /><span>מסך הבית</span>
              </button>
            )}
            <button type="button" className={`tb-btn guide-back${backLabel ? ' is-return' : ''}`} onClick={onClose} autoFocus>
              <ArrowRightOutlined /><span>{backLabel ?? 'חזרה'}</span>
            </button>
          </div>
          {/* The library is reached from the guide (user, 21.12.2026: not on the main screen) */}
          <div className="guide-page-switch" role="tablist" aria-label="מדריך ומקור נורמטיבי">
            {[{ label: 'מדריך', lib: false, to: pages.find((p) => p.group !== BACKGROUND_GROUP)!.id },
              { label: BACKGROUND_GROUP, lib: true, to: libraryPages[0].id }].map((t) => (
              <button
                key={t.label}
                type="button"
                role="tab"
                aria-selected={inLibrary === t.lib}
                className="guide-page-switch-btn"
                onClick={() => { if (inLibrary !== t.lib) go(t.to); }}
              >
                {t.lib && <BankOutlined />}<span>{t.label}</span>
              </button>
            ))}
          </div>
        </header>
        {inLibrary && (
          <div className="bg-tabs" role="tablist" aria-label="נושאי המקור הנורמטיבי">
            {libraryTabs.map((p) => (
              <button
                key={p.section}
                type="button"
                role="tab"
                aria-selected={p.section === activeTab}
                className="bg-tab"
                onClick={() => go(p.id)}
              >
                {p.section}
              </button>
            ))}
          </div>
        )}
        <div className="guide-layout">
          <nav className="guide-index" aria-label="תוכן עניינים">
            {groups.map((g) => (
              <div key={g} className="guide-index-group">
                {!inLibrary && <div className="guide-index-head">{g}</div>}
                <ul>
                  {indexPages.filter((p) => p.group === g).map((p) => (
                    <li key={p.id}>
                      {link(p.id, p.title, `guide-index-link${p.caseLaw ? ' has-case-law' : ''}`)}
                      {p.id === active && topics.length > 0 && (
                        <ul className="guide-index-topics">
                          {topics.map((t) => <li key={t.id}>{link(t.id, t.title, t.sub ? 'guide-index-topic guide-index-subtopic' : 'guide-index-topic')}</li>)}
                        </ul>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </nav>

          <div className="guide-body" ref={bodyRef}>
            <div className="guide-sheet ref-page">
              {GUIDE_CHAPTERS.map((c) => (
                <section key={c.id} id={guideAnchor(c.id)} data-guide-page className={`guide-chapter${c.group === BACKGROUND_GROUP ? ' bg-chapter' : ''}`} hidden={guideAnchor(c.id) !== active}>
                  <div className="guide-crumb">{c.section ? `${c.group} › ${c.section}` : c.group}</div>
                  <h2>{c.title}</h2>
                  {c.body}
                </section>
              ))}

              {data?.sections.map((s) => (
                <section key={s.key} id={refAnchor(s.key)} data-guide-page className="guide-chapter ref-section" hidden={refAnchor(s.key) !== active}>
                  <div className="guide-crumb">נתוני יסוד</div>
                  <h2>{s.title}</h2>
                  <table className="ref-table">
                    <tbody>
                      {s.rows.map((r, i) => (
                        <tr key={i}>
                          <td className="ref-value"><bdi>{r.value}</bdi></td>
                          <td className="ref-meaning">{withTermLinks(r.meaning)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {s.key === 'current' && <p className="ref-note">{data.tables_note}</p>}
                </section>
              ))}
              {error && active.startsWith('ref-') && <Alert type="error" showIcon title="נתוני היסוד לא נטענו. יש לסגור את המדריך ולפתוח אותו שוב." />}
              {!data && !error && active.startsWith('ref-') && <div className="ref-loading"><Spin /></div>}

              <div className="guide-pager">
                {prev ? (
                  <button type="button" className="guide-pager-btn" onClick={() => go(prev.id)}>
                    <ArrowRightOutlined /><span><small>הקודם</small>{prev.title}</span>
                  </button>
                ) : <span />}
                {next && (
                  <button type="button" className="guide-pager-btn is-next" onClick={() => go(next.id)}>
                    <span><small>הבא</small>{next.title}</span><ArrowLeftOutlined />
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </InGuideContext.Provider>
    </GuideNavContext.Provider>
  );
}
