import { useRef } from 'react';
import type { Dispatch, SetStateAction } from 'react';
import { Tooltip } from 'antd';
import { CalculatorOutlined, SaveOutlined, UnorderedListOutlined, HomeOutlined, SettingOutlined, MoonOutlined, ReadOutlined, SearchOutlined, SunOutlined, FormOutlined, BarChartOutlined, FileTextOutlined } from '@ant-design/icons';
import { useEffectiveTheme, usePreferences } from '../preferences';
import type { AutoSave, EditorView, ViewMode } from './types';
import type { Calculation } from './useCalculation';
import { openSearch } from '../search/openSearch';
import { RedoGlyph, UndoGlyph } from '../components/ArrowGlyphs';
import ToolbarTip from '../components/ToolbarTip';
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
  /** the client was opened from the intake questionnaire: how many blocking flags are still open,
   * and how many yellow ones were not marked as handled */
  questionnaire: { blocking: number; open: number } | null;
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
          <ToolbarTip name="מסך הבית">
            <button type="button" className="tb-btn" onClick={viewMode === 'editor' ? handleGoHome : () => setViewMode('home')}>
              <HomeOutlined /><span>מסך הבית</span>
            </button>
          </ToolbarTip>
          {viewMode === 'editor' && (
            <ToolbarTip name="מנהל התיקים">
              <button type="button" className="tb-btn" onClick={handleBackToList}>
                <UnorderedListOutlined /><span>מנהל התיקים</span>
              </button>
            </ToolbarTip>
          )}
        </div>
      )}
      {viewMode === 'editor' && (
        <>
          <div className="toolbar-group">
            <ToolbarTip name="שמור" keys="Ctrl+S">
              <button
                type="button"
                className="tb-btn"
                onClick={onSave}
                disabled={!hasUnsavedChanges || saveStatus === 'saving'}
              >
                <SaveOutlined /><span>שמור</span>
              </button>
            </ToolbarTip>
            <ToolbarTip name="בטל" keys="Ctrl+Z">
              <button type="button" className="tb-btn" onClick={undo} disabled={!canUndo}>
                <UndoGlyph /><span>בטל</span>
              </button>
            </ToolbarTip>
            <ToolbarTip name="בצע שוב" keys="Ctrl+Y">
              <button type="button" className="tb-btn" onClick={redo} disabled={!canRedo}>
                <RedoGlyph /><span>בצע שוב</span>
              </button>
            </ToolbarTip>
          </div>
          <div className="toolbar-group" role="group" aria-label="תצוגה">
            <ToolbarTip name="טופס">
              <button
                type="button"
                className={`tb-btn tb-toggle${editorView === 'form' ? ' is-on' : ''}`}
                aria-pressed={editorView === 'form'}
                onClick={() => setEditorView('form')}
              >
                <FormOutlined /><span>טופס</span>
              </button>
            </ToolbarTip>
            {questionnaire && (
              <ToolbarTip name="שאלון קליטה" text={questionnaire.blocking ? `שאלון קליטה, ${questionnaire.blocking === 1 ? 'דגל חוסם אחד' : `${questionnaire.blocking} דגלים חוסמים`}` : questionnaire.open ? `שאלון קליטה, ${questionnaire.open === 1 ? 'אזהרה אחת לטיפול' : `${questionnaire.open} אזהרות לטיפול`}` : undefined}>
                <button
                  type="button"
                  className={`tb-btn tb-toggle tb-questionnaire${editorView === 'questionnaire' ? ' is-on' : ''}`}
                  aria-pressed={editorView === 'questionnaire'}
                  onClick={() => setEditorView('questionnaire')}
                >
                  <FileTextOutlined /><span>שאלון קליטה{questionnaire.blocking > 0
                    ? <span style={{ color: 'var(--c-danger)' }}> ({questionnaire.blocking})</span>
                    : questionnaire.open > 0 && <span style={{ color: 'var(--c-warn)' }}> ({questionnaire.open})</span>}</span>
                </button>
              </ToolbarTip>
            )}
            <ToolbarTip name="תוצאות" text={hasResult ? undefined : 'עדיין אין תוצאות. כדי לחשב, לוחצים "חשב זכויות".'}>
              <button
                type="button"
                className={`tb-btn tb-toggle${editorView === 'results' ? ' is-on' : ''}`}
                aria-pressed={editorView === 'results'}
                onClick={() => setEditorView('results')}
                disabled={!hasResult}
              >
                <BarChartOutlined /><span>תוצאות</span>
              </button>
            </ToolbarTip>
          </div>
          <div className="toolbar-group">
            <button type="button" className="tb-btn tb-btn-primary" onClick={() => handleCalculate()} disabled={loading || resultsCurrent}>
              <CalculatorOutlined /><span>{resultsCurrent ? 'התוצאות מעודכנות' : 'חשב זכויות'}</span>
            </button>
          </div>
        </>
      )}
        <div className="toolbar-group toolbar-group-end">
        <ToolbarTip name="חיפוש" keys="Ctrl+F">
          <button type="button" className="tb-btn" onClick={openSearch}>
            <SearchOutlined /><span>חיפוש</span>
          </button>
        </ToolbarTip>
        <ToolbarTip name="הגדרות">
          <button type="button" className="tb-btn" onClick={() => setSettingsOpen(true)}>
            <SettingOutlined /><span>הגדרות</span>
          </button>
        </ToolbarTip>
        <ToolbarTip name="מדריך" text="מדריך ונתוני יסוד">
          <button type="button" className="tb-btn" onClick={() => setReferenceOpen(true)}>
            <ReadOutlined /><span>מדריך</span>
          </button>
        </ToolbarTip>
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
