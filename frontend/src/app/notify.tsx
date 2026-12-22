/**
 * Failure messages: what happened and what to do. They stay on screen until closed (or until the
 * next message replaces them); success messages still disappear by themselves.
 */
import { message } from 'antd';
import { CloseOutlined } from '@ant-design/icons';

/** Ending for a failure whose cause the program does not know. */
export const TRY_AGAIN = 'יש לנסות שוב. אם זה חוזר, יש לסגור את התוכנה ולפתוח אותה מחדש.';

export const NOT_DONE = `הפעולה לא בוצעה. ${TRY_AGAIN}`;

export function showError(text: string, { key = 'error', onClick }: { key?: string; onClick?: () => void } = {}) {
  const close = () => message.destroy(key);
  message.error({
    key,
    duration: 0,
    content: (
      <span className="toast-error" role="alert">
        {onClick
          ? <button type="button" className="toast-link" onClick={() => { close(); onClick(); }}>{text}</button>
          : <span>{text}</span>}
        <button type="button" className="toast-close" aria-label="סגור את ההודעה" onClick={close}><CloseOutlined /></button>
      </span>
    ),
  });
}

/** The server's own explanation when there is one, otherwise `fallback`. */
export const errorText = (e: unknown, fallback: string) =>
  e instanceof Error && /[א-ת]/.test(e.message) ? e.message : fallback;
