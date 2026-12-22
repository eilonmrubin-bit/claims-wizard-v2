/**
 * The tooltip of a toolbar button. Shows only what the button itself doesn't: the action with its
 * shortcut ("בטל (Ctrl+Z)") or a fuller text, and the bare name only while the toolbar hides it.
 */
import { useRef, useState } from 'react';
import type { ReactElement } from 'react';
import { Tooltip } from 'antd';
import type { TooltipRef } from 'antd/es/tooltip';

/** useToolbarFit leaves a hidden name 1px wide, for screen readers */
const nameHidden = (button?: HTMLElement | null) =>
  ((button?.querySelector('span:not(.anticon)') as HTMLElement | null)?.offsetWidth ?? 0) <= 1;

export default function ToolbarTip({ name, keys, text, children }: {
  name: string;
  keys?: string;
  /** Replaces the name: what the button's caption leaves out */
  text?: string;
  children: ReactElement;
}) {
  const ref = useRef<TooltipRef>(null);
  const [open, setOpen] = useState(false);
  return (
    <Tooltip
      ref={ref}
      title={text || (keys ? `${name} (${keys})` : name)}
      open={open}
      onOpenChange={(next) => setOpen(next && (!!text || !!keys || nameHidden(ref.current?.nativeElement)))}
    >
      {children}
    </Tooltip>
  );
}
