// Example JSON input for debug tab
export const EXAMPLE_JSON_INPUT = {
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
export const EXAMPLE_REST_WINDOW = {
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

export const EXAMPLE_CLEANING_SEVERANCE_RECREATION = {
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

export const EXAMPLE_GENERAL_RECREATION = {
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

export const EXAMPLE_GENERAL_VACATION = {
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

export const EXAMPLE_CONSTRUCTION_VACATION = {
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

export const EXAMPLE_CONSTRUCTION_LODGING_WEEKLY = {
  case_metadata: {
    case_name: "בניין — לינה שבועית 4 לילות",
    notes: "עובד א–ה, לן באתר 4 לילות בכל שבוע (יוצא ראשון, חוזר חמישי). צפוי: 2 ימי נסיעה לשבוע, אש\"ל ~208 לילות × התעריף ללילה (142.80 ₪, מ-9.2024 153.00 ₪)"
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
  claim_document: { lodging_place: "sites", lodging_demand: "employer" },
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

export const EXAMPLE_CONSTRUCTION_LODGING_CYCLIC = {
  case_metadata: {
    case_name: "בניין — מחזור שבועיים עבודה + שבועיים בית",
    notes: "מחזור 4 שבועות: שבועיים עובד (10 לילות/מחזור), שבועיים בבית. צפוי: 2 ימי נסיעה לכל מחזור (2 שבועות), ~26 שבועות עבודה בשנה. אש\"ל: ~130 לילות × התעריף ללילה"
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
  claim_document: { lodging_place: "sites", lodging_demand: "employer" },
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
