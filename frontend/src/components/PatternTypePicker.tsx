import type { PatternType } from '../types';
import { HelpTip } from './Help';

// Mini week illustration: one row per week, 7 cells from Sunday (right) to Saturday (left).
// Cell value: 1 = work day, 0 = day off, 0.5 = sometimes.
type Week = number[];

const DAY_LETTERS = ['א', 'ב', 'ג', 'ד', 'ה', 'ו', 'ש'];

function WeekIllustration({ weeks, captions }: { weeks: Week[]; captions?: string[] }) {
  return (
    <div className="ptp-illustration" aria-hidden="true">
      <div className="ptp-row ptp-row-head">
        <span className="ptp-caption" />
        {DAY_LETTERS.map((d) => (
          <span key={d} className="ptp-day-letter">{d}</span>
        ))}
      </div>
      {weeks.map((w, i) => (
        <div key={i} className="ptp-row">
          <span className="ptp-caption">{captions?.[i] ?? ''}</span>
          {w.map((v, j) => (
            <span
              key={j}
              className={`ptp-cell${v === 1 ? ' on' : v > 0 ? ' partial' : ''}`}
            />
          ))}
        </div>
      ))}
    </div>
  );
}

const OPTIONS: {
  value: PatternType;
  title: string;
  summary: string;
  example: string;
  weeks: Week[];
  captions: string[];
}[] = [
  {
    value: 'weekly_simple',
    title: 'שבועי',
    summary: 'אותו שבוע חוזר על עצמו לאורך כל התקופה.',
    example: 'ראשון עד חמישי, 07:00–16:00, כל שבוע.',
    weeks: [
      [1, 1, 1, 1, 1, 0, 0],
      [1, 1, 1, 1, 1, 0, 0],
      [1, 1, 1, 1, 1, 0, 0],
    ],
    captions: ['שבוע 1', 'שבוע 2', 'שבוע 3'],
  },
  {
    value: 'cyclic',
    title: 'מחזורי',
    summary: 'כמה שבועות שונים זה מזה, שחוזרים בסבב קבוע.',
    example: 'שבוע אחד ראשון–חמישי ושבוע אחד ראשון–שישי, לסירוגין.',
    weeks: [
      [1, 1, 1, 1, 1, 0, 0],
      [1, 1, 1, 1, 1, 1, 0],
      [1, 1, 1, 1, 1, 0, 0],
    ],
    captions: ['שבוע 1', 'שבוע 2', 'שבוע 1'],
  },
  {
    value: 'statistical',
    title: 'סטטיסטי',
    summary: 'אין לוח קבוע, רק ממוצע: כמה ימים מכל סוג ובכמה שעות. המערכת בונה מזה שבוע מייצג.',
    example: 'בערך 22 ימים בחודש, 9 שעות ביום, ועוד 2 לילות בשבוע.',
    weeks: [[1, 1, 1, 1, 1, 0.5, 0]],
    captions: ['ממוצע'],
  },
];

function PatternTypeGuide() {
  return (
    <div className="ptp-guide">
      {OPTIONS.map((o) => (
        <div key={o.value} className="ptp-guide-item">
          <div className="ptp-guide-title">{o.title}</div>
          <div className="ptp-summary">{o.summary}</div>
          <WeekIllustration weeks={o.weeks} captions={o.captions} />
          <div className="ptp-example">
            <b>לדוגמה: </b>
            {o.example}
          </div>
        </div>
      ))}
    </div>
  );
}

export default function PatternTypePicker({
  value,
  onChange,
}: {
  value: PatternType;
  onChange: (v: PatternType) => void;
}) {
  return (
    <div className="ptp-compact">
      <div className="ptp-segmented" role="radiogroup" aria-label="סוג דפוס">
        {OPTIONS.map((o) => {
          const selected = value === o.value;
          return (
            <button
              key={o.value}
              type="button"
              role="radio"
              aria-checked={selected}
              className={`ptp-seg${selected ? ' selected' : ''}`}
              onClick={() => !selected && onChange(o.value)}
            >
              {o.title}
            </button>
          );
        })}
      </div>
      <span className="ptp-current-hint">{OPTIONS.find((o) => o.value === value)?.summary}</span>
      <HelpTip
        wide
        help={{ title: 'איזה סוג דפוס לבחור?', body: <PatternTypeGuide />, guide: 'pattern-type' }}
      />
    </div>
  );
}
