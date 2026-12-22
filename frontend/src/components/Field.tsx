/**
 * A form field: Ant Design's Form.Item whose label is linked to its control. Use it instead of
 * Form.Item: outside a named form, Form.Item leaves the label and the control unconnected.
 * The control is the single child; a control wrapped in something else takes its id by itself.
 */
import { isValidElement, useId } from 'react';
import type { ReactNode } from 'react';
import { Form } from 'antd';
import type { FormItemProps } from 'antd';
import { LabelIdContext, isGroupControl, linkControl } from './fieldLabel';

type FieldProps = Omit<FormItemProps, 'children'> & {
  children?: ReactNode;
  /** The child is a set of buttons with a name of its own: no single control to go to */
  group?: boolean;
};

export default function Field({ label, children, group, ...rest }: FieldProps) {
  const id = useId();
  const labelId = `${id}label`;
  const named = label !== undefined && label !== ' ';
  const single = named && !group && isValidElement(children) && !isGroupControl(children);
  return (
    <Form.Item
      {...rest}
      htmlFor={single ? id : undefined}
      label={typeof label === 'string' && named
        ? <span id={labelId}>{label}</span>
        : label && <LabelIdContext.Provider value={labelId}>{label}</LabelIdContext.Provider>}
    >
      {named && !group ? linkControl(children, id, labelId, { required: rest.required, invalid: rest.validateStatus === 'error' }) : children}
    </Form.Item>
  );
}
