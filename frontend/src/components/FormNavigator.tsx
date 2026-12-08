/**
 * FormNavigator — side rail listing the form's sections as numbered steps.
 * Shows, per section, whether it is complete or what is still missing,
 * highlights the section currently on screen, and scrolls to a section on click.
 * Purely navigational: it reads completion status, it does not calculate anything.
 */
import { useEffect, useState } from 'react';
import { CheckOutlined, ExclamationOutlined, CalculatorOutlined, WarningOutlined } from '@ant-design/icons';
import type { ProgressItem, ValidationWarning } from '../hooks/useFormProgress';

export interface FormSection {
  key: string;
  title: string;
}

export type SectionState = 'done' | 'missing' | 'optional' | 'none';

export interface SectionStatus {
  state: SectionState;
  missingRequired: string[];
  missingRecommended: string[];
}

// Which form section each progress item belongs to
export const ITEM_SECTION: Record<string, string> = {
  birth_year: 'personal',
  employment_period: 'employment',
  work_pattern: 'patterns',
  salary_tier: 'salary',
  filing_date: 'settings',
  termination_reason: 'settings',
  case_name: 'case',
  employee_name: 'personal',
  id_number: 'personal',
  defendant_name: 'defendant',
};

export function computeSectionStatus(sectionKey: string, items: ProgressItem[]): SectionStatus {
  const own = items.filter((i) => ITEM_SECTION[i.key] === sectionKey);
  const missingRequired = own.filter((i) => i.type === 'required' && !i.fulfilled).map((i) => i.label);
  const missingRecommended = own.filter((i) => i.type === 'recommended' && !i.fulfilled).map((i) => i.label);
  const hasRequired = own.some((i) => i.type === 'required');
  if (own.length === 0) return { state: 'none', missingRequired, missingRecommended };
  let state: SectionState = 'optional';
  if (missingRequired.length > 0) state = 'missing';
  else if (hasRequired || (own.length > 0 && missingRecommended.length === 0)) state = 'done';
  return { state, missingRequired, missingRecommended };
}

export function scrollToSection(key: string) {
  const el = document.querySelector(`.form-section-${key}`);
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

interface Props {
  sections: FormSection[];
  items: ProgressItem[];
  warnings: ValidationWarning[];
  requiredFilled: number;
  requiredTotal: number;
  onOpenSection: (key: string) => void;
  onCalculate: () => void;
  isCalculating: boolean;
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
}: Props) {
  const [current, setCurrent] = useState<string>(sections[0]?.key ?? '');

  // Scroll-spy: the current section is the last one whose top passed the sticky header
  useEffect(() => {
    const onScroll = () => {
      const offset = 140;
      let active = sections[0]?.key ?? '';
      for (const s of sections) {
        const el = document.querySelector(`.form-section-${s.key}`);
        if (el && el.getBoundingClientRect().top - offset <= 0) active = s.key;
      }
      setCurrent(active);
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, [sections]);

  const go = (key: string) => {
    onOpenSection(key);
    // wait a tick so an opened section has its height
    window.setTimeout(() => scrollToSection(key), 30);
  };

  const allRequired = requiredFilled === requiredTotal;
  const percent = requiredTotal ? Math.round((requiredFilled / requiredTotal) * 100) : 0;

  return (
    <nav className="form-nav" aria-label="שלבי הטופס">
      <div className="form-nav-progress">
        <div className="form-nav-progress-text">
          {allRequired ? 'כל שדות החובה מולאו' : `מולאו ${requiredFilled} מתוך ${requiredTotal} שדות חובה`}
        </div>
        <div className="form-nav-bar">
          <div className={`form-nav-bar-fill${allRequired ? ' done' : ''}`} style={{ width: `${percent}%` }} />
        </div>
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
                  {st.state === 'done' ? <CheckOutlined /> : st.state === 'missing' ? <ExclamationOutlined /> : i + 1}
                </span>
                <span className="form-nav-text">
                  <span className="form-nav-title">{s.title}</span>
                  {st.state === 'missing' && (
                    <span className="form-nav-sub">חסר: {st.missingRequired.join(', ')}</span>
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
              <WarningOutlined /> {w.message}
            </button>
          ))}
        </div>
      )}

      <button type="button" className="form-nav-calc" onClick={onCalculate} disabled={isCalculating}>
        <CalculatorOutlined /> חשב זכויות
      </button>
      {!allRequired && <div className="form-nav-calc-hint">מומלץ להשלים קודם את השלבים המסומנים באדום</div>}
    </nav>
  );
}

/** Small status chip shown in each section header */
export function SectionStatusChip({ status }: { status: SectionStatus }) {
  if (status.state === 'done') return <span className="section-chip chip-done"><CheckOutlined /> הושלם</span>;
  if (status.state === 'missing')
    return <span className="section-chip chip-missing"><ExclamationOutlined /> חסר: {status.missingRequired.join(', ')}</span>;
  if (status.state === 'optional') return <span className="section-chip chip-optional">לא חובה</span>;
  return null;
}
