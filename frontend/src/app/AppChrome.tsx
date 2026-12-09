import type { Dispatch, SetStateAction } from 'react';
import { Tooltip } from 'antd';
import { CalculatorOutlined, SaveOutlined, UnorderedListOutlined, HomeOutlined, SettingOutlined, UndoOutlined, RedoOutlined, MoonOutlined, ReadOutlined, SunOutlined } from '@ant-design/icons';
import { useEffectiveTheme, usePreferences } from '../preferences';
import type { AutoSave, ViewMode } from './types';
import type { Calculation } from './useCalculation';
import AppLogo from '../components/AppLogo';

type AppChromeProps = {
  viewMode: ViewMode;
  caseTitle: string;
  onSave: () => void;
  hasUnsavedChanges: boolean;
  saveStatus: AutoSave['saveStatus'];
  undo: () => void;
  redo: () => void;
  canUndo: boolean;
  canRedo: boolean;
  loading: boolean;
  handleBackToList: () => void;
  handleCalculate: Calculation['handleCalculate'];
  setViewMode: Dispatch<SetStateAction<ViewMode>>;
  setSettingsOpen: Dispatch<SetStateAction<boolean>>;
  setReferenceOpen: Dispatch<SetStateAction<boolean>>;
};

export default function AppChrome({
  viewMode,
  caseTitle,
  onSave,
  hasUnsavedChanges,
  saveStatus,
  undo,
  redo,
  canUndo,
  canRedo,
  loading,
  handleBackToList,
  handleCalculate,
  setViewMode,
  setSettingsOpen,
  setReferenceOpen,
}: AppChromeProps) {
  // Read here, not in App: a theme switch re-renders only the toolbar
  const colorMode = useEffectiveTheme();
  const { update: updatePrefs } = usePreferences();
  const setColorMode = (m: 'light' | 'dark') => { void updatePrefs({ theme: m }); };
  return (
    <header className="app-chrome">
      <div className="app-titlebar">
        <span className="app-titlebar-brand">
          <AppLogo size={28} />
          <span>אשף התביעות</span>
        </span>
        {viewMode === 'editor' && (
          <span className="app-titlebar-doc" title={caseTitle}>{caseTitle}</span>
        )}
        {viewMode === 'list' && (
          <span className="app-titlebar-doc">רשימת תיקים</span>
        )}
      </div>
      <div className="app-toolbar" role="toolbar" aria-label="סרגל כלים">
      {viewMode === 'editor' && (
        <>
          <div className="toolbar-group">
            <button type="button" className="tb-btn" onClick={handleBackToList}>
              <UnorderedListOutlined /><span>רשימת תיקים</span>
            </button>
            <button
              type="button"
              className="tb-btn"
              onClick={onSave}
              disabled={!hasUnsavedChanges || saveStatus === 'saving'}
            >
              <SaveOutlined /><span>שמור</span>
            </button>
          </div>
          <div className="toolbar-group">
            <Tooltip title="Ctrl+Z">
              <button type="button" className="tb-btn" onClick={undo} disabled={!canUndo}>
                <UndoOutlined /><span>בטל</span>
              </button>
            </Tooltip>
            <Tooltip title="Ctrl+Y / Ctrl+Shift+Z">
              <button type="button" className="tb-btn" onClick={redo} disabled={!canRedo}>
                <RedoOutlined /><span>בצע שוב</span>
              </button>
            </Tooltip>
          </div>
          <div className="toolbar-group">
            <button type="button" className="tb-btn tb-btn-primary" onClick={() => handleCalculate()} disabled={loading}>
              <CalculatorOutlined /><span>חשב זכויות</span>
            </button>
          </div>
        </>
      )}
      {viewMode === 'list' && (
        <div className="toolbar-group">
          <button type="button" className="tb-btn" onClick={() => setViewMode('home')}>
            <HomeOutlined /><span>מסך הבית</span>
          </button>
        </div>
      )}
        <div className="toolbar-group toolbar-group-end">
        <button type="button" className="tb-btn" onClick={() => setSettingsOpen(true)}>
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
