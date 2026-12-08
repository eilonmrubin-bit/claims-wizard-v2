import { useState, useCallback, useEffect, useMemo, useRef } from 'react';
import {
  ConfigProvider,
  Form,
  Input,
  InputNumber,
  Button,
  Select,
  TimePicker,
  Checkbox,
  Radio,
  Card,
  Collapse,
  Space,
  Divider,
  Row,
  Col,
  Spin,
  message,
  Tooltip,
  Popover,
  Dropdown,
  Tabs,
  Switch,
  Modal,
  theme,
} from 'antd';
import {
  PlusOutlined,
  DeleteOutlined,
  CalculatorOutlined,
  LinkOutlined,
  PushpinOutlined,
  CodeOutlined,
  SaveOutlined,
  CheckCircleOutlined,
  LoadingOutlined,
  ExclamationCircleOutlined,
  UnorderedListOutlined,
  HomeOutlined,
  SettingOutlined,
  UndoOutlined,
  RedoOutlined,
  MoonOutlined,
  ReadOutlined,
  SunOutlined,
} from '@ant-design/icons';
import heIL from 'antd/locale/he_IL';

// Word-style theme
type ColorMode = 'light' | 'dark';

const buildTheme = (mode: ColorMode) => ({
  algorithm: mode === 'dark' ? theme.darkAlgorithm : theme.defaultAlgorithm,
  token: mode === 'dark'
    ? {
        colorPrimary: '#C9A44C',
        colorLink: '#D4B25E',
        colorBgContainer: '#1F2228',
        colorBgElevated: '#262A31',
        colorBgLayout: '#16181D',
        colorText: '#E6E8EB',
        colorTextSecondary: '#A3AAB6',
        colorBorder: '#555B66',
        colorBorderSecondary: '#3A3F48',
        colorError: '#F97066',
        colorWarning: '#FDB022',
        colorSuccess: '#32D583',
        borderRadius: 6,
        fontFamily: "'Frank Ruhl Libre', 'David', 'Times New Roman', serif",
      }
    : {
        colorPrimary: '#2F3437',
        colorLink: '#8A6D24',
        colorBgContainer: '#FFFFFF',
        colorBgElevated: '#FFFFFF',
        colorBgLayout: '#F3F4F6',
        colorText: '#1F1F1F',
        colorTextSecondary: '#5A6170',
        colorBorder: '#ABABAB',
        colorBorderSecondary: '#D0D5DD',
        colorError: '#C4320A',
        colorWarning: '#B54708',
        colorSuccess: '#039855',
        borderRadius: 6,
        fontFamily: "'Frank Ruhl Libre', 'David', 'Times New Roman', serif",
      },
});


/** דברי הסבר: הפסקות לפי חוק שעות עבודה ומנוחה (סעיף 20) */
const BREAK_LAW_NOTE =
  'הזינו את ההפסקה שהעובד קיבל בפועל. לפי חוק שעות עבודה ומנוחה, ביום עבודה של 6 שעות ומעלה מגיעה הפסקה של 45 דקות, מתוכן לפחות 30 ברציפות. ' +
  'ההפסקה אינה חלק משעות העבודה, אלא אם העובד נדרש להישאר במקום העבודה בזמנה. אם העובד לא קיבל הפסקה, או נדרש להישאר זמין – הזינו 0. ' +
  'המערכת לא מוסיפה הפסקה מעצמה.';
import dayjs from 'dayjs';
import 'dayjs/locale/he';
import ResultsView from './ResultsView';
import DateInput from './components/DateInput';
import WeekPanel from './components/WeekPanel';
import CaseList from './components/CaseList';
import { HelpLabel } from './components/Help';
import VacationUsedDays from './components/VacationUsedDays';
import { readUsedDays } from './utils/vacationUsedDays';
import type { VacationUsedDaysValue } from './utils/vacationUsedDays';
import AppLogo from './components/AppLogo';
import HomeScreen from './components/HomeScreen';
import FormNavigator, { SectionStatusChip } from './components/FormNavigator';
import ReferencePanel from './components/ReferencePanel';
import SettingsDialog from './components/SettingsDialog';
import { cachedPreferences, useEffectiveTheme, usePreferences } from './preferences';
import { computeSectionStatus } from './components/formSections';
import type { FormSection } from './components/formSections';
import { useFormProgress } from './hooks/useFormProgress';

const FORM_SECTIONS: FormSection[] = [
  { key: 'case', title: 'פרטי תיק' },
  { key: 'personal', title: 'פרטי עובד' },
  { key: 'defendant', title: 'פרטי נתבע' },
  { key: 'employment', title: 'תקופות העסקה' },
  { key: 'patterns', title: 'דפוסי עבודה' },
  { key: 'salary', title: 'מדרגות שכר' },
  { key: 'settings', title: 'הגדרות כלליות' },
  { key: 'seniority', title: 'ותק ענפי' },
  { key: 'toggles', title: 'זכויות נתבעות' },
  { key: 'deductions', title: 'הפרשות מעסיק' },
];
import PatternTypePicker from './components/PatternTypePicker';
import { sectionHelp, fieldHelp } from './helpTexts';
import { useAutoSave } from './hooks/useAutoSave';
import { useUndoRedo } from './hooks/useUndoRedo';
import type {
  SSOTInput,
  EmploymentPeriod,
  WorkPattern,
  SalaryTier,
  TimeRange,
  SeniorityMethod,
  RestDay,
  District,
  PatternType,
  DayTypeInput,
  PatternLevelC,
  CountPeriod,
  NightPlacement,
  PerDayShifts,
  ShiftInputMode,
  ShiftEntry,
  WeekPattern,
  PatternLevelB,
  TerminationReason,
  LodgingPeriod,
  LodgingPatternType,
  VisitGroup,
} from './types';

dayjs.locale('he');

// Helper: generate unique ID
const generateId = (): string => {
  return `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
};

// Time conversion helpers
const timeToMinutes = (timeStr: string): number => {
  if (!timeStr) return 0;
  const [h, m] = timeStr.split(':').map(Number);
  return h * 60 + m;
};

const minutesToTimeStr = (mins: number): string => {
  const normalizedMins = ((mins % (24 * 60)) + 24 * 60) % (24 * 60);
  const h = Math.floor(normalizedMins / 60);
  const m = normalizedMins % 60;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:00`;
};

// Convert break_minutes to TimeRange centered in the shift
const breakToTimeRange = (breakMinutes: number, shiftStart: string, shiftEnd: string): TimeRange | null => {
  if (breakMinutes <= 0) return null;
  const sMins = timeToMinutes(shiftStart);
  let eMins = timeToMinutes(shiftEnd);
  // Handle overnight shifts
  if (eMins <= sMins) eMins += 24 * 60;
  const mid = Math.floor((sMins + eMins) / 2);
  const half = Math.floor(breakMinutes / 2);
  return {
    start_time: minutesToTimeStr(mid - half),
    end_time: minutesToTimeStr(mid - half + breakMinutes),
  };
};

/**
 * Check if a shift crosses midnight (end time earlier than start time).
 */
const isOvernightShift = (shift: { start_time: string; end_time: string }): boolean => {
  if (!shift.start_time || !shift.end_time) return false;
  const startMins = timeToMinutes(shift.start_time);
  const endMins = timeToMinutes(shift.end_time);
  return endMins < startMins;
};

interface ConvertedPattern {
  per_day: Record<string, { shifts: { start_time: string; end_time: string }[]; breaks?: { start_time: string; end_time: string }[] }>;
  work_days: number[];
}

/**
 * Convert frontend PerDayShifts to backend DayShifts format.
 * Each ShiftEntry has its own break_minutes which gets converted to TimeRange.
 * Handles anchor='ends_here' by moving overnight shifts to the previous day.
 * Returns updated work_days reflecting actual days with shifts after anchor adjustments.
 */
const convertPerDayForBackend = (
  perDay: Record<number, PerDayShifts>,
  _originalWorkDays: number[],
): ConvertedPattern => {
  // First pass: collect all shifts, handling anchor moves
  const adjustedPerDay: Record<number, { shifts: ShiftEntry[] }> = {};

  for (const [dayStr, dayData] of Object.entries(perDay)) {
    const day = parseInt(dayStr);
    if (!adjustedPerDay[day]) adjustedPerDay[day] = { shifts: [] };
    for (const shift of dayData.shifts) {
      if (shift.anchor === 'ends_here' && isOvernightShift(shift)) {
        // Move to previous day (0=Sunday → 6=Saturday wraps)
        const prevDay = (day - 1 + 7) % 7;
        if (!adjustedPerDay[prevDay]) adjustedPerDay[prevDay] = { shifts: [] };
        adjustedPerDay[prevDay].shifts.push({ ...shift, anchor: 'starts_here' });
      } else {
        adjustedPerDay[day].shifts.push(shift);
      }
    }
  }

  // Second pass: convert to backend format
  const result: Record<string, { shifts: { start_time: string; end_time: string }[]; breaks?: { start_time: string; end_time: string }[] }> = {};

  for (const [dayStr, dayData] of Object.entries(adjustedPerDay)) {
    if (dayData.shifts.length === 0) continue;

    const shifts = dayData.shifts.map(s => ({
      start_time: s.start_time,
      end_time: s.end_time,
    }));

    const breaks: { start_time: string; end_time: string }[] = [];
    for (const shift of dayData.shifts) {
      if (shift.break_minutes > 0) {
        const br = breakToTimeRange(shift.break_minutes, shift.start_time, shift.end_time);
        if (br) breaks.push(br);
      }
    }

    result[dayStr] = {
      shifts,
      breaks: breaks.length > 0 ? breaks : undefined,
    };
  }

  // Compute updated work_days: days that have at least one shift after adjustment
  const updatedWorkDays = Object.entries(adjustedPerDay)
    .filter(([_, data]) => data.shifts.length > 0)
    .map(([dayStr]) => parseInt(dayStr))
    .sort((a, b) => a - b);

  return { per_day: result, work_days: updatedWorkDays };
};

// Get end of current month as default filing date
// Plausible gross ranges per salary type; outside them the amount was likely entered with the wrong type
const SALARY_PLAUSIBLE_RANGE: Record<string, { min: number; max: number; label: string }> = {
  hourly: { min: 15, max: 300, label: 'לשעה' },
  daily: { min: 100, max: 3000, label: 'ליום' },
  per_shift: { min: 100, max: 3000, label: 'למשמרת' },
  monthly: { min: 2000, max: 60000, label: 'לחודש' },
};

const getSalaryAmountWarning = (tier: SalaryTier): string | undefined => {
  const amount = parseFloat(tier.amount);
  const range = SALARY_PLAUSIBLE_RANGE[tier.type];
  if (!amount || !range) return undefined;
  if (amount < range.min || amount > range.max) {
    return `₪${amount.toLocaleString('he-IL')} ${range.label} נראה לא סביר — האם סוג השכר נכון?`;
  }
  return undefined;
};

const getEndOfCurrentMonth = (): string => {
  return dayjs().endOf('month').format('YYYY-MM-DD');
};

// Initial empty data
const createEmptyInput = (): SSOTInput => ({
  case_metadata: { case_name: '', notes: '' },
  personal_details: { birth_year: 0 },
  defendant_details: {},
  employment_periods: [],
  work_patterns: [],
  salary_tiers: [],
  rest_day: 'saturday',
  district: 'tel_aviv',
  industry: 'general',
  filing_date: getEndOfCurrentMonth(),
  termination_reason: 'fired',
  seniority_input: { method: 'prior_plus_pattern', prior_months: 0 },
  right_toggles: {
    overtime: { enabled: true },
    holidays: { enabled: true },
    severance: { enabled: true },
    training_fund: { enabled: false },
    travel: { enabled: true },
  },
  deductions_input: {},
  right_specific_inputs: {},
  training_fund_tiers: [],
  travel_distance_km: null,
  lodging_input: null,
});

type SeniorityUnit = 'months' | 'years';

// Example JSON input for debug tab
const EXAMPLE_JSON_INPUT = {
  case_metadata: { case_name: "תיק בדיקה — 8 שנות עבודה, דפוס משתנה, התיישנות חלקית", notes: "עובד בניין, שינוי דפוס מ-6 ל-5 ימים, 3 מדרגות שכר, ~1.5 שנים מתיישנות" },
  personal_details: { first_name: "אחמד", last_name: "חסן", id_number: "123456789", birth_year: 1985 },
  defendant_details: { name: "חברת בנייה בע\"מ", id_number: "514000000", address: "תל אביב" },
  employment_periods: [
    { id: "ep1", start: "2017-01-01", end: "2024-12-31" }
  ],
  work_patterns: [
    {
      id: "wp1",
      start: "2017-01-01",
      end: "2021-06-30",
      work_days: [0, 1, 2, 3, 4, 5],
      default_shifts: [{ start_time: "06:00:00", end_time: "14:00:00" }],
      default_breaks: [{ start_time: "10:00:00", end_time: "10:30:00" }]
    },
    {
      id: "wp2",
      start: "2021-07-01",
      end: "2024-12-31",
      work_days: [0, 1, 2, 3, 4],
      default_shifts: [{ start_time: "08:00:00", end_time: "18:00:00" }],
      default_breaks: [{ start_time: "12:00:00", end_time: "12:30:00" }]
    }
  ],
  salary_tiers: [
    {
      id: "st1",
      start: "2017-01-01",
      end: "2019-12-31",
      amount: "30",
      type: "hourly",
      net_or_gross: "gross"
    },
    {
      id: "st2",
      start: "2020-01-01",
      end: "2022-12-31",
      amount: "35",
      type: "hourly",
      net_or_gross: "gross"
    },
    {
      id: "st3",
      start: "2023-01-01",
      end: "2024-12-31",
      amount: "45",
      type: "hourly",
      net_or_gross: "gross"
    }
  ],
  rest_day: "saturday",
  district: "tel_aviv",
  industry: "general",
  filing_date: "2025-12-31",
  termination_reason: "fired",
  seniority_input: { method: "prior_plus_pattern", prior_months: 0 },
  right_toggles: {},
  deductions_input: { overtime: "0", holidays: "0", severance: "15000" },
  right_specific_inputs: {}
};

// Example for testing rest window (stage 7 + stage 8 pricing)
const EXAMPLE_REST_WINDOW = {
  case_metadata: {
    case_name: "בדיקת חלון מנוחה — משמרת שישי חוצה שבת",
    notes: "משמרת שישי 14:00-22:00 חוצה כניסת שבת (~16:31-17:40). בודק stage 7 אופטימיזציה + stage 8 pricing split."
  },
  personal_details: { first_name: "בדיקה", last_name: "חלון-מנוחה", id_number: "999888777", birth_year: 1990 },
  defendant_details: { name: "חברת בדיקות בע\"מ", id_number: "514111111", address: "תל אביב" },
  employment_periods: [
    { id: "ep1", start: "2024-01-01", end: "2024-03-31" }
  ],
  work_patterns: [
    {
      id: "wp1",
      start: "2024-01-01",
      end: "2024-03-31",
      work_days: [0, 1, 2, 3, 4, 5],
      default_shifts: [{ start_time: "07:00:00", end_time: "15:30:00" }],
      default_breaks: [{ start_time: "12:00:00", end_time: "12:30:00" }],
      per_day: {
        "5": {
          shifts: [{ start_time: "14:00:00", end_time: "22:00:00" }],
          breaks: [{ start_time: "18:00:00", end_time: "18:30:00" }]
        }
      }
    }
  ],
  salary_tiers: [
    { id: "st1", start: "2024-01-01", end: "2024-03-31", amount: "40", type: "hourly", net_or_gross: "gross" }
  ],
  rest_day: "saturday",
  district: "tel_aviv",
  industry: "general",
  filing_date: "2025-12-31",
  seniority_input: { method: "prior_plus_pattern", prior_months: 0 },
  right_toggles: {},
  deductions_input: { overtime: "0", holidays: "0" },
  right_specific_inputs: {}
};

