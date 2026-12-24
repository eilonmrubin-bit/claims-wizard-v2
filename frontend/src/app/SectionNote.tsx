import { useState } from 'react';
import { Button } from 'antd';
import { FileTextOutlined } from '@ant-design/icons';
import { DraftTextArea } from '../components/DraftText';

/**
 * The notes of a form section, in the free end of its header: a written note is always in view,
 * an empty one is a button that opens the field and comes back when the field is left empty.
 */
export default function SectionNote({ title, text, onText }: {
  title: string;
  text: string;
  onText: (text: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  return (
    // The header opens and closes the section: clicks and keys of the note stay here
    <div className="section-note" onClick={(e) => e.stopPropagation()} onKeyDown={(e) => e.stopPropagation()}>
      {text || editing ? (
        <DraftTextArea
          value={text}
          onText={onText}
          onFocus={() => setEditing(true)}
          onBlur={() => setEditing(false)}
          autoFocus={editing}
          aria-label={`הערות: ${title}`}
          placeholder="הערות נוספות..."
          className="bidi-auto"
          autoSize={{ minRows: 2, maxRows: 8 }}
        />
      ) : (
        <Button icon={<FileTextOutlined />} aria-label={`הערות: ${title}`} onClick={() => setEditing(true)}>הערות</Button>
      )}
    </div>
  );
}
