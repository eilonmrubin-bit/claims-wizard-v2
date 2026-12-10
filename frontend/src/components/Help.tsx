import { useCallback, useContext, useEffect, useId, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { Popover } from 'antd';
import { CloseOutlined, QuestionCircleOutlined, ReadOutlined } from '@ant-design/icons';
import { usePreferences } from '../preferences';
import { guideAnchor } from '../guide/anchors';
import { InGuideContext, openGuide } from '../guide/navigation';

export interface HelpContent {
  title: string;
  body: ReactNode;
  example?: ReactNode;
  /** Guide topic or chapter id (guide/chapters/*.tsx): adds "הסבר מלא במדריך" at the bottom. */
  guide?: string;
}

const OPEN_DELAY = 250;
const CLOSE_DELAY = 300;

/** Only one explanation is open at a time: opening one closes the previous. */
let closeCurrent: (() => void) | null = null;
/** The pinned bubble (by its popup class): hovering another "?" must not replace it. */
let pinnedOwner: string | null = null;

/**
 * Small "?" button that opens a short explanation in plain Hebrew.
 * Hover opens it (after a short delay) and it stays open while the mouse is
 * over the "?" or the bubble. A click pins it open; a second click does not
 * close it. A pinned bubble closes on Esc, a click outside, or its ✕ button.
 */
export function HelpTip({ help, wide = false }: { help: HelpContent; wide?: boolean }) {
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  const inGuide = useContext(InGuideContext);
  const timer = useRef<number | undefined>(undefined);
  const triggerRef = useRef<HTMLSpanElement>(null);
  const popupClass = `help-pop-${useId().replace(/[^a-zA-Z0-9_-]/g, '')}`;

  const close = useCallback(() => {
    window.clearTimeout(timer.current);
    setOpen(false);
    setPinned(false);
    if (pinnedOwner === popupClass) pinnedOwner = null;
  }, [popupClass]);

  const show = useCallback(() => {
    if (closeCurrent && closeCurrent !== close) closeCurrent();
    closeCurrent = close;
    setOpen(true);
  }, [close]);

  const showOnHover = useCallback(() => {
    // A pinned bubble stays until Esc, a click outside or its ✕
    if (pinnedOwner && pinnedOwner !== popupClass) return;
    show();
  }, [popupClass, show]);

  const hoverOpens = usePreferences().prefs.help_mode === 'hover';
  const hoverIn = () => {
    window.clearTimeout(timer.current);
    if (!hoverOpens) return;
    if (!open) timer.current = window.setTimeout(showOnHover, OPEN_DELAY);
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

  // A pinned bubble must not hide other "?" buttons: lift the ones under it above it.
  useEffect(() => {
    if (!open || !pinned) return;
    const raised: HTMLElement[] = [];
    const lift = () => {
      const popup = document.querySelector<HTMLElement>(`.${popupClass} .ant-popover-container, .${popupClass} .ant-popover-inner`);
      if (!popup) return;
      const p = popup.getBoundingClientRect();
      document.querySelectorAll<HTMLElement>('.help-tip').forEach((tip) => {
        if (tip === triggerRef.current) return;
        const r = tip.getBoundingClientRect();
        if (r.right > p.left && r.left < p.right && r.bottom > p.top && r.top < p.bottom) {
          tip.classList.add('help-tip-raised');
          raised.push(tip);
        }
      });
    };
    // Once placed, and again after the opening animation
    const t1 = window.setTimeout(lift, 0);
    const t2 = window.setTimeout(lift, 350);
    return () => {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
      raised.forEach((tip) => tip.classList.remove('help-tip-raised'));
    };
  }, [open, pinned, popupClass]);

  useEffect(() => () => {
    window.clearTimeout(timer.current);
    if (closeCurrent === close) closeCurrent = null;
    if (pinnedOwner === popupClass) pinnedOwner = null;
  }, [close, popupClass]);

  const pin = () => {
    window.clearTimeout(timer.current);
    show();
    setPinned(true);
    pinnedOwner = popupClass;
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
          {help.guide && !inGuide && (
            <button
              type="button"
              className="help-guide-link"
              onClick={() => {
                const tip = triggerRef.current;
                close();
                openGuide({ target: guideAnchor(help.guide!), returnTo: tip });
              }}
            >
              <ReadOutlined /><span>הסבר מלא במדריך</span>
            </button>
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
        onFocus={() => { if (!pinnedOwner || pinnedOwner === popupClass) show(); }}
        onBlur={() => { if (!pinned) setOpen(false); }}
        onClick={(e) => { e.stopPropagation(); e.preventDefault(); pin(); }}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') { e.stopPropagation(); e.preventDefault(); pin(); }
          // Esc closes whichever bubble is open, also one opened from another "?"
          if (e.key === 'Escape') { closeCurrent?.(); close(); }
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

/** Several options in one explanation: each option starts on its own line. */
export function HelpOptions({ items }: { items: [string, ReactNode][] }) {
  return (
    <ul className="help-options">
      {items.map(([name, text]) => (
        <li key={name}><b>{name}:</b> {text}</li>
      ))}
    </ul>
  );
}
