import { useCallback, useContext, useEffect, useId, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { Popover } from 'antd';
import { BankOutlined, CloseOutlined, QuestionCircleOutlined, ReadOutlined } from '@ant-design/icons';
import { usePreferences } from '../preferences';
import { guideAnchor } from '../guide/anchors';
import { InGuideContext, openGuide } from '../guide/navigation';
import { LabelIdContext } from './fieldLabel';

export interface HelpContent {
  title: string;
  body: ReactNode;
  example?: ReactNode;
  /** Guide topic or chapter id (guide/chapters/*.tsx): adds "הסבר מלא במדריך" at the bottom. */
  guide?: string;
  /** Normative background topic (legal/background): adds "מקור נורמטיבי" next to the guide link. */
  background?: string;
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
 * Keyboard: Enter on the "?", or F1 inside the field (app/useFieldHelpKey.ts); passing over it
 * with Tab does not open it, so it never covers the next fields.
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
      arrow={{ pointAtCenter: true }}
      rootClassName={`help-popover${wide ? ' help-popover-wide' : ''}${pinned ? ' is-pinned' : ''} ${popupClass}`}
      title={
        <div className="help-title">
          <span>{help.title}</span>
          <button type="button" className="help-close" aria-label="סגור את ההסבר" onClick={close}>
            <CloseOutlined />
          </button>
        </div>
      }
      content={
        <div className="help-body">
          <div>{help.body}</div>
          {help.example && (
            <div className="help-example">
              <span className="help-example-label">לדוגמא: </span>
              {help.example}
            </div>
          )}
          {!inGuide && (help.guide || help.background) && (
            <div className="help-links">
              {help.guide && (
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
              {help.background && (
                <button
                  type="button"
                  className="help-guide-link"
                  onClick={() => {
                    const tip = triggerRef.current;
                    close();
                    openGuide({ target: guideAnchor(`bg-${help.background}`), returnTo: tip });
                  }}
                >
                  <BankOutlined /><span>מקור נורמטיבי</span>
                </button>
              )}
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
        data-help-title={help.title}
        aria-expanded={open}
        onMouseEnter={hoverIn}
        onMouseLeave={hoverOut}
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
/** `tool`: an icon placed to the left of the "?" (e.g. a reference table), never a note under the field */
export function HelpLabel({ text, help, tool }: { text: ReactNode; help?: HelpContent; tool?: ReactNode }) {
  const labelId = useContext(LabelIdContext);
  return (
    <span className="help-label">
      <span id={labelId}>{text}</span>
      {help && <HelpTip help={help} />}
      {tool}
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