const EXAMPLE_CLEANING_SEVERANCE_RECREATION = {
  case_metadata: {
    case_name: "בדיקה: ניקיון — פיצויי פיטורין + הבראה",
    notes: "עובד ניקיון, 3 שנים, ותק ענפי 8 שנים, פוטר, סעיף 14 נופל. בודק: חיבור הבראה לפיצויים, 2 segments בשנה 3, recreation_pending=false."
  },
  personal_details: { first_name: "מוחמד", last_name: "עבד", id_number: "987654321", birth_year: 1982 },
  defendant_details: { name: "חברת ניקיון בע\"מ", id_number: "514222222", address: "חיפה" },
  employment_periods: [
    { id: "ep1", start: "2021-01-01", end: "2023-12-31" }
  ],
  work_patterns: [
    {
      id: "wp1",
      start: "2021-01-01",
      end: "2023-12-31",
      work_days: [0, 1, 2, 3, 4],
      default_shifts: [{ start_time: "07:00:00", end_time: "15:00:00" }],
      default_breaks: [{ start_time: "11:00:00", end_time: "11:30:00" }]
    }
  ],
  salary_tiers: [
    {
      id: "st1",
      start: "2021-01-01",
      end: "2023-12-31",
      amount: "10000",
      type: "monthly",
      net_or_gross: "gross"
    }
  ],
  rest_day: "saturday",
  district: "haifa",
  industry: "cleaning",
  filing_date: "2025-01-01",
  termination_reason: "fired",
  seniority_input: { method: "prior_plus_pattern", prior_months: 96 },
  right_toggles: {},
  deductions_input: { overtime: "0", holidays: "0", severance: "5000" },
  right_specific_inputs: {}
};

const EXAMPLE_GENERAL_RECREATION = {
  case_metadata: {
    case_name: "בדיקה: כללי — הבראה + התיישנות",
    notes: "עובד כללי, 6 שנים (2019–2024), ותק ענפי 8 שנים. בודק: 6 שנות הבראה, segments בשנה 5 (2023), התיישנות (כל השנים בחלון)."
  },
  personal_details: { first_name: "אחמד", last_name: "יוסף", id_number: "111222333", birth_year: 1985 },
  defendant_details: { name: "קבלן כללי בע\"מ", id_number: "514333333", address: "תל אביב" },
  employment_periods: [
    { id: "ep1", start: "2019-01-01", end: "2024-12-31" }
  ],
  work_patterns: [
    {
      id: "wp1",
      start: "2019-01-01",
      end: "2024-12-31",
      work_days: [0, 1, 2, 3, 4],
      default_shifts: [{ start_time: "08:00:00", end_time: "16:00:00" }],
      default_breaks: [{ start_time: "12:00:00", end_time: "12:30:00" }]
    }
  ],
  salary_tiers: [
    {
      id: "st1",
      start: "2019-01-01",
      end: "2024-12-31",
      amount: "50",
      type: "hourly",
      net_or_gross: "gross"
    }
  ],
  rest_day: "saturday",
  district: "tel_aviv",
  industry: "general",
  filing_date: "2025-06-01",
  termination_reason: "fired",
  seniority_input: { method: "prior_plus_pattern", prior_months: 96 },
  right_toggles: {},
  deductions_input: { overtime: "0", holidays: "0", severance: "0" },
  right_specific_inputs: {}
};

const EXAMPLE_GENERAL_VACATION = {
  case_metadata: {
    case_name: "בדיקה: כללי — חופשה שנתית + התיישנות",
    notes: "עובד כללי, 3 שנים (2021–2023), prior=0, שכר 10,000₪/חודש, 5 ימים. filing 01.01.2026 → חלון חופשה מ-2023. שנות 2021+2022 נחתכות, רק 2023 בת-תביעה."
  },
  personal_details: { first_name: "חסן", last_name: "עבדאללה", id_number: "444555666", birth_year: 1990 },
  defendant_details: { name: "חברת כללי בע\"מ", id_number: "514444444", address: "תל אביב" },
  employment_periods: [
    { id: "ep1", start: "2021-01-01", end: "2023-12-31" }
  ],
  work_patterns: [
    {
      id: "wp1",
      start: "2021-01-01",
      end: "2023-12-31",
      work_days: [0, 1, 2, 3, 4],
      default_shifts: [{ start_time: "08:00:00", end_time: "16:00:00" }],
      default_breaks: [{ start_time: "12:00:00", end_time: "12:30:00" }]
    }
  ],
  salary_tiers: [
    {
      id: "st1",
      start: "2021-01-01",
      end: "2023-12-31",
      amount: "10000",
      type: "monthly",
      net_or_gross: "gross"
    }
  ],
  rest_day: "saturday",
  district: "tel_aviv",
  industry: "general",
  filing_date: "2026-01-01",
  termination_reason: "fired",
  seniority_input: { method: "prior_plus_pattern", prior_months: 0 },
  right_toggles: {},
  deductions_input: { overtime: "0", holidays: "0", severance: "0" },
  right_specific_inputs: {}
};

const EXAMPLE_CONSTRUCTION_VACATION = {
  case_metadata: {
    case_name: "בדיקה: בנייה — חופשה, שבוע מעורב, גיל 55",
    notes: "עובד בנייה, 10 שנים (2015–2024), prior=24m (2y ותק ענפי), birth_year=1969 (גיל 55 ב-2024). דפוס: 6 ימים עד 30.06.2020, 5 ימים מ-01.07.2020. שנת 2020 מעורבת (50/50). שנת 2024 — גיל 55+ ו-seniority 12 → 24 ימים."
  },
  personal_details: { first_name: "מחמוד", last_name: "אחמד", id_number: "777888999", birth_year: 1969 },
  defendant_details: { name: "חברת בנייה בע\"מ", id_number: "514555555", address: "חיפה" },
  employment_periods: [
    { id: "ep1", start: "2015-01-01", end: "2024-12-31" }
  ],
  work_patterns: [
    {
      id: "wp1",
      start: "2015-01-01",
      end: "2020-06-30",
      work_days: [0, 1, 2, 3, 4, 5],
      default_shifts: [{ start_time: "06:00:00", end_time: "14:00:00" }],
      default_breaks: [{ start_time: "10:00:00", end_time: "10:30:00" }]
    },
    {
      id: "wp2",
      start: "2020-07-01",
      end: "2024-12-31",
      work_days: [0, 1, 2, 3, 4],
      default_shifts: [{ start_time: "07:00:00", end_time: "15:00:00" }],
      default_breaks: [{ start_time: "11:00:00", end_time: "11:30:00" }]
    }
  ],
  salary_tiers: [
    {
      id: "st1",
      start: "2015-01-01",
      end: "2024-12-31",
      amount: "45",
      type: "hourly",
      net_or_gross: "gross"
    }
  ],
  rest_day: "saturday",
  district: "haifa",
  industry: "construction",
  filing_date: "2025-06-01",
  termination_reason: "fired",
  seniority_input: { method: "prior_plus_pattern", prior_months: 24 },
  right_toggles: {},
  deductions_input: { overtime: "0", holidays: "0", severance: "0" },
  right_specific_inputs: {}
};

const EXAMPLE_CONSTRUCTION_LODGING_WEEKLY = {
  case_metadata: {
    case_name: "בניין — לינה שבועית 4 לילות",
    notes: "עובד א–ה, לן באתר 4 לילות בכל שבוע (יוצא ראשון, חוזר חמישי). צפוי: 2 ימי נסיעה לשבוע, אש\"ל ~52×4×143.5=29,848 ₪"
  },
  personal_details: { first_name: "יוסף", last_name: "חמדאן", id_number: "123456789", birth_year: 1985 },
  defendant_details: { name: "חברת בנייה בע\"מ", id_number: "514000001", address: "תל אביב" },
  employment_periods: [
    { id: "ep1", start: "2023-01-01", end: "2023-12-31" }
  ],
  work_patterns: [
    {
      id: "wp1",
      start: "2023-01-01",
      end: "2023-12-31",
      work_days: [0, 1, 2, 3, 4],
      default_shifts: [{ start_time: "07:00:00", end_time: "15:00:00" }],
      default_breaks: [{ start_time: "11:00:00", end_time: "11:30:00" }]
    }
  ],
  salary_tiers: [
    { id: "st1", start: "2023-01-01", end: "2023-12-31", amount: "50", type: "hourly", net_or_gross: "gross" }
  ],
  rest_day: "saturday",
  district: "tel_aviv",
  industry: "construction",
  filing_date: "2025-01-01",
  termination_reason: "fired",
  seniority_input: { method: "prior_plus_pattern", prior_months: 0 },
  right_toggles: { meal_allowance: { enabled: true }, travel: { enabled: true } },
  deductions_input: { overtime: "0", holidays: "0", severance: "0", meal_allowance: "0" },
  travel_distance_km: 0,
  lodging_input: {
    periods: [
      {
        id: "lp1",
        start: "2023-01-01",
        end: "2023-12-31",
        snap_to: null,
        snap_ref_id: null,
        pattern_type: "weekly",
        visit_groups: [
          { id: "vg1", nights_per_visit: 4, count: 1 }
        ]
      }
    ]
  },
  right_specific_inputs: {}
};

const EXAMPLE_CONSTRUCTION_LODGING_CYCLIC = {
  case_metadata: {
    case_name: "בניין — מחזור שבועיים עבודה + שבועיים בית",
    notes: "מחזור 4 שבועות: שבועיים עובד (10 לילות/מחזור), שבועיים בבית. צפוי: 2 ימי נסיעה לכל מחזור (2 שבועות), ~26 שבועות עבודה בשנה. אש\"ל: ~26×5×143.5 = 18,655 ₪"
  },
  personal_details: { first_name: "מוחמד", last_name: "אבו-סלאמה", id_number: "987654321", birth_year: 1980 },
  defendant_details: { name: "קבלן בנייה בע\"מ", id_number: "514000002", address: "חיפה" },
  employment_periods: [
    { id: "ep1", start: "2023-01-01", end: "2023-12-31" }
  ],
  work_patterns: [
    {
      id: "wp1",
      start: "2023-01-01",
      end: "2023-12-31",
      pattern_type: "cyclic",
      work_days: [0, 1, 2, 3, 4],
      default_shifts: [{ start_time: "07:00:00", end_time: "15:00:00" }],
      default_breaks: [],
      level_b: {
        cycle_length: 4,
        cycle: [
          { work_days: [0, 1, 2, 3, 4], per_day: {}, repeats: 1 },
          { work_days: [0, 1, 2, 3, 4], per_day: {}, repeats: 1 },
          { work_days: [], per_day: {}, repeats: 1 },
          { work_days: [], per_day: {}, repeats: 1 }
        ]
      }
    }
  ],
  salary_tiers: [
    { id: "st1", start: "2023-01-01", end: "2023-12-31", amount: "55", type: "hourly", net_or_gross: "gross" }
  ],
  rest_day: "saturday",
  district: "haifa",
  industry: "construction",
  filing_date: "2025-01-01",
  termination_reason: "fired",
  seniority_input: { method: "prior_plus_pattern", prior_months: 0 },
  right_toggles: { meal_allowance: { enabled: true }, travel: { enabled: true } },
  deductions_input: { overtime: "0", holidays: "0", severance: "0", meal_allowance: "0" },
  travel_distance_km: 0,
  lodging_input: {
    periods: [
      {
        id: "lp1",
        start: "2023-01-01",
        end: "2023-12-31",
        snap_to: null,
        snap_ref_id: null,
        pattern_type: "weekly",
        cycle_weeks: 2,
        visit_groups: [
          { id: "vg1", nights_per_visit: 10, count: 1 }
        ]
      }
    ]
  },
  right_specific_inputs: {}
};

