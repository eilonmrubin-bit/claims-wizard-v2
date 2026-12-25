"""The edge-case bank: every input field at its edge values, and their combinations (user, 25.12.2026).

qa_cases.py draws ordinary cases; here each field takes the values where programs break: the exact
day of a threshold and the day beside it, a leap day, the first and last day of a month, an empty
or huge amount, a shift around midnight, a period of one day. FACETS lists the fields, each with its
named values. edge_case(i) combines them, reproducibly: the first cases set one field alone (so a
failure names its cause), the next every pair of fields in turn, the rest several fields at random.

A new form field = a new facet, and a new threshold = its two sides. edge_checks.py holds what must
be true in every case; test_edge_bank.py runs a part of the bank with the tests. All of it:

    python -m tests.edge_run --cases 5000 --jobs 4
"""

from __future__ import annotations

import itertools
import random
from copy import deepcopy
from datetime import date, timedelta

D = date.fromisoformat
CALC_DAY = "2026-12-24"  # no edge is later: a case without a filing date is measured from today


def _shift(a: str, b: str) -> dict:
    return {"start_time": f"{a}:00", "end_time": f"{b}:00"}


def _base() -> dict:
    """A plain case: 3.4 years, five days a week of 9 hours, 45 an hour, dismissed."""
    return {
        "case_metadata": {"case_name": "edge", "notes": ""},
        "personal_details": {"id_number": "000000018", "first_name": "משה", "last_name": "כהן", "birth_year": 1985},
        "defendant_details": {"name": "הנתבעת בע\"מ", "id_number": "510000000"},
        "employment_periods": [{"id": "ep0", "start": "2021-02-10", "end": "2024-06-30"}],
        "rest_day": "saturday", "district": "tel_aviv", "industry": "general", "filing_date": "2026-01-15",
        "worked_on_holidays": False, "termination_reason": "fired",
        "seniority_input": {"method": "prior_plus_pattern", "prior_months": 0},
        "right_toggles": {}, "deductions_input": {}, "right_specific_inputs": {},
        "claim_document": {"plaintiff_gender": "male"},
        # turned into work_patterns and salary_tiers once the dates are known (_finish)
        "_days": [0, 1, 2, 3, 4], "_shifts": [("08:00", "17:00")], "_breaks": [], "_kind": "weekly",
        "_wage": {"amount": "45", "type": "hourly", "net_or_gross": "gross"},
    }


# ----------------------------------------------------------------------------- the fields' values

def _set(**kw):
    return lambda c: c.update(deepcopy(kw))


def _sub(key: str, **kw):
    return lambda c: c.setdefault(key, {}).update(deepcopy(kw))


def _periods(*pairs: tuple[str, str]):
    return lambda c: c.update(employment_periods=[{"id": f"ep{i}", "start": a, "end": b} for i, (a, b) in enumerate(pairs)])


def _filed(filing: str, *pairs: tuple[str, str], **kw):
    """Periods placed against the first month that is not time-barred."""
    def f(c):
        _periods(*pairs)(c)
        c.update(filing_date=filing, **deepcopy(kw))
    return f


def _hours(*shifts: tuple[str, str], breaks: tuple = ()):
    return _set(_shifts=list(shifts), _breaks=list(breaks))


def _wage(amount, kind: str, ng: str = "gross", **kw):
    return _set(_wage={"amount": str(amount), "type": kind, "net_or_gross": ng, **kw})


def _stat(*types: tuple, place: str = "average"):
    """types: (type_id, count, period, hours, break minutes) or (..., shift start, shift end) for a clock range."""
    return _set(_kind="statistical", _types=[list(t) for t in types], _place=place)


def _lodging(place: str, pattern: str, nights: int, count: int = 1, cycle: int = 1, **kw):
    def f(c):
        c["claim_document"]["lodging_place"] = place
        c["_lodging"] = {"pattern_type": pattern, "cycle_weeks": cycle, "nights": nights, "count": count, **kw}
    return f


