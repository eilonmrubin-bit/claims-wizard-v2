"""Display names for eve-of-rest and rest hours on each shift (user request 10.12.2026).

Display only: thresholds and rest windows are decided in stages 4 and 7; this only says
which rest it was, e.g. "ערב יום כיפור" or "שמחת תורה", so the UI and Excel can write
"ערב מנוחה – ערב יום כיפור" / "מנוחה – שבת".
"""

from datetime import timedelta

from ...ssot import District, RestDay, Shift
from .holiday_times import get_named_holiday_windows, holiday_ids

# Holiday names as they are said in Israel (Shemini Atzeret is Simchat Torah)
HOLIDAY_DISPLAY_NAMES = {
    "rosh_hashana_1": "ראש השנה",
    "rosh_hashana_2": "יום ב' של ראש השנה",
    "yom_kippur": "יום כיפור",
    "sukkot": "סוכות",
    "shmini_atzeret": "שמחת תורה",
    "pesach": "פסח",
    "pesach_7": "שביעי של פסח",
    "yom_haatzmaut": "יום העצמאות",
    "shavuot": "שבועות",
}

WEEKLY_REST_NAMES = {
    RestDay.SATURDAY: "שבת",
    RestDay.FRIDAY: "יום שישי",
    RestDay.SUNDAY: "יום ראשון",
}


def is_holiday_rest(shift: Shift) -> bool:
    """The shift's hours in a rest window are a holiday's, not the weekly rest day's (rest_name)."""
    return bool(shift.rest_name) and shift.rest_name not in (*WEEKLY_REST_NAMES.values(), "יום המנוחה")


def _has_rest_hours(shift: Shift) -> bool:
    return (shift.rest_window_regular_hours + shift.rest_window_ot_tier1_hours
            + shift.rest_window_ot_tier2_hours) > 0


def name_rest_days(shifts: list[Shift], rest_day: RestDay, district: District) -> None:
    """Fill shift.eve_name (when the threshold is an eve of rest) and shift.rest_name
    (when the shift has hours in a rest window)."""
    days = [s.assigned_day for s in shifts if s.assigned_day]
    if not days:
        return
    ids = holiday_ids(district)
    windows = get_named_holiday_windows(min(days), max(days), district, rest_day)
    weekly = WEEKLY_REST_NAMES.get(rest_day, "יום המנוחה")

    def holiday_name(d) -> str:
        hid = ids.get(d, "")
        return HOLIDAY_DISPLAY_NAMES.get(hid, hid)

    for shift in shifts:
        if shift.start is None or shift.end is None:
            continue
        if "eve" in shift.threshold_reason:
            # Same test as stage 4: the shift starts within the 24 hours before a holiday entry
            eve = next((d for entry, _, d in windows if entry - timedelta(hours=24) <= shift.start < entry), None)
            shift.eve_name = f"ערב {holiday_name(eve)}" if eve else f"ערב {weekly}"
        if _has_rest_hours(shift):
            hol = next((d for entry, exit_, d in windows if shift.start < exit_ and shift.end > entry), None)
            shift.rest_name = holiday_name(hol) if hol else weekly
