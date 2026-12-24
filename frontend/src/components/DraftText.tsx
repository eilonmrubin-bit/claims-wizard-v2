/**
 * Free-text fields of the form. The typed text stays in the field and reaches the form after a
 * short pause, on leaving the field, or on Ctrl (before a shortcut such as Ctrl+S): every change
 * of the form redraws all of it, and doing so on each key made fast typing stutter.
 */
import { useEffect, useRef, useState } from 'react';
import type { ComponentProps, FocusEvent, KeyboardEvent } from 'react';
import { Input } from 'antd';

const PAUSE_MS = 500;

interface DraftProps<E> {
  value: string;
  /** The text to keep in the form */
  onText: (text: string) => void;
  onBlur?: (e: FocusEvent<E>) => void;
  onKeyDown?: (e: KeyboardEvent<E>) => void;
}

function useDraft<E>({ value, onText, onBlur, onKeyDown }: DraftProps<E>) {
  const [draft, setDraft] = useState<string | null>(null);
  const pending = useRef<string | null>(null);
  const timer = useRef<number | undefined>(undefined);
  // The latest handler: the one of the render in which the typing began may hold older form data
  const send = useRef(onText);
  useEffect(() => { send.current = onText; });
  useEffect(() => () => window.clearTimeout(timer.current), []);

  const commit = () => {
    window.clearTimeout(timer.current);
    if (pending.current === null) return;
    const text = pending.current;
    pending.current = null;
    setDraft(null);
    send.current(text);
  };
  return {
    value: draft ?? value,
    onChange: (e: { target: { value: string } }) => {
      pending.current = e.target.value;
      setDraft(e.target.value);
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(commit, PAUSE_MS);
    },
    onBlur: (e: FocusEvent<E>) => { commit(); onBlur?.(e); },
    onKeyDown: (e: KeyboardEvent<E>) => { if (e.key === 'Control' || e.key === 'Meta') commit(); onKeyDown?.(e); },
  };
}

type Props<P, E> = Omit<P, 'value' | 'onChange' | 'onBlur' | 'onKeyDown'> & DraftProps<E>;

export function DraftInput({ value, onText, onBlur, onKeyDown, ...rest }: Props<ComponentProps<typeof Input>, HTMLInputElement>) {
  return <Input {...rest} {...useDraft({ value, onText, onBlur, onKeyDown })} />;
}

export function DraftTextArea({ value, onText, onBlur, onKeyDown, ...rest }: Props<ComponentProps<typeof Input.TextArea>, HTMLTextAreaElement>) {
  return <Input.TextArea {...rest} {...useDraft({ value, onText, onBlur, onKeyDown })} />;
}
