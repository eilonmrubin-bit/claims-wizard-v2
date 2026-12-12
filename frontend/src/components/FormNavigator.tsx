/**
 * FormNavigator — side rail listing the form's sections as numbered steps.
 * Shows, per section, whether it is complete or what is still missing,
 * highlights the section currently on screen, and scrolls to a section on click.
 * Purely navigational: it reads completion status, it does not calculate anything.
 */
import { useEffect, useRef, useState } from 'react';
import { CalculatorOutlined, WarningOutlined } from '@ant-design/icons';
import { CheckGlyph, ExclamationGlyph } from './StatusGlyph';
import { setTerminationReasonConfirmed } from '../hooks/useFormProgress';
import type { ProgressItem, ValidationWarning } from '../hooks/useFormProgress';
import { computeSectionStatus, scrollToSection } from './formSections';
import type { FormSection, SectionStatus } from './formSections';

interface Props {
  sections: FormSection[];
  items: ProgressItem[];
  warnings: ValidationWarning[];
  requiredFilled: number;
  requiredTotal: number;
  onOpenSection: (key: string) => void;
  onCalculate: () => void;
  isCalculating: boolean;
  /** Results match the form: nothing to recalculate */
  resultsCurrent?: boolean;
}

export default function FormNavigator({
  sections,
  items,
  warnings,
  requiredFilled,
  requiredTotal,
  onOpenSection,
  onCalculate,
  isCalculating,
  resultsCurrent = false,
}: Props) {
  const [current, setCurrent] = useState<string>(sections[0]?.key ?? '');

  // Entering the editor: start at the top of the form (the previous screen's scroll must not carry over),
  // and treat the termination reason of an existing case (one with employment periods) as already chosen.
  useEffect(() => {
    window.scrollTo(0, 0);
    const ep = items.find((i) => i.key === 'employment_period');
    setTerminationReasonConfirmed(!!ep && (ep.fulfilled || !!ep.issue));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per editor entry
  }, []);

  // Page zoom (Settings → ui_scale is applied as CSS zoom on <html>'s inline style): rects come back in zoomed px.
  // Read the inline style, not the computed one, so this never forces a style recalculation (theme switch).
  const zoomFactor = () => parseFloat(document.documentElement.style.zoom) || 1;

  // Fit the rail to the window: 100vh is not scaled by CSS zoom, so compute the height in CSS px
  const [maxHeight, setMaxHeight] = useState<number | undefined>(undefined);
  useEffect(() => {
    const fit = () => setMaxHeight(Math.max(240, window.innerHeight / zoomFactor() - 150));
    fit();
    window.addEventListener('resize', fit);
    const mo = new MutationObserver(fit);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['style'] });
    return () => {
      window.removeEventListener('resize', fit);
      mo.disconnect();
    };
  }, []);

  // A step clicked in the rail stays highlighted while the page scrolls to it
  const clickedRef = useRef<{ key: string; until: number } | null>(null);

  // Scroll-spy: the current section is the last one whose top reached the sticky header line
  // (the sections' scroll-margin-top, scaled by zoom). At the bottom of the page the last
  // sections can't reach that line, so the last section whose top is on screen wins.
  useEffect(() => {
    const onScroll = () => {
      const clicked = clickedRef.current;
      if (clicked && Date.now() < clicked.until) {
        setCurrent(clicked.key);
        return;
      }
      clickedRef.current = null;
      const zoom = zoomFactor();
      const first = document.querySelector(`.form-section-${sections[0]?.key}`);
      const margin = first ? parseFloat(getComputedStyle(first).scrollMarginTop) || 0 : 0;
      const line = margin * zoom + 12;
      const atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
      let active = sections[0]?.key ?? '';
      for (const s of sections) {
        const el = document.querySelector(`.form-section-${s.key}`);
        if (!el) continue;
        const top = el.getBoundingClientRect().top;
        if (top <= line || (atBottom && top < window.innerHeight * 0.6)) active = s.key;
      }
      setCurrent(active);
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    // Manual scrolling ends the "clicked step" hold
    const release = () => { clickedRef.current = null; };
    window.addEventListener('wheel', release, { passive: true });
    window.addEventListener('keydown', release);
    window.addEventListener('touchstart', release, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('wheel', release);
      window.removeEventListener('keydown', release);
      window.removeEventListener('touchstart', release);
    };
  }, [sections]);

  const go = (key: string) => {
    onOpenSection(key);
    clickedRef.current = { key, until: Date.now() + 1200 };
    setCurrent(key);
    // wait a tick so an opened section has its height
    window.setTimeout(() => scrollToSection(key), 30);
  };

  const allRequired = requiredFilled === requiredTotal;
  const recommendedLeft = items.filter((i) => i.type === 'recommended' && !i.fulfilled).length;
  const percent = requiredTotal ? Math.round((requiredFilled / requiredTotal) * 100) : 0;

  return (
    <nav className="form-nav" aria-label="שלבי הטופס" style={maxHeight ? { maxHeight } : undefined}>
      <div className="form-nav-progress">
        <div className="form-nav-progress-text">
          {allRequired ? 'כל שדות החובה מולאו' : `מולאו ${requiredFilled} מתוך ${requiredTotal} שדות חובה`}
        </div>
        <div className="form-nav-bar">
          <div className={`form-nav-bar-fill${allRequired ? ' done' : ''}`} style={{ width: `${percent}%` }} />
        </div>
        {recommendedLeft > 0 && (
          <div className="form-nav-progress-rec">
            {recommendedLeft === 1 ? 'נותר שדה מומלץ אחד' : `נותרו ${recommendedLeft} שדות מומלצים`}
          </div>
        )}
      </div>

      <ol className="form-nav-steps">
        {sections.map((s, i) => {
          const st = computeSectionStatus(s.key, items);
          return (
            <li key={s.key}>
              <button
                type="button"
                className={`form-nav-step state-${st.state}${current === s.key ? ' current' : ''}`}
                onClick={() => go(s.key)}
                aria-current={current === s.key ? 'step' : undefined}
              >
                <span className="form-nav-num">
                  {st.state === 'done' ? <CheckGlyph /> : st.state === 'missing' ? <ExclamationGlyph /> : i + 1}
                </span>
                <span className="form-nav-text">
                  <span className="form-nav-title">{s.title}</span>
                  {(st.state === 'missing' || st.state === 'recommended') && (
                    <span className="form-nav-sub" title={st.summary}>{st.summary}</span>
                  )}
                </span>
              </button>
            </li>
          );
        })}
      </ol>

      {warnings.length > 0 && (
        <div className="form-nav-warnings">
          {warnings.map((w) => (
            <button key={w.key} type="button" className="form-nav-warning" onClick={() => go(w.panelKey)}>
              <WarningOutlined />
              <span>{w.message}</span>
            </button>
          ))}
        </div>
      )}

      <button type="button" className="form-nav-calc" onClick={onCalculate} disabled={isCalculating || resultsCurrent} title={resultsCurrent ? 'התוצאות מעודכנות' : undefined}>
        <CalculatorOutlined />
        <span>חשב זכויות</span>
      </button>
      {!allRequired && <div className="form-nav-calc-hint">יש להשלים קודם את השלבים המסומנים באדום</div>}
      {allRequired && recommendedLeft > 0 && (
        <div className="form-nav-calc-hint">אפשר לחשב. בשדות המומלצים שלא מולאו, החישוב לפי ברירת המחדל.</div>
      )}
    </nav>
  );
}

/** Small status chip shown in each section header */
export function SectionStatusChip({ status }: { status: SectionStatus }) {
  if (status.state === 'done') return <span className="section-chip chip-done"><CheckGlyph /><span>הושלם</span></span>;
  if (status.state === 'missing') return <span className="section-chip chip-missing">{status.summary}</span>;
  if (status.state === 'recommended') return <span className="section-chip chip-recommended">{status.summary}</span>;
  if (status.state === 'optional') return <span className="section-chip chip-optional">לא חובה</span>;
  return null;
}
