/**
 * The search index that does not depend on the screen in view: form steps, every field
 * with a "?" explanation, results sections, guide chapters and topics, and glossary terms.
 * Fields without a "?" are added from the screen itself (liveIndex.ts).
 */
import { Fragment, isValidElement } from 'react';
import type { ReactElement, ReactNode } from 'react';
import { fieldHelp, sectionHelp } from '../helpTexts';
import { FORM_SECTIONS } from '../app/constants';
import { GUIDE_CHAPTERS } from '../guide/guideContent';
import { Topic } from '../guide/Topic';
import { guideAnchor } from '../guide/anchors';
import { TERMS, termAnchor } from '../guide/termsData';
import type { SearchEntry } from './types';

export const FORM_WHERE = 'טופס קלט';
export const RESULTS_WHERE = 'תוצאות';
export const GUIDE_WHERE = 'מדריך';

const sectionTitle = (key: string) => FORM_SECTIONS.find((s) => s.key === key)?.title ?? '';

/** Form step of each field "?" (null: on the results screen). */
const FIELD_SECTION: Record<string, string | null> = {
  defendantRole: 'defendant',
  defendantPeriods: 'defendant',
  defendantKind: 'defendant',
  birthDate: 'personal', plaintiffGender: 'personal', maritalStatus: 'personal', residency: 'personal', taxCreditPoints: 'personal', netToGrossMethod: 'personal',
  workBreak: 'employment',
  inputMode: 'patterns', nightPlacement: 'patterns',
  salaryType: 'salary', netOrGross: 'salary', globalSalary: 'salary', monthlyHolidays: 'salary',
  absenceDeduction: 'salary', absenceDivisorDays: 'salary', dayHoursBasis: 'salary',
  restDay: 'settings', restHoursNotice: 'settings', district: 'settings', industry: 'settings', woodEmployerSize: 'settings',
  filingDate: 'settings', terminationReason: 'settings', workedOnHolidays: 'settings',
  holidayEveWork: 'settings', cleaningSupervisor: 'settings', renovationWorker: 'settings', employerMealDays: 'settings', metalEmployerSize: 'settings', shiftWork: 'settings',
  insuredAtStart: 'settings', nearYearRecreation: 'settings',
  seniorityMethod: 'seniority',
  constructionForeman: 'toggles', familySpouse: 'toggles', travelDailyFare: 'toggles', travelRoute: 'toggles',
  lodgingPlace: 'toggles', lodgingDemand: 'toggles', lodgingDemandDetails: 'toggles', lodgingClaimAnyway: 'toggles', travelDistance: 'toggles', workSites: 'toggles',
  claimWorkPermit: 'claim_document', claimPayslips: 'claim_document', claimManagers: 'claim_document',
  claimLodging: 'claim_document', homeTravelCost: 'claim_document', claimPriorNotice: 'claim_document', claimHearing: 'claim_document', claimPermitDeduction: 'claim_document', claimHoursFullVersion: 'claim_document',
  claimDeponentLanguage: 'claim_document', affidavitExport: null, claimPrint: null,
  claimNotice: 'claim_document', claimHebrewContract: 'claim_document', claimResignationReason: 'claim_document',
  vacationUsedDays: null, vacationUsedDaysOrder: null, depositPeriods: 'deductions',
  netAsGross: null, altEmployeePension: null, altHourlyBasis: null, altClaimScope: null, altCap: null,
  altGardening: null, altDailyThreshold: null,
};

/** Results sections, by their name on the screen (data-nav-label). */
export const RESULT_SECTIONS = [
  'סיכום תביעה', 'פירוט זכויות', 'התיישנות', 'פירוט שכר', 'גילום נטו לברוטו', 'היקף משרה',
  'פרטי העסקה וותק', 'שעות נוספות', 'דמי חגים', 'פיצויי פיטורין', 'דמי הבראה', 'פנסיה',
  'קרן השתלמות', 'דמי נסיעות', 'אש״ל', 'זמן נסיעה', 'תוספת ותק', 'חופשה',
];

/** Guide topic that explains each results section (default: the per-right detail tables). */
const RESULT_GUIDE: Record<string, string> = {
  'סיכום תביעה': 'summary', 'פירוט זכויות': 'rights-table', 'התיישנות': 'limitation-card',
  'גילום נטו לברוטו': 'net-gross', 'חופשה': 'vacation', 'זמן נסיעה': 'work-sites', 'פירוט שכר': 'results',
  'היקף משרה': 'results', 'פרטי העסקה וותק': 'results',
};

const BLOCK = new Set(['p', 'li', 'ul', 'ol', 'dl', 'dt', 'dd', 'div', 'section', 'h3', 'h4', 'table', 'tr', 'td', 'th', 'br']);

