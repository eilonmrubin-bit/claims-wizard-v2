import { describe, expect, it, vi } from 'vitest';
import type { MenuProps } from 'antd';
import { patternMenu } from '../../app/sections/patternMenuItems';
import { dayMenu, joinMenus, weekMenu } from './menus';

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

  it('offers a break in the work only in the menu of the pattern itself', () => {
    const keys = (over: object) => JSON.stringify(patternMenu({ number: 1, hasData: false, canPaste: true, ...actions(), ...over }).items);
    expect(keys({})).toContain('pattern-break');
    expect(keys({ onAddBreak: undefined })).not.toContain('pattern-break');
  });

  it('sends each action to the part it is listed under', () => {
    click(menu, 'week-copy');
    expect([week.onCopy.mock.calls.length, pattern.onCopy.mock.calls.length]).toEqual([1, 0]);
    click(menu, 'pattern-copy');
    expect([week.onCopy.mock.calls.length, pattern.onCopy.mock.calls.length]).toEqual([1, 1]);
  });
});

describe('menu of a day', () => {
  const keys = (over: Partial<Parameters<typeof dayMenu>[0]>) => {
    const menu = dayMenu({
      title: 'יום שני', name: 'שני', isWorkDay: true, count: 1, canPaste: false, hasWorkDays: true,
      onAdd: vi.fn(), onCopy: vi.fn(), onPaste: vi.fn(), onClear: vi.fn(), ...over,
    });
    const group = menu.items![0] as { label: string; children: { key: string; disabled?: boolean }[] };
    return [group.label, ...group.children.map((i) => i.key + (i.disabled ? ' off' : ''))];
  };

  it('a work day: copy, paste, clear', () => {
    expect(keys({})).toEqual(['יום שני', 'day-copy', 'day-paste off', 'day-clear']);
  });

  it('a day off: make it a work day, or paste', () => {
    expect(keys({ isWorkDay: false, hasWorkDays: false, canPaste: true })).toEqual(['יום שני', 'day-add', 'day-paste']);
  });

  it('several selected days', () => {
    expect(keys({ isWorkDay: false, count: 3, canPaste: true })).toEqual(['נבחרו 3 ימים', 'day-paste', 'day-clear']);
  });
});
