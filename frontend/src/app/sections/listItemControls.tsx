/**
 * Shared controls for list items in the form (periods, patterns, tiers):
 * a delete button that asks first when the item has data.
 */
import type { ReactNode } from 'react';
import { Button, Popconfirm } from 'antd';
import { DeleteOutlined } from '@ant-design/icons';

interface DeleteItemButtonProps {
  onDelete: () => void;
  /** Item has user data: ask before deleting */
  confirm: boolean;
  /** Accessible name, e.g. "מחיקת תקופה 2" */
  ariaLabel: string;
  children?: ReactNode;
  size?: 'small' | 'middle';
}

export function DeleteItemButton({ onDelete, confirm, ariaLabel, children, size }: DeleteItemButtonProps) {
  const button = (
    <Button
      type="text"
      danger
      size={size}
      icon={<DeleteOutlined />}
      aria-label={ariaLabel}
      onClick={confirm ? undefined : onDelete}
    >
      {children}
    </Button>
  );
  if (!confirm) return button;
  return (
    <Popconfirm
      title="למחוק?"
      okText="מחק"
      cancelText="ביטול"
      okButtonProps={{ danger: true }}
      onConfirm={onDelete}
    >
      {button}
    </Popconfirm>
  );
}
