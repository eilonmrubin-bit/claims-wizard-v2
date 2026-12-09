import { useState, useCallback, useEffect, useMemo, useRef } from 'react';
import {
  ConfigProvider,
  Form,
  Button,
  Collapse,
  Spin,
  message,
  Tabs,
  Modal,
} from 'antd';
import {
  CalculatorOutlined,
  CodeOutlined,
} from '@ant-design/icons';
import heIL from 'antd/locale/he_IL';
import dayjs from 'dayjs';
import 'dayjs/locale/he';
import ResultsView from './ResultsView';
import CaseList from './components/CaseList';
import { HelpLabel } from './components/Help';
import { readUsedDays } from './utils/vacationUsedDays';
import HomeScreen from './components/HomeScreen';
import UpdateBanner from './components/UpdateBanner';
import CaseDropZone from './app/CaseDropZone';
import { useGlobalShortcuts } from './app/useGlobalShortcuts';
import FormNavigator, { SectionStatusChip } from './components/FormNavigator';
import ReferencePanel from './components/ReferencePanel';
import SettingsDialog from './components/SettingsDialog';
import { cachedPreferences, useEffectiveTheme, usePreferences } from './preferences';
import { computeSectionStatus } from './components/formSections';
import { useFormProgress } from './hooks/useFormProgress';
import { sectionHelp } from './helpTexts';
import { useAutoSave } from './hooks/useAutoSave';
import { useUndoRedo } from './hooks/useUndoRedo';
import type {
  SSOTInput,
  PerDayShifts,
} from './types';
import { buildTheme } from './app/theme';
import type { ColorMode } from './app/theme';
import { FORM_SECTIONS } from './app/constants';
import { createEmptyInput } from './app/helpers';
import type { EditorSectionProps, SeniorityUnit } from './app/types';
import { useLodgingHandlers } from './app/useLodgingHandlers';
import { usePatternHandlers } from './app/usePatternHandlers';
import { useSnapHandlers } from './app/useSnapHandlers';
import { useListHandlers } from './app/useListHandlers';
import { useCalculation } from './app/useCalculation';
import { useJsonTab } from './app/useJsonTab';
import AppChrome from './app/AppChrome';
import StatusBar from './app/StatusBar';
import CaseSection from './app/sections/CaseSection';
import PersonalSection from './app/sections/PersonalSection';
import DefendantSection from './app/sections/DefendantSection';
import EmploymentSection from './app/sections/EmploymentSection';
import PatternsSection from './app/sections/PatternsSection';
import SalarySection from './app/sections/SalarySection';
import SettingsSection from './app/sections/SettingsSection';
import SenioritySection from './app/sections/SenioritySection';
import RightsTogglesSection from './app/sections/RightsTogglesSection';
import DeductionsSection from './app/sections/DeductionsSection';
import AlternativesSection from './app/sections/AlternativesSection';
import JsonTab from './app/sections/JsonTab';

dayjs.locale('he');

