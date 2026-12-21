/**
 * The answers of one questionnaire in Hebrew, by section, for whoever prepares the claim
 * (user, 21.12.2026). Free text the client wrote in Arabic is marked "לתרגום".
 * Backend: app/questionnaire_summary.py. Printing opens the summary in its own window.
 */
import { Button, Modal, Spin, Tag } from 'antd';
import { PrinterOutlined } from '@ant-design/icons';
import { useEffect, useState } from 'react';
import type { InboxSummary } from './questionnaireInbox';
import { questionnaireInbox } from './questionnaireInbox';

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c] as string));

const shown = (iso: string | null) =>
  iso ? new Date(iso).toLocaleDateString('he-IL', { day: '2-digit', month: '2-digit', year: 'numeric' }).replace(/\//g, '.') : '';

function printHtml(s: InboxSummary): string {
  const body = s.sections.map((sec) => `<h2>${esc(sec.title)}</h2><table>${sec.rows.map((r) =>
    `<tr><th>${esc(r.q)}</th><td>${esc(r.a)}${r.arabic ? ' <b>(בערבית, לתרגום)</b>' : ''}</td></tr>`).join('')}</table>`).join('');
  return `<!DOCTYPE html><html lang="he" dir="rtl"><head><meta charset="utf-8"><title>${esc(s.name || 'שאלון')}</title>
<style>body{font-family:David,'Frank Ruhl Libre',serif;font-size:12pt;margin:24px}h1{font-size:16pt}h2{font-size:13pt;margin:18px 0 6px}
table{border-collapse:collapse;width:100%}th,td{border:1px solid #999;padding:4px 8px;text-align:right;vertical-align:top}th{width:45%;font-weight:normal;background:#f3f3f3}</style>
</head><body><h1>שאלון קליטה: ${esc(s.name)}</h1><p>מולא ב-${esc(shown(s.filled_at))}${s.lang ? `, ב${esc(s.lang)}` : ''}${s.staff ? ', הושלם במשרד' : ''}</p>${body}</body></html>`;
}

export default function QuestionnaireSummary({ file, onClose }: { file: string | null; onClose: () => void }) {
  // the answer is kept with the file it belongs to, so switching files never shows a stale one
  const [loaded, setLoaded] = useState<{ file: string; data?: InboxSummary; error?: string } | null>(null);
  useEffect(() => {
    if (!file) return undefined;
    let live = true;
    questionnaireInbox.summary(file)
      .then((data) => { if (live) setLoaded({ file, data }); })
      .catch((e: Error) => { if (live) setLoaded({ file, error: e.message }); });
    return () => { live = false; };
  }, [file]);
  const current = loaded && loaded.file === file ? loaded : null;
  const data = current?.data ?? null;
  const error = current?.error ?? '';

  const print = () => {
    if (!data) return;
    const w = window.open('', '_blank');
    if (!w) return;
    w.document.write(printHtml(data));
    w.document.close();
    w.focus();
    w.print();
  };

  return (
    <Modal
      open={!!file}
      title={data ? `סיכום השאלון: ${data.name}` : 'סיכום השאלון'}
      onCancel={onClose}
      footer={<Button icon={<PrinterOutlined />} disabled={!data} onClick={print}>הדפסה</Button>}
      width={720}
      destroyOnClose
    >
      {error && <p>{error}</p>}
      {!data && !error && <Spin />}
      {data && (
        <div className="questionnaire-summary">
          <p className="questionnaire-inbox-meta">
            מולא ב-{shown(data.filled_at)}{data.lang ? `, ב${data.lang}` : ''}{data.staff ? '. הושלם במשרד' : ''}
            {data.to_translate > 0 && `. ${data.to_translate === 1 ? 'תשובה אחת כתובה' : `${data.to_translate} תשובות כתובות`} בערבית ומסומנות לתרגום.`}
          </p>
          {data.sections.map((sec) => (
            <section key={sec.title}>
              <h3>{sec.title}</h3>
              <dl>
                {sec.rows.map((r) => (
                  <div key={r.q}>
                    <dt>{r.q}</dt>
                    <dd>{r.a}{r.arabic && <Tag color="gold" style={{ marginInlineStart: 8 }}>בערבית, לתרגום</Tag>}</dd>
                  </div>
                ))}
              </dl>
            </section>
          ))}
        </div>
      )}
    </Modal>
  );
}
