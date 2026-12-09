/**
 * Takes in case files that reach the window from outside:
 * - a file opened by double-click (the launcher hands it over as ?import=<token>)
 * - a file dragged onto the window
 */
import { useEffect, useRef, useState } from 'react';
import { InboxOutlined } from '@ant-design/icons';
import { importCase, isCaseFileName } from './caseTransfer';

export default function CaseDropZone({ onOpen }: { onOpen: (caseId: string) => void }) {
  const [dragging, setDragging] = useState(false);
  const depth = useRef(0);
  const openRef = useRef(onOpen);
  useEffect(() => {
    openRef.current = onOpen;
  }, [onOpen]);

  // Opened by double-click
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const token = params.get('import');
    if (!token) return;
    window.history.replaceState(null, '', window.location.pathname);
    importCase({ token }, (id) => openRef.current(id));
  }, []);

  // Dragged onto the window
  useEffect(() => {
    const hasFiles = (e: DragEvent) => Array.from(e.dataTransfer?.types ?? []).includes('Files');
    const onEnter = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      depth.current += 1;
      setDragging(true);
    };
    const onLeave = (e: DragEvent) => {
      if (!hasFiles(e)) return;
      depth.current = Math.max(0, depth.current - 1);
      if (depth.current === 0) setDragging(false);
    };
    const onOver = (e: DragEvent) => {
      if (hasFiles(e)) e.preventDefault();
    };
    const onDrop = async (e: DragEvent) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      depth.current = 0;
      setDragging(false);
      const file = Array.from(e.dataTransfer?.files ?? []).find((f) => isCaseFileName(f.name));
      if (file) await importCase({ content: await file.text() }, (id) => openRef.current(id));
    };
    window.addEventListener('dragenter', onEnter);
    window.addEventListener('dragleave', onLeave);
    window.addEventListener('dragover', onOver);
    window.addEventListener('drop', onDrop);
    return () => {
      window.removeEventListener('dragenter', onEnter);
      window.removeEventListener('dragleave', onLeave);
      window.removeEventListener('dragover', onOver);
      window.removeEventListener('drop', onDrop);
    };
  }, []);

  if (!dragging) return null;
  return (
    <div className="case-drop-overlay" aria-live="polite">
      <div className="case-drop-box">
        <InboxOutlined />
        <span>שחררו כאן כדי לפתוח את התיק</span>
      </div>
    </div>
  );
}
