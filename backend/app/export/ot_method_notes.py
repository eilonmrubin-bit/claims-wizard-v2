"""Overtime sheets: how the calculation was done in two rare situations (user, 25.12.2026: explained in the
Excel and in the normative tab, "שעות נוספות: שיטת החישוב" in docs/legal/LEGAL_TEXT.md). Nothing is
calculated here, and a case without the situation gets no line."""

from __future__ import annotations

from datetime import date, datetime

WAGE_CHANGE_LINE = ("משמרת שהחלה לפני מועד שינוי השכר והסתיימה אחריו חושבה כולה לפי השכר שחל ביום תחילתה.")
NIGHTS_LINE = ("לילות העבודה חושבו לפי ממוצע שבועי, ושובצו ככל האפשר בלילה שלפני יום עבודה ומחוץ ליום המנוחה, "
               "באופן שאינו מגדיל את התביעה.")

SATURDAY_NIGHT_LINE = ("המנוחה השבועית חושבה עד מוצאי שבת בחצות, בהיעדר הודעה לעובד שמגדירה בבירור אחרת. "
                       "ראו: ע\"ע (ארצי) 9623-02-18 מיקוד, סעיפים 87 ו-89.")


def _day(value) -> date:
    return datetime.fromisoformat(str(value)).date()


def _crosses_a_wage_change(shifts: list[dict], tiers: list[dict]) -> bool:
    changes = {_day(t["start"]) for t in tiers if t.get("start")}
    return any(_day(sh["start"]) < c <= _day(sh["end"]) for sh in shifts if sh.get("start") and sh.get("end")
               for c in changes)


def _averaged_nights(shifts: list[dict], sources: list[dict]) -> bool:
    """An averages pattern with nights placed for the employer, inside the claim period."""
    days = [_day(sh["start"]) for sh in shifts if sh.get("start")]
    for source in sources:
        data = source.get("level_c_data") or {}
        if data.get("night_placement") != "employer_favor" or not any(
                t.get("type_id") == "night" and float(t.get("count") or 0) > 0 for t in data.get("day_types") or []):
            continue
        if any(_day(source["start"]) <= x <= _day(source["end"]) for x in days):
            return True
    return False


def _saturday_night(shifts: list[dict], weeks: list[dict]) -> bool:
    """A shift after Shabbat, before midnight, whose hours are rest hours (overtime SKILL §7.2 rule 2)."""
    evenings = {_day(w["end_date"]) for w in weeks if float(w.get("saturday_night_hours") or 0) > 0}
    return any(_day(sh["start"]) in evenings or (_day(sh["end"]) in evenings and _day(sh["start"]) != _day(sh["end"]))
               for sh in shifts if sh.get("start") and sh.get("end"))


def overtime_method_notes(inp: dict, shifts: list[dict], weeks: list[dict]) -> list[str]:
    """inp, weeks = SSOT.input, SSOT.weeks; shifts = those of the claim period."""
    return [*([WAGE_CHANGE_LINE] if _crosses_a_wage_change(shifts, inp.get("salary_tiers") or []) else []),
            *([NIGHTS_LINE] if _averaged_nights(shifts, inp.get("pattern_sources") or []) else []),
            *([SATURDAY_NIGHT_LINE] if _saturday_night(shifts, weeks) else [])]
