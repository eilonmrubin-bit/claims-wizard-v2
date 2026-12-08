import type { ReactNode } from 'react';
import { Popover } from 'antd';
import { QuestionCircleOutlined } from '@ant-design/icons';

export interface HelpContent {
  title: string;
  body: ReactNode;
  example?: ReactNode;
}

/** Small "?" button that opens a short explanation in plain Hebrew. */
export function HelpTip({ help, wide = false }: { help: HelpContent; wide?: boolean }) {
  return (
    <Popover
      trigger={['hover', 'click']}
      placement="bottomRight"
      mouseEnterDelay={0.25}
      overlayClassName={`help-popover${wide ? ' help-popover-wide' : ''}`}
      title={help.title}
      content={
        <div className="help-body">
          <div>{help.body}</div>
          {help.example && (
            <div className="help-example">
              <span className="help-example-label">לדוגמה: </span>
              {help.example}
            </div>
          )}
        </div>
      }
    >
      <span
        className="help-tip"
        role="button"
        tabIndex={0}
        aria-label={`הסבר: ${help.title}`}
        onClick={(e) => e.stopPropagation()}
        onKeyDown={(e) => e.stopPropagation()}
      >
        <QuestionCircleOutlined />
      </span>
    </Popover>
  );
}

/** A label (field or section) followed by an optional help "?" */
export function HelpLabel({ text, help }: { text: ReactNode; help?: HelpContent }) {
  return (
    <span className="help-label">
      <span>{text}</span>
      {help && <HelpTip help={help} />}
    </span>
  );
}
