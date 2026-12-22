import { useRef } from 'react';
import type { Dispatch, SetStateAction } from 'react';
import { Tooltip } from 'antd';
import { CalculatorOutlined, SaveOutlined, UnorderedListOutlined, HomeOutlined, SettingOutlined, MoonOutlined, ReadOutlined, SearchOutlined, SunOutlined, FormOutlined, BarChartOutlined, FileTextOutlined } from '@ant-design/icons';
import { useEffectiveTheme, usePreferences } from '../preferences';
import type { AutoSave, EditorView, ViewMode } from './types';
import type { Calculation } from './useCalculation';
import { openSearch } from '../search/openSearch';
import { RedoGlyph, UndoGlyph } from '../components/ArrowGlyphs';
import { useToolbarFit } from '../hooks/useToolbarFit';

type AppChromeProps = {
  viewMode: ViewMode;
  onSave: () => void;
  hasUnsavedChanges: boolean;
  saveStatus: AutoSave['saveStatus'];
  undo: () => void;
  redo: () => void;
  canUndo: boolean;
  canRedo: boolean;
  loading: boolean;
  handleBackToList: () => void;
  handleGoHome: () => void;
  editorView: EditorView;
  setEditorView: (v: EditorView) => void;
  /** the client was opened from the intake questionnaire: how many blocking flags are still open */
  questionnaire: { blocking: number } | null;
  hasResult: boolean;
  /** Results match the form: nothing to recalculate */
  resultsCurrent: boolean;
  handleCalculate: Calculation['handleCalculate'];
  setViewMode: Dispatch<SetStateAction<ViewMode>>;
  setSettingsOpen: Dispatch<SetStateAction<boolean>>;
  setReferenceOpen: Dispatch<SetStateAction<boolean>>;
};

export default function AppChrome({
  viewMode,
  onSave,
  hasUnsavedChanges,
  saveStatus,
  undo,
  redo,
  canUndo,
  canRedo,
  loading,
  handleBackToList,
  handleGoHome,
  editorView,
  setEditorView,
  questionnaire,
  hasResult,
  resultsCurrent,
  handleCalculate,
  setViewMode,
  setSettingsOpen,
  setReferenceOpen,
}: AppChromeProps) {
  const barRef = useRef<HTMLDivElement>(null);
  useToolbarFit(barRef);
  // Read here, not in App: a theme switch re-renders only the toolbar
  const colorMode = useEffectiveTheme();
  const { update: updatePrefs } = usePreferences();
  const setColorMode = (m: 'light' | 'dark') => { void updatePrefs({ theme: m }); };
  return (
    <header className="app-chrome">
      <div className="app-toolbar" ref={barRef} role="toolbar" aria-label="סרגל כלים">
      {/* Navigation: the same buttons in the same place on every screen (home is always first) */}
      {viewMode !== 'home' && (
        <div className="toolbar-group">
          <button type="button" className="tb-btn" title="מסך הבית" onClick={viewMode === 'editor' ? handleGoHome : () => setViewMode('home')}>
            <HomeOutlined /><span>מסך הבית</span>
          </button>
          {viewMode === 'editor' && (
            <button type="button" className="tb-btn" title="מנהל התיקים" onClick={handleBackToList}>
              <UnorderedListOutlined /><span>מנהל התיקים</span>
            </button>
          )}
        </div>
      )}
      {viewMode === 'editor' && (
        <>
          <div className="toolbar-group">
            <button
              type="button"
              className="tb-btn"
              title="שמור (Ctrl+S)"
              onClick={onSave}
              disabled={!hasUnsavedChanges || saveStatus === 'saving'}
            >
              <SaveOutlined /><span>שמור</span>
            </button>
            <Tooltip title="Ctrl+Z">
              <button type="button" className="tb-btn" onClick={undo} disabled={!canUndo}>
                <UndoGlyph /><span>בטל</span>
              </button>
            </Tooltip>
            <Tooltip title="Ctrl+Y / Ctrl+Shift+Z">
              <button type="button" className="tb-btn" onClick={redo} disabled={!canRedo}>
                <RedoGlyph /><span>בצע שוב</span>
              </button>
            </Tooltip>
          </div>
          <div className="toolbar-group" role="group" aria-label="תצוגה">
            <button
              type="button"
              className={`tb-btn tb-toggle${editorView === 'form' ? ' is-on' : ''}`}
              aria-pressed={editorView === 'form'}
              title="טופס"
              onClick={() => setEditorView('form')}
            >
              <FormOutlined /><span>טופס</span>
            </button>
            {questionnaire && (
              <button
                type="button"
                className={`tb-btn tb-toggle tb-questionnaire${editorView === 'questionnaire' ? ' is-on' : ''}`}
                aria-pressed={editorView === 'questionnaire'}
                title={questionnaire.blocking ? `שאלון קליטה, ${questionnaire.blocking === 1 ? 'דגל חוסם אחד' : `${questionnaire.blocking} דגלים חוסמים`}` : 'שאלון קליטה'}
                onClick={() => setEditorView('questionnaire')}
              >
                <FileTextOutlined /><span>שאלון קליטה{questionnaire.blocking > 0 && <span style={{ color: 'var(--c-danger)' }}> ({questionnaire.blocking})</span>}</span>
              </button>
            )}
            <Tooltip title={hasResult ? '' : 'עדיין אין תוצאות. כדי לחשב, לוחצים "חשב זכויות".'}>
              <button
                type="button"
                className={`tb-btn tb-toggle${editorView === 'results' ? ' is-on' : ''}`}
                aria-pressed={editorView === 'results'}
                onClick={() => setEditorView('results')}
                disabled={!hasResult}
              >
                <BarChartOutlined /><span>תוצאות</span>
              </button>
            </Tooltip>
          </div>
          <div className="toolbar-group">
            <button type="button" className="tb-btn tb-btn-primary" onClick={() => handleCalculate()} disabled={loading || resultsCurrent}>
              <CalculatorOutlined /><span>{resultsCurrent ? 'התוצאות מעודכנות' : 'חשב זכויות'}</span>
            </button>
          </div>
        </>
      )}
        <div className="toolbar-group toolbar-group-end">
        <Tooltip title="Ctrl+F">
          <button type="button" className="tb-btn" onClick={openSearch}>
            <SearchOutlined /><span>חיפוש</span>
          </button>
        </Tooltip>
        <button type="button" className="tb-btn" title="הגדרות" onClick={() => setSettingsOpen(true)}>
          <SettingOutlined /><span>הגדרות</span>
        </button>
        <Tooltip title="מדריך ונתוני יסוד">
          <button type="button" className="tb-btn" onClick={() => setReferenceOpen(true)}>
            <ReadOutlined /><span>מדריך</span>
          </button>
        </Tooltip>
        <Tooltip title={colorMode === 'dark' ? 'מצב בהיר' : 'מצב כהה'}>
          <button
            type="button"
            className="tb-btn tb-btn-icon"
            onClick={() => setColorMode(colorMode === 'dark' ? 'light' : 'dark')}
            aria-label={colorMode === 'dark' ? 'מעבר למצב בהיר' : 'מעבר למצב כהה'}
          >
            {colorMode === 'dark' ? <SunOutlined /> : <MoonOutlined />}
          </button>
        </Tooltip>
        </div>
      </div>
    </header>
  );
}
