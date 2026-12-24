import { describe, expect, it, vi } from 'vitest';
import type { MenuProps } from 'antd';
import { patternMenu } from '../../app/sections/patternMenuItems';
import { joinMenus, weekMenu } from './menus';

const actions = () => ({ onCopy: vi.fn(), onPaste: vi.fn(), onClear: vi.fn(), onReplace: vi.fn(), onAddBreak: vi.fn(), onDelete: vi.fn() });
const click = (menu: MenuProps, key: string) => menu.onClick?.({ key, domEvent: { stopPropagation: () => {} } } as Parameters<NonNullable<MenuProps['onClick']>>[0]);

describe('menu of a week inside a pattern', () => {
  const week = actions();
  const pattern = actions();
  const menu = joinMenus(
    weekMenu({ number: 2, canPaste: true, hasWorkDays: true, ...week }),
    patternMenu({ number: 3, hasData: false, canPaste: true, ...pattern }),
  );

  it('names the week and the pattern above their actions', () => {
    const titles = menu.items!.flatMap((i) => (i && 'label' in i ? [i.label] : []));
    expect(titles).toEqual(['שבוע 2', 'דפוס עבודה 3']);
  });

  it('sends each action to the part it is listed under', () => {
    click(menu, 'week-copy');
    expect([week.onCopy.mock.calls.length, pattern.onCopy.mock.calls.length]).toEqual([1, 0]);
    click(menu, 'pattern-copy');
    expect([week.onCopy.mock.calls.length, pattern.onCopy.mock.calls.length]).toEqual([1, 1]);
  });
});