// Format months as "X שנים ו-Y חודשים"
const formatMonthsDisplay = (totalMonths: number): string => {
  if (totalMonths === 0) return '0 חודשים';

  const years = Math.floor(totalMonths / 12);
  const months = totalMonths % 12;

  if (years === 0) {
    return months === 1 ? 'חודש' : `${months} חודשים`;
  }

  const yearsStr = years === 1 ? 'שנה' : `${years} שנים`;

  if (months === 0) {
    return yearsStr;
  }

  const monthsStr = months === 1 ? 'חודש' : `${months} חודשים`;
  return `${yearsStr} ו-${monthsStr}`;
};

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
      if (result.needs_recalculation && result.cache) {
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

  // Global keyboard shortcuts - prevent browser defaults
  useEffect(() => {
    const handleGlobalKeyDown = (e: KeyboardEvent) => {
      // Ctrl+S - Save
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        e.stopPropagation();
        if (caseId) {
          save(formData);
        }
        return false;
      }
      // Ctrl+Z - Undo
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        e.stopPropagation();
        undo();
        return false;
      }
      // Ctrl+Shift+Z or Ctrl+Y - Redo
      if ((e.ctrlKey || e.metaKey) && ((e.shiftKey && e.key.toLowerCase() === 'z') || e.key.toLowerCase() === 'y')) {
        e.preventDefault();
        e.stopPropagation();
        redo();
        return false;
      }
    };

    // Use capture phase to intercept before browser
    document.addEventListener('keydown', handleGlobalKeyDown, true);
    return () => document.removeEventListener('keydown', handleGlobalKeyDown, true);
  }, [caseId, formData, save, undo, redo]);

  // Helper: toggle period selection for SNAP
  const toggleSnapSelection = (id: string, periodIndex: number) => {
    setSnapSelections((prev) => {
      const current = prev[id] || [];
      const exists = current.includes(periodIndex);
      return {
        ...prev,
        [id]: exists
          ? current.filter((i) => i !== periodIndex)
          : [...current, periodIndex],
      };
    });
  };

  // Helper: compute min start, max end from multiple periods
  const computeSnapRange = (periodIndices: number[]): { start: string; end: string } | null => {
    if (periodIndices.length === 0) return null;
    const periods = periodIndices
      .map((i) => formData.employment_periods[i])
      .filter((p) => p && p.start && p.end);
    if (periods.length === 0) return null;

    const starts = periods.map((p) => p.start).sort();
    const ends = periods.map((p) => p.end).sort();
    return {
      start: starts[0],
      end: ends[ends.length - 1],
    };
  };

  // Update nested fields
  const updateField = useCallback(<K extends keyof SSOTInput>(
    key: K,
    value: SSOTInput[K]
  ) => {
    setFormData((prev) => ({ ...prev, [key]: value }));
    markDirty();
  }, [markDirty]);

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
  }, [markDirty]);

  // Employment periods handlers
  const addEmploymentPeriod = () => {
    const newPeriod: EmploymentPeriod = {
      id: generateId(),
      start: '',
      end: '',
    };
    updateField('employment_periods', [...formData.employment_periods, newPeriod]);
  };

  const updateEmploymentPeriod = (index: number, field: keyof EmploymentPeriod, value: string) => {
    const updated = [...formData.employment_periods];
    updated[index] = { ...updated[index], [field]: value };
    updateField('employment_periods', updated);
  };

  const removeEmploymentPeriod = (index: number) => {
    const updated = formData.employment_periods.filter((_, i) => i !== index);
    updateField('employment_periods', updated);
  };

  // Lodging period handlers
  const addLodgingPeriod = () => {
    const newPeriod: LodgingPeriod = {
      id: generateId(),
      start: null,
      end: null,
      snap_to: null,
      snap_ref_id: null,
      pattern_type: 'weekly',
      cycle_weeks: 1,
      visit_groups: [{ id: generateId(), nights_per_visit: 4, count: 1 }],
    };
    const currentPeriods = formData.lodging_input?.periods || [];
    updateField('lodging_input', { periods: [...currentPeriods, newPeriod] });
  };

  const updateLodgingPeriod = (index: number, field: keyof LodgingPeriod, value: unknown) => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const updated = [...currentPeriods];
    updated[index] = { ...updated[index], [field]: value };
    updateField('lodging_input', { periods: updated });
  };

  const removeLodgingPeriod = (index: number) => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const updated = currentPeriods.filter((_, i) => i !== index);
    updateField('lodging_input', updated.length > 0 ? { periods: updated } : null);
  };

  const snapLodgingPeriod = (index: number, snapTo: 'employment_period' | 'work_pattern', refId: string, start: string, end: string) => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const updated = [...currentPeriods];
    updated[index] = {
      ...updated[index],
      snap_to: snapTo,
      snap_ref_id: refId,
      start,
      end,
    };
    updateField('lodging_input', { periods: updated });
  };

  // Visit group handlers
  const addVisitGroup = (periodIndex: number) => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const period = currentPeriods[periodIndex];
    if (!period) return;

    const newGroup: VisitGroup = {
      id: generateId(),
      nights_per_visit: 1,
      count: 1,
    };
    const updated = [...currentPeriods];
    updated[periodIndex] = {
      ...period,
      visit_groups: [...period.visit_groups, newGroup],
    };
    updateField('lodging_input', { periods: updated });
  };

  const updateVisitGroup = (periodIndex: number, groupIndex: number, field: keyof VisitGroup, value: unknown) => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const period = currentPeriods[periodIndex];
    if (!period) return;

    const workDaysPerUnit = getWorkDaysPerUnit(period, period.pattern_type as LodgingPatternType);

    // Compute other groups' contributions (excluding current group)
    const otherGroupsNights = period.visit_groups
      .filter((_, i) => i !== groupIndex)
      .reduce((sum, vg) => sum + vg.nights_per_visit * vg.count, 0);
    const otherGroupsVisits = period.visit_groups
      .filter((_, i) => i !== groupIndex)
      .reduce((sum, vg) => sum + vg.count, 0);

    const currentGroup = period.visit_groups[groupIndex];
    let finalValue = value as number;

    if (field === 'nights_per_visit') {
      // Validation: total_nights + total_visits <= work_days_per_unit
      // nights_max = work_days_per_unit - total_visits - nights_of_other_groups
      const currentCount = currentGroup.count;
      const totalVisitsWithThis = otherGroupsVisits + currentCount;
      // newNights * currentCount + otherGroupsNights + totalVisitsWithThis <= workDaysPerUnit
      // newNights * currentCount <= workDaysPerUnit - totalVisitsWithThis - otherGroupsNights
      const maxNightsTotal = workDaysPerUnit - totalVisitsWithThis - otherGroupsNights;
      const maxNightsPerVisit = currentCount > 0 ? Math.floor(maxNightsTotal / currentCount) : 0;
      const clampedMax = Math.max(1, maxNightsPerVisit);

      if (finalValue > clampedMax) {
        finalValue = clampedMax;
        message.warning(`מספר הלילות צומצם ל-${clampedMax} — לא ניתן ללון יותר ממספר ימי העבודה בניכוי יום נסיעה לכל ביקור`, 4);
      }
    } else if (field === 'count') {
      // Validation: total_nights + total_visits <= work_days_per_unit
      // count_max such that: nights_per_visit * count + otherGroupsNights + otherGroupsVisits + count <= workDaysPerUnit
      // count * (nights_per_visit + 1) <= workDaysPerUnit - otherGroupsNights - otherGroupsVisits
      const nightsPerVisit = currentGroup.nights_per_visit;
      const available = workDaysPerUnit - otherGroupsNights - otherGroupsVisits;
      const maxCount = nightsPerVisit + 1 > 0 ? Math.floor(available / (nightsPerVisit + 1)) : 0;
      const clampedMax = Math.max(1, maxCount);

      if (finalValue > clampedMax) {
        finalValue = clampedMax;
        message.warning(`מספר הביקורים צומצם ל-${clampedMax} — לא ניתן ללון יותר ממספר ימי העבודה בניכוי יום נסיעה לכל ביקור`, 4);
      }
    }

    const updatedGroups = [...period.visit_groups];
    updatedGroups[groupIndex] = { ...updatedGroups[groupIndex], [field]: finalValue };
    const updated = [...currentPeriods];
    updated[periodIndex] = { ...period, visit_groups: updatedGroups };
    updateField('lodging_input', { periods: updated });
  };

  const removeVisitGroup = (periodIndex: number, groupIndex: number) => {
    const currentPeriods = formData.lodging_input?.periods || [];
    const period = currentPeriods[periodIndex];
    if (!period) return;

    const updatedGroups = period.visit_groups.filter((_, i) => i !== groupIndex);
    const updated = [...currentPeriods];
    updated[periodIndex] = { ...period, visit_groups: updatedGroups };
    updateField('lodging_input', { periods: updated });
  };

  // Helper to compute totals from visit groups
  const computeLodgingTotals = (groups: VisitGroup[]) => {
    const totalNights = groups.reduce((sum, vg) => sum + vg.nights_per_visit * vg.count, 0);
    const totalVisits = groups.reduce((sum, vg) => sum + vg.count, 0);
    return { totalNights, totalVisits };
  };

  // Helper to compute work_days_per_unit for lodging validation
  // Returns the minimum work days from overlapping work patterns
  // When cycle_weeks > 1, multiplies by cycle_weeks to get days per cycle
  const getWorkDaysPerUnit = (period: LodgingPeriod, patternType: LodgingPatternType): number => {
    if (patternType === 'none') return 0;

    const periodStart = period.start ? new Date(period.start) : null;
    const periodEnd = period.end ? new Date(period.end) : null;
    const cw = period.cycle_weeks ?? 1;

    // Find overlapping work patterns
    const overlappingPatterns = formData.work_patterns.filter(wp => {
      if (!wp.start || !wp.end || !periodStart || !periodEnd) return true; // If dates missing, assume overlap
      const wpStart = new Date(wp.start);
      const wpEnd = new Date(wp.end);
      return wpStart <= periodEnd && wpEnd >= periodStart;
    });

    if (overlappingPatterns.length === 0) {
      // No work patterns, assume 5 days/week default
      return patternType === 'weekly' ? 5 * cw : Math.floor(5 * 4.33);
    }

    // Get minimum work days from overlapping patterns
    const workDaysPerWeek = overlappingPatterns.map(wp => wp.work_days?.length || 5);
    const minWorkDaysPerWeek = Math.min(...workDaysPerWeek);

    if (patternType === 'weekly') {
      return minWorkDaysPerWeek * cw;
    } else {
      // Monthly: multiply by 4.33 and floor
      return Math.floor(minWorkDaysPerWeek * 4.33);
    }
  };

  // Check if a lodging period overlaps with any cyclic work pattern
  // Returns true if monthly lodging is NOT allowed (because cyclic pattern exists)
  const lodgingOverlapsCyclicPattern = (period: LodgingPeriod): boolean => {
    const periodStart = period.start ? new Date(period.start) : null;
    const periodEnd = period.end ? new Date(period.end) : null;

    return formData.work_patterns.some(wp => {
      // Check if work pattern is cyclic
      if (wp.pattern_type !== 'cyclic') return false;

      // Check date overlap
      if (!periodStart || !periodEnd) return true; // If dates missing, assume overlap to be safe
      if (!wp.start || !wp.end) return true;

      const wpStart = new Date(wp.start);
      const wpEnd = new Date(wp.end);
      return wpStart <= periodEnd && wpEnd >= periodStart;
    });
  };

  // Default Level C data
  const createDefaultLevelC = (): PatternLevelC => ({
    day_types: [
      { type_id: 'regular', count: 5, count_period: 'weekly', hours: 9, break_minutes: 0 },
      { type_id: 'eve_of_rest', count: 0, count_period: 'weekly', hours: 6, break_minutes: 0 },
      { type_id: 'rest_day', count: 0, count_period: 'weekly', hours: 0, break_minutes: 0 },
      { type_id: 'night', count: 0, count_period: 'weekly', hours: 0, break_minutes: 0 },
    ],
    night_placement: 'average',
  });

  // Work patterns handlers
  // The first pattern/tier defaults to the whole employment span (first start → last end)
  const getDefaultSpan = (existingCount: number): { start: string; end: string } => {
    const periods = formData.employment_periods.filter(p => p.start && p.end);
    if (existingCount > 0 || periods.length === 0) return { start: '', end: '' };
    return {
      start: periods.map(p => p.start).sort()[0],
      end: periods.map(p => p.end).sort().slice(-1)[0],
    };
  };

  const addWorkPattern = () => {
    const newPattern: WorkPattern = {
      id: generateId(),
      ...getDefaultSpan(formData.work_patterns.length),
      pattern_type: 'statistical', // Default to statistical (Level C)
      work_days: [0, 1, 2, 3, 4], // Default: Sunday-Thursday
      default_shifts: [{ start_time: '08:00:00', end_time: '17:00:00' }],
      default_breaks: [],  // No phantom breaks - user configures via per_day/level_c
      level_c: createDefaultLevelC(),
    };
    updateField('work_patterns', [...formData.work_patterns, newPattern]);
  };

  const updateWorkPattern = (index: number, field: keyof WorkPattern, value: unknown) => {
    const updated = [...formData.work_patterns];
    updated[index] = { ...updated[index], [field]: value };
    updateField('work_patterns', updated);
  };

  const removeWorkPattern = (index: number) => {
    const updated = formData.work_patterns.filter((_, i) => i !== index);
    updateField('work_patterns', updated);
  };

  // Level C handlers
  const updateDayType = (
    patternIndex: number,
    dayTypeIndex: number,
    field: keyof DayTypeInput,
    value: number | CountPeriod | string
  ) => {
    const updated = [...formData.work_patterns];
    const pattern = updated[patternIndex];
    if (!pattern.level_c) return;
    const dayTypes = [...pattern.level_c.day_types];
    dayTypes[dayTypeIndex] = { ...dayTypes[dayTypeIndex], [field]: value };
    updated[patternIndex] = {
      ...pattern,
      level_c: { ...pattern.level_c, day_types: dayTypes },
    };
    updateField('work_patterns', updated);
  };

  const updateNightPlacement = (patternIndex: number, placement: NightPlacement) => {
    const updated = [...formData.work_patterns];
    const pattern = updated[patternIndex];
    if (!pattern.level_c) return;
    updated[patternIndex] = {
      ...pattern,
      level_c: { ...pattern.level_c, night_placement: placement },
    };
    updateField('work_patterns', updated);
  };

  const updateLevelCInputMode = (patternIndex: number, mode: ShiftInputMode) => {
    const updated = [...formData.work_patterns];
    const pattern = updated[patternIndex];
    if (!pattern.level_c) return;
    updated[patternIndex] = {
      ...pattern,
      level_c: { ...pattern.level_c, input_mode: mode },
    };
    updateField('work_patterns', updated);
  };

  // Create default per_day structure for weekly_simple
  const createDefaultPerDay = (): Record<number, PerDayShifts> => ({
    0: { shifts: [{ start_time: '07:00:00', end_time: '16:00:00', break_minutes: 0 }] },
    1: { shifts: [{ start_time: '07:00:00', end_time: '16:00:00', break_minutes: 0 }] },
    2: { shifts: [{ start_time: '07:00:00', end_time: '16:00:00', break_minutes: 0 }] },
    3: { shifts: [{ start_time: '07:00:00', end_time: '16:00:00', break_minutes: 0 }] },
    4: { shifts: [{ start_time: '07:00:00', end_time: '16:00:00', break_minutes: 0 }] },
  });

  // Create default week for cyclic patterns
  const createDefaultWeek = (): WeekPattern => ({
    work_days: [0, 1, 2, 3, 4],
    per_day: createDefaultPerDay(),
  });

  // Create default level_b structure for cyclic patterns
  const createDefaultLevelB = (): PatternLevelB => ({
    cycle_length: 2,
    cycle: [createDefaultWeek(), createDefaultWeek()],
  });

  // Switch pattern type and initialize appropriate data
  const switchPatternType = (patternIndex: number, newType: PatternType) => {
    const updated = [...formData.work_patterns];
    const pattern = updated[patternIndex];
    updated[patternIndex] = {
      ...pattern,
      pattern_type: newType,
      level_c: newType === 'statistical' && !pattern.level_c ? createDefaultLevelC() : pattern.level_c,
      level_b: newType === 'cyclic' && !pattern.level_b ? createDefaultLevelB() : pattern.level_b,
      per_day: newType === 'weekly_simple' && !pattern.per_day ? createDefaultPerDay() : pattern.per_day,
      work_days: newType === 'weekly_simple' && (!pattern.work_days || pattern.work_days.length === 0) ? [0, 1, 2, 3, 4] : pattern.work_days,
      input_mode: (newType === 'weekly_simple' || newType === 'cyclic') && !pattern.input_mode ? 'time_range' : pattern.input_mode,
    };
    updateField('work_patterns', updated);
  };

  // Update a week in the cyclic pattern
  const updateCycleWeek = (patternIndex: number, weekIndex: number, workDays: number[], perDay: Record<number, PerDayShifts>) => {
    const updated = [...formData.work_patterns];
    const levelB = { ...updated[patternIndex].level_b! };
    const cycle = [...levelB.cycle];
    cycle[weekIndex] = { work_days: workDays, per_day: perDay };
    levelB.cycle = cycle;
    updated[patternIndex] = { ...updated[patternIndex], level_b: levelB };
    updateField('work_patterns', updated);
  };

  // Update week repeats in cyclic pattern
  const updateWeekRepeats = (patternIndex: number, weekIndex: number, value: number) => {
    const updated = [...formData.work_patterns];
    const levelB = { ...updated[patternIndex].level_b! };
    const cycle = [...levelB.cycle];
    cycle[weekIndex] = { ...cycle[weekIndex], repeats: value };
    levelB.cycle = cycle;
    levelB.cycle_length = cycle.reduce((sum, w) => sum + (w.repeats || 1), 0);
    updated[patternIndex] = { ...updated[patternIndex], level_b: levelB };
    updateField('work_patterns', updated);
  };

  // Remove a specific week from cyclic pattern
  const removeCycleWeek = (patternIndex: number, weekIndex: number) => {
    const updated = [...formData.work_patterns];
    const levelB = { ...updated[patternIndex].level_b! };
    if (levelB.cycle.length <= 2) return;  // minimum 2 weeks
    const cycle = levelB.cycle.filter((_, i) => i !== weekIndex);
    levelB.cycle = cycle;
    levelB.cycle_length = cycle.reduce((sum, w) => sum + (w.repeats || 1), 0);
    updated[patternIndex] = { ...updated[patternIndex], level_b: levelB };
    updateField('work_patterns', updated);
  };

  // Copy a week from cyclic pattern to clipboard
  const copyWeek = (patternIndex: number, weekIndex: number) => {
    const week = formData.work_patterns[patternIndex].level_b!.cycle[weekIndex];
    setCopiedWeek({
      workDays: [...(week.work_days || [])],
      perDay: JSON.parse(JSON.stringify(week.per_day || {})),
    });
  };

  // Paste week from clipboard to cyclic pattern
  const pasteWeek = (patternIndex: number, weekIndex: number) => {
    if (!copiedWeek) return;
    const updated = [...formData.work_patterns];
    const levelB = { ...updated[patternIndex].level_b! };
    const cycle = [...levelB.cycle];
    cycle[weekIndex] = {
      ...cycle[weekIndex],
      work_days: [...copiedWeek.workDays],
      per_day: JSON.parse(JSON.stringify(copiedWeek.perDay)),
    };
    levelB.cycle = cycle;
    updated[patternIndex] = { ...updated[patternIndex], level_b: levelB };
    updateField('work_patterns', updated);
  };

  // Add a new week to cyclic pattern
  const addCycleWeek = (patternIndex: number) => {
    const updated = [...formData.work_patterns];
    const levelB = { ...updated[patternIndex].level_b! };
    levelB.cycle = [...levelB.cycle, createDefaultWeek()];
    levelB.cycle_length = levelB.cycle.reduce((sum, w) => sum + (w.repeats || 1), 0);
    updated[patternIndex] = { ...updated[patternIndex], level_b: levelB };
    updateField('work_patterns', updated);
  };

  // SNAP work pattern to multiple periods (uses min start, max end)
  const snapWorkPatternToMultiple = (patternIndex: number, periodIndices: number[]) => {
    const range = computeSnapRange(periodIndices);
    if (!range) return;
    const updated = [...formData.work_patterns];
    updated[patternIndex] = {
      ...updated[patternIndex],
      start: range.start,
      end: range.end,
    };
    updateField('work_patterns', updated);
    // Clear selection after snap
    setSnapSelections((prev) => {
      const newSel = { ...prev };
      delete newSel[formData.work_patterns[patternIndex].id];
      return newSel;
    });
    message.success(`דפוס עבודה ${patternIndex + 1} הותאם ל-${periodIndices.length} תקופות`);
  };

  // SNAP salary tier to multiple periods
  const snapSalaryTierToMultiple = (tierIndex: number, periodIndices: number[]) => {
    const range = computeSnapRange(periodIndices);
    if (!range) return;
    const updated = [...formData.salary_tiers];
    updated[tierIndex] = {
      ...updated[tierIndex],
      start: range.start,
      end: range.end,
    };
    updateField('salary_tiers', updated);
    // Clear selection after snap
    setSnapSelections((prev) => {
      const newSel = { ...prev };
      delete newSel[formData.salary_tiers[tierIndex].id];
      return newSel;
    });
    message.success(`מדרגת שכר ${tierIndex + 1} הותאמה ל-${periodIndices.length} תקופות`);
  };

  // SNAP to all employment periods
  const snapWorkPatternToAll = (patternIndex: number) => {
    const allIndices = formData.employment_periods.map((_, i) => i);
    snapWorkPatternToMultiple(patternIndex, allIndices);
  };

  const snapSalaryTierToAll = (tierIndex: number) => {
    const allIndices = formData.employment_periods.map((_, i) => i);
    snapSalaryTierToMultiple(tierIndex, allIndices);
  };

  // Render SNAP popover content for multi-select
  const renderSnapContent = (
    id: string,
    onSnapSelected: (indices: number[]) => void,
    onSnapAll: () => void
  ) => {
    const selected = snapSelections[id] || [];
    if (formData.employment_periods.length === 0) {
      return <div style={{ padding: 8, color: 'var(--c-text-2)' }}>אין תקופות העסקה</div>;
    }
    return (
      <div style={{ minWidth: 260 }}>
        {formData.employment_periods.map((period, index) => (
          <div key={index} style={{ padding: '4px 0' }}>
            <Checkbox
              checked={selected.includes(index)}
              onChange={() => toggleSnapSelection(id, index)}
            >
              תקופה {index + 1}: {period.start ? dayjs(period.start).format('DD.MM.YYYY') : '?'} - {period.end ? dayjs(period.end).format('DD.MM.YYYY') : '?'}
            </Checkbox>
          </div>
        ))}
        <Divider style={{ margin: '8px 0' }} />
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <Button
            size="small"
            type="primary"
            disabled={selected.length === 0}
            onClick={() => onSnapSelected(selected)}
            block
          >
            התאם לנבחרות ({selected.length})
          </Button>
          <Button
            size="small"
            onClick={onSnapAll}
            block
          >
            התאם לכולן
          </Button>
        </div>
      </div>
    );
  };

  // Salary tiers handlers
  const addSalaryTier = () => {
    const newTier: SalaryTier = {
      id: generateId(),
      ...getDefaultSpan(formData.salary_tiers.length),
      amount: '0',
      type: 'hourly',
      net_or_gross: 'gross',
    };
    updateField('salary_tiers', [...formData.salary_tiers, newTier]);
  };

  const updateSalaryTier = (index: number, field: keyof SalaryTier, value: string) => {
    const updated = [...formData.salary_tiers];
    updated[index] = { ...updated[index], [field]: value };
    updateField('salary_tiers', updated);
  };

  const removeSalaryTier = (index: number) => {
    const updated = formData.salary_tiers.filter((_, i) => i !== index);
    updateField('salary_tiers', updated);
  };

  // Training fund tiers handlers
  const addTrainingFundTier = () => {
    updateField('training_fund_tiers', [
      ...(formData.training_fund_tiers || []),
      { seniority_type: 'industry' as const, from_months: 0, to_months: null, employer_rate: '0.075' }
    ]);
  };

  const updateTrainingFundTier = (index: number, field: keyof import('./types').TrainingFundTier, value: string | number | null) => {
    const updated = [...(formData.training_fund_tiers || [])];
    updated[index] = { ...updated[index], [field]: value };
    updateField('training_fund_tiers', updated);
  };

  const removeTrainingFundTier = (index: number) => {
    updateField('training_fund_tiers', (formData.training_fund_tiers || []).filter((_, i) => i !== index));
  };

  // Training fund tier validation
  const getTrainingFundTierErrors = (): string[] => {
    const tiers = formData.training_fund_tiers || [];
    const errors: string[] = [];

    // Check for multiple infinity tiers per seniority type
    const infinityByType: Record<string, number> = {};
    tiers.forEach((tier, idx) => {
      if (tier.to_months === null) {
        const key = tier.seniority_type;
        if (infinityByType[key] !== undefined) {
          errors.push(`לא ניתן להגדיר שתי מדרגות "עד אינסוף" לאותו סוג ותק (שורות ${infinityByType[key] + 1} ו-${idx + 1})`);
        } else {
          infinityByType[key] = idx;
        }
      }
    });

    // Check for from >= to (only if to_months is not null)
    tiers.forEach((tier, idx) => {
      if (tier.to_months !== null && tier.from_months >= tier.to_months) {
        errors.push(`שורה ${idx + 1}: "מ-ותק" חייב להיות קטן מ"עד ותק"`);
      }
    });

    // Check for overlapping ranges within same seniority type
    const tiersByType: Record<string, Array<{ idx: number; from: number; to: number | null }>> = {};
    tiers.forEach((tier, idx) => {
      const key = tier.seniority_type;
      if (!tiersByType[key]) tiersByType[key] = [];
      tiersByType[key].push({ idx, from: tier.from_months, to: tier.to_months });
    });

    Object.entries(tiersByType).forEach(([_type, typeTiers]) => {
      for (let i = 0; i < typeTiers.length; i++) {
        for (let j = i + 1; j < typeTiers.length; j++) {
          const a = typeTiers[i];
          const b = typeTiers[j];
          const aTo = a.to === null ? Infinity : a.to;
          const bTo = b.to === null ? Infinity : b.to;
          // Check if ranges overlap
          if (a.from < bTo && b.from < aTo) {
            errors.push(`חפיפה בין שורה ${a.idx + 1} לשורה ${b.idx + 1}`);
          }
        }
      }
    });

    return errors;
  };

  // Deductions handlers
  const updateDeduction = (rightId: string, value: string) => {
    updateField('deductions_input', {
      ...formData.deductions_input,
      [rightId]: value,
    });
  };

  // Used vacation days (optional, right_specific_inputs.vacation)
  const withVacationUsedDays = (data: SSOTInput, next: VacationUsedDaysValue): SSOTInput => ({
    ...data,
    right_specific_inputs: {
      ...data.right_specific_inputs,
      vacation: { ...(data.right_specific_inputs?.vacation || {}), ...next },
    },
  });
  const updateVacationUsedDays = (next: VacationUsedDaysValue) => {
    updateField('right_specific_inputs', withVacationUsedDays(formData, next).right_specific_inputs);
  };

  // Right toggles handlers
  const updateRightToggle = (rightId: string, toggleKey: string, value: boolean) => {
    const currentToggles = formData.right_toggles[rightId] || {};
    updateField('right_toggles', {
      ...formData.right_toggles,
      [rightId]: {
        ...currentToggles,
        [toggleKey]: value,
      },
    });
  };

  // Build pattern_sources for patterns that need translation
  // Returns backend-compatible format (may differ from frontend types)
  const buildPatternSources = () => {
    return formData.work_patterns
      .filter(p => p.pattern_type && p.pattern_type !== 'weekly_simple')
      .map(p => {
        let level_c_data = p.pattern_type === 'statistical' ? p.level_c : undefined;

        // Convert time_range mode to shifts/breaks format for Level C
        if (level_c_data && level_c_data.input_mode === 'time_range') {
          level_c_data = {
            ...level_c_data,
            day_types: level_c_data.day_types.map(dt => {
              if (dt.shift_start && dt.shift_end) {
                const shifts = [{ start_time: dt.shift_start, end_time: dt.shift_end }];
                const breakRange = breakToTimeRange(dt.break_minutes, dt.shift_start, dt.shift_end);
                return {
                  ...dt,
                  hours: 0, // Backend will calculate from shifts
                  shifts,
                  breaks: breakRange ? [breakRange] : undefined,
                };
              }
              return dt;
            }),
          };
        }

        // Convert cyclic pattern to backend format
        const level_b_data = p.pattern_type === 'cyclic' && p.level_b ? {
          cycle_length: p.level_b.cycle.reduce((sum, w) => sum + (w.repeats || 1), 0),
          cycle: p.level_b.cycle.flatMap(week => {
            const reps = week.repeats || 1;
            const convertedPerDay = convertPerDayForBackend(week.per_day, week.work_days);
            const item = {
              id: p.id,
              start: p.start,
              end: p.end,
              work_days: convertedPerDay.work_days,
              default_shifts: [],
              default_breaks: [],
              per_day: convertedPerDay.per_day,
            };
            return Array(reps).fill(item);
          }),
        } : undefined;

        return {
          id: p.id,
          type: p.pattern_type as PatternType,
          start: p.start,
          end: p.end,
          level_c_data,
          level_b_data,
        };
      });
  };

  // Submit handler
  // dataOverride: calculate with this input (used by the results screen); keepResult: don't blank the results while recalculating
  const handleCalculate = async (dataOverride?: SSOTInput, keepResult = false) => {
    const formData_ = dataOverride ?? formData;
    setLoading(true);
    setError(null);
    if (!keepResult) setResult(null);

    try {
      const patternSources = buildPatternSources();

      // Convert per_day for all work patterns before sending
      const convertedWorkPatterns = formData_.work_patterns.map(wp => {
        if (wp.per_day) {
          const converted = convertPerDayForBackend(wp.per_day, wp.work_days || []);
          return {
            ...wp,
            per_day: converted.per_day,
            work_days: converted.work_days,
          };
        }
        return wp;
      });

      const requestBody = {
        ...formData_,
        work_patterns: convertedWorkPatterns,
        pattern_sources: patternSources.length > 0 ? patternSources : undefined,
      };

      const response = await fetch('/calculate', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(requestBody),
      });

      const data = await response.json();

      if (!response.ok) {
        // Handle error response
        const errorDetail = data.detail;
        if (errorDetail && errorDetail.errors) {
          const errorMessages = errorDetail.errors
            .map((e: { message: string }) => e.message)
            .join('\n');
          setError(errorMessages);
        } else {
          setError('שגיאה בחישוב');
        }
      } else {
        setResult(data.ssot);
        message.success('החישוב הושלם בהצלחה');

        // Auto-save with computed results as cache
        if (caseId) {
          await save(formData_, {
            input_hash: '', // Will be computed by backend
            computed_at: new Date().toISOString(),
            ssot: data.ssot,
          });
        }
      }
    } catch (err) {
      setError(`שגיאת תקשורת: ${err instanceof Error ? err.message : 'לא ידוע'}`);
    } finally {
      setLoading(false);
    }
  };

  // JSON tab handlers
  const handleJsonCalculate = async () => {
    setJsonError(null);
    let parsed;
    try {
      parsed = JSON.parse(jsonInput);
    } catch (e) {
      setJsonError(`שגיאת פרסור JSON: ${e instanceof Error ? e.message : 'לא ידוע'}`);
      return;
    }

    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const response = await fetch('/calculate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(parsed),
      });
      const data = await response.json();
      if (!response.ok) {
        const errorDetail = data.detail;
        if (errorDetail?.errors) {
          setError(errorDetail.errors.map((e: { message: string }) => e.message).join('\n'));
        } else {
          setError('שגיאה בחישוב');
        }
      } else {
        setResult(data.ssot);
        message.success('החישוב הושלם בהצלחה');
      }
    } catch (err) {
      setError(`שגיאת תקשורת: ${err instanceof Error ? err.message : 'לא ידוע'}`);
    } finally {
      setLoading(false);
    }
  };

  const loadExample = (example: 'main' | 'rest_window' | 'cleaning_recreation' | 'general_recreation' | 'general_vacation' | 'construction_vacation' | 'construction_lodging_weekly' | 'construction_lodging_cyclic' = 'main') => {
    const examples = {
      main: EXAMPLE_JSON_INPUT,
      rest_window: EXAMPLE_REST_WINDOW,
      cleaning_recreation: EXAMPLE_CLEANING_SEVERANCE_RECREATION,
      general_recreation: EXAMPLE_GENERAL_RECREATION,
      general_vacation: EXAMPLE_GENERAL_VACATION,
      construction_vacation: EXAMPLE_CONSTRUCTION_VACATION,
      construction_lodging_weekly: EXAMPLE_CONSTRUCTION_LODGING_WEEKLY,
      construction_lodging_cyclic: EXAMPLE_CONSTRUCTION_LODGING_CYCLIC,
    };
    setJsonInput(JSON.stringify(examples[example], null, 2));
    setJsonError(null);
  };

  // Load JSON into the form
  const loadJsonToForm = () => {
    if (!jsonInput) {
      setJsonError('אין JSON לטעון');
      return;
    }

    let parsed;
    try {
      parsed = JSON.parse(jsonInput);
    } catch (e) {
      setJsonError(`שגיאת פרסור JSON: ${e instanceof Error ? e.message : 'לא ידוע'}`);
      return;
    }

    // 1. Cancel any pending auto-save
    cancelPendingSave();

    // 2. Reset undo/redo history
    resetHistory();

    // 3. Create new case ID for this loaded data
    createNewCase();

    // 4. Load the parsed JSON into the form
    setFormData(parsed as SSOTInput);
    setResult(null);
    setError(null);
    setJsonError(null);

    // 5. Switch to form tab would be nice but Tabs doesn't expose this easily
    message.success('הנתונים נטענו לטופס בהצלחה');
  };

  const saveJsonToFile = () => {
    if (!jsonInput) return;
    const blob = new Blob([jsonInput], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'claims-wizard-input.json';
    a.click();
    URL.revokeObjectURL(url);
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
        <header className="app-chrome">
          <div className="app-titlebar">
            <span className="app-titlebar-brand">
              <AppLogo size={28} />
              <span>אשף התביעות</span>
            </span>
            {viewMode === 'editor' && (
              <span className="app-titlebar-doc">{caseTitle}</span>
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
                  onClick={() => save(formData)}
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
                <Tooltip title="Ctrl+Shift+Z">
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
                onClick={() => {
                  const root = document.documentElement;
                  root.classList.add('theme-fading');
                  window.setTimeout(() => root.classList.remove('theme-fading'), 350);
                  setColorMode(colorMode === 'dark' ? 'light' : 'dark');
                }}
                aria-label={colorMode === 'dark' ? 'מעבר למצב בהיר' : 'מעבר למצב כהה'}
              >
                {colorMode === 'dark' ? <SunOutlined /> : <MoonOutlined />}
              </button>
            </Tooltip>
            </div>
          </div>
        </header>

        {/* Word-style status bar */}
        <footer className="word-statusbar">
          {viewMode === 'editor' ? (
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
                <span className="status-item status-warn"><ExclamationCircleOutlined /> שגיאה בשמירה (Ctrl+S לנסות שוב)</span>
              )}
            </>
          ) : (
            <span className="status-item">מוכן</span>
          )}
          <span className="status-spacer" />
          <span className="status-item">עברית (ישראל)</span>
        </footer>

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
                  <Row gutter={16}>
                    <Col span={12}>
                      <Form.Item label="שם התיק">
                        <Input
                          value={formData.case_metadata.case_name}
                          onChange={(e) => updateNestedField('case_metadata', 'case_name', e.target.value)}
                          placeholder="לדוגמה: תיק אחמד נגד חברה בע״מ"
                        />
                      </Form.Item>
                    </Col>
                    <Col span={12}>
                      <Form.Item label="הערות">
                        <Input.TextArea
                          value={formData.case_metadata.notes}
                          onChange={(e) => updateNestedField('case_metadata', 'notes', e.target.value)}
                          placeholder="הערות נוספות..."
                          rows={2}
                        />
                      </Form.Item>
                    </Col>
                  </Row>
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
                  <Row gutter={16}>
                    <Col span={6}>
                      <Form.Item label="שנת לידה" required extra="שנה בין 1940 ל-2010">
                        <InputNumber
                          value={formData.personal_details.birth_year || undefined}
                          onChange={(v) => updateNestedField('personal_details', 'birth_year', v || 0)}
                          min={1940}
                          max={2010}
                          style={{ width: '100%' }}
                          placeholder="1980"
                        />
                      </Form.Item>
                    </Col>
                    <Col span={6}>
                      <Form.Item label="שם פרטי">
                        <Input
                          value={formData.personal_details.first_name || ''}
                          onChange={(e) => updateNestedField('personal_details', 'first_name', e.target.value)}
                          placeholder="שם פרטי"
                        />
                      </Form.Item>
                    </Col>
                    <Col span={6}>
                      <Form.Item label="שם משפחה">
                        <Input
                          value={formData.personal_details.last_name || ''}
                          onChange={(e) => updateNestedField('personal_details', 'last_name', e.target.value)}
                          placeholder="שם משפחה"
                        />
                      </Form.Item>
                    </Col>
                    <Col span={6}>
                      <Form.Item label="תעודת זהות">
                        <Input
                          value={formData.personal_details.id_number || ''}
                          onChange={(e) => updateNestedField('personal_details', 'id_number', e.target.value)}
                          placeholder="מספר ת״ז"
                        />
                      </Form.Item>
                    </Col>
                  </Row>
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
                  <Row gutter={16}>
                    <Col span={8}>
                      <Form.Item label="שם הנתבע">
                        <Input
                          value={formData.defendant_details.name || ''}
                          onChange={(e) => updateNestedField('defendant_details', 'name', e.target.value)}
                          placeholder="שם החברה / המעסיק"
                        />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item label="ח.פ. / ע.מ.">
                        <Input
                          value={formData.defendant_details.id_number || ''}
                          onChange={(e) => updateNestedField('defendant_details', 'id_number', e.target.value)}
                          placeholder="מספר חברה"
                        />
                      </Form.Item>
                    </Col>
                    <Col span={8}>
                      <Form.Item label="כתובת">
                        <Input
                          value={formData.defendant_details.address || ''}
                          onChange={(e) => updateNestedField('defendant_details', 'address', e.target.value)}
                          placeholder="כתובת הנתבע"
                        />
                      </Form.Item>
                    </Col>
                  </Row>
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
                  <div>
                    {formData.employment_periods.map((period, index) => (
                      <div key={period.id} className="dynamic-list-item">
                        <Row gutter={16} align="middle">
                          <Col span={10}>
                            <Form.Item label="תאריך התחלה">
                              <DateInput
                                value={period.start}
                                onChange={(v) => updateEmploymentPeriod(index, 'start', v)}
                                style={{ width: '100%' }}
                              />
                            </Form.Item>
                          </Col>
                          <Col span={10}>
                            <Form.Item label="תאריך סיום">
                              <DateInput
                                value={period.end}
                                onChange={(v) => updateEmploymentPeriod(index, 'end', v)}
                                style={{ width: '100%' }}
                              />
                            </Form.Item>
                          </Col>
                          <Col span={4}>
                            <Button
                              type="text"
                              danger
                              icon={<DeleteOutlined />}
                              onClick={() => removeEmploymentPeriod(index)}
                            >
                              מחק
                            </Button>
                          </Col>
                        </Row>
                      </div>
                    ))}
                    <Button type="dashed" onClick={addEmploymentPeriod} icon={<PlusOutlined />} block>
                      הוסף תקופת העסקה
                    </Button>
                  </div>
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
                  <div>
                    {formData.work_patterns.map((pattern, pIndex) => (
                      <Card
                        key={pattern.id}
                        title={`דפוס עבודה ${pIndex + 1}`}
                        extra={
                          <Button
                            type="text"
                            danger
                            icon={<DeleteOutlined />}
                            onClick={() => removeWorkPattern(pIndex)}
                          />
                        }
                        style={{ marginBottom: 16 }}
                      >
                        <Row gutter={16}>
                          <Col span={11}>
                            <Form.Item label="תאריך התחלה">
                              <DateInput
                                value={pattern.start}
                                onChange={(v) => updateWorkPattern(pIndex, 'start', v)}
                                style={{ width: '100%' }}
                              />
                            </Form.Item>
                          </Col>
                          <Col span={11}>
                            <Form.Item label="תאריך סיום">
                              <DateInput
                                value={pattern.end}
                                onChange={(v) => updateWorkPattern(pIndex, 'end', v)}
                                style={{ width: '100%' }}
                              />
                            </Form.Item>
                          </Col>
                          <Col span={2} className="field-aside">
                            <Popover
                              content={renderSnapContent(
                                pattern.id,
                                (indices) => snapWorkPatternToMultiple(pIndex, indices),
                                () => snapWorkPatternToAll(pIndex)
                              )}
                              trigger="click"
                              placement="bottomRight"
                            >
                              <Tooltip title="הצמדה לתקופות העסקה: לחץ כדי להעתיק את תאריכי תקופה אחת או יותר לכאן">
                                <Button
                                  type="default"
                                  size="small"
                                  icon={<PushpinOutlined />}
                                />
                              </Tooltip>
                            </Popover>
                          </Col>
                        </Row>

                        <Form.Item label="סוג דפוס">
                          <PatternTypePicker
                            value={pattern.pattern_type || 'weekly_simple'}
                            onChange={(v) => switchPatternType(pIndex, v)}
                          />
                        </Form.Item>

                        {/* Level C (Statistical) Form */}
                        {pattern.pattern_type === 'statistical' && pattern.level_c && (
                          <>
                            {/* Input mode selector */}
                            <Form.Item label={<HelpLabel text="אופן הזנה" help={fieldHelp.inputMode} />} style={{ marginBottom: 8 }}>
                              <Radio.Group
                                value={pattern.level_c.input_mode || 'duration'}
                                onChange={(e) => updateLevelCInputMode(pIndex, e.target.value as ShiftInputMode)}
                                size="small"
                              >
                                <Radio value="duration">אורך (שעות)</Radio>
                                <Radio value="time_range">טווח (שעה-שעה)</Radio>
                              </Radio.Group>
                            </Form.Item>

                            <Divider>סוגי משמרות</Divider>
                            {pattern.level_c.day_types.map((dayType, dtIndex) => {
                              const labels: Record<string, string> = {
                                regular: 'יום רגיל',
                                eve_of_rest: 'ערב מנוחה',
                                rest_day: 'יום מנוחה',
                                night: 'לילה',
                              };
                              const levelCMode = pattern.level_c?.input_mode || 'duration';
                              return (
                                <Row key={dayType.type_id} gutter={8} align="middle" style={{ marginBottom: 8 }}>
                                  <Col span={3}>
                                    <span style={{ color: 'var(--c-text-2)' }}>{labels[dayType.type_id]}:</span>
                                  </Col>
                                  <Col span={3}>
                                    <InputNumber
                                      value={dayType.count}
                                      onChange={(v) => updateDayType(pIndex, dtIndex, 'count', v || 0)}
                                      min={0}
                                      max={dayType.count_period === 'weekly' ? 7 : 31}
                                      precision={1}
                                      step={0.5}
                                      style={{ width: '100%' }}
                                      addonAfter="ימים"
                                    />
                                  </Col>
                                  <Col span={3}>
                                    <Select
                                      value={dayType.count_period}
                                      onChange={(v) => updateDayType(pIndex, dtIndex, 'count_period', v as CountPeriod)}
                                      style={{ width: '100%' }}
                                      size="small"
                                    >
                                      <Select.Option value="weekly">לשבוע</Select.Option>
                                      <Select.Option value="monthly">לחודש</Select.Option>
                                    </Select>
                                  </Col>
                                  {levelCMode === 'duration' ? (
                                    <Col span={4}>
                                      <InputNumber
                                        value={dayType.hours}
                                        onChange={(v) => updateDayType(pIndex, dtIndex, 'hours', v || 0)}
                                        min={0}
                                        max={dayType.type_id === 'night' ? 12 : 14}
                                        precision={1}
                                        step={0.5}
                                        style={{ width: '100%' }}
                                        addonAfter="שעות"
                                      />
                                    </Col>
                                  ) : (
                                    <>
                                      <Col span={3}>
                                        <TimePicker
                                          value={dayType.shift_start ? dayjs(dayType.shift_start, 'HH:mm:ss') : null}
                                          onChange={(d) => updateDayType(pIndex, dtIndex, 'shift_start', d ? d.format('HH:mm:ss') : '')}
                                          format="HH:mm"
                                          size="small"
                                          style={{ width: '100%' }}
                                          placeholder="התחלה"
                                        />
                                      </Col>
                                      <Col span={1} style={{ textAlign: 'center' }}>-</Col>
                                      <Col span={3}>
                                        <TimePicker
                                          value={dayType.shift_end ? dayjs(dayType.shift_end, 'HH:mm:ss') : null}
                                          onChange={(d) => updateDayType(pIndex, dtIndex, 'shift_end', d ? d.format('HH:mm:ss') : '')}
                                          format="HH:mm"
                                          size="small"
                                          style={{ width: '100%' }}
                                          placeholder="סיום"
                                        />
                                      </Col>
                                    </>
                                  )}
                                  <Col span={5}>
                                    <Tooltip title={BREAK_LAW_NOTE}>
                                    <InputNumber
                                      value={dayType.break_minutes}
                                      onChange={(v) => updateDayType(pIndex, dtIndex, 'break_minutes', v || 0)}
                                      min={0}
                                      max={180}
                                      precision={0}
                                      size="small"
                                      style={{ width: '100%', minWidth: 120 }}
                                      addonBefore="הפ'"
                                      addonAfter="דק'"
                                    />
                                    </Tooltip>
                                  </Col>
                                </Row>
                              );
                            })}

                            {/* Night placement - only show if night count > 0 */}
                            {(pattern.level_c?.day_types.find(dt => dt.type_id === 'night')?.count ?? 0) > 0 && (
                              <Form.Item label={<HelpLabel text="שיבוץ לילות" help={fieldHelp.nightPlacement} />} style={{ marginTop: 16 }}>
                                <Radio.Group
                                  value={pattern.level_c.night_placement}
                                  onChange={(e) => updateNightPlacement(pIndex, e.target.value as NightPlacement)}
                                >
                                  <Radio value="employer_favor">לטובת מעביד</Radio>
                                  <Radio value="employee_favor">לטובת עובד</Radio>
                                  <Radio value="average">ממוצע</Radio>
                                </Radio.Group>
                              </Form.Item>
                            )}
                          </>
                        )}

                        {/* Level A (Weekly Simple) Form - WeekPanel */}
                        {(pattern.pattern_type === 'weekly_simple' || !pattern.pattern_type) && (
                          <WeekPanel
                            workDays={pattern.work_days}
                            perDay={pattern.per_day || {}}
                            restDay={formData.rest_day}
                            inputMode={pattern.input_mode || 'time_range'}
                            onInputModeChange={(mode) => updateWorkPattern(pIndex, 'input_mode', mode)}
                            onChange={(workDays, perDay) => {
                              const updated = [...formData.work_patterns];
                              updated[pIndex] = { ...updated[pIndex], work_days: workDays, per_day: perDay };
                              updateField('work_patterns', updated);
                            }}
                          />
                        )}

                        {/* Level B (Cyclic) Form */}
                        {pattern.pattern_type === 'cyclic' && pattern.level_b && (
                          <>
                            <div className="wp-cycle">
                              {pattern.level_b.cycle.map((week, wIndex) => (
                                <WeekPanel
                                  key={wIndex}
                                  workDays={week.work_days}
                                  perDay={week.per_day}
                                  restDay={formData.rest_day}
                                  inputMode={pattern.input_mode || 'time_range'}
                                  onInputModeChange={(mode) => updateWorkPattern(pIndex, 'input_mode', mode)}
                                  onChange={(wd, pd) => updateCycleWeek(pIndex, wIndex, wd, pd)}
                                  weekIndex={wIndex}
                                  onCopyWeek={() => copyWeek(pIndex, wIndex)}
                                  onPasteWeek={() => pasteWeek(pIndex, wIndex)}
                                  hasCopiedWeek={copiedWeek !== null}
                                  showDayHeader={wIndex === 0}
                                  rowLabel={
                                    <div className="wp-row-title">
                                      <span className="wp-row-name">שבוע {wIndex + 1}</span>
                                      <span className="wp-row-repeats">
                                        <span>חוזר</span>
                                        <InputNumber
                                          value={week.repeats || 1}
                                          onChange={(v) => updateWeekRepeats(pIndex, wIndex, v || 1)}
                                          min={1}
                                          max={20}
                                          size="small"
                                          style={{ width: 52 }}
                                        />
                                        <span>פעמים</span>
                                      </span>
                                      {pattern.level_b!.cycle.length > 2 && (
                                        <Tooltip title="מחק שבוע">
                                          <Button
                                            type="text"
                                            danger
                                            size="small"
                                            icon={<DeleteOutlined />}
                                            onClick={() => removeCycleWeek(pIndex, wIndex)}
                                            aria-label={`מחק שבוע ${wIndex + 1}`}
                                          />
                                        </Tooltip>
                                      )}
                                    </div>
                                  }
                                />
                              ))}
                            </div>

                            <Button
                              type="dashed"
                              size="small"
                              onClick={() => addCycleWeek(pIndex)}
                              disabled={pattern.level_b.cycle.length >= 52}
                              icon={<PlusOutlined />}
                              style={{ marginTop: 12 }}
                            >
                              הוסף שבוע
                            </Button>
                          </>
                        )}
                      </Card>
                    ))}
                    <Button type="dashed" onClick={addWorkPattern} icon={<PlusOutlined />} block>
                      הוסף דפוס עבודה
                    </Button>
                  </div>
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
                  <div>
                    {formData.salary_tiers.map((tier, index) => (
                      <div key={tier.id} className="dynamic-list-item">
                        <Row gutter={16} align="middle">
                          <Col span={3}>
                            <Form.Item
                              label="סכום"
                              validateStatus={getSalaryAmountWarning(tier) ? 'warning' : undefined}
                              help={getSalaryAmountWarning(tier)}
                            >
                              <InputNumber
                                value={parseFloat(tier.amount) || undefined}
                                onChange={(v) => updateSalaryTier(index, 'amount', String(v || 0))}
                                min={0}
                                style={{ width: '100%' }}
                                placeholder="0"
                              />
                            </Form.Item>
                          </Col>
                          <Col span={3}>
                            <Form.Item label={<HelpLabel text="סוג שכר" help={fieldHelp.salaryType} />}>
                              <Select
                                value={tier.type}
                                onChange={(v) => updateSalaryTier(index, 'type', v)}
                                style={{ width: '100%' }}
                              >
                                <Select.Option value="hourly">שעתי</Select.Option>
                                <Select.Option value="daily">יומי</Select.Option>
                                <Select.Option value="monthly">חודשי</Select.Option>
                                <Select.Option value="per_shift">למשמרת</Select.Option>
                              </Select>
                            </Form.Item>
                          </Col>
                          <Col span={3}>
                            <Form.Item label={<HelpLabel text="ברוטו / נטו" help={fieldHelp.netOrGross} />}>
                              <Select
                                value={tier.net_or_gross}
                                onChange={(v) => updateSalaryTier(index, 'net_or_gross', v)}
                                style={{ width: '100%' }}
                              >
                                <Select.Option value="gross">ברוטו</Select.Option>
                                <Select.Option value="net">נטו</Select.Option>
                              </Select>
                            </Form.Item>
                          </Col>
                          <Col span={5}>
                            <Form.Item label="מתאריך">
                              <DateInput
                                value={tier.start}
                                onChange={(v) => updateSalaryTier(index, 'start', v)}
                                style={{ width: '100%' }}
                              />
                            </Form.Item>
                          </Col>
                          <Col span={5}>
                            <Form.Item label="עד תאריך">
                              <DateInput
                                value={tier.end}
                                onChange={(v) => updateSalaryTier(index, 'end', v)}
                                style={{ width: '100%' }}
                              />
                            </Form.Item>
                          </Col>
                          <Col span={3} className="field-aside">
                            <Popover
                              content={renderSnapContent(
                                tier.id,
                                (indices) => snapSalaryTierToMultiple(index, indices),
                                () => snapSalaryTierToAll(index)
                              )}
                              trigger="click"
                              placement="bottomRight"
                            >
                              <Tooltip title="הצמדה לתקופות העסקה: לחץ כדי להעתיק את תאריכי תקופה אחת או יותר לכאן">
                                <Button
                                  type="default"
                                  size="small"
                                  icon={<PushpinOutlined />}
                                />
                              </Tooltip>
                            </Popover>
                          </Col>
                          <Col span={2}>
                            <Button
                              type="text"
                              danger
                              icon={<DeleteOutlined />}
                              onClick={() => removeSalaryTier(index)}
                            />
                          </Col>
                        </Row>
                      </div>
                    ))}
                    <Button type="dashed" onClick={addSalaryTier} icon={<PlusOutlined />} block>
                      הוסף מדרגת שכר
                    </Button>
                    {formData.salary_tiers.some((t) => t.type === 'monthly') && (
                      <div style={{ marginTop: 16 }}>
                        <Space>
                          <Switch
                            checked={formData.right_toggles.holidays?.include_monthly === true}
                            onChange={(checked) => updateRightToggle('holidays', 'include_monthly', checked)}
                          />
                          <HelpLabel text="לתבוע דמי חגים גם על תקופות בשכר חודשי" help={fieldHelp.monthlyHolidays} />
                        </Space>
                      </div>
                    )}
                  </div>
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
                  <>
                    <Row gutter={16}>
                      <Col span={6}>
                        <Form.Item label={<HelpLabel text="יום מנוחה" help={fieldHelp.restDay} />}>
                          <Select
                            value={formData.rest_day}
                            onChange={(v: RestDay) => updateField('rest_day', v)}
                            style={{ width: '100%' }}
                          >
                            <Select.Option value="saturday">שבת</Select.Option>
                            <Select.Option value="friday">שישי</Select.Option>
                            <Select.Option value="sunday">ראשון</Select.Option>
                          </Select>
                        </Form.Item>
                      </Col>
                      <Col span={6}>
                        <Form.Item label={<HelpLabel text="מחוז" help={fieldHelp.district} />}>
                          <Select
                            value={formData.district}
                            onChange={(v: District) => updateField('district', v)}
                            style={{ width: '100%' }}
                          >
                            <Select.Option value="tel_aviv">תל אביב</Select.Option>
                            <Select.Option value="jerusalem">ירושלים</Select.Option>
                            <Select.Option value="haifa">חיפה</Select.Option>
                            <Select.Option value="south">דרום</Select.Option>
                            <Select.Option value="galil">גליל</Select.Option>
                          </Select>
                        </Form.Item>
                      </Col>
                      <Col span={6}>
                        <Form.Item label={<HelpLabel text="ענף" help={fieldHelp.industry} />}>
                          <Select
                            value={formData.industry}
                            onChange={(v) => {
                              updateField('industry', v);
                              // Training fund default: OFF for general, ON for industries with training fund
                              const hasTrainingFund = v !== 'general';
                              updateRightToggle('training_fund', 'enabled', hasTrainingFund);
                            }}
                            style={{ width: '100%' }}
                          >
                            <Select.Option value="general">כללי</Select.Option>
                            <Select.Option value="construction">בנייה</Select.Option>
                            <Select.Option value="cleaning">ניקיון</Select.Option>
                            <Select.Option value="agriculture">חקלאות</Select.Option>
                          </Select>
                        </Form.Item>
                      </Col>
                      <Col span={6}>
                        <Form.Item label={<HelpLabel text="תאריך הגשת תביעה" help={fieldHelp.filingDate} />}>
                          <DateInput
                            value={formData.filing_date || ''}
                            onChange={(v) => updateField('filing_date', v || undefined)}
                            style={{ width: '100%' }}
                          />
                        </Form.Item>
                      </Col>
                    </Row>
                    <Row gutter={16}>
                      <Col span={6}>
                        <Form.Item label={<HelpLabel text="סיבת סיום העסקה" help={fieldHelp.terminationReason} />}>
                          <Select
                            value={formData.termination_reason}
                            onChange={(v: TerminationReason) => updateField('termination_reason', v)}
                            style={{ width: '100%' }}
                            placeholder="בחר סיבה"
                            allowClear
                          >
                            <Select.Option value="fired">פוטר</Select.Option>
                            <Select.Option value="resigned_as_fired">התפטר בדין מפוטר</Select.Option>
                            <Select.Option value="resigned">התפטר</Select.Option>
                          </Select>
                        </Form.Item>
                      </Col>
                    </Row>
                  </>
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
                  <div>
                    <Form.Item label={<HelpLabel text="שיטת חישוב ותק" help={fieldHelp.seniorityMethod} />}>
                      <Radio.Group
                        value={formData.seniority_input.method}
                        onChange={(e) =>
                          updateField('seniority_input', {
                            ...formData.seniority_input,
                            method: e.target.value as SeniorityMethod,
                          })
                        }
                      >
                        <Space direction="vertical">
                          <Radio value="prior_plus_pattern">
                            ותק קודם + חישוב מדפוס העבודה
                          </Radio>
                          <Radio value="total_plus_pattern">
                            סה״כ ותק ענפי + חישוב מדפוס העבודה
                          </Radio>
                          <Radio value="matash_pdf" disabled>חילוץ מקובץ מת״ש (בקרוב)</Radio>
                        </Space>
                      </Radio.Group>
                    </Form.Item>

                    {formData.seniority_input.method === 'prior_plus_pattern' && (
                      <Form.Item label="ותק קודם בענף (לפני הנתבע)">
                        <Space>
                          <InputNumber
                            value={
                              priorSeniorityUnit === 'years'
                                ? (formData.seniority_input.prior_months || 0) / 12
                                : formData.seniority_input.prior_months || 0
                            }
                            onChange={(v) => {
                              const value = v || 0;
                              updateField('seniority_input', {
                                ...formData.seniority_input,
                                prior_months: priorSeniorityUnit === 'years' ? value * 12 : value,
                              });
                            }}
                            min={0}
                            max={priorSeniorityUnit === 'years' ? 50 : 600}
                            precision={0}
                            style={{ width: 100 }}
                          />
                          <Select
                            value={priorSeniorityUnit}
                            onChange={(unit: SeniorityUnit) => {
                              const currentMonths = formData.seniority_input.prior_months || 0;
                              setPriorSeniorityUnit(unit);
                              if (unit === 'years') {
                                // Round to nearest year when switching
                                const years = Math.round(currentMonths / 12);
                                updateField('seniority_input', {
                                  ...formData.seniority_input,
                                  prior_months: years * 12,
                                });
                              }
                            }}
                            style={{ width: 100 }}
                          >
                            <Select.Option value="months">חודשים</Select.Option>
                            <Select.Option value="years">שנים</Select.Option>
                          </Select>
                          <span style={{ color: 'var(--c-text-2)' }}>
                            = {formatMonthsDisplay(formData.seniority_input.prior_months || 0)}
                          </span>
                        </Space>
                      </Form.Item>
                    )}

                    {formData.seniority_input.method === 'total_plus_pattern' && (
                      <Form.Item label="סה״כ ותק ענפי (כולל כל המעסיקים בענף)">
                        <Space>
                          <InputNumber
                            value={
                              totalSeniorityUnit === 'years'
                                ? (formData.seniority_input.total_industry_months || 0) / 12
                                : formData.seniority_input.total_industry_months || 0
                            }
                            onChange={(v) => {
                              const value = v || 0;
                              updateField('seniority_input', {
                                ...formData.seniority_input,
                                total_industry_months: totalSeniorityUnit === 'years' ? value * 12 : value,
                              });
                            }}
                            min={0}
                            max={totalSeniorityUnit === 'years' ? 50 : 600}
                            precision={0}
                            style={{ width: 100 }}
                          />
                          <Select
                            value={totalSeniorityUnit}
                            onChange={(unit: SeniorityUnit) => {
                              const currentMonths = formData.seniority_input.total_industry_months || 0;
                              setTotalSeniorityUnit(unit);
                              if (unit === 'years') {
                                const years = Math.round(currentMonths / 12);
                                updateField('seniority_input', {
                                  ...formData.seniority_input,
                                  total_industry_months: years * 12,
                                });
                              }
                            }}
                            style={{ width: 100 }}
                          >
                            <Select.Option value="months">חודשים</Select.Option>
                            <Select.Option value="years">שנים</Select.Option>
                          </Select>
                          <span style={{ color: 'var(--c-text-2)' }}>
                            = {formatMonthsDisplay(formData.seniority_input.total_industry_months || 0)}
                          </span>
                        </Space>
                      </Form.Item>
                    )}
                  </div>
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
                  <>
                  {/* Row 1: 4 toggles */}
                  <Row gutter={24} style={{ marginBottom: 16 }}>
                    <Col span={6}>
                      <Space>
                        <Switch
                          checked={formData.right_toggles.overtime?.enabled !== false}
                          onChange={(checked) => updateRightToggle('overtime', 'enabled', checked)}
                        />
                        <span style={{ fontWeight: 500 }}>שעות נוספות</span>
                      </Space>
                    </Col>
                    <Col span={6}>
                      <Space>
                        <Switch
                          checked={formData.right_toggles.holidays?.enabled !== false}
                          onChange={(checked) => updateRightToggle('holidays', 'enabled', checked)}
                        />
                        <span style={{ fontWeight: 500 }}>חגים</span>
                      </Space>
                    </Col>
                    <Col span={6}>
                      <Space>
                        <Switch
                          checked={formData.right_toggles.severance?.enabled !== false}
                          onChange={(checked) => updateRightToggle('severance', 'enabled', checked)}
                        />
                        <span style={{ fontWeight: 500 }}>פיצויי פיטורין</span>
                      </Space>
                    </Col>
                    <Col span={6}>
                      <Space>
                        <Switch
                          checked={formData.right_toggles.recreation?.enabled !== false}
                          onChange={(checked) => updateRightToggle('recreation', 'enabled', checked)}
                        />
                        <span style={{ fontWeight: 500 }}>הבראה</span>
                      </Space>
                    </Col>
                  </Row>
                  {/* Row 2: 2 toggles */}
                  <Row gutter={24} style={{ marginBottom: 16 }}>
                    <Col span={6}>
                      <Space>
                        <Switch
                          checked={formData.right_toggles.vacation?.enabled !== false}
                          onChange={(checked) => updateRightToggle('vacation', 'enabled', checked)}
                        />
                        <span style={{ fontWeight: 500 }}>חופשה</span>
                      </Space>
                    </Col>
                    <Col span={6}>
                      <Space>
                        <Switch
                          checked={formData.right_toggles.pension?.enabled !== false}
                          onChange={(checked) => updateRightToggle('pension', 'enabled', checked)}
                        />
                        <span style={{ fontWeight: 500 }}>פנסיה</span>
                      </Space>
                    </Col>
                  </Row>
                  {/* Row 3: Training fund Collapse with toggle in header */}
                  <Row gutter={24} style={{ marginTop: 16 }}>
                    <Col span={24}>
                      <Collapse
                        collapsible={formData.right_toggles.training_fund?.enabled !== false ? 'header' : 'disabled'}
                        activeKey={formData.right_toggles.training_fund?.enabled !== false ? undefined : []}
                        items={[
                          {
                            key: 'training_fund_tiers',
                            label: (
                              <Space onClick={(e) => e.stopPropagation()}>
                                <Switch
                                  checked={formData.right_toggles.training_fund?.enabled !== false}
                                  onChange={(checked) => updateRightToggle('training_fund', 'enabled', checked)}
                                />
                                <span style={{ fontWeight: 500 }}>קרן השתלמות</span>
                                {formData.right_toggles.training_fund?.enabled !== false && (
                                  <span style={{ color: 'var(--c-text-2)', marginRight: 8 }}>
                                    ({(formData.training_fund_tiers || []).length > 0
                                      ? `${(formData.training_fund_tiers || []).length} מדרגות`
                                      : formData.industry === 'general'
                                        ? '0'
                                        : 'ברירת מחדל ענפית'})
                                  </span>
                                )}
                              </Space>
                            ),
                            children: (
                            <div>
                                <div style={{ marginBottom: 12, fontSize: 12, color: 'var(--c-text-2)' }}>
                                  מדרגות חוזה אישי עוקפות את ברירת המחדל הענפית לפי טווח ותק.
                                  ותק שאינו מכוסה על ידי מדרגה חוזר לברירת מחדל.
                                </div>
                                {(formData.training_fund_tiers || []).map((tier, index) => (
                                  <Row gutter={16} align="middle" key={index} style={{ marginBottom: 8 }}>
                                    <Col span={5}>
                                      <Form.Item label="סוג ותק" style={{ marginBottom: 0 }}>
                                        <Select
                                          value={tier.seniority_type}
                                          onChange={(v) => updateTrainingFundTier(index, 'seniority_type', v)}
                                          style={{ width: '100%' }}
                                        >
                                          <Select.Option value="industry">ותק ענפי</Select.Option>
                                          <Select.Option value="employer">ותק אצל מעסיק</Select.Option>
                                        </Select>
                                      </Form.Item>
                                    </Col>
                                    <Col span={5}>
                                      <Form.Item label="מ-ותק (חודשים)" style={{ marginBottom: 0 }}>
                                        <InputNumber
                                          value={tier.from_months}
                                          onChange={(v) => updateTrainingFundTier(index, 'from_months', v ?? 0)}
                                          min={0}
                                          style={{ width: '100%' }}
                                        />
                                      </Form.Item>
                                    </Col>
                                    <Col span={5}>
                                      <Form.Item label="עד ותק (חודשים)" style={{ marginBottom: 0 }}>
                                        <Space.Compact style={{ width: '100%' }}>
                                          <div
                                            style={{ width: 'calc(100% - 32px)', cursor: tier.to_months === null ? 'pointer' : 'default' }}
                                            onClick={() => tier.to_months === null && updateTrainingFundTier(index, 'to_months', 0)}
                                          >
                                            <InputNumber
                                              value={tier.to_months === null ? undefined : tier.to_months}
                                              onChange={(v) => updateTrainingFundTier(index, 'to_months', v ?? 0)}
                                              min={0}
                                              disabled={tier.to_months === null}
                                              placeholder={tier.to_months === null ? '∞' : undefined}
                                              style={{ width: '100%', pointerEvents: tier.to_months === null ? 'none' : 'auto' }}
                                            />
                                          </div>
                                          <Button
                                            type={tier.to_months === null ? 'primary' : 'default'}
                                            onClick={() => updateTrainingFundTier(index, 'to_months', tier.to_months === null ? 0 : null)}
                                            style={{ fontWeight: 'bold' }}
                                          >
                                            ∞
                                          </Button>
                                        </Space.Compact>
                                      </Form.Item>
                                    </Col>
                                    <Col span={5}>
                                      <Form.Item label="אחוז הפרשה" style={{ marginBottom: 0 }}>
                                        <InputNumber
                                          value={parseFloat(tier.employer_rate) * 100 || undefined}
                                          onChange={(v) => updateTrainingFundTier(index, 'employer_rate', String((v || 0) / 100))}
                                          min={0}
                                          max={100}
                                          step={0.5}
                                          addonAfter="%"
                                          style={{ width: '100%' }}
                                        />
                                      </Form.Item>
                                    </Col>
                                    <Col span={2} className="field-aside">
                                      <Button danger icon={<DeleteOutlined />} onClick={() => removeTrainingFundTier(index)} />
                                    </Col>
                                  </Row>
                                ))}
                                <Button type="dashed" onClick={addTrainingFundTier} icon={<PlusOutlined />} block>
                                  הוסף מדרגה
                                </Button>
                                {getTrainingFundTierErrors().length > 0 && (
                                  <div style={{ marginTop: 12, padding: 8, background: 'var(--c-danger-bg)', borderRadius: 4, border: '1px solid #ff4d4f' }}>
                                    {getTrainingFundTierErrors().map((error, i) => (
                                      <div key={i} style={{ color: 'var(--c-danger)', fontSize: 12 }}>⚠ {error}</div>
                                    ))}
                                  </div>
                                )}
                              </div>
                            ),
                            },
                          ]}
                        />
                    </Col>
                  </Row>
                  {/* Decorative divider before travel section */}
                  <div style={{
                    borderBottom: '1px solid rgba(154, 123, 47, 0.3)',
                    margin: '24px 0 8px 0',
                  }} />
                  {/* Row 4: Travel Collapse */}
                  <Row gutter={24} style={{ marginTop: 16 }}>
                    <Col span={24}>
                      <Collapse
                        collapsible={formData.right_toggles.travel?.enabled !== false ? 'header' : 'disabled'}
                        activeKey={formData.right_toggles.travel?.enabled !== false ? undefined : []}
                        items={[
                          {
                            key: 'travel_settings',
                            label: (
                              <Space onClick={(e) => e.stopPropagation()}>
                                <Switch
                                  checked={formData.right_toggles.travel?.enabled !== false}
                                  onChange={(checked) => updateRightToggle('travel', 'enabled', checked)}
                                />
                                <span style={{ fontWeight: 500 }}>דמי נסיעות</span>
                                {formData.right_toggles.travel?.enabled !== false && formData.industry === 'construction' && (
                                  <span style={{ color: 'var(--c-text-2)', marginRight: 8 }}>
                                    ({formData.travel_distance_km !== null && formData.travel_distance_km !== undefined && formData.travel_distance_km >= 40 ? '33.9' : '22.6'} ₪/יום)
                                  </span>
                                )}
                              </Space>
                            ),
                            children: (
                              <div>
                                {formData.industry !== 'construction' ? (
                                  <div style={{ fontSize: 12, color: 'var(--c-text-2)' }}>
                                    מחושב לפי ימי עבודה × תעריף יומי (22.6 ₪)
                                  </div>
                                ) : (
                                  <>
                                    <Row gutter={16} style={{ marginBottom: 16 }}>
                                      <Col span={24}>
                                        <Form.Item label="מרחק מהבית לאתר" style={{ marginBottom: 8 }}>
                                          <Radio.Group
                                            value={formData.travel_distance_km !== null && formData.travel_distance_km !== undefined && formData.travel_distance_km >= 40 ? 'above' : 'below'}
                                            onChange={(e) => updateField('travel_distance_km', e.target.value === 'above' ? 40 : 0)}
                                          >
                                            <Radio.Button value="below">מתחת 40 ק״מ (22.6 ₪/יום)</Radio.Button>
                                            <Radio.Button value="above">40 ק״מ ומעלה (33.9 ₪/יום)</Radio.Button>
                                          </Radio.Group>
                                        </Form.Item>
                                      </Col>
                                    </Row>
                                    <div style={{ fontSize: 11, color: 'var(--c-text-2)', marginTop: 8 }}>
                                      נוסחה: ימי נסיעה = ימי עבודה + רצפים − לילות
                                    </div>
                                  </>
                                )}
                              </div>
                            ),
                          },
                        ]}
                      />
                    </Col>
                  </Row>
                  {/* Row 4.5: Meal Allowance toggle (construction only) */}
                  {formData.industry === 'construction' && (
                    <Row gutter={24} style={{ marginTop: 16 }}>
                      <Col span={24}>
                        <div style={{
                          background: 'rgba(154, 123, 47, 0.05)',
                          padding: '12px 16px',
                          borderRadius: 8,
                          border: '1px solid rgba(154, 123, 47, 0.2)',
                        }}>
                          <Space>
                            <Switch
                              checked={formData.right_toggles.meal_allowance?.enabled !== false}
                              onChange={(checked) => updateRightToggle('meal_allowance', 'enabled', checked)}
                            />
                            <span style={{ fontWeight: 500 }}>אש״ל (לינה באתר)</span>
                            {formData.right_toggles.meal_allowance?.enabled !== false && (
                              <span style={{ color: 'var(--c-text-2)', marginRight: 8 }}>
                                (143.5 ₪/לילה)
                              </span>
                            )}
                          </Space>
                          {formData.right_toggles.meal_allowance?.enabled !== false && (
                            <div style={{ fontSize: 12, color: 'var(--c-text-2)', marginTop: 8 }}>
                              אש״ל מחושב על פי לילות לינה באתר. הגדר תקופות לינה בסעיף להלן.
                            </div>
                          )}
                        </div>
                      </Col>
                    </Row>
                  )}
                  {/* Row 4.6: Lodging section (construction only) */}
                  {formData.industry === 'construction' && (
                    <Row gutter={24} style={{ marginTop: 16 }}>
                      <Col span={24}>
                        <div style={{
                          background: 'rgba(154, 123, 47, 0.1)',
                          padding: 12,
                          borderRadius: 8,
                          border: '1px solid rgba(154, 123, 47, 0.2)',
                        }}>
                          <Row justify="space-between" align="middle" style={{ marginBottom: 12 }}>
                            <Col>
                              <span style={{ fontWeight: 500 }}>לינה באתר</span>
                            </Col>
                            <Col>
                              <Button
                                type="dashed"
                                size="small"
                                icon={<PlusOutlined />}
                                onClick={addLodgingPeriod}
                              >
                                הוסף תקופת לינה
                              </Button>
                            </Col>
                          </Row>
                          {(formData.lodging_input?.periods || []).map((period, idx) => {
                            const formatDate = (d: string | null) => d ? dayjs(d).format('DD.MM.YYYY') : '';
                            const snapMenuItems = [
                              ...formData.employment_periods.filter(ep => ep.start && ep.end).map(ep => ({
                                key: `ep_${ep.id}`,
                                label: `תקופת העסקה (${formatDate(ep.start)}–${formatDate(ep.end)})`,
                                onClick: () => snapLodgingPeriod(idx, 'employment_period', ep.id, ep.start, ep.end),
                              })),
                              ...formData.work_patterns.filter(wp => wp.start && wp.end).map(wp => ({
                                key: `wp_${wp.id}`,
                                label: `דפוס עבודה (${formatDate(wp.start)}–${formatDate(wp.end)})`,
                                onClick: () => snapLodgingPeriod(idx, 'work_pattern', wp.id, wp.start, wp.end),
                              })),
                            ];
                            const { totalNights, totalVisits } = computeLodgingTotals(period.visit_groups);
                            const cw = period.pattern_type === 'weekly' ? (period.cycle_weeks ?? 1) : 1;
                            const unitLabel = period.pattern_type === 'weekly'
                              ? (cw > 1 ? `${cw} שבועות` : 'שבוע')
                              : 'חודש';
                            const maxNights = period.pattern_type === 'weekly' ? 7 * cw : 28;
                            const isOverLimit = totalNights > maxNights;
                            return (
                              <div
                                key={period.id}
                                style={{
                                  background: 'rgba(0,0,0,0.2)',
                                  padding: 12,
                                  borderRadius: 6,
                                  marginBottom: 8,
                                }}
                              >
                                <Row justify="space-between" align="middle" style={{ marginBottom: 8 }}>
                                  <Col>
                                    <span style={{ fontWeight: 500, color: 'var(--c-accent)' }}>
                                      תקופת לינה {idx + 1}
                                    </span>
                                  </Col>
                                  <Col>
                                    <Button
                                      type="text"
                                      danger
                                      size="small"
                                      icon={<DeleteOutlined />}
                                      onClick={() => removeLodgingPeriod(idx)}
                                    />
                                  </Col>
                                </Row>
                                <Row gutter={8} align="middle" style={{ marginBottom: 8 }}>
                                  <Col>
                                    <Form.Item label="מתאריך" style={{ marginBottom: 0 }}>
                                      <DateInput
                                        value={period.start || ''}
                                        onChange={(v) => updateLodgingPeriod(idx, 'start', v || null)}
                                        placeholder="DD.MM.YYYY"
                                      />
                                    </Form.Item>
                                  </Col>
                                  <Col>
                                    <Form.Item label="עד תאריך" style={{ marginBottom: 0 }}>
                                      <DateInput
                                        value={period.end || ''}
                                        onChange={(v) => updateLodgingPeriod(idx, 'end', v || null)}
                                        placeholder="DD.MM.YYYY"
                                      />
                                    </Form.Item>
                                  </Col>
                                  <Col>
                                    <Form.Item label=" " style={{ marginBottom: 0 }}>
                                      <Tooltip title="התאם לתקופת העסקה או דפוס עבודה">
                                        <Dropdown
                                          menu={{ items: snapMenuItems }}
                                          trigger={['click']}
                                          disabled={snapMenuItems.length === 0}
                                        >
                                          <Button size="small" icon={<LinkOutlined />} />
                                        </Dropdown>
                                      </Tooltip>
                                    </Form.Item>
                                  </Col>
                                </Row>
                                <Row gutter={16} align="middle" style={{ marginBottom: 8 }}>
                                  <Col span={24}>
                                    {(() => {
                                      const isCyclicOverlap = lodgingOverlapsCyclicPattern(period);
                                      return (
                                        <Radio.Group
                                          value={period.pattern_type}
                                          onChange={(e) => {
                                            const newType = e.target.value as LodgingPatternType;
                                            // Block monthly selection for cyclic patterns
                                            if (newType === 'monthly' && isCyclicOverlap) {
                                              message.warning('לדפוס עבודה מחזורי ניתן להגדיר לינה שבועית בלבד', 4);
                                              return;
                                            }
                                            const currentPeriods = formData.lodging_input?.periods || [];
                                            const updated = [...currentPeriods];
                                            if (newType === 'none') {
                                              updated[idx] = { ...updated[idx], pattern_type: newType, cycle_weeks: 1, visit_groups: [] };
                                            } else if (period.visit_groups.length === 0) {
                                              // Add default visit group when switching from none
                                              const defaultGroup: VisitGroup = {
                                                id: generateId(),
                                                nights_per_visit: newType === 'weekly' ? 4 : 15,
                                                count: 1,
                                              };
                                              updated[idx] = { ...updated[idx], pattern_type: newType, cycle_weeks: newType === 'weekly' ? (period.cycle_weeks ?? 1) : 1, visit_groups: [defaultGroup] };
                                            } else {
                                              // Reset cycle_weeks to 1 when switching to non-weekly
                                              const newCycleWeeks = newType === 'weekly' ? (period.cycle_weeks ?? 1) : 1;
                                              updated[idx] = { ...updated[idx], pattern_type: newType, cycle_weeks: newCycleWeeks };
                                            }
                                            updateField('lodging_input', { periods: updated });
                                          }}
                                        >
                                          <Radio.Button value="weekly">שבועי</Radio.Button>
                                          {!isCyclicOverlap && <Radio.Button value="monthly">חודשי</Radio.Button>}
                                          <Radio.Button value="none">ללא לינה</Radio.Button>
                                        </Radio.Group>
                                      );
                                    })()}
                                  </Col>
                                </Row>
                                {period.pattern_type === 'weekly' && (
                                  <Row gutter={8} align="middle" style={{ marginBottom: 8 }}>
                                    <Col>
                                      <Form.Item label="שבועות במחזור" style={{ marginBottom: 0 }}>
                                        <InputNumber
                                          min={1}
                                          max={8}
                                          value={period.cycle_weeks ?? 1}
                                          onChange={(v) => {
                                            const newCycleWeeks = v ?? 1;
                                            const oldCycleWeeks = period.cycle_weeks ?? 1;
                                            if (newCycleWeeks === oldCycleWeeks) return;

                                            // Scale nights_per_visit proportionally for all visit groups
                                            const scale = newCycleWeeks / oldCycleWeeks;
                                            const scaledVisitGroups = period.visit_groups.map(vg => ({
                                              ...vg,
                                              nights_per_visit: Math.max(1, Math.round(vg.nights_per_visit * scale)),
                                            }));

                                            const currentPeriods = formData.lodging_input?.periods || [];
                                            const updated = [...currentPeriods];
                                            updated[idx] = {
                                              ...updated[idx],
                                              cycle_weeks: newCycleWeeks,
                                              visit_groups: scaledVisitGroups,
                                            };
                                            updateField('lodging_input', { periods: updated });
                                          }}
                                          style={{ width: 80 }}
                                        />
                                      </Form.Item>
                                    </Col>
                                    <Col style={{ paddingTop: 22, color: 'var(--c-text-2)', fontSize: 12 }}>
                                      {(period.cycle_weeks ?? 1) === 1
                                        ? 'דפוס רגיל — חישוב נסיעות לכל שבוע בנפרד'
                                        : `דפוס ${period.cycle_weeks} שבועות עבודה רצופים — לילות הלינה מתייחסים לכל המחזור`
                                      }
                                    </Col>
                                  </Row>
                                )}
                                {period.pattern_type !== 'none' && (
                                  <>
                                    {/* Visit Groups */}
                                    {period.visit_groups.map((vg, vgIdx) => {
                                      // Calculate nights from other groups (excluding current)
                                      const otherGroupsNights = period.visit_groups
                                        .filter((_, i) => i !== vgIdx)
                                        .reduce((sum, g) => sum + g.nights_per_visit * g.count, 0);
                                      const availableNights = maxNights - otherGroupsNights;

                                      return (
                                        <Row key={vg.id} gutter={8} align="middle" style={{ marginBottom: 8 }}>
                                          <Col>
                                            <Space size={4}>
                                              <InputNumber
                                                value={vg.nights_per_visit}
                                                onChange={(v) => {
                                                  const newNights = v ?? 1;
                                                  // Limit so total doesn't exceed max
                                                  const maxAllowed = Math.floor(availableNights / vg.count);
                                                  const limitedNights = Math.min(Math.max(1, newNights), Math.max(1, maxAllowed));
                                                  updateVisitGroup(idx, vgIdx, 'nights_per_visit', limitedNights);
                                                }}
                                                min={1}
                                                max={Math.max(1, Math.floor(availableNights / vg.count))}
                                                style={{ width: 50 }}
                                              />
                                              <span style={{ fontSize: 12 }}>לילות לרצף</span>
                                            </Space>
                                          </Col>
                                          <Col style={{ padding: '0 4px' }}>×</Col>
                                          <Col>
                                            <Space size={4}>
                                              <InputNumber
                                                value={vg.count}
                                                onChange={(v) => {
                                                  const newCount = v ?? 1;
                                                  // Limit so total doesn't exceed max
                                                  const maxAllowed = Math.floor(availableNights / vg.nights_per_visit);
                                                  const limitedCount = Math.min(Math.max(1, newCount), Math.max(1, maxAllowed));
                                                  updateVisitGroup(idx, vgIdx, 'count', limitedCount);
                                                }}
                                                min={1}
                                                max={Math.max(1, Math.floor(availableNights / vg.nights_per_visit))}
                                                style={{ width: 50 }}
                                              />
                                              <span style={{ fontSize: 12 }}>רצפים ל{unitLabel}</span>
                                            </Space>
                                          </Col>
                                          <Col>
                                            <Button
                                              type="text"
                                              danger
                                              size="small"
                                              icon={<DeleteOutlined />}
                                              onClick={() => removeVisitGroup(idx, vgIdx)}
                                              disabled={period.visit_groups.length <= 1}
                                            />
                                          </Col>
                                        </Row>
                                      );
                                    })}
                                    <Row style={{ marginBottom: 8 }}>
                                      <Col>
                                        <Button
                                          type="dashed"
                                          size="small"
                                          icon={<PlusOutlined />}
                                          onClick={() => addVisitGroup(idx)}
                                          disabled={totalNights >= maxNights}
                                        >
                                          הוסף רצף לינות
                                        </Button>
                                      </Col>
                                    </Row>
                                    <div style={{ fontSize: 12, color: isOverLimit ? 'var(--c-danger)' : 'var(--c-text-2)' }}>
                                      סה״כ: {totalNights} לילות, {totalVisits} רצפים ל{unitLabel}
                                      {isOverLimit && ` (מקסימום ${maxNights} לילות ל${unitLabel})`}
                                    </div>
                                    <div style={{ fontSize: 11, color: 'var(--c-text-2)', marginTop: 4 }}>
                                      ימי נסיעה = ימי עבודה + {totalVisits} − {totalNights}
                                    </div>
                                  </>
                                )}
                              </div>
                            );
                          })}
                          {(formData.lodging_input?.periods || []).length === 0 && (
                            <div style={{ fontSize: 12, color: 'var(--c-text-2)', textAlign: 'center', padding: 8 }}>
                              לא הוגדרו תקופות לינה. לחץ "הוסף תקופת לינה" להוספה.
                            </div>
                          )}
                        </div>
                      </Col>
                    </Row>
                  )}
                  </>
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
                  <Row gutter={16}>
                    {formData.right_toggles.overtime?.enabled !== false && (
                      <Col span={8}>
                        <Form.Item label="שעות נוספות ששולמו">
                          <InputNumber
                            value={parseFloat(formData.deductions_input.overtime) || undefined}
                            onChange={(v) => updateDeduction('overtime', String(v || 0))}
                            min={0}
                            style={{ width: '100%' }}
                            placeholder="סכום בש״ח"
                            addonAfter="₪"
                          />
                        </Form.Item>
                      </Col>
                    )}
                    {formData.right_toggles.holidays?.enabled !== false && (
                      <Col span={8}>
                        <Form.Item label="דמי חגים ששולמו">
                          <InputNumber
                            value={parseFloat(formData.deductions_input.holidays) || undefined}
                            onChange={(v) => updateDeduction('holidays', String(v || 0))}
                            min={0}
                            style={{ width: '100%' }}
                            placeholder="סכום בש״ח"
                            addonAfter="₪"
                          />
                        </Form.Item>
                      </Col>
                    )}
                    {formData.right_toggles.severance?.enabled !== false && (
                      <Col span={8}>
                        <Form.Item label="פיצויים ששולמו">
                          <InputNumber
                            value={parseFloat(formData.deductions_input.severance) || undefined}
                            onChange={(v) => updateDeduction('severance', String(v || 0))}
                            min={0}
                            style={{ width: '100%' }}
                            placeholder="סכום בש״ח"
                            addonAfter="₪"
                          />
                        </Form.Item>
                      </Col>
                    )}
                    {formData.right_toggles.pension?.enabled !== false && (
                      <Col span={8}>
                        <Form.Item label="פנסיה ששולמה">
                          <InputNumber
                            value={parseFloat(formData.deductions_input.pension) || undefined}
                            onChange={(v) => updateDeduction('pension', String(v || 0))}
                            min={0}
                            style={{ width: '100%' }}
                            placeholder="סכום בש״ח"
                            addonAfter="₪"
                          />
                        </Form.Item>
                      </Col>
                    )}
                    {formData.right_toggles.training_fund?.enabled !== false && (
                      <Col span={8}>
                        <Form.Item label="קרן השתלמות ששולמה">
                          <InputNumber
                            value={parseFloat(formData.deductions_input.training_fund) || undefined}
                            onChange={(v) => updateDeduction('training_fund', String(v || 0))}
                            min={0}
                            style={{ width: '100%' }}
                            placeholder="סכום בש״ח"
                            addonAfter="₪"
                          />
                        </Form.Item>
                      </Col>
                    )}
                    {formData.right_toggles.vacation?.enabled !== false && (
                      <Col span={8}>
                        <Form.Item label="חופשה ששולמה">
                          <InputNumber
                            value={parseFloat(formData.deductions_input.vacation) || undefined}
                            onChange={(v) => updateDeduction('vacation', String(v || 0))}
                            min={0}
                            style={{ width: '100%' }}
                            placeholder="סכום בש״ח"
                            addonAfter="₪"
                          />
                        </Form.Item>
                      </Col>
                    )}
                    {formData.right_toggles.recreation?.enabled !== false && (
                      <Col span={8}>
                        <Form.Item label="הבראה ששולמה">
                          <InputNumber
                            value={parseFloat(formData.deductions_input.recreation) || undefined}
                            onChange={(v) => updateDeduction('recreation', String(v || 0))}
                            min={0}
                            style={{ width: '100%' }}
                            placeholder="סכום בש״ח"
                            addonAfter="₪"
                          />
                        </Form.Item>
                      </Col>
                    )}
                    <Col span={8}>
                      <Form.Item label="נסיעות ששולמו">
                        <InputNumber
                          value={parseFloat(formData.deductions_input.travel) || undefined}
                          onChange={(v) => updateDeduction('travel', String(v || 0))}
                          min={0}
                          style={{ width: '100%' }}
                          placeholder="סכום בש״ח"
                          addonAfter="₪"
                        />
                      </Form.Item>
                    </Col>
                    {formData.industry === 'construction' && formData.right_toggles.meal_allowance?.enabled !== false && (
                      <Col span={8}>
                        <Form.Item label="אש״ל ששולם">
                          <InputNumber
                            value={parseFloat(formData.deductions_input.meal_allowance) || undefined}
                            onChange={(v) => updateDeduction('meal_allowance', String(v || 0))}
                            min={0}
                            style={{ width: '100%' }}
                            placeholder="סכום בש״ח"
                            addonAfter="₪"
                          />
                        </Form.Item>
                      </Col>
                    )}
                    {formData.right_toggles.vacation?.enabled !== false && (
                      <Col span={24}>
                        <VacationUsedDays
                          value={readUsedDays(formData.right_specific_inputs)}
                          onChange={updateVacationUsedDays}
                        />
                      </Col>
                    )}
                  </Row>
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
                <div>
                  <div style={{ direction: 'ltr', textAlign: 'left' }}>
                    <Input.TextArea
                      value={jsonInput}
                      onChange={(e) => setJsonInput(e.target.value)}
                      rows={22}
                      style={{ fontFamily: 'monospace', fontSize: 13 }}
                      placeholder='הדבק כאן SSOT input בפורמט JSON...'
                    />
                  </div>
                  {jsonError && (
                    <div style={{ color: 'var(--c-danger)', marginTop: 8 }}>{jsonError}</div>
                  )}
                  <div style={{ marginTop: 16, display: 'flex', gap: 12, justifyContent: 'center' }}>
                    <Button type="primary" onClick={handleJsonCalculate} loading={loading}>
                      חשב מ-JSON
                    </Button>
                    <Button onClick={loadJsonToForm} disabled={!jsonInput}>
                      טען לטופס
                    </Button>
                    <Dropdown
                      menu={{
                        items: [
                          { key: 'main', label: '8 שנים, דפוס משתנה, התיישנות' },
                          { key: 'rest_window', label: 'חלון מנוחה — שישי חוצה שבת' },
                          { key: 'cleaning_recreation', label: 'ניקיון — פיצויים + הבראה' },
                          { key: 'general_recreation', label: 'כללי — הבראה + התיישנות' },
                          { key: 'general_vacation', label: 'כללי — חופשה + התיישנות' },
                          { key: 'construction_vacation', label: 'בנייה — חופשה, שבוע מעורב, גיל 55' },
                          { key: 'construction_lodging_weekly', label: 'בנייה — לינה שבועית 4 לילות' },
                          { key: 'construction_lodging_cyclic', label: 'בנייה — מחזור שבועיים עבודה + שבועיים בית' },
                        ],
                        onClick: ({ key }) => loadExample(key as 'main' | 'rest_window' | 'cleaning_recreation' | 'general_recreation' | 'general_vacation' | 'construction_vacation' | 'construction_lodging_weekly' | 'construction_lodging_cyclic'),
                      }}
                    >
                      <Button>טען דוגמה ▾</Button>
                    </Dropdown>
                    <Button onClick={saveJsonToFile} disabled={!jsonInput}>
                      שמור input לקובץ
                    </Button>
                  </div>
                </div>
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
