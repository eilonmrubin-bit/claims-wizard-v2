import { useCallback, useEffect, useId, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { Popover } from 'antd';
import { CloseOutlined, QuestionCircleOutlined } from '@ant-design/icons';
import { usePreferences } from '../preferences';

export interface HelpContent {
  title: string;
  body: ReactNode;
  example?: ReactNode;
}

const OPEN_DELAY = 250;
const CLOSE_DELAY = 300;

/** Only one explanation is open at a time: opening one closes the previous. */
let closeCurrent: (() => void) | null = null;

/**
 * Small "?" button that opens a short explanation in plain Hebrew.
 * Hover opens it (after a short delay) and it stays open while the mouse is
 * over the "?" or the bubble. A click pins it open; a second click does not
 * close it. A pinned bubble closes on Esc, a click outside, or its ✕ button.
 */
export function HelpTip({ help, wide = false }: { help: HelpContent; wide?: boolean }) {
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  const triggerRef = useRef<HTMLSpanElement>(null);
  const popupClass = `help-pop-${useId().replace(/[^a-zA-Z0-9_-]/g, '')}`;

  const close = useCallback(() => {
    window.clearTimeout(timer.current);
    setOpen(false);
    setPinned(false);
  }, []);

  const show = useCallback(() => {
    if (closeCurrent && closeCurrent !== close) closeCurrent();
    closeCurrent = close;
    setOpen(true);
  }, [close]);

  const hoverOpens = usePreferences().prefs.help_mode === 'hover';
  const hoverIn = () => {
    window.clearTimeout(timer.current);
    if (!hoverOpens) return;
    if (!open) timer.current = window.setTimeout(show, OPEN_DELAY);
  };
  const hoverOut = () => {
    window.clearTimeout(timer.current);
    if (!pinned) timer.current = window.setTimeout(() => setOpen(false), CLOSE_DELAY);
  };

  // Keep it open while the mouse is over the bubble itself.
  useEffect(() => {
    if (!open) return;
    const popup = document.querySelector<HTMLElement>(`.${popupClass}`);
    if (!popup) return;
    popup.addEventListener('mouseenter', hoverIn);
    popup.addEventListener('mouseleave', hoverOut);
    return () => {
      popup.removeEventListener('mouseenter', hoverIn);
      popup.removeEventListener('mouseleave', hoverOut);
    };
  });

  // Esc or a click outside closes it.
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      const t = e.target as Node;
      if (triggerRef.current?.contains(t)) return;
      if (document.querySelector(`.${popupClass}`)?.contains(t)) return;
      close();
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close();
    };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open, close, popupClass]);

  useEffect(() => () => {
    window.clearTimeout(timer.current);
    if (closeCurrent === close) closeCurrent = null;
  }, [close]);

  const pin = () => {
    window.clearTimeout(timer.current);
    show();
    setPinned(true);
  };

  return (
    <Popover
      open={open}
      trigger={[]}
      placement="bottomRight"
      rootClassName={`help-popover${wide ? ' help-popover-wide' : ''}${pinned ? ' is-pinned' : ''} ${popupClass}`}
      title={
        <div className="help-title">
          <span>{help.title}</span>
          <button type="button" className="help-close" aria-label="סגור הסבר" onClick={close}>
            <CloseOutlined />
          </button>
        </div>
      }
      content={
        <div className="help-body">
          <div>{help.body}</div>
          {help.example && (
            <div className="help-example">
              <span className="help-example-label">לדוגמה: </span>
              {help.example}
            </div>
          )}
        </div>
      }
    >
      <span
        ref={triggerRef}
        className={`help-tip${open ? ' is-open' : ''}`}
        role="button"
        tabIndex={0}
        aria-label={`הסבר: ${help.title}`}
        aria-expanded={open}
        onMouseEnter={hoverIn}
        onMouseLeave={hoverOut}
        onFocus={show}
        onBlur={() => { if (!pinned) setOpen(false); }}
        onClick={(e) => { e.stopPropagation(); e.preventDefault(); pin(); }}
        onKeyDown={(e) => {
          e.stopPropagation();
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pin(); }
          if (e.key === 'Escape') close();
        }}
      >
        <QuestionCircleOutlined />
      </span>
    </Popover>
  );
}

/** A label (field or section) followed by an optional help "?" */
export function HelpLabel({ text, help }: { text: ReactNode; help?: HelpContent }) {
  return (
    <span className="help-label">
      <span>{text}</span>
      {help && <HelpTip help={help} />}
    </span>
  );
}
