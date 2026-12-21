/**
 * The office intake questionnaire inside the wizard (user, 21.12.2026): the same page the staffer
 * uses (questionnaire/app.js, embedded mode), shown in a window. Opens empty ("שאלון במשרד") or
 * with a questionnaire from the Drive folder to continue (e.g. one the staffer handed over).
 * "קליטה לאשף" at its end makes the client, exactly like "קליטה" in the list.
 * Nothing is kept in the browser: closing the window before "קליטה לאשף" drops the answers.
 */
import { useEffect, useRef, useState } from 'react';
import { Modal, Spin } from 'antd';
import { questionnaireInbox } from './questionnaireInbox';

interface Props {
  open: boolean;
  /** questionnaire text to continue; null = a new one */
  text: string | null;
  title: string;
  onClose: () => void;
  onImport: (text: string) => void;
}

export default function QuestionnaireForm({ open, text, title, onClose, onImport }: Props) {
  const [page, setPage] = useState<{ html: string } | { error: string } | null>(null);
  const frame = useRef<HTMLIFrameElement>(null);

  useEffect(() => {
    if (!open || page) return;
    questionnaireInbox.page().then((html) => setPage({ html }), (e: Error) => setPage({ error: e.message }));
  }, [open, page]);

  useEffect(() => {
    if (!open) return undefined;
    const onMessage = (e: MessageEvent) => {
      if (!frame.current || e.source !== frame.current.contentWindow) return;
      const data = e.data as { type?: string; text?: string } | null;
      if (data?.type === 'questionnaire-ready' && text) {
        frame.current.contentWindow?.postMessage({ type: 'questionnaire-load', text }, '*');
      }
      if (data?.type === 'questionnaire-import' && typeof data.text === 'string') onImport(data.text);
    };
    window.addEventListener('message', onMessage);
    return () => window.removeEventListener('message', onMessage);
  }, [open, text, onImport]);

  const close = () => Modal.confirm({
    title: 'לסגור את השאלון?',
    content: 'תשובות שלא נקלטו לאשף לא יישמרו.',
    okText: 'סגירה',
    cancelText: 'חזרה לשאלון',
    onOk: onClose,
  });

  return (
    <Modal open={open} title={title} footer={null} onCancel={close} destroyOnClose width={720} maskClosable={false}>
      {page === null && <Spin />}
      {page && 'error' in page && <p>{page.error}</p>}
      {page && 'html' in page && (
        <iframe ref={frame} className="questionnaire-frame" title="שאלון קליטה" srcDoc={page.html} />
      )}
    </Modal>
  );
}