/** Plain text of static JSX (the guide chapters), without rendering it. */
export function nodeText(node: ReactNode, onTopic?: (t: ReactElement<TopicProps>) => void): string {
  if (node == null || typeof node === 'boolean') return '';
  if (typeof node === 'string' || typeof node === 'number') return String(node);
  if (Array.isArray(node)) return node.map((n) => nodeText(n, onTopic)).join('');
  if (!isValidElement(node)) return '';
  const el = node as ReactElement<{ children?: ReactNode }>;
  if (el.type === Topic && onTopic) { onTopic(el as unknown as ReactElement<TopicProps>); return ' '; }
  const inner = nodeText(el.props.children, onTopic);
  return el.type !== Fragment && typeof el.type === 'string' && BLOCK.has(el.type) ? ` ${inner} ` : inner;
}

interface TopicProps { id: string; title: string; children: ReactNode }

const clean = (s: string) => s.replace(/\s+/g, ' ').trim();

/** Text of a "?" explanation: body and example. */
export function helpText(help: { body: ReactNode; example?: ReactNode }): string {
  return clean(`${nodeText(help.body)} ${help.example ? nodeText(help.example) : ''}`);
}

function guideEntries(): SearchEntry[] {
  const out: SearchEntry[] = [];
  for (const ch of GUIDE_CHAPTERS) {
    const topics: ReactElement<TopicProps>[] = [];
    const intro = clean(nodeText(ch.body, (t) => topics.push(t)));
    out.push({
      id: `guide:${ch.id}`,
      group: 'guide',
      title: ch.title,
      where: `${GUIDE_WHERE} › ${ch.group}`,
      text: intro,
      preview: ch.body,
      guide: guideAnchor(ch.id),
      target: { type: 'guide', anchor: guideAnchor(ch.id) },
      boost: 0.9,
    });
    for (const t of topics) {
      out.push({
        id: `guide:${t.props.id}`,
        group: 'guide',
        title: t.props.title,
        where: `${GUIDE_WHERE} › ${ch.title}`,
        text: clean(nodeText(t.props.children)),
        preview: t.props.children,
        guide: guideAnchor(t.props.id),
        target: { type: 'guide', anchor: guideAnchor(t.props.id) },
        boost: 0.95,
      });
    }
  }
  for (const term of TERMS) {
    out.push({
      id: `term:${term.id}`,
      group: 'guide',
      title: term.title,
      where: `${GUIDE_WHERE} › מונחים`,
      text: clean(nodeText(term.body)),
      keywords: term.aliases,
      preview: term.body,
      guide: termAnchor(term.id),
      target: { type: 'guide', anchor: termAnchor(term.id) },
    });
  }
  return out;
}

let cache: SearchEntry[] | null = null;

export function staticEntries(): SearchEntry[] {
  if (cache) return cache;
  const out: SearchEntry[] = [];
  for (const s of FORM_SECTIONS) {
    const help = sectionHelp[s.key];
    out.push({
      id: `section:${s.key}`,
      group: 'form',
      title: s.title,
      where: FORM_WHERE,
      text: help ? helpText(help) : undefined,
      help,
      guide: help?.guide ? guideAnchor(help.guide) : undefined,
      target: { type: 'section', section: s.key },
      boost: 1.15,
    });
  }
  for (const [key, help] of Object.entries(fieldHelp)) {
    const section = FIELD_SECTION[key];
    if (section === undefined) continue;
    out.push({
      id: `field:${key}`,
      group: section ? 'form' : 'results',
      title: help.title,
      where: section ? `${FORM_WHERE} › ${sectionTitle(section)}` : RESULTS_WHERE,
      text: helpText(help),
      help,
      guide: help.guide ? guideAnchor(help.guide) : undefined,
      target: { type: 'field', section, label: help.title },
      boost: 1.1,
    });
  }
  const alt = sectionHelp.alternatives;
  if (alt) {
    out.push({
      id: 'result:alternatives', group: 'results', title: alt.title, where: RESULTS_WHERE, text: helpText(alt), help: alt,
      guide: alt.guide ? guideAnchor(alt.guide) : undefined, target: { type: 'field', section: null, label: alt.title },
    });
  }
  for (const label of RESULT_SECTIONS) {
    out.push({
      id: `result:${label}`, group: 'results', title: label, where: RESULTS_WHERE,
      guide: guideAnchor(RESULT_GUIDE[label] ?? 'detail-tables'), target: { type: 'result', label },
    });
  }
  out.push(...guideEntries());
  cache = out;
  return out;
}

/** Ids every field "?" must have in FIELD_SECTION (test: a new "?" must say where it is). */
export const FIELD_SECTION_KEYS = Object.keys(FIELD_SECTION);
