/**
 * Preview of the chosen result: its explanation (the "?" text, the guide topic or the term),
 * and links to the place itself and to the full explanation in the guide.
 */
import { useMemo } from 'react';
import { AimOutlined, ReadOutlined } from '@ant-design/icons';
import { GuideNavContext, openGuide } from '../guide/navigation';
import { search, snippet } from './engine';
import type { Hit, prepare } from './engine';
import { reachable } from './navigate';
import type { SearchNav } from './navigate';
import Marked from './Marked';

interface Props {
  hit: Hit;
  index: ReturnType<typeof prepare>;
  nav: SearchNav;
  onChoose: () => void;
  onClose: () => void;
}

function goLabel(hit: Hit): string {
  const t = hit.entry.target;
  if (t.type === 'guide') return 'פתיחה במדריך';
  if (t.type === 'section') return 'מעבר לשלב בטופס';
  if (t.type === 'result') return 'מעבר לחלק בתוצאות';
  return 'מעבר לשדה';
}

function blockedNote(nav: SearchNav): string {
  if (!nav.inEditor) return 'כדי לעבור למקום הזה, פותחים לקוח.';
  return 'כדי לעבור לתוצאות, לוחצים קודם "חשב זכויות".';
}

export default function SearchPreview({ hit, index, nav, onChoose, onClose }: Props) {
  const { entry } = hit;
  // The guide topic this entry links to: shown under a short "?" text, or instead of a missing one
  const topic = useMemo(() => {
    if (entry.preview || !entry.guide) return null;
    return index.find((p) => p.entry.group === 'guide' && p.entry.guide === entry.guide && p.entry.preview)?.entry ?? null;
  }, [entry, index]);
  // No explanation and no topic: the closest guide topic by name
  const related = useMemo(() => {
    if (entry.help || entry.preview || topic) return null;
    const guideOnly = index.filter((p) => p.entry.group === 'guide');
    return search(guideOnly, entry.title, 1).hits[0]?.entry ?? null;
  }, [entry, index, topic]);
  const guideId = entry.guide ?? related?.guide;
  const canGo = reachable(entry.target, nav);
  const toGuide = (id: string) => { onClose(); openGuide({ target: id }); };

  return (
    <div className="search-preview" aria-live="polite">
      <div className="search-preview-where">{entry.where}</div>
      <h3 className="search-preview-title">{entry.title}</h3>
      <div className="search-preview-body">
        <GuideNavContext.Provider value={toGuide}>
          {entry.help ? (
            <>
              <div>{entry.help.body}</div>
              {entry.help.example && <div className="search-preview-example"><b>לדוגמה: </b>{entry.help.example}</div>}
              {topic && (
                <div className="search-preview-topic">
                  <div className="search-preview-from">מהמדריך: {topic.title}</div>
                  <div className="search-preview-guide">{topic.preview}</div>
                </div>
              )}
            </>
          ) : entry.preview ? (
            <div className="search-preview-guide">{entry.preview}</div>
          ) : entry.text ? (
            <p><Marked segments={snippet(entry.text, hit.matched, 60)} /></p>
          ) : topic ? (
            <>
              <div className="search-preview-from">מהמדריך: {topic.title}</div>
              <div className="search-preview-guide">{topic.preview}</div>
            </>
          ) : related ? (
            <>
              <div className="search-preview-from">מהמדריך: {related.title}</div>
              <div className="search-preview-guide">{related.preview ?? related.text}</div>
            </>
          ) : null}
        </GuideNavContext.Provider>
      </div>
      <div className="search-preview-actions">
        {entry.target.type !== 'guide' && (
          canGo ? (
            <button type="button" className="search-action is-primary" onClick={onChoose}>
              <AimOutlined /><span>{goLabel(hit)}</span>
            </button>
          ) : <span className="search-preview-note">{blockedNote(nav)}</span>
        )}
        {guideId && (
          <button
            type="button"
            className={`search-action${entry.target.type === 'guide' ? ' is-primary' : ''}`}
            onClick={() => toGuide(guideId)}
          >
            <ReadOutlined /><span>{entry.target.type === 'guide' ? 'פתיחה במדריך' : 'הסבר מלא במדריך'}</span>
          </button>
        )}
      </div>
    </div>
  );
}
