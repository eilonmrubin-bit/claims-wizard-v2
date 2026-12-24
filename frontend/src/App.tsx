import { useState, useCallback, useEffect, useMemo, useRef } from 'react';
import {
  ConfigProvider,
  Form,
  Button,
  Collapse,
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
import AlternativeResults from './results/AlternativeResults';
import CaseList from './components/CaseList';
import { HelpLabel } from './components/Help';
import { readUsedDays } from './utils/vacationUsedDays';
import HomeScreen from './components/HomeScreen';
import TopBanners from './components/TopBanners';
import CaseDropZone from './app/CaseDropZone';
import FormNavigator, { SectionStatusChip } from './components/FormNavigator';
import GuidePage from './components/GuidePage';
import { onGuideRequest } from './guide/navigation';
import type { GuideRequest } from './guide/navigation';
import SettingsDialog from './components/SettingsDialog';
import { cachedPreferences, newClientDefaults, usePreferences } from './preferences';
import { computeSectionStatus, scrollToSection } from './components/formSections';
import { useFormProgress } from './hooks/useFormProgress';
import { sectionHelp } from './helpTexts';
import { useAutoSave } from './hooks/useAutoSave';
import { useUndoRedo } from './hooks/useUndoRedo';
import type { SSOTInput, PerDayShifts } from './types';
import { useCaseSession } from './app/useCaseSession';
import ErrorBoundary from './app/ErrorBoundary';
import { buildTheme } from './app/theme';
import AntdDarkVars, { APP_CSS_VAR_KEY } from './app/AntdDarkVars';
import { useStaticPopupTheme } from './app/staticPopupTheme';
import { FORM_SECTIONS } from './app/constants';
import { createEmptyInput } from './app/helpers';
import type { EditorSectionProps, EditorView } from './app/types';
import CalcErrorsDialog, { CalcErrorList } from './app/CalcErrors';
import type { CalcError } from './app/calcErrorRank';
import { useLodgingHandlers } from './app/useLodgingHandlers';
import { usePatternHandlers } from './app/usePatternHandlers';
import { useSnapHandlers } from './app/useSnapHandlers';
import { useListHandlers } from './app/useListHandlers';
import { useCalculation } from './app/useCalculation';
import { useJsonTab } from './app/useJsonTab';
import { useFieldHelpKey } from './app/useFieldHelpKey';
import AppChrome from './app/AppChrome';
import StatusBar from './app/StatusBar';
import CaseSection from './app/sections/CaseSection';
import PersonalSection from './app/sections/PersonalSection';
import DefendantSection from './app/sections/DefendantSection';
import ClaimDocumentSection from './app/sections/ClaimDocumentSection';
import EmploymentSection from './app/sections/EmploymentSection';
import PatternsSection from './app/sections/PatternsSection';
import SalarySection from './app/sections/SalarySection';
import SettingsSection from './app/sections/SettingsSection';
import SenioritySection from './app/sections/SenioritySection';
import RightsTogglesSection from './app/sections/RightsTogglesSection';
import DeductionsSection from './app/sections/DeductionsSection';
import JsonTab from './app/sections/JsonTab';
import { intakeTabItem } from './app/intake/intakeTabItem';
import { hasQuestionnaire, openRedFlags } from './app/intake/intake';
import IntakeTab from './app/intake/IntakeTab';
import QuestionnaireStatus from './app/intake/QuestionnaireStatus';
import QuestionnairePanel from './app/intake/QuestionnairePanel';
import AppSearch from './search/AppSearch';
import { collapseIcon } from './app/collapseIcon';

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
    replaceState,
  } = useUndoRedo<SSOTInput>(createEmptyInput(newClientDefaults()), { maxHistory: 50, debounceMs: 500 });
  const progress = useFormProgress(formData);
  const { prefs, loaded: prefsLoaded } = usePreferences();
  const [referenceOpen, setReferenceOpen] = useState(false);
  // Set when a "?" help tip opened the guide at a topic: back returns to that "?"
  const [guideReq, setGuideReq] = useState<(GuideRequest & { n: number }) | null>(null);
  useEffect(() => onGuideRequest((req) => {
    setGuideReq((prev) => ({ ...req, n: (prev?.n ?? 0) + 1 }));
    setReferenceOpen(true);
  }), []);
  const closeGuide = useCallback(() => {
    const tip = guideReq?.returnTo;
    setReferenceOpen(false);
    setGuideReq(null);
    // Back on the same spot (the form stayed in place under the guide): mark the "?" for a moment
    if (tip?.isConnected) {
      tip.scrollIntoView({ block: 'nearest' });
      tip.classList.add('help-tip-return');
      window.setTimeout(() => tip.classList.remove('help-tip-return'), 1800);
    }
  }, [guideReq]);
  useFieldHelpKey(useCallback(() => setReferenceOpen(true), []));
  const [settingsOpen, setSettingsOpen] = useState(false);
  const motionOn = prefs.motion === 'on';
  // The Ant Design theme is always the light one: dark mode only switches CSS variables
  // (data-theme, see AntdDarkVars), so a theme switch never re-renders the page.
  // token.motion=false turns off Ant Design's own animations at the source
  const antdTheme = useMemo(() => {
    const t = buildTheme('light');
    return { ...t, token: { ...t.token, motion: motionOn }, cssVar: { key: APP_CSS_VAR_KEY } };
  }, [motionOn]);
  // message / notification / Modal.confirm get the same theme (and dark colours)
  useStaticPopupTheme(antdTheme);
  const [openSections, setOpenSections] = useState<string[]>(FORM_SECTIONS.map((s) => s.key));
  const openSection = (key: string) =>
    setOpenSections((prev) => (prev.includes(key) ? prev : [...prev, key]));
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<CalcError[] | null>(null);

  const [jsonInput, setJsonInput] = useState('');
  const [jsonError, setJsonError] = useState<string | null>(null);
  // SNAP selection state: keyed by pattern/tier ID
  const [snapSelections, setSnapSelections] = useState<Record<string, number[]>>({});

  // Week-level clipboard for cyclic pattern copy/paste
  const [copiedWeek, setCopiedWeek] = useState<{ workDays: number[]; perDay: Record<number, PerDayShifts> } | null>(null);

  // View mode: 'home' is the start screen, 'list' shows case list, 'editor' shows the form
  const [viewMode, setViewModeRaw] = useState<'home' | 'list' | 'editor'>(() => cachedPreferences().start_screen);
  // Inside the editor: form or results screen. Every screen change (and every case opened) starts on the form.
  const [resultsOpen, setResultsOpen] = useState(false);
  // The input the shown results were calculated from: unchanged form = results are current, no recalculation
  const [calcKey, setCalcKey] = useState<string | null>(null);
  const setViewMode: typeof setViewModeRaw = (v) => { setResultsOpen(false); setViewModeRaw(v); };
  // Once the saved preferences arrive, honour the chosen start screen (only before the user moved on)
  const startApplied = useRef(false);
  useEffect(() => {
    if (!prefsLoaded || startApplied.current) return;
    startApplied.current = true;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- pre-existing; reported since App no longer contains try/finally (which made the React Compiler skip it)
    setViewModeRaw((v) => (v === 'editor' ? v : prefs.start_screen));
  }, [prefsLoaded, prefs.start_screen]);

  // Auto-save hook
  const autoSave = useAutoSave(formData, {
    debounceMs: prefs.autosave_delay * 1000,
    enabled: viewMode === 'editor' && prefs.autosave,
    warnOnUnload: prefs.confirm_unsaved,
  });
  const { saveStatus, lastSavedAt, hasUnsavedChanges, save, markDirty } = autoSave;

  const [modal, modalHolder] = Modal.useModal();
  const [editorTab, setEditorTab] = useState('form');
  // Each visit to the editor starts on the form tab
  const [tabsViewMode, setTabsViewMode] = useState(viewMode);
  if (tabsViewMode !== viewMode) {
    setTabsViewMode(viewMode);
    setEditorTab('form');
  }
  // Open / new / leave case, shortcuts, window title
  const session = useCaseSession({
    autoSave,
    formData,
    replaceState,
    undo,
    redo,
    viewMode,
    setViewMode,
    editorTab,
    autosaveOn: prefs.autosave,
    confirmUnsaved: prefs.confirm_unsaved,
    setResult,
    setError,
    modal,
    onCaseLoaded: (input, results) => {
      setCalcKey(results === 'fresh' ? JSON.stringify(input) : null);
      if (results === 'recalculate') void calculation.handleCalculate(input, true, true);
    },
  });
  const { handleLoadCase, handleNewCase, handleNewClientInMatter } = session;
  const handleBackToList = () => { void session.handleLeaveEditor('list'); };
  const handleGoHome = () => { void session.handleLeaveEditor('home'); };
  // A failed recalculation leaves no results: the form comes back
  const editorView: EditorView = viewMode === 'editor' && resultsOpen && (result || loading) ? 'results'
    : viewMode === 'editor' && editorTab === 'intake' && hasQuestionnaire(formData.intake) ? 'questionnaire' : 'form';
  const showEditorView = (v: EditorView) => { setResultsOpen(v === 'results'); setEditorTab(v === 'questionnaire' ? 'intake' : 'form'); window.scrollTo(0, 0); };
  // From an error to its form section
  const goToSection = (key: string) => {
    setResultsOpen(false);
    setEditorTab('form');
    openSection(key);
    window.setTimeout(() => scrollToSection(key), 60);
    // A form that has just opened still grows above the section: land on it once it settled
    if (editorView !== 'form') window.setTimeout(() => scrollToSection(key), 800);
  };

  // Update nested fields
  const updateField = useCallback(<K extends keyof SSOTInput>(key: K, value: SSOTInput[K]) => {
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
  const patternHandlers = usePatternHandlers({ formData, updateField, copiedWeek, setCopiedWeek });
  const lodgingHandlers = useLodgingHandlers({ formData, updateField, getDefaultSpan: patternHandlers.getDefaultSpan });
  const snapHandlers = useSnapHandlers({ formData, updateField, snapSelections, setSnapSelections });
  const listHandlers = useListHandlers({ formData, updateField, getDefaultSpan: patternHandlers.getDefaultSpan });
  const { withVacationUsedDays } = listHandlers;
  const calculation = useCalculation({
    formData, save, setLoading, setError, setResult,
    showResults: () => showEditorView('results'),
    onCalculated: (input) => setCalcKey(JSON.stringify(input)), onFieldsClosed: (input) => { setFormData(input); markDirty(); },
  });
  const resultsCurrent = useMemo(() => !!result && calcKey === JSON.stringify(formData), [result, calcKey, formData]);
  const { handleCalculate } = calculation;
  const jsonTabHandlers = useJsonTab({
    formData,
    jsonInput,
    setJsonInput,
    setJsonError,
    setLoading,
    setError,
    setResult,
    loadAsNewCase: session.loadAsNewCase,
    showForm: () => setEditorTab('form'),
  });

  // Props shared by the editor form sections (each section picks what it uses)
  const sectionProps: EditorSectionProps = {
    formData,
    updateField,
    updateNestedField,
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
    <ConfigProvider direction="rtl" locale={heIL} theme={antdTheme} modal={{ centered: true, closable: { 'aria-label': 'סגור' } }} collapse={{ expandIcon: collapseIcon }}>
      <AntdDarkVars motion={motionOn} />
      <div className="app-container">
        {/* Loading overlay */}
        {loading && (
          <div className="loading-overlay" role="status" aria-live="polite">
            <div className="loading-panel">
              <span className="loading-ring" aria-hidden="true" />
              <span className="loading-text">מחשב זכויות…</span>
            </div>
          </div>
        )}

        {/* App chrome: slim title bar + compact toolbar */}
        <AppChrome
          viewMode={viewMode}
          onSave={() => { void save(); }}
          hasUnsavedChanges={hasUnsavedChanges}
          saveStatus={saveStatus}
          undo={session.handleUndo}
          redo={session.handleRedo}
          canUndo={canUndo}
          canRedo={canRedo}
          loading={loading}
          handleBackToList={handleBackToList}
          handleGoHome={handleGoHome}
          editorView={editorView}
          setEditorView={showEditorView}
          questionnaire={hasQuestionnaire(formData.intake) ? { blocking: openRedFlags(formData) } : null}
          hasResult={!!result}
          resultsCurrent={resultsCurrent}
          handleCalculate={handleCalculate}
          setViewMode={setViewMode}
          setSettingsOpen={setSettingsOpen}
          setReferenceOpen={setReferenceOpen}
        />

        <TopBanners />
        {/* A received case file: double-click or drag onto the window. Unsaved edits are saved first */}
        <CaseDropZone onOpen={async (id) => { if (hasUnsavedChanges && viewMode === 'editor') await save(); handleLoadCase(id); }} />

        {/* Word-style status bar */}
        <StatusBar viewMode={viewMode} saveStatus={saveStatus} lastSavedAt={lastSavedAt} readOnly={autoSave.readOnlyMessage} />

        <GuidePage
          open={referenceOpen}
          target={guideReq?.target}
          request={guideReq?.n ?? 0}
          backLabel={guideReq?.returnTo
            ? guideReq.returnTo.closest('.ant-modal') ? 'חזרה' : editorView === 'results' ? 'חזרה לתוצאות' : editorView === 'questionnaire' ? 'חזרה לשאלון' : 'חזרה לטופס'
            : undefined}
          onClose={closeGuide}
          onGoHome={() => { setReferenceOpen(false); setGuideReq(null); if (viewMode === 'editor') handleGoHome(); else setViewMode('home'); }}
        />
        <SettingsDialog open={settingsOpen} onClose={() => setSettingsOpen(false)} />
        <AppSearch screen={viewMode !== 'editor' ? 'guide' : editorView === 'results' ? 'results' : 'form'} inEditor={viewMode === 'editor'} hasResult={viewMode === 'editor' && !!result}
          goToSection={goToSection} showResults={() => showEditorView('results')} closeGuide={closeGuide} />
        <CalcErrorsDialog onGo={goToSection} />

        <main className={`app-main${viewMode === 'editor' && editorView === 'form' ? ' with-nav' : ''}${viewMode === 'home' ? ' home-view' : ''}`}>
        {viewMode === 'editor' && editorView === 'form' && (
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
              resultsCurrent={resultsCurrent}
            />
          </aside>
        )}
        <div className="app-content view-enter" key={viewMode === 'editor' ? `editor-${editorView}` : viewMode}>
        <ErrorBoundary
          backText="חזרה לרשימת הלקוחות"
          onBack={() => { autoSave.closeCase(); setViewMode('list'); }}
        >
        {/* Case list view */}
        {viewMode === 'home' && !session.restoring && (
          <HomeScreen
            onNewCase={handleNewCase}
            onOpenCases={() => setViewMode('list')}
            onOpenReference={() => setReferenceOpen(true)}
            onOpenClient={handleLoadCase}
          />
        )}
        {viewMode === 'list' && !session.restoring && (
          <CaseList
            onSelectCase={handleLoadCase}
            onNewCase={handleNewCase}
            onNewClientInMatter={handleNewClientInMatter}
            hasUnsavedChanges={false}
          />
        )}

        {/* Editor: the form, or the results screen (toolbar: טופס / תוצאות) */}
        {viewMode === 'editor' && editorView === 'form' && (
        <>
        <Tabs
          className="doc-tabs"
          activeKey={(editorTab === 'intake' && !formData.intake) || (editorTab === 'json' && !prefs.show_dev_tools) ? 'form' : editorTab}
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
                    <HelpLabel text={'פרטי לקוח'} help={sectionHelp.case} />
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
                    <HelpLabel text={'נתבעים'} help={sectionHelp.defendant} />
                    <SectionStatusChip status={computeSectionStatus('defendant', progress.items)} />
                  </span>
                ),
                children: (
                  <DefendantSection {...sectionProps} caseId={autoSave.caseId} />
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
                key: 'claim_document',
                className: 'form-section form-section-claim_document',
                label: (
                  <span className="section-label">
                    <HelpLabel text={'כתב תביעה'} help={sectionHelp.claim_document} />
                  </span>
                ),
                children: (
                  <ClaimDocumentSection {...sectionProps} />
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
                      disabled={resultsCurrent}
                      style={{ minWidth: 200, height: 48, fontSize: 18 }}
                    >{resultsCurrent ? 'התוצאות מעודכנות' : 'חשב זכויות'}</Button>
                  </div>
                </Form>
              ),
            },
            ...(!prefs.show_dev_tools ? [] : [{
              key: 'json',
              label: (
                <span>
                  <CodeOutlined /> קובץ נתונים (למפתחים)
                </span>
              ),
              children: (
                <JsonTab {...sectionProps} />
              ),
            }]),
            ...intakeTabItem(formData.intake),
          ]}
        />

        {/* Calculation errors: the full list, most critical first */}
        {error && (
          <div className="error-container" style={{ marginTop: 24 }}>
            <div className="error-title">החישוב לא בוצע</div>
            <CalcErrorList errors={error} onGo={goToSection} />
          </div>
        )}
        </>
        )}

        {editorView === 'questionnaire' && <IntakeTab intake={formData.intake} status={<QuestionnaireStatus input={formData} onGo={goToSection}
          onAnswered={autoSave.readOnlyMessage ? undefined : (next) => { setFormData(next); markDirty(); }} />} />}
        {viewMode === 'editor' && editorView === 'results' && (
        <>
        {/* Results display */}
        {result && (
          <AlternativeResults
            ssot={result}
            input={formData}
            caseId={autoSave.caseId}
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
        </ErrorBoundary>
        </div>
        {viewMode === 'editor' && editorView !== 'results' && hasQuestionnaire(formData.intake) && <QuestionnairePanel key={editorView} caseId={autoSave.caseId} />}
        </main>
        {modalHolder}
      </div>
    </ConfigProvider>
  );
}

export default App;
