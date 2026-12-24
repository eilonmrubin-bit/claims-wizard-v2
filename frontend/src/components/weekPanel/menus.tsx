/** Right-click menus of the pattern editor: joining two menus, asking before a delete, the menus of a week and a day. */
import type React from 'react';
import { Modal } from 'antd';
import type { MenuProps } from 'antd';
import { ClearOutlined, CopyOutlined, DeleteOutlined, PlusOutlined, SnippetsOutlined } from '@ant-design/icons';

/** Menu label with its keyboard shortcut */
export const menuLabel = (text: string, keys: string) => (
  <span className="wp-menu-item">
    <span>{text}</span>
    <kbd dir="ltr">{keys}</kbd>
  </span>
);

type Items = NonNullable<MenuProps['items']>;

/** The menu under a heading that names what its actions work on ("שבוע 2", "דפוס עבודה 1") */
export const titledMenu = (title: string, menu: MenuProps): MenuProps => (menu.items?.length
  ? { ...menu, items: [{ type: 'group', key: `title-${title}`, label: title, children: menu.items }] }
  : menu);

const itemKeys = (items: Items): React.Key[] => items.flatMap((i) => (
  i && 'children' in i && i.children ? itemKeys(i.children) : i?.key ?? []));

/** The menu of the clicked part, with the actions of what surrounds it below a line */
export function joinMenus(inner: MenuProps, outer?: MenuProps): MenuProps {
  if (!outer?.items?.length) return inner;
  const outerKeys = new Set(itemKeys(outer.items));
  return {
    items: [...(inner.items ?? []), ...(inner.items?.length ? [{ type: 'divider' as const }] : []), ...outer.items],
    onClick: (info) => (outerKeys.has(info.key) ? outer : inner).onClick?.(info),
  };
}

/** Actions by item key. The menu is in the page body, but React still passes its click to what is under it */
export const menuActions = (actions: Record<string, () => void>): MenuProps['onClick'] => ({ key, domEvent }) => {
  domEvent.stopPropagation();
  actions[key]?.();
};

export const confirmRemoval = (title: string, okText: string, onOk: () => void) => Modal.confirm({
  title,
  okText,
  cancelText: 'ביטול',
  okButtonProps: { danger: true },
  autoFocusButton: 'cancel',
  onOk,
});

export function weekMenu(week: {
  /** 1-based, as in the row's title */
  number: number;
  canPaste: boolean;
  hasWorkDays: boolean;
  onCopy: () => void;
  onPaste: () => void;
  onClear: () => void;
  /** Missing: the cycle is at its shortest, so the week can't be deleted */
  onDelete?: () => void;
}): MenuProps {
  const { onDelete } = week;
  return titledMenu(`שבוע ${week.number}`, {
    items: [
      { key: 'week-copy', label: menuLabel('העתק שבוע', 'Ctrl+C'), icon: <CopyOutlined /> },
      { key: 'week-paste', label: menuLabel('הדבק שבוע', 'Ctrl+V'), icon: <SnippetsOutlined />, disabled: !week.canPaste },
      { key: 'week-clear', label: 'נקה את ימי השבוע', icon: <ClearOutlined />, disabled: !week.hasWorkDays },
      { key: 'week-delete', label: 'מחק שבוע', icon: <DeleteOutlined />, danger: true, disabled: !onDelete },
    ],
    onClick: menuActions({
      'week-copy': week.onCopy,
      'week-paste': week.onPaste,
      'week-clear': () => confirmRemoval(`לנקות את כל הימים של שבוע ${week.number}?`, 'נקה', week.onClear),
      'week-delete': () => {
        if (!onDelete) return;
        if (week.hasWorkDays) confirmRemoval(`למחוק את שבוע ${week.number}?`, 'מחק', onDelete);
        else onDelete();
      },
    }),
  });
}

/** Same actions as the week's menu. A day off offers to become a work day instead of copy and clear */
export function dayMenu(day: {
  /** "שבוע 2, יום שני" */
  title: string;
  name: string;
  isWorkDay: boolean;
  /** Days the actions apply to: 1, or the number of selected days */
  count: number;
  canPaste: boolean;
  hasWorkDays: boolean;
  onAdd: () => void;
  onCopy: () => void;
  onPaste: () => void;
  onClear: () => void;
}): MenuProps {
  const many = day.count > 1;
  const items: Items = [];
  if (day.isWorkDay) {
    items.push({ key: 'day-copy', label: menuLabel(many ? `העתק את יום ${day.name}` : 'העתק יום', 'Ctrl+C'), icon: <CopyOutlined /> });
  } else if (!many) {
    items.push({ key: 'day-add', label: 'הוסף יום עבודה', icon: <PlusOutlined /> });
  }
  items.push({ key: 'day-paste', label: menuLabel(many ? `הדבק ב-${day.count} ימים` : 'הדבק יום', 'Ctrl+V'), icon: <SnippetsOutlined />, disabled: !day.canPaste });
  if (day.isWorkDay || many) {
    items.push({ key: 'day-clear', label: menuLabel(many ? `נקה ${day.count} ימים` : 'נקה את היום', 'Delete'), icon: <ClearOutlined />, disabled: !day.hasWorkDays });
  }
  return titledMenu(many ? `נבחרו ${day.count} ימים` : day.title, {
    items,
    onClick: menuActions({
      'day-add': day.onAdd, 'day-copy': day.onCopy, 'day-paste': day.onPaste, 'day-clear': day.onClear,
    }),
  });
}
