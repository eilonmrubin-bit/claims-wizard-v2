import { CheckCircleOutlined, LoadingOutlined, ExclamationCircleOutlined, LockOutlined } from '@ant-design/icons';
import type { AutoSave, ViewMode } from './types';

type StatusBarProps = {
  viewMode: ViewMode;
  saveStatus: AutoSave['saveStatus'];
  lastSavedAt: AutoSave['lastSavedAt'];
  /** Set: the client is open for viewing only (another computer has it open) */
  readOnly?: string | null;
};

export default function StatusBar({
  viewMode,
  saveStatus,
  lastSavedAt,
  readOnly,
}: StatusBarProps) {
  return (
    <footer className="word-statusbar">
      {viewMode === 'editor' && readOnly ? (
        <span className="status-item status-warn" title={readOnly}><LockOutlined /> לצפייה בלבד. השינויים לא נשמרים.</span>
      ) : viewMode === 'editor' ? (
        <>
          {saveStatus === 'saving' && (
            <span className="status-item"><LoadingOutlined spin /> שומר...</span>
          )}
          {saveStatus === 'saved' && (
            <span className="status-item">
              <CheckCircleOutlined /> נשמר
              {lastSavedAt ? ` ב-${new Date(lastSavedAt).toLocaleTimeString('he-IL')}` : ''}
            </span>
          )}
          {saveStatus === 'unsaved' && (
            <span className="status-item status-warn"><ExclamationCircleOutlined /> שינויים לא שמורים</span>
          )}
          {saveStatus === 'error' && (
            <span className="status-item status-warn"><ExclamationCircleOutlined /> השמירה נכשלה. אפשר לנסות שוב ב-Ctrl+S.</span>
          )}
        </>
      ) : (
        <span className="status-item">מוכן</span>
      )}
      <span className="status-spacer" />
      <span className="status-item">עברית (ישראל)</span>
    </footer>
  );
}
