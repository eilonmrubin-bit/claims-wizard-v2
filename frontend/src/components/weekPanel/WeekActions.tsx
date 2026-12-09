/**
 * Week-level buttons: copy / paste week (cyclic patterns) and clear all days.
 * "bar" sits above the grid, "row" in the week's row label. In the row the copy and paste
 * buttons show their shortcuts, which work while the week header has the focus.
 */

import React from 'react';
import { Button, Popconfirm } from 'antd';
import { CopyOutlined, SnippetsOutlined, ClearOutlined } from '@ant-design/icons';

interface WeekActionsProps {
  variant: 'bar' | 'row';
  onCopyWeek?: () => void;
  onPasteWeek?: () => void;
  hasCopiedWeek?: boolean;
  hasWorkDays: boolean;
  onClearAll: () => void;
}

export const WeekActions: React.FC<WeekActionsProps> = ({
  variant,
  onCopyWeek,
  onPasteWeek,
  hasCopiedWeek,
  hasWorkDays,
  onClearAll,
}) => {
  const row = variant === 'row';
  return (
    <div className={row ? 'wp-row-actions' : 'wp-week-actions'}>
      {onCopyWeek && (
        <>
          <Button size="small" type={row ? 'text' : undefined} icon={<CopyOutlined />} onClick={onCopyWeek}>
            העתק שבוע{row && <kbd dir="ltr">Ctrl+C</kbd>}
          </Button>
          {hasCopiedWeek && (
            row ? (
              <Button size="small" type="text" icon={<SnippetsOutlined />} onClick={onPasteWeek}>
                הדבק שבוע<kbd dir="ltr">Ctrl+V</kbd>
              </Button>
            ) : (
              <Button size="small" icon={<SnippetsOutlined />} type="primary" ghost onClick={onPasteWeek}>
                הדבק שבוע
              </Button>
            )
          )}
        </>
      )}
      {hasWorkDays && (
        <Popconfirm
          title="לנקות את כל ימי השבוע?"
          okText="נקה"
          cancelText="ביטול"
          okButtonProps={{ danger: true }}
          onConfirm={onClearAll}
        >
          <Button size="small" type={row ? 'text' : undefined} icon={<ClearOutlined />} danger>
            נקה הכל
          </Button>
        </Popconfirm>
      )}
    </div>
  );
};

export default WeekActions;
