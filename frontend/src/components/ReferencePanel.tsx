import { useEffect, useState } from 'react';
import { withTermLinks } from '../guide/termLinks';
import { Alert, Spin } from 'antd';
import { ArrowRightOutlined, HomeOutlined } from '@ant-design/icons';
import { GUIDE_CHAPTERS } from '../guide/guideContent';
import { guideAnchor, refAnchor, scrollToAnchor } from '../guide/anchors';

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

/**
 * Guide page (full window, with a back button): the user guide (chapters from guide/guideContent.tsx) followed by
 * the base data ("נתוני יסוד", from GET /reference: the same settings, tables and
 * constants the calculation reads). A side index jumps to any chapter or data section.
 */
export default function ReferencePanel({ open, onClose, onGoHome }: { open: boolean; onClose: () => void; onGoHome: () => void }) {
  const [data, setData] = useState<RefData | null>(null);
  const [error, setError] = useState(false);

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

  // Esc returns from the guide, like the back button
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  const navItem = (id: string, title: string) => (
    <li key={id}>
      <a href={`#${id}`} onClick={(e) => { e.preventDefault(); scrollToAnchor(id); }}>{title}</a>
    </li>
  );

  if (!open) return null;

  return (
    <div className="guide-page" role="dialog" aria-modal="true" aria-label="מדריך">
      <header className="guide-page-head">
        {/* Same place and look as the main toolbar: home first (far right), then back */}
        <div className="toolbar-group">
          <button type="button" className="tb-btn" onClick={onGoHome}>
            <HomeOutlined /><span>מסך הבית</span>
          </button>
          <button type="button" className="tb-btn guide-back" onClick={onClose} autoFocus>
            <ArrowRightOutlined /><span>חזרה</span>
          </button>
        </div>
        <h1 className="guide-page-title">מדריך</h1>
      </header>
      <div className="guide-layout">
        <nav className="guide-index" aria-label="תוכן עניינים">
          <div className="guide-index-head">מדריך</div>
          <ul>{GUIDE_CHAPTERS.map((c) => navItem(guideAnchor(c.id), c.title))}</ul>
          <div className="guide-index-head">נתוני יסוד</div>
          <ul>{(data?.sections ?? []).map((s) => navItem(refAnchor(s.key), s.title))}</ul>
        </nav>

        <div className="ref-page guide-body">
          <h2 className="guide-part">מדריך</h2>
          {GUIDE_CHAPTERS.map((c) => (
            <section key={c.id} id={guideAnchor(c.id)} className="guide-chapter">
              <h3>{c.title}</h3>
              {c.body}
            </section>
          ))}

          <h2 className="guide-part" id="ref-top">נתוני יסוד</h2>
          {error && <Alert type="error" showIcon title="שגיאה בטעינת הנתונים" />}
          {!data && !error && <div className="ref-loading"><Spin /></div>}
          {data?.sections.map((s) => (
            <section key={s.key} id={refAnchor(s.key)} className="ref-section">
              <h3>{s.title}</h3>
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
            </section>
          ))}
          {data && <p className="ref-note">{data.tables_note}</p>}
        </div>
      </div>
    </div>
  );
}