function App() {
  // Form state with undo/redo support
  const {
    state: formData,
    setState: setFormData,
    undo,
    redo,
    canUndo,
    canRedo,
    resetHistory,
  } = useUndoRedo<SSOTInput>(createEmptyInput(), { maxHistory: 50, debounceMs: 500 });
  const progress = useFormProgress(formData);
  const { prefs, loaded: prefsLoaded, update: updatePrefs } = usePreferences();
  const colorMode: ColorMode = useEffectiveTheme(prefs.theme);
  const setColorMode = (m: ColorMode) => { void updatePrefs({ theme: m }); };
  const [referenceOpen, setReferenceOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', colorMode);
    // Window frame colour (Edge/Chrome app window) follows the app's title bar
    document.querySelector('meta[name="theme-color"]')
      ?.setAttribute('content', colorMode === 'dark' ? '#0F1113' : '#2F3437');
  }, [colorMode]);
  const motionOn = prefs.motion === 'on';
  // token.motion=false turns off Ant Design's own animations at the source
  const antdTheme = useMemo(() => {
    const t = buildTheme(colorMode);
    return { ...t, token: { ...t.token, motion: motionOn } };
  }, [colorMode, motionOn]);
  const [openSections, setOpenSections] = useState<string[]>(FORM_SECTIONS.map((s) => s.key));
  const openSection = (key: string) =>
    setOpenSections((prev) => (prev.includes(key) ? prev : [...prev, key]));
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [priorSeniorityUnit, setPriorSeniorityUnit] = useState<SeniorityUnit>('months');
  const [totalSeniorityUnit, setTotalSeniorityUnit] = useState<SeniorityUnit>('months');
  const [jsonInput, setJsonInput] = useState('');
  const [jsonError, setJsonError] = useState<string | null>(null);
  // SNAP selection state: keyed by pattern/tier ID
  const [snapSelections, setSnapSelections] = useState<Record<string, number[]>>({});

  // Week-level clipboard for cyclic pattern copy/paste
  const [copiedWeek, setCopiedWeek] = useState<{
    workDays: number[];
    perDay: Record<number, PerDayShifts>;
  } | null>(null);

  // View mode: 'home' is the start screen, 'list' shows case list, 'editor' shows the form
  const [viewMode, setViewMode] = useState<'home' | 'list' | 'editor'>(() => cachedPreferences().start_screen);
  // Once the saved preferences arrive, honour the chosen start screen (only before the user moved on)
  const startApplied = useRef(false);
  useEffect(() => {
    if (!prefsLoaded || startApplied.current) return;
    startApplied.current = true;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- pre-existing; reported since App no longer contains try/finally (which made the React Compiler skip it)
    setViewMode((v) => (v === 'editor' ? v : prefs.start_screen));
  }, [prefsLoaded, prefs.start_screen]);

  // Auto-save hook
  const {
    caseId,
    saveStatus,
    lastSavedAt,
    hasUnsavedChanges,
    save,
    load,
    createNewCase,
    markDirty,
    markClean,
    cancelPendingSave,
  } = useAutoSave(formData, {
    debounceMs: prefs.autosave_delay * 1000,
    enabled: viewMode === 'editor' && prefs.autosave,
  });

  // Handle loading a case
  const handleLoadCase = async (loadCaseId: string) => {
    // 1. Cancel any pending auto-save to prevent overwriting
    cancelPendingSave();

    const result = await load(loadCaseId);
    if (result.success && result.input) {
      // 2. Reset undo/redo history
      resetHistory();

      // 3. Update form state with loaded data
      setFormData(result.input as unknown as SSOTInput);
      setResult(result.cache?.ssot as Record<string, unknown> | null);

      // 4. Mark as clean (this is the new baseline)
      markClean();

      // 5. Switch to editor view
      setViewMode('editor');

      if (result.version_warning) {
        message.warning(result.version_warning);
      }
      if (result.version_changed) {
        message.info('התיק נשמר בגרסה אחרת של התוכנה. לחצו "חשב זכויות" כדי לראות תוצאות');
      } else if (result.needs_recalculation && result.cache) {
        message.info('התוצאות עשויות להיות לא עדכניות - מומלץ לחשב מחדש');
      }
    } else {
      message.error(result.error || 'שגיאה בטעינת התיק');
    }
  };

  // Handle creating a new case
  const handleNewCase = () => {
    // 1. Cancel any pending auto-save
    cancelPendingSave();

    // 2. Reset undo/redo history
    resetHistory();

    // 3. Create new case ID
    createNewCase();

    // 4. Reset form to empty state
    setFormData(createEmptyInput());
    setResult(null);
    setError(null);

    // 5. Switch to editor view
    setViewMode('editor');
  };

  // Handle leaving the editor (to the case list or the home screen)
  const handleLeaveEditor = (target: 'list' | 'home') => {
    if (viewMode === 'editor' && hasUnsavedChanges && prefs.confirm_unsaved) {
      Modal.confirm({
        title: 'שינויים לא שמורים',
        content: 'יש שינויים שלא נשמרו. האם להמשיך בכל זאת?',
        okText: 'המשך',
        cancelText: 'ביטול',
        okType: 'danger',
        onOk: () => setViewMode(target),
      });
    } else {
      setViewMode(target);
    }
  };
  const handleBackToList = () => handleLeaveEditor('list');

  // Window title follows the current page (shown in the desktop window frame)
  const [editorTab, setEditorTab] = useState('form');
  const caseTitle = formData.case_metadata.case_name || 'תיק ללא שם';
  useEffect(() => {
    const page =
      viewMode === 'home' ? null
      : viewMode === 'list' ? 'רשימת תיקים'
      : editorTab === 'json' ? `${caseTitle} · קובץ נתונים`
      : caseTitle;
    document.title = page ? `${page} – אשף התביעות` : 'אשף התביעות';
  }, [viewMode, editorTab, caseTitle]);

  // Global keyboard shortcuts (Ctrl+S, Ctrl+Z, Ctrl+Y) - prevent browser defaults
  useGlobalShortcuts({ caseId, formData, save, undo, redo });

  // Update nested fields
  const updateField = useCallback(<K extends keyof SSOTInput>(
    key: K,
    value: SSOTInput[K]
  ) => {
    setFormData((prev) => ({ ...prev, [key]: value }));
    markDirty();
  }, [markDirty, setFormData]);

  const updateNestedField = useCallback(<K extends keyof SSOTInput>(
    parentKey: K,
    childKey: string,
    value: unknown
  ) => {
    setFormData((prev) => ({
      ...prev,
      [parentKey]: {
        ...(prev[parentKey] as Record<string, unknown>),
        [childKey]: value,
      },
    }));
    markDirty();
  }, [markDirty, setFormData]);

  // Form handlers, grouped by area (see src/app/use*.ts)
  const lodgingHandlers = useLodgingHandlers({ formData, updateField });
  const patternHandlers = usePatternHandlers({ formData, updateField, copiedWeek, setCopiedWeek });
  const snapHandlers = useSnapHandlers({ formData, updateField, snapSelections, setSnapSelections });
  const listHandlers = useListHandlers({ formData, updateField, getDefaultSpan: patternHandlers.getDefaultSpan });
  const { withVacationUsedDays } = listHandlers;
  const calculation = useCalculation({ formData, caseId, save, setLoading, setError, setResult });
  const { handleCalculate } = calculation;
  const jsonTabHandlers = useJsonTab({
    jsonInput,
    setJsonInput,
    setJsonError,
    setLoading,
    setError,
    setResult,
    setFormData,
    cancelPendingSave,
    resetHistory,
    createNewCase,
  });

  // Props shared by the editor form sections (each section picks what it uses)
  const sectionProps: EditorSectionProps = {
    formData,
    updateField,
    updateNestedField,
    priorSeniorityUnit,
    setPriorSeniorityUnit,
    totalSeniorityUnit,
    setTotalSeniorityUnit,
    copiedWeek,
    jsonInput,
    setJsonInput,
    jsonError,
    loading,
    ...lodgingHandlers,
    ...patternHandlers,
    ...snapHandlers,
    ...listHandlers,
    ...calculation,
    ...jsonTabHandlers,
  };

  return (
    <ConfigProvider direction="rtl" locale={heIL} theme={antdTheme}>
      <div className="app-container">
        {/* Loading overlay */}
        {loading && (
          <div className="loading-overlay">
            <Spin size="large" tip="מחשב..." />
          </div>
        )}

        {/* App chrome: slim title bar + compact toolbar */}
        <AppChrome
          viewMode={viewMode}
          caseTitle={caseTitle}
          formData={formData}
          save={save}
          hasUnsavedChanges={hasUnsavedChanges}
          saveStatus={saveStatus}
          undo={undo}
          redo={redo}
          canUndo={canUndo}
          canRedo={canRedo}
          loading={loading}
          colorMode={colorMode}
          setColorMode={setColorMode}
          handleBackToList={handleBackToList}
          handleCalculate={handleCalculate}
          setViewMode={setViewMode}
          setSettingsOpen={setSettingsOpen}
          setReferenceOpen={setReferenceOpen}
        />

        <UpdateBanner />
        {/* A received case file: double-click or drag onto the window. Unsaved edits are saved first */}
        <CaseDropZone onOpen={async (id) => { if (hasUnsavedChanges && viewMode === 'editor') await save(formData); handleLoadCase(id); }} />

        {/* Word-style status bar */}
        <StatusBar viewMode={viewMode} saveStatus={saveStatus} lastSavedAt={lastSavedAt} />

        <ReferencePanel open={referenceOpen} onClose={() => setReferenceOpen(false)} />
        <SettingsDialog open={settingsOpen} onClose={() => setSettingsOpen(false)} />

        <main className={`app-main${viewMode === 'editor' ? ' with-nav' : ''}${viewMode === 'home' ? ' home-view' : ''}`}>
        {viewMode === 'editor' && (
          <aside className="app-side">
            <FormNavigator
              sections={FORM_SECTIONS}
              items={progress.items}
              warnings={progress.warnings}
              requiredFilled={progress.requiredFilled}
              requiredTotal={progress.requiredTotal}
              onOpenSection={openSection}
              onCalculate={() => handleCalculate()}
              isCalculating={loading}
            />
          </aside>
        )}
        <div className="app-content view-enter" key={viewMode}>

        {/* Case list view */}
        {viewMode === 'home' && (
          <HomeScreen
            onNewCase={handleNewCase}
            onOpenCases={() => setViewMode('list')}
            onOpenReference={() => setReferenceOpen(true)}
          />
        )}
        {viewMode === 'list' && (
          <CaseList
            onSelectCase={handleLoadCase}
            onNewCase={handleNewCase}
            hasUnsavedChanges={hasUnsavedChanges}
          />
        )}

        {/* Editor view */}
        {viewMode === 'editor' && (
        <>
        <Tabs
          className="doc-tabs"
          defaultActiveKey="form"
          onChange={setEditorTab}
          items={[
            {
              key: 'form',
              label: 'טופס קלט',
              children: (
                <Form layout="vertical" className="doc-form">
                  <Collapse
            activeKey={openSections}
            onChange={(keys) => setOpenSections(Array.isArray(keys) ? keys : [keys])}
            items={[
              {
                key: 'case',
                className: 'form-section form-section-case',
                label: (
                  <span className="section-label">
                    <HelpLabel text={'פרטי תיק'} help={sectionHelp.case} />
                    <SectionStatusChip status={computeSectionStatus('case', progress.items)} />
                  </span>
                ),
                children: (
                  <CaseSection {...sectionProps} />
                ),
              },
              {
                key: 'personal',
                className: 'form-section form-section-personal',
                label: (
                  <span className="section-label">
                    <HelpLabel text={'פרטי עובד'} help={sectionHelp.personal} />
                    <SectionStatusChip status={computeSectionStatus('personal', progress.items)} />
                  </span>
                ),
                children: (
                  <PersonalSection {...sectionProps} />
                ),
              },
              {
                key: 'defendant',
                className: 'form-section form-section-defendant',
                label: (
                  <span className="section-label">
                    <HelpLabel text={'פרטי נתבע'} help={sectionHelp.defendant} />
                    <SectionStatusChip status={computeSectionStatus('defendant', progress.items)} />
                  </span>
                ),
                children: (
                  <DefendantSection {...sectionProps} />
                ),
              },
              {
                key: 'employment',
                className: 'form-section form-section-employment',
                label: (
                  <span className="section-label">
                    <HelpLabel text={`תקופות העסקה (${formData.employment_periods.length})`} help={sectionHelp.employment} />
                    <SectionStatusChip status={computeSectionStatus('employment', progress.items)} />
                  </span>
                ),
                children: (
                  <EmploymentSection {...sectionProps} />
                ),
              },
              {
                key: 'patterns',
                className: 'form-section form-section-patterns',
                label: (
                  <span className="section-label">
                    <HelpLabel text={`דפוסי עבודה (${formData.work_patterns.length})`} help={sectionHelp.patterns} />
                    <SectionStatusChip status={computeSectionStatus('patterns', progress.items)} />
                  </span>
                ),
                children: (
                  <PatternsSection {...sectionProps} />
                ),
              },
              {
                key: 'salary',
                className: 'form-section form-section-salary',
                label: (
                  <span className="section-label">
                    <HelpLabel text={`מדרגות שכר (${formData.salary_tiers.length})`} help={sectionHelp.salary} />
                    <SectionStatusChip status={computeSectionStatus('salary', progress.items)} />
                  </span>
                ),
                children: (
                  <SalarySection {...sectionProps} />
                ),
              },
              {
                key: 'settings',
                className: 'form-section form-section-settings',
                label: (
                  <span className="section-label">
                    <HelpLabel text={'הגדרות כלליות'} help={sectionHelp.settings} />
                    <SectionStatusChip status={computeSectionStatus('settings', progress.items)} />
                  </span>
                ),
                children: (
                  <SettingsSection {...sectionProps} />
                ),
              },
              {
                key: 'seniority',
                className: 'form-section form-section-seniority',
                label: (
                  <span className="section-label">
                    <HelpLabel text={'ותק ענפי'} help={sectionHelp.seniority} />
                    <SectionStatusChip status={computeSectionStatus('seniority', progress.items)} />
                  </span>
                ),
                children: (
                  <SenioritySection {...sectionProps} />
                ),
              },
              {
                key: 'toggles',
                className: 'form-section form-section-toggles',
                label: (
                  <span className="section-label">
                    <HelpLabel text={'זכויות נתבעות'} help={sectionHelp.toggles} />
                    <SectionStatusChip status={computeSectionStatus('toggles', progress.items)} />
                  </span>
                ),
                children: (
                  <RightsTogglesSection {...sectionProps} />
                ),
              },
              {
                key: 'deductions',
                className: 'form-section form-section-deductions',
                label: (
                  <span className="section-label">
                    <HelpLabel text={'הפרשות מעסיק'} help={sectionHelp.deductions} />
                    <SectionStatusChip status={computeSectionStatus('deductions', progress.items)} />
                  </span>
                ),
                children: (
                  <DeductionsSection {...sectionProps} />
                ),
              },
              {
                key: 'alternatives',
                className: 'form-section form-section-alternatives',
                label: (
                  <span className="section-label">
                    <HelpLabel text={'תחשיבים חלופיים'} help={sectionHelp.alternatives} />
                  </span>
                ),
                children: (
                  <AlternativesSection {...sectionProps} />
                ),
              },
            ]}
          />

                  {/* Calculate button */}
                  <div style={{ marginTop: 24, textAlign: 'center' }}>
                    <Button
                      type="primary"
                      size="large"
                      icon={<CalculatorOutlined />}
                      onClick={() => handleCalculate()}
                      loading={loading}
                      style={{ minWidth: 200, height: 48, fontSize: 18 }}
                    >
                      חשב
                    </Button>
                  </div>
                </Form>
              ),
            },
            {
              key: 'json',
              label: (
                <span>
                  <CodeOutlined /> קובץ נתונים (למפתחים)
                </span>
              ),
              children: (
                <JsonTab {...sectionProps} />
              ),
            },
          ]}
        />

        {/* Error display */}
        {error && (
          <div className="error-container" style={{ marginTop: 24 }}>
            <div className="error-title">שגיאה בחישוב</div>
            <div className="error-message" style={{ whiteSpace: 'pre-wrap' }}>{error}</div>
          </div>
        )}

        {/* Results display */}
        {result && (
          <ResultsView
            ssot={result}
            input={{ lodging_input: formData.lodging_input, employment_periods: formData.employment_periods, work_patterns: formData.work_patterns }}
            vacationUsedDays={readUsedDays(formData.right_specific_inputs)}
            recalculating={loading}
            onApplyVacationUsedDays={(next) => {
              const nextData = withVacationUsedDays(formData, next);
              updateField('right_specific_inputs', nextData.right_specific_inputs);
              handleCalculate(nextData, true);
            }}
          />
        )}
        </>
        )}
        </div>
        </main>
      </div>
    </ConfigProvider>
  );
}

export default App;