FACETS: dict[str, dict] = {
    "industry": {k: _set(industry=k) for k in ("construction", "cleaning", "agriculture", "gardening", "metal",
                                               "metal_large", "wood", "wood_large", "garages", "halls")} | {
        "metal, over 20": lambda c: (c.update(industry="metal"),
                                     c["right_specific_inputs"].update(industry={"employer_size": "large"})),
        "metal, over 20, shifts": lambda c: (c.update(industry="metal"),
                                             c["right_specific_inputs"].update(
                                                 industry={"employer_size": "large", "shift_work": True})),
        "construction foreman": _set(industry="construction", is_construction_foreman=True),
        "renovation worker": _set(industry="construction", is_renovation_worker=True, employer_meal_days=2),
        "renovation worker, far sites": _set(industry="construction", is_renovation_worker=True, work_sites=[
            {"place": "תל אביב", "days": 3, "distance_km": 120, "travel_minutes": 80},
            {"place": "חיפה", "days": 2, "days_unit": "month", "distance_km": 150, "travel_minutes": 110, "estimated": True, "origin": "pickup"},
            {"distance_km": 45}]),
        "cleaning supervisor": _set(industry="cleaning", is_cleaning_supervisor=True)},
    "dates": {name: _periods(*p) for name, p in {
        "one day": [("2024-03-05", "2024-03-05")],
        "one rest day": [("2024-03-09", "2024-03-09")],
        "a week over a month end": [("2024-02-25", "2024-03-02")],
        "29 days, February": [("2024-02-01", "2024-02-29")],
        "a leap day start": [("2020-02-29", "2024-02-28")],
        "started on the 31st": [("2022-08-31", "2023-08-30")],
        "a day short of a year": [("2023-01-01", "2023-12-30")],
        "exactly a year": [("2023-01-01", "2023-12-31")],
        "exactly eleven months": [("2023-01-01", "2023-11-30")],
        "a day over eleven months": [("2023-01-01", "2023-12-01")],
        "six months, waiting period": [("2023-01-15", "2023-07-14")],
        "six months and a day": [("2023-01-15", "2023-07-15")],
        "three months, holidays gate": [("2024-01-04", "2024-04-23")],
        "ended on 6.10.2023": [("2021-05-01", "2023-10-06")],
        "ended on 7.10.2023": [("2021-05-01", "2023-10-07")],
        "ended on 6.4.2024": [("2021-05-01", "2024-04-06")],
        "past every rate change": [("2013-11-17", "2026-11-30")],
        "eight years": [("2016-01-01", "2023-12-31")],
        "a 20-day break": [("2021-02-10", "2022-03-07"), ("2022-03-28", "2024-06-30")],
        "a break inside one month": [("2021-02-10", "2022-03-07"), ("2022-03-20", "2024-06-30")],
        "a break of exactly six months": [("2021-01-01", "2022-06-30"), ("2023-01-01", "2024-06-30")],
        "a break of six months and a day": [("2021-01-01", "2022-06-30"), ("2023-01-02", "2024-06-30")],
        "adjacent periods": [("2021-02-10", "2022-06-14"), ("2022-06-15", "2024-06-30")],
        "three periods, a short last": [("2019-01-01", "2020-12-31"), ("2021-03-01", "2021-04-20"), ("2022-01-02", "2022-01-20")],
        "an old separate employment": [("2008-01-01", "2012-12-31"), ("2020-01-01", "2024-05-31")],
    }.items()} | {
        "a break where the claim starts": _filed("2026-12-20", ("2015-01-01", "2019-06-10"), ("2019-08-01", "2024-05-31")),
        "a raise where the claim starts": _filed("2026-12-20", ("2015-01-01", "2024-05-31"), _raises=[("2019-06-10", None, 1.3)]),
        "a short first job, partly barred": _filed("2026-12-01", ("2018-09-01", "2019-07-31"), ("2020-03-01", "2022-02-28")),
        "a short first job, wholly barred": _filed("2026-12-01", ("2017-09-01", "2018-07-31"), ("2020-03-01", "2022-02-28")),
        "a night at a change of wage": _filed("2026-01-15", ("2023-01-01", "2024-06-30"), _shifts=[("22:00", "07:00")], _per_day={
            "2": [("07:00", "16:00"), ("22:00", "06:00")], "3": [("07:00", "16:00")]},
            _wage={"amount": "400", "type": "daily", "net_or_gross": "gross", "is_global": True},
            _raises=[("2023-05-03", {"amount": "50", "type": "hourly", "net_or_gross": "gross"}, 1)])},
    "filing": {
        "none": _set(filing_date=None),
        "on the last day": _set(_filing=0),
        "a year later": _set(_filing=365), "seven years later": _set(_filing=2557),
        "seven and a half years later": _set(_filing=2740), "mid-month, barred years": _set(_filing=1650),
        "inside the war freeze": _set(filing_date="2024-01-10")},
    "week": {
        "one day": _set(_days=[2]), "six days": _set(_days=[0, 1, 2, 3, 4, 5]), "seven days": _set(_days=[0, 1, 2, 3, 4, 5, 6]),
        "the rest day only": _set(_days=[6]), "Friday and Saturday": _set(_days=[5, 6]),
        "days of different lengths": _set(_days=[0, 1, 2, 3, 4, 5], _per_day={
            "0": [("06:00", "18:00")], "3": [("08:00", "12:00")], "5": [("07:00", "14:00")]}),
        "a second shift on Tuesday": _set(_per_day={"2": [("06:00", "10:00"), ("17:00", "22:30")]})},
    "hours": {
        "15 minutes": _hours(("08:00", "08:15")), "exactly 8.4": _hours(("08:00", "16:24")),
        "a minute over 8.4": _hours(("08:00", "16:25")), "exactly 10.4": _hours(("07:00", "17:24")),
        "16 hours": _hours(("06:00", "22:00")), "24 hours": _hours(("08:00", "08:00")),
        "to midnight": _hours(("15:00", "00:00")), "from midnight": _hours(("00:00", "08:00")),
        "night": _hours(("22:00", "06:00")), "two night hours exactly": _hours(("15:00", "00:00")),
        "over midnight, Friday eve": _hours(("20:00", "04:30")),
        "break after midnight": _hours(("20:00", "07:00"), breaks=(("01:00", "01:45"),)),
        "break over midnight": _hours(("18:00", "05:00"), breaks=(("23:45", "00:15"),)),
        "break in the night hours": _hours(("15:00", "00:30"), breaks=(("22:00", "23:00"),)),
        "split, 3 hours apart": _hours(("06:00", "10:00"), ("13:00", "18:00")),
        "split, over 3 hours apart": _hours(("06:00", "10:00"), ("13:01", "18:00")),
        "two breaks": _hours(("07:00", "19:00"), breaks=(("10:00", "10:15"), ("13:00", "13:45")))},
    "pattern": {
        "cyclic, a week off": _set(_kind="cyclic", _cycle=[[0, 1, 2, 3, 4], []]),
        "cyclic, three weeks": _set(_kind="cyclic", _cycle=[[0, 1, 2, 3, 4, 5], [0, 1, 2], [4, 6]]),
        "a new pattern in mid-week": _set(_second_pattern="2023-03-15"),
        "a new pattern on the last day": _set(_second_pattern="end"),
        "statistical": _stat(("regular", 5, "weekly", 9, 30)),
        "statistical, six regular days": _stat(("regular", 6, "weekly", 8, 0)),
        "statistical, all kinds": _stat(("regular", 4, "weekly", 10, 45), ("eve_of_rest", 1, "weekly", 6, 0),
                                        ("night", 1, "weekly", 9, 30), ("rest_day", "0.5", "weekly", 8, 0)),
        "statistical, monthly": _stat(("regular", 18, "monthly", 8.5, 0), ("night", 3, "monthly", 8, 0), place="employee_favor"),
        "statistical, nights on work days": _stat(("regular", 5, "weekly", 8, 0), ("night", 2, "weekly", 9, 60), place="employer_favor"),
        "statistical, by the clock": _stat(("regular", 4, "weekly", None, 30, "08:00", "19:00")),
        "statistical, by the clock with nights": _stat(("regular", 4, "weekly", None, 0, "08:00", "17:00"),
                                                       ("night", 1, "weekly", None, 30, "22:00", "07:00"), place="employer_favor")},
    "wage": {
        "0": _wage(0, "hourly"), "the minimum exactly": _wage("5571.75", "monthly"), "below the minimum": _wage(20, "hourly"),
        "monthly": _wage(9000, "monthly"), "monthly, very high": _wage(48000, "monthly"), "monthly, very low": _wage(1200, "monthly"),
        "monthly net": _wage(7500, "monthly", "net"), "monthly global": _wage(8000, "monthly", is_global=True),
        "monthly global net, low": _wage(3500, "monthly", "net", is_global=True),
        "monthly, absences deducted": _wage(9000, "monthly", absence_deduction=True, absence_divisor_days="25"),
        "hourly net": _wage(38, "hourly", "net"), "hourly, agorot": _wage("47.37", "hourly"),
        "daily": _wage(400, "daily"), "daily net": _wage(380, "daily", "net"), "daily global": _wage(420, "daily", is_global=True),
        "daily, average hours": _wage(400, "daily", day_hours_basis="average"),
        "daily global, average hours": _wage(400, "daily", is_global=True, day_hours_basis="average"),
        "per shift": _wage(350, "per_shift"), "per shift global net": _wage(330, "per_shift", "net", is_global=True)},
    "raises": {
        "mid-month": _set(_raises=[("2022-08-17", None, 1.2)]), "on the first": _set(_raises=[("2023-04-01", None, 1.1)]),
        "on the last day": _set(_raises=[("end", None, 1.5)]), "three": _set(_raises=[("2021-09-01", None, 1.1), ("2022-08-17", None, 1.2), ("2024-01-01", None, 0.9)]),
        "from daily global to hourly": _set(_raises=[("2023-02-15", {"amount": "52", "type": "hourly", "net_or_gross": "gross"}, 1)],
                                            _wage={"amount": "400", "type": "daily", "net_or_gross": "gross", "is_global": True}),
        "from net to gross": _set(_raises=[("2022-11-20", {"amount": "9000", "type": "monthly", "net_or_gross": "gross"}, 1)],
                                  _wage={"amount": "350", "type": "daily", "net_or_gross": "net"})},
    "rest day": {"Friday": _set(rest_day="friday"), "Sunday": _set(rest_day="sunday")},
    "district": {k: _set(district=k) for k in ("jerusalem", "haifa", "south", "galil")},
    "holidays": {
        "worked": _set(worked_on_holidays=True), "some worked": _set(worked_holidays=["pesach", "yom_haatzmaut"]),
        "one year different": _set(worked_holidays=[], worked_holiday_exceptions=[{"year": 2023, "holiday_id": "shavuot", "worked": True}]),
        "eves as usual": _set(holiday_eve_work="regular"), "eves off": _set(holiday_eve_work="none"),
        "paid also for a monthly wage": lambda c: c["right_toggles"].setdefault("holidays", {}).update(include_monthly=True)},
    "termination": {"resigned": _set(termination_reason="resigned"), "as dismissed": _set(termination_reason="resigned_as_fired"),
                    "as dismissed, wages held": lambda c: (c.update(termination_reason="resigned_as_fired"),
                                                           c["claim_document"].update(resignation_reason="wage_withholding")),
                    "other": _set(termination_reason="other_stop"), "not said": _set(termination_reason=None),
                    "notice and hearing given": _sub("claim_document", no_prior_notice=False, no_hearing=False)},
    "age": {
        "16 at the start": _sub("personal_details", birth_year=2005, birth_date="2005-01-20"),
        "18 in the middle": _sub("personal_details", birth_year=2004, birth_date="2004-08-17"),
        "18, year only": _sub("personal_details", birth_year=2004), "21 in the middle": _sub("personal_details", birth_year=2002),
        "born on 29 February": _sub("personal_details", birth_year=2004, birth_date="2004-02-29"),
        "55 in the middle": _sub("personal_details", birth_year=1967), "70": _sub("personal_details", birth_year=1952)},
    "tax": {
        "resident, points": _sub("personal_details", residency="resident", tax_credit_points="2.25"),
        "area": _sub("personal_details", residency="area", tax_credit_points="0.25"),
        "12 per cent": _sub("personal_details", net_to_gross_method="fixed_12"),
        "points by status": _sub("personal_details", worker_status="palestinian")},
    "gender": {"a woman": _sub("claim_document", plaintiff_gender="female")},
    "defendant": {
        "a man": _set(defendant_details={"name": "דוד לוי", "id_number": "000000026", "kind": "male"}),
        "a woman": _set(defendant_details={"name": "רות לוי", "id_number": "000000026", "kind": "female"}),
        "no name": _set(defendant_details={}),
        "three": _set(additional_defendants=[{"name": "כוח אדם בע\"מ", "role": "manpower", "kind": "company"},
                                             {"name": "דוד לוי", "role": "owner", "kind": "male"}]),
        "by periods": lambda c: (c.update(additional_defendants=[{"name": "האחות בע\"מ", "role": "employer", "kind": "company"}]),
                                 c["claim_document"].update(defendant_periods=[
                                     {"start": "2021-01-01", "end": "2022-08-16", "defendants": [0]},
                                     {"start": "2022-08-17", "end": "2024-12-31", "defendants": [1]}]))},
    "payslips": {k: _sub("claim_document", payslips=k) for k in ("received", "none", "fictitious")},
    "permit": {"with": _sub("claim_document", work_permit="with"), "without": _sub("claim_document", work_permit="without"),
               "bought": _sub("claim_document", work_permit="bought", permit_deduction={"monthly_amount": 1500, "start": "", "end": ""}),
               "deducted for a while": _sub("claim_document", work_permit="with", permit_deduction={
                   "monthly_amount": 2000, "start": "2021-05", "end": "2022-04"}),
               "no employment notice": _sub("claim_document", no_employment_notice=True, contract_hebrew_only=True)},
    "typed amounts": {"all": _sub("claim_document", manual_items={"unpaid_wages": 7000, "prior_notice": 4000, "unlawful_dismissal": 20000,
                                                                  "section_26": 3000, "notice_law": 5000})},
    "sleeping": {
        "at home, periods left": _lodging("home", "weekly", 4), "on site, four nights": _lodging("sites", "weekly", 4),
        "on site, two weeks": _lodging("sites", "weekly", 9, cycle=2), "on site, two visits": _lodging("sites", "weekly", 1, count=2),
        "on site, monthly": _lodging("sites", "monthly", 20), "on site, part of the time": _lodging("sites", "weekly", 3, start="2023-01-08", end="2023-02-15"),
        "the employer's flat": _lodging("employer_apartment", "weekly", 4, cost=90),
        "his own flat": _lodging("own_apartment", "weekly", 4)},
    "travel": {"low fare": _set(travel_daily_fare="9", travel_route="שני אוטובוסים"), "high fare": _set(travel_daily_fare="80"),
               "39 km": _set(travel_distance_km="39"), "40 km": _set(travel_distance_km="40"), "120 km": _set(travel_distance_km="120")},
    "seniority": {
        "35 months before": _sub("seniority_input", prior_months=35), "36 months before": _sub("seniority_input", prior_months=36),
        "72 months before": _sub("seniority_input", prior_months=72), "30 years before": _sub("seniority_input", prior_months=360),
        "total only": _set(seniority_input={"method": "total_plus_pattern", "total_industry_months": 200})},
    "paid": {"100 for each right": lambda c: c.update(deductions_input={r: 100 for r in PAID_RIGHTS}),
             "everything": lambda c: c.update(deductions_input={r: 999999 for r in PAID_RIGHTS}),
             "severance in part": _set(deductions_input={"severance": "4999.99"}),
             "training fund in part": _set(deductions_input={"training_fund": 500})},
    "training fund": {"contract tiers": _set(training_fund_tiers=[
        {"seniority_type": "employer", "from_months": 0, "to_months": 12, "employer_rate": 0},
        {"seniority_type": "employer", "from_months": 12, "to_months": None, "employer_rate": 0.075}])},
    "vacation used": {f"{n} days, {o}": lambda c, n=n, o=o: c["right_specific_inputs"].update(
        vacation={"deduct_used_days": True, "used_days_total": n, "used_days_order": o})
        for n, o in ((0, "claim_period_only"), (7.5, "claim_period_only"), (400, "oldest_first"))},
    "insured": {"at the start": lambda c: c["right_specific_inputs"].update(pension={"insured_at_start": True})},
    "family": {"spouse at home": lambda c: c["right_specific_inputs"].update(family_allowance={"spouse_status": "not_working"})},
    "switched off": {r: lambda c, r=r: c["right_toggles"].update({r: {"enabled": False}})
                     for r in ("overtime", "holidays", "vacation", "severance", "pension", "recreation", "travel")} | {
        "everything": lambda c: c["right_toggles"].update({r: {"enabled": False} for r in PAID_RIGHTS})},
}

