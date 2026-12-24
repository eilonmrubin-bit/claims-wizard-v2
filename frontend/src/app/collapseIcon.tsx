import { RightOutlined } from '@ant-design/icons';

/** The arrow of a closing section. Decoration only: the section's title itself says if it is open
 *  (aria-expanded), and Ant Design's own arrow adds an English name to it. */
export const collapseIcon = ({ isActive }: { isActive?: boolean }) => (
  <RightOutlined rotate={isActive ? -90 : undefined} aria-hidden aria-label={undefined} />
);
