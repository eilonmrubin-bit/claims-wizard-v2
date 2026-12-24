/** What the menu of a whole work pattern offers (shown by PatternMenu.tsx, and under the menus of a day and a week). */
import type { MenuProps } from 'antd';
import { CopyOutlined, DeleteOutlined, PauseCircleOutlined, SnippetsOutlined, SwapOutlined } from '@ant-design/icons';
import { confirmRemoval, menuActions, titledMenu } from '../../components/weekPanel/menus';

export function patternMenu(pattern: {
  /** 1-based, as in the pattern's title */
  number: number;
  /** The pattern has data: ask before deleting */
  hasData: boolean;
  /** A pattern was copied before */
  canPaste: boolean;
  onCopy: () => void;
  onPaste: () => void;
  onReplace: () => void;
  /** Missing: the pattern is shown under the menu of a day or a week */
  onAddBreak?: () => void;
  onDelete: () => void;
}): MenuProps {
  return titledMenu(`דפוס עבודה ${pattern.number}`, {
    items: [
      { key: 'pattern-copy', label: 'העתק דפוס', icon: <CopyOutlined /> },
      { key: 'pattern-paste', label: 'הדבק כדפוס חדש', icon: <SnippetsOutlined />, disabled: !pattern.canPaste },
      { key: 'pattern-replace', label: 'החלף בדפוס שהועתק', icon: <SwapOutlined />, disabled: !pattern.canPaste },
      ...(pattern.onAddBreak ? [
        { type: 'divider' as const, key: 'pattern-line-1' },
        { key: 'pattern-break', label: 'הוסף הפסקת עבודה', icon: <PauseCircleOutlined /> },
      ] : []),
      { type: 'divider', key: 'pattern-line-2' },
      { key: 'pattern-delete', label: 'מחק דפוס', icon: <DeleteOutlined />, danger: true },
    ],
    onClick: menuActions({
      'pattern-copy': pattern.onCopy,
      'pattern-paste': pattern.onPaste,
      'pattern-replace': pattern.onReplace,
      'pattern-break': () => pattern.onAddBreak?.(),
      'pattern-delete': () => {
        if (pattern.hasData) confirmRemoval(`למחוק את דפוס עבודה ${pattern.number}?`, 'מחק', pattern.onDelete);
        else pattern.onDelete();
      },
    }),
  });
}