PAID_RIGHTS = ("overtime", "holidays", "vacation", "severance", "pension", "recreation", "training_fund", "travel",
               "salary_completion", "meal_allowance", "daily_meals", "travel_time", "seniority_bonus",
               "shift_supplement")


# ----------------------------------------------------------------------------- a whole case

def _pattern_days(c: dict, days: list[int]) -> dict:
    out = {"work_days": sorted(days), "default_shifts": [_shift(*s) for s in c["_shifts"]],
           "default_breaks": [_shift(*b) for b in c["_breaks"]]}
    own = {d: s for d, s in (c.get("_per_day") or {}).items() if int(d) in days}
    if own:
        out["per_day"] = {d: {"shifts": [_shift(*x) for x in s], "breaks": []} for d, s in own.items()}
    return out


def _day_type(t: list) -> dict:
    kind, count, period, hours, rest, *clock = t
    out = {"type_id": kind, "count": count, "count_period": period, "hours": hours, "break_minutes": rest}
    if clock:  # as calcRequest.ts sends a clock range: no hours, the shift and the break as times
        middle = (int(clock[0][:2]) + 4) % 24
        out |= {"hours": 0, "shifts": [_shift(*clock)],
                "breaks": [_shift(f"{middle:02d}:00", f"{middle:02d}:{rest:02d}")] if rest else None}
    return out


