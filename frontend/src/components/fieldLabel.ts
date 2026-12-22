import { cloneElement, createContext, isValidElement } from 'react';
import type { ReactElement, ReactNode } from 'react';
import { Checkbox, Button, Popover, Radio, Segmented } from 'antd';

/** Id for the label's text (without its "?"): HelpLabel puts it on the text, see components/Field.tsx */
export const LabelIdContext = createContext<string | undefined>(undefined);

/** Controls made of several buttons: named by the label, but a click on it can't focus "the" field */
const GROUPS: unknown[] = [Radio.Group, Checkbox.Group, Segmented];
export const isGroupControl = (node: ReactNode) => isValidElement(node) && GROUPS.includes(node.type);

/**
 * The control with its id and its name (aria-labelledby), so a screen reader reads the label
 * and a click on the label goes to the control. Anything but a single component stays as is.
 */
export function linkControl(node: ReactNode, id: string, labelId: string, state?: { required?: boolean; invalid?: boolean }): ReactNode {
  if (!isValidElement(node) || typeof node.type === 'string') return node;
  const el = node as ReactElement<Record<string, unknown>>;
  // A button has a name of its own
  if (node.type === Button) return node;
  // A bubble around the control: the control is inside it
  if (node.type === Popover) return cloneElement(el, {}, linkControl(el.props.children as ReactNode, id, labelId, state));
  return cloneElement(el, {
    ...(isGroupControl(node) ? {} : { id: el.props.id ?? id }),
    ...(el.props['aria-label'] ? {} : { 'aria-labelledby': el.props['aria-labelledby'] ?? labelId }),
    ...(state?.required ? { 'aria-required': true } : {}),
    ...(state?.invalid ? { 'aria-invalid': true } : {}),
  });
}
