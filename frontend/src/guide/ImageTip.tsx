import type { ReactNode } from 'react';
import { Popover } from 'antd';

/** A term in guide text that shows an illustration on hover, focus or click. */
export function ImageTip({ src, alt, children }: { src: string; alt: string; children: ReactNode }) {
  return (
    <Popover
      trigger={['hover', 'focus', 'click']}
      placement="bottom"
      arrow={{ pointAtCenter: true }}
      rootClassName="guide-image-pop"
      content={<img className="guide-image" src={src} alt={alt} />}
    >
      <span className="guide-image-term" tabIndex={0} role="button">{children}</span>
    </Popover>
  );
}
