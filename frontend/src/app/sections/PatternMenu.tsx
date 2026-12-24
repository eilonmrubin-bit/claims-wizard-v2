/** Menu of a whole work pattern: right-click anywhere on it, or the "⋯" button in its title. */
import type { ReactNode } from 'react';
import { Button, Dropdown } from 'antd';
import type { MenuProps } from 'antd';
import { EllipsisOutlined } from '@ant-design/icons';
import { isTyping } from '../../components/weekPanel/weekUtils';

/** Right-click area around the pattern. A text field keeps the browser's menu (copy and paste of text) */
export function PatternMenuArea({ menu, children }: { menu: MenuProps; children: ReactNode }) {
  return (
    <Dropdown menu={menu} trigger={['contextMenu']} rootClassName="wp-day-dropdown">
      <div className="pattern-menu-area">
        <div
          onContextMenu={(e) => {
            if (isTyping(e.target) || !e.currentTarget.contains(e.target as Node)) e.stopPropagation();
          }}
        >
          {children}
        </div>
      </div>
    </Dropdown>
  );
}

export function PatternMenuButton({ menu, number }: { menu: MenuProps; number: number }) {
  return (
    <Dropdown menu={menu} trigger={['click']} rootClassName="wp-day-dropdown">
      <Button type="text" aria-label={`פעולות לדפוס ${number}`} icon={<EllipsisOutlined />} />
    </Dropdown>
  );
}