def _pattern(c: dict, pid: str, a: str, b: str) -> tuple[dict, dict | None]:
    p = {"id": pid, "start": a, "end": b, "pattern_type": "weekly_simple", **_pattern_days(c, c["_days"])}
    if c["_kind"] == "cyclic":
        weeks = [{"id": pid, "start": a, "end": b, **_pattern_days(c, days)} for days in c["_cycle"]]
        return p | {"pattern_type": "cyclic"}, {"id": pid, "type": "cyclic", "start": a, "end": b,
                                                "level_b_data": {"cycle_length": len(weeks), "cycle": weeks}}
    if c["_kind"] == "statistical":
        data = {"day_types": [_day_type(t) for t in c["_types"]], "night_placement": c["_place"]}
        if any(len(t) > 5 for t in c["_types"]):
            data["input_mode"] = "time_range"
        return p | {"pattern_type": "statistical"}, {"id": pid, "type": "statistical", "start": a, "end": b, "level_c_data": data}
    return p, None


def _day_before(d: str) -> str:
    return (D(d) - timedelta(days=1)).isoformat()


def _finish(c: dict) -> dict:
    """The patterns, wages, lodging and filing date, once the employment dates are known."""
    start, end = c["employment_periods"][0]["start"], c["employment_periods"][-1]["end"]
    if "_filing" in c:
        c["filing_date"] = min((D(end) + timedelta(days=c["_filing"])).isoformat(), max(end, CALC_DAY))
    if c["filing_date"] and c["filing_date"] < end:
        c["filing_date"] = end

    cut = c.get("_second_pattern")
    cut = end if cut == "end" else cut
    spans = [(start, _day_before(cut)), (cut, end)] if cut and start < cut <= end else [(start, end)]
    c["work_patterns"], sources = [], []
    for i, (a, b) in enumerate(spans):
        if i:  # the second pattern: an hour later, six days
            c |= {"_days": sorted({*c["_days"], 5}), "_kind": "weekly"}
        p, source = _pattern(c, f"wp{i}", a, b)
        c["work_patterns"].append(p)
        sources += [source] if source else []
    if sources:
        c["pattern_sources"] = sources

    tiers, wage, a = [], dict(c["_wage"]), start
    for at, new, times in c.get("_raises") or []:
        at = end if at == "end" else at
        if a < at <= end:
            tiers.append({"id": f"st{len(tiers)}", "start": a, "end": _day_before(at), **wage})
            wage, a = dict(new) if new else {**wage, "amount": str(round(float(wage["amount"]) * times, 2))}, at
    c["salary_tiers"] = [*tiers, {"id": f"st{len(tiers)}", "start": a, "end": end, **wage}]

    if lodging := c.get("_lodging"):
        a, b = max(start, lodging.get("start", start)), min(end, lodging.get("end", end))
        nights = lodging["nights"]
        if lodging["pattern_type"] == "weekly":  # the form does not let more nights than work days
            days = min(len(set(p["work_days"])) for p in c["work_patterns"]) * lodging["cycle_weeks"]
            nights = max(1, min(nights, days // lodging["count"]))
            lodging["count"] = min(lodging["count"], days)
        if a <= b:
            c["lodging_input"] = {"periods": [{"id": "l", "start": a, "end": b, "pattern_type": lodging["pattern_type"],
                                               "cycle_weeks": lodging["cycle_weeks"],
                                               "visit_groups": [{"id": "g", "nights_per_visit": nights, "count": lodging["count"]}]}]}
            c["claim_document"].setdefault("lodging_demand", "employer")
        if lodging.get("cost"):
            c["claim_document"]["home_travel_cost"] = lodging["cost"]
    if c["personal_details"]["birth_year"] > D(start).year - 14:  # the form refuses a worker not born yet; under 14 is no edge
        c["personal_details"] |= {"birth_year": D(start).year - 14}
        c["personal_details"].pop("birth_date", None)
    return {k: v for k, v in c.items() if not k.startswith("_")}


def build(chosen: list[tuple[str, str]]) -> dict:
    """The case with these (field, value) set, the rest plain."""
    c = _base()
    for facet, value in chosen:
        FACETS[facet][value](c)
    c["case_metadata"]["case_name"] = "edge: " + "; ".join(f"{f} = {v}" for f, v in chosen)
    return _finish(c)


SINGLES = [[(f, v)] for f, values in FACETS.items() for v in values]
_PAIRS = list(itertools.combinations(FACETS, 2))


def chosen_for(i: int, seed: int = 0) -> list[tuple[str, str]]:
    """What case i sets: one field (the first cases), then the pairs of fields in turn, then 3 to 12 of them."""
    if i < len(SINGLES):
        return SINGLES[i]
    r = random.Random(f"{seed}:{i}")
    j = i - len(SINGLES)
    # one case of three is a pair, so any prefix of the bank holds pairs and wide combinations
    facets = _PAIRS[(j // 3) % len(_PAIRS)] if j % 3 == 0 else r.sample(list(FACETS), r.randint(3, 12))
    order = list(FACETS)
    return [(f, r.choice(list(FACETS[f]))) for f in sorted(facets, key=order.index)]


def edge_case(i: int, seed: int = 0) -> dict:
    return build(chosen_for(i, seed))
