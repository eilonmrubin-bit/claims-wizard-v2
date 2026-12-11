import { Tooltip } from 'antd';
import { BookOutlined } from '@ant-design/icons';

// The legal source of a decision shown in the results (user rule 11.12.2026).
export const LegalSource: React.FC<{ source?: string }> = ({ source }) => {
  if (!source) return null;
  return (
    <Tooltip title={<>מקור משפטי: {source}</>}>
      <BookOutlined aria-label="מקור משפטי" style={{ marginRight: 8, color: 'var(--c-text-2)', cursor: 'help' }} />
    </Tooltip>
  );
};
