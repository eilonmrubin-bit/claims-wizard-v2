/**
 * Reader of the single legal-text file, docs/legal/LEGAL_TEXT.md (user, 22.12.2026).
 *
 * Every legal text the program shows is written there and only there. The claim and the Excel read
 * the same file (backend/app/export/legal_text.py). Format: docs/skills/legal-sources/SKILL.md.
 * To change a source or a summary: change the file, after checking it in Nevo and with the user's approval.
 */
import raw from '../../../docs/legal/LEGAL_TEXT.md?raw';

export interface LegalSource {
  /** Stable id inside the topic: an industry entry with the same key replaces the general one */
  key: string;
  /** The rule, as a short full sentence */
  rule: string;
  /** Statute / extension order / ruling, with section and Yalkut HaPirsumim number when known */
  source: string;
}

export interface LegalTopic {
  title: string;
  general: LegalSource[];
  byIndustry?: Record<string, LegalSource[]>;
}

/** One ruling summary: a heading, the holding in one sentence, and its paragraphs and lists. */
export interface CaseLawText {
  id: string;
  title: string;
  gist?: string;
  blocks: { list: boolean; items: string[] }[];
}

export interface LegalText {
  names: Record<string, string>;
  topics: Record<string, LegalTopic>;
  caseLaw: Record<string, CaseLawText[]>;
  industryLabels: Record<string, string>;
  /** ISO date of the next half-yearly full review against Nevo (1 January or 1 July) */
  nextReview: string;
}

export function parseLegalText(text: string): LegalText {
  const out: LegalText = { names: {}, topics: {}, caseLaw: {}, industryLabels: {}, nextReview: '' };
  let kind = '';
  let topic: LegalTopic | undefined;
  let topicId = '';
  let rules: LegalSource[] = [];
  let ruling: CaseLawText | undefined;
  let blank = true;

  const fail = (line: number, what: string): never => {
    throw new Error(`LEGAL_TEXT.md:${line}: ${what}`);
  };
  const resolve = (t: string, line: number) =>
    t.replace(/\{((?:law|order|claim_order|case)\.\w+)\}/g, (_, k: string) => out.names[k] ?? fail(line, `unknown name ${k}`));

  text.split(/\r?\n/).forEach((rawLine, i) => {
    const n = i + 1;
    const line = rawLine.trimEnd();
    if (line.startsWith('>')) return;
    if (!line) {
      blank = true;
      return;
    }
    const afterBlank = blank;
    blank = false;
    const heading = /^(#{1,2}) ([^:]+?)(?:: (.+))?$/.exec(line);
    if (heading) {
      const [, level, word, rest = ''] = heading;
      const [id, title = ''] = rest.split(' | ');
      kind = word;
      if (level === '#') {
        if (word === 'נושא') {
          topic = { title, general: [] };
          topicId = id;
          out.topics[id] = topic;
        } else if (word === 'הבדיקה המלאה הבאה') {
          const d = /^(\d{2})\.(\d{2})\.(\d{4})$/.exec(rest) ?? fail(n, 'bad date');
          out.nextReview = `${d[3]}-${d[2]}-${d[1]}`;
        } else if (word !== 'שמות') fail(n, `unknown heading ${word}`);
      } else if (word === 'כללים') {
        rules = topic!.general;
        if (id !== 'כללי') {
          rules = [];
          (topic!.byIndustry ??= {})[id] = rules;
          out.industryLabels[id] = title;
        }
      } else if (word === 'פסיקה') {
        ruling = { id, title, blocks: [] };
        (out.caseLaw[topicId] ??= []).push(ruling);
      } else if (!['כתב התביעה', 'הערות לאקסל', 'הערות פנימיות'].includes(word)) fail(n, `unknown heading ${word}`);
      return;
    }
    if (kind === 'שמות' || kind === 'כללים') {
      const item = /^- \[([\w.-]+)\] (.+)$/.exec(line);
      if (item && kind === 'שמות') out.names[item[1]] = item[2];
      else if (item) rules.push({ key: item[1], rule: item[2], source: '' });
      else if (kind === 'כללים' && rules.length && line.startsWith('  מקור: ')) {
        rules[rules.length - 1].source = resolve(line.slice('  מקור: '.length), n);
      } else fail(n, 'unexpected line');
    } else if (kind === 'פסיקה') {
      if (line.startsWith('תמצית: ')) ruling!.gist = line.slice('תמצית: '.length);
      else {
        const list = line.startsWith('- ');
        const item = resolve(list ? line.slice(2) : line, n);
        const last = ruling!.blocks[ruling!.blocks.length - 1];
        if (list && last?.list && !afterBlank) last.items.push(item);
        else ruling!.blocks.push({ list, items: [item] });
      }
    }
    // "כתב התביעה" and "הערות לאקסל" are read by the claim and the Excel only (legal_text.py); "הערות פנימיות" are the office's, in no file
  });
  return out;
}

export const LEGAL_TEXT: LegalText = parseLegalText(raw);
