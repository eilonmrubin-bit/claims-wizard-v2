"""Generated cases for the claim's consistency gate (test_claim_consistency.py).

Random but reproducible: case i with the same seed is always the same case. The cases cover every
industry, wage type (hourly / daily / per shift / monthly, net or gross, global), pattern type
(weekly / cyclic / statistical), termination (fired / resigned / resigned as fired / other),
payslips and work-permit facts, limitation (filing dates near and far from the end), breaks
between employment periods, the pension waiting period and age (young workers whose age
condition falls inside the employment, insured at start), deductions and used vacation days.

REGRESSION_CASES (bottom): every bug found on a real case becomes a permanent case here, with the
situations similar to it (user's standing rule, 21.12.2026). Add, never remove.
"""

import random
from datetime import date, timedelta

IND = ["general", "construction", "cleaning", "agriculture"]
DISTRICTS = ["tel_aviv", "jerusalem", "haifa", "south", "galil"]

SHIFT_SETS = {
    "day8": ([("08:00", "16:00")], []),
    "day84": ([("08:00", "16:24")], []),
    "day9b": ([("08:00", "17:00")], [("12:00", "12:30")]),
    "long10": ([("07:00", "17:00")], []),
    "long12": ([("07:00", "19:00")], []),
    "half": ([("08:00", "12:00")], []),
    "split": ([("06:00", "10:00"), ("15:00", "20:00")], []),
    "evening": ([("14:00", "23:00")], []),
    "night": ([("22:00", "06:00")], []),
    "night12": ([("19:00", "07:00")], []),
    "day11b": ([("07:00", "18:00")], [("12:00", "13:00")]),
}

def iso(d): return d.isoformat()

def tr(a, b): return {"start_time": a + ":00", "end_time": b + ":00"}

def rand_date(r, y0, y1):
    d0 = date(y0, 1, 1); d1 = date(y1, 12, 31)
    return d0 + timedelta(days=r.randrange((d1 - d0).days))

def edge_start(r):
    c = r.random()
    if c < 0.3:
        y = r.randint(2009, 2025); m = r.randint(1, 12); return date(y, m, 1)
    if c < 0.4:
        return r.choice([date(2016, 2, 29), date(2020, 2, 29), date(2023, 10, 7), date(2024, 4, 6), date(2019, 12, 31)])
    return rand_date(r, 2009, 2025)

def split_range(r, s, e, k):
    """Split [s,e] into up to k consecutive pieces at random interior dates."""
    days = (e - s).days
    if days < 20 or k <= 1: return [(s, e)]
    cuts = sorted(set(r.randrange(5, days - 5) for _ in range(k - 1)))
    pts = [s] + [s + timedelta(days=c) for c in cuts]
    out = []
    for i, p in enumerate(pts):
        q = (pts[i + 1] - timedelta(days=1)) if i + 1 < len(pts) else e
        out.append((p, q))
    return out

def work_days_for(r, rest):
    rest_i = {"saturday": 6, "friday": 5, "sunday": 0}[rest]
    allowed = [d for d in range(7) if d != rest_i]
    n = r.choice([5, 5, 5, 6, 6, 4, 3])
    if n == 6: return sorted(allowed)
    eve = (rest_i - 1) % 7
    base = [d for d in allowed if d != eve]
    return sorted(r.sample(base, min(n, len(base))))

def weekly_pattern(r, pid, s, e, rest, night_ok=True):
    wd = work_days_for(r, rest)
    keys = list(SHIFT_SETS) if night_ok else [k for k in SHIFT_SETS if "night" not in k]
    k = r.choice(keys)
    shifts, breaks = SHIFT_SETS[k]
    p = {"id": pid, "start": iso(s), "end": iso(e), "pattern_type": "weekly_simple", "work_days": wd,
         "default_shifts": [tr(*x) for x in shifts], "default_breaks": [tr(*x) for x in breaks]}
    if r.random() < 0.3 and len(wd) > 1:  # one day different
        d = r.choice(wd); k2 = r.choice(keys); sh2, br2 = SHIFT_SETS[k2]
        p["per_day"] = {str(d): {"shifts": [tr(*x) for x in sh2], "breaks": [tr(*x) for x in br2]}}
    if r.random() < 0.15:  # works on rest day too
        rest_i = {"saturday": 6, "friday": 5, "sunday": 0}[rest]
        sh2, br2 = SHIFT_SETS[r.choice(["day8", "long10", "half"])]
        p["work_days"] = sorted(set(wd) | {rest_i})
        p.setdefault("per_day", {})[str(rest_i)] = {"shifts": [tr(*x) for x in sh2], "breaks": [tr(*x) for x in br2]}
    return p

def cyclic_pattern(r, pid, s, e, rest):
    weeks = []
    for _ in range(r.choice([2, 2, 3])):
        wd = work_days_for(r, rest)
        sh, br = SHIFT_SETS[r.choice(["day8", "long10", "long12", "night12", "day9b"])]
        weeks.append({"work_days": wd, "per_day": {str(d): {"shifts": [tr(*x) for x in sh], "breaks": [tr(*x) for x in br]} for d in wd}})
    cyc = [{"id": pid, "start": iso(s), "end": iso(e), "work_days": w["work_days"], "default_shifts": [], "default_breaks": [], "per_day": w["per_day"]} for w in weeks]
    p = {"id": pid, "start": iso(s), "end": iso(e), "pattern_type": "cyclic", "work_days": weeks[0]["work_days"],
         "default_shifts": [], "default_breaks": []}
    src = {"id": pid, "type": "cyclic", "start": iso(s), "end": iso(e), "level_b_data": {"cycle_length": len(cyc), "cycle": cyc}}
    return p, src

def statistical_pattern(r, pid, s, e, rest):
    dts = [{"type_id": "regular", "count": r.choice([3, 4, 4.5, 5]), "count_period": "weekly", "hours": r.choice([8, 9, 10, 12]), "break_minutes": r.choice([0, 30])}]
    if r.random() < 0.6: dts.append({"type_id": "eve_of_rest", "count": r.choice([0.5, 1]), "count_period": "weekly", "hours": r.choice([5, 7, 8]), "break_minutes": 0})
    if r.random() < 0.4: dts.append({"type_id": "night", "count": r.choice([1, 2]), "count_period": "weekly", "hours": r.choice([8, 10]), "break_minutes": 0})
    if r.random() < 0.3: dts.append({"type_id": "rest_day", "count": r.choice([0.25, 0.5, 1]), "count_period": "weekly", "hours": 8, "break_minutes": 0})
    p = {"id": pid, "start": iso(s), "end": iso(e), "pattern_type": "statistical", "work_days": [], "default_shifts": [], "default_breaks": [],
         "level_c": {"day_types": dts, "night_placement": r.choice(["average", "employer_favor", "employee_favor"])}}
    src = {"id": pid, "type": "statistical", "start": iso(s), "end": iso(e), "level_c_data": {"day_types": dts, "night_placement": p["level_c"]["night_placement"]}}
    return p, src

def _base_case(i, seed=0):
    r = random.Random(seed * 100003 + i)
    industry = IND[i % 4] if r.random() < 0.8 else r.choice(IND)
    rest = "saturday" if r.random() < 0.8 else r.choice(["friday", "sunday"])
    start = edge_start(r)
    dur = r.choice([25, 60, 100, 200, 365, 400, 700, 1100, 1500, 2200, 3000, 4500, 5500])
    dur = int(dur * r.uniform(0.85, 1.15))
    end = min(start + timedelta(days=dur), date(2026, 11, 30))
    if r.random() < 0.15: end = end.replace(day=1) - timedelta(days=1) if end.day > 1 else end  # last day of month
    if end <= start + timedelta(days=10): end = start + timedelta(days=40)
    # employment periods with gaps
    eps = [(start, end)]
    if r.random() < 0.25 and (end - start).days > 200:
        g0 = start + timedelta(days=r.randrange(60, (end - start).days - 100))
        g1 = g0 + timedelta(days=r.randrange(20, 90))
        eps = [(start, g0 - timedelta(days=1)), (g1, end)]
    # patterns
    kind = r.choices(["weekly", "cyclic", "statistical"], [0.7, 0.18, 0.12])[0]
    pieces = split_range(r, start, end, r.choice([1, 1, 1, 2, 3]))
    patterns, sources = [], []
    for j, (s, e) in enumerate(pieces):
        k = kind if j == 0 else r.choice(["weekly", kind])
        if k == "weekly": patterns.append(weekly_pattern(r, f"wp{j}", s, e, rest))
        elif k == "cyclic":
            p, src = cyclic_pattern(r, f"wp{j}", s, e, rest); patterns.append(p); sources.append(src)
        else:
            p, src = statistical_pattern(r, f"wp{j}", s, e, rest); patterns.append(p); sources.append(src)
    # salary tiers
    stype = r.choice(["hourly", "hourly", "daily", "monthly", "monthly", "per_shift"])
    tiers = []
    for j, (s, e) in enumerate(split_range(r, start, end, r.choice([1, 1, 2, 3]))):
        if stype == "hourly": amt = r.choice([25, 30, 35, 40, 50, 65])
        elif stype == "daily": amt = r.choice([200, 280, 350, 450])
        elif stype == "per_shift": amt = r.choice([220, 300, 420])
        else: amt = r.choice([4000, 5500, 6500, 8000, 12000])
        t = {"id": f"st{j}", "start": iso(s), "end": iso(e), "amount": str(amt), "type": stype,
             "net_or_gross": "net" if r.random() < 0.2 else "gross"}
        if r.random() < 0.2: t["is_global"] = True
        tiers.append(t)
    term = r.choice(["fired", "fired", "resigned", "resigned_as_fired", None])
    fc = r.random()
    if fc < 0.15: filing = date(2026, 12, 9)  # no filing date: server requires one (finding); use calc date
    elif fc < 0.6: filing = end + timedelta(days=r.randrange(1, 400))
    else: filing = end + timedelta(days=r.randrange(400, 3000))
    if filing and filing > date(2026, 12, 9): filing = date(2026, 12, 1)
    case = {
        "case_metadata": {"case_name": f"QA {i:04d}", "notes": ""},
        "personal_details": {"id_number": "000000018", "first_name": r.choice(["משה", "דנה", "אחמד", "יוסי"]),
                             "last_name": r.choice(["כהן", "לוי", "חאג'"]), "birth_year": r.choice([1960, 1965, 1970, 1980, 1995])},
        "defendant_details": {"name": r.choice(["בע\"מ הבונים", "שירותי ניקיון בע\"מ", "משק השרון"]), "id_number": "510000000"},
        "employment_periods": [{"id": f"ep{j}", "start": iso(s), "end": iso(e)} for j, (s, e) in enumerate(eps)],
        "work_patterns": patterns,
        "salary_tiers": tiers,
        "rest_day": rest, "district": r.choice(DISTRICTS), "industry": industry,
        "filing_date": iso(filing) if filing else None,
        "worked_on_holidays": r.random() < 0.6,
        "termination_reason": term,
        "seniority_input": ({"method": "prior_plus_pattern", "prior_months": r.choice([0, 0, 0, 14, 40, 75, 130])}
                            if r.random() < 0.8 else {"method": "total_plus_pattern", "total_industry_months": r.choice([30, 90, 200]) + (end - start).days // 30 + 2}),
        "right_toggles": {}, "deductions_input": {}, "right_specific_inputs": {},
        "claim_document": {"plaintiff_gender": r.choice(["male", "female"]), "defendant_gender": r.choice(["female", "male"])},
    }
    if sources: case["pattern_sources"] = sources
    if r.random() < 0.2: case["right_toggles"].setdefault("holidays", {})["include_monthly"] = True
    if r.random() < 0.08: case["right_toggles"]["pension"] = {"enabled": False}
    if r.random() < 0.3: case["deductions_input"]["severance"] = r.choice([1000, 5000, 20000, 60000])
    if r.random() < 0.2: case["deductions_input"]["pension"] = r.choice([500, 5000])
    if r.random() < 0.1: case["deductions_input"]["recreation"] = 800
    if r.random() < 0.15: case["right_specific_inputs"]["vacation"] = {"deduct_used_days": True, "used_days_total": r.choice([3, 10, 40]),
                                                                        "used_days_order": r.choice(["claim_period_only", "oldest_first"])}
    if industry == "construction":
        if r.random() < 0.4: case["travel_distance_km"] = r.choice([20, 40, 75])
        case["is_construction_foreman"] = r.random() < 0.2
        if r.random() < 0.15:
            ls = date.fromisoformat(patterns[0]["start"]); le = date.fromisoformat(patterns[0]["end"])
            case["lodging_input"] = {"periods": [{"id": "lp1", "start": iso(ls), "end": iso(le), "pattern_type": "weekly", "cycle_weeks": r.choice([1, 1, 2]),
                                                   "visit_groups": [{"id": "vg1", "nights_per_visit": r.choice([2, 4]), "count": 1}]}]}
            case.setdefault("claim_document", {})["lodging_demand"] = r.choice(["employer", "employer", "employer", "no_way_home", "own_choice"])
    if industry == "general" and r.random() < 0.15:
        case["training_fund_tiers"] = [{"seniority_type": "employer", "from_months": 0, "to_months": 36, "employer_rate": 0.025},
                                       {"seniority_type": "employer", "from_months": 36, "to_months": None, "employer_rate": 0.075}]
    return case



INDUSTRIES = ["general", "construction", "cleaning", "agriculture", "gardening", "metal", "wood",
              "garages", "halls"]


def make_case(i: int, seed: int = 7) -> dict:
    """Case i: the base case, then the facts that vary the claim's wording and the pension rules."""
    c = _base_case(i, seed)
    r = random.Random(seed * 7919 + i)
    c["industry"] = INDUSTRIES[i % len(INDUSTRIES)] if r.random() < 0.7 else c["industry"]
    start = date.fromisoformat(c["employment_periods"][0]["start"])
    # young workers: the pension age condition (21, a woman 20) falls inside the employment
    if r.random() < 0.35:
        c["personal_details"]["birth_year"] = start.year - r.choice([18, 19, 20, 21])
    if r.random() < 0.2:
        c["right_specific_inputs"].setdefault("pension", {})["insured_at_start"] = True
    cd = c["claim_document"]
    cd["payslips"] = r.choice([None, "received", "none", "fictitious"])
    cd["work_permit"] = r.choice([None, "with", "without"])
    if r.random() < 0.3:
        cd["no_employment_notice"] = True
    if r.random() < 0.1:
        c["termination_reason"] = "other_stop"
    return c


def _period_case(start: str, end: str, **kw) -> dict:
    """A plain case: one employment period, a 5-day week of 8.4 hours, a monthly wage."""
    c = {
        "case_metadata": {"case_name": kw.pop("name", "regression"), "notes": ""},
        "personal_details": {"id_number": "000000018", "first_name": "משה", "last_name": "כהן",
                             "birth_year": kw.pop("birth_year", 1980)},
        "defendant_details": {"name": "הנתבעת בע\"מ", "id_number": "510000000"},
        "employment_periods": [{"id": "ep0", "start": start, "end": end}],
        "work_patterns": [{"id": "wp0", "start": start, "end": end, "pattern_type": "weekly_simple",
                           "work_days": [0, 1, 2, 3, 4],
                           "default_shifts": [{"start_time": "08:00:00", "end_time": "16:24:00"}],
                           "default_breaks": []}],
        "salary_tiers": [{"id": "st0", "start": start, "end": end, "amount": str(kw.pop("wage", 7000)),
                          "type": kw.pop("wage_type", "monthly"), "net_or_gross": "gross"}],
        "rest_day": "saturday", "district": "tel_aviv", "industry": kw.pop("industry", "general"),
        "filing_date": kw.pop("filing_date", "2026-12-01"), "worked_on_holidays": False,
        "termination_reason": kw.pop("termination_reason", "fired"),
        "seniority_input": {"method": "prior_plus_pattern", "prior_months": 0},
        "right_toggles": {}, "deductions_input": {}, "right_specific_inputs": {},
        "claim_document": {"plaintiff_gender": kw.pop("gender", "male"), "defendant_gender": "female"},
    }
    c.update(kw)
    return c


def _shift_pattern(pid: str, start: str, end: str, begins: str, ends: str) -> dict:
    return {"id": pid, "start": start, "end": end, "pattern_type": "weekly_simple", "work_days": [0, 1, 2, 3, 4],
            "default_shifts": [{"start_time": begins, "end_time": ends}], "default_breaks": []}


def _born(c: dict, day: str) -> dict:
    c["personal_details"].update(birth_date=day, birth_year=int(day[:4]))
    return c


def _long_day_case(start: str, end: str, **kw) -> dict:
    """A plain case with ten-hour days, so that there is overtime."""
    c = _period_case(start, end, **kw)
    c["work_patterns"][0]["default_shifts"] = [{"start_time": "07:00:00", "end_time": "17:00:00"}]
    return c


def _cyclic(c: dict, weeks, begin: str = "07:00:00", finish: str = "16:00:00") -> dict:
    """The case with a cyclic pattern: `weeks` = the work days of each week of the cycle."""
    (ep,) = c["employment_periods"]
    span = {"id": "wp0", "start": ep["start"], "end": ep["end"]}
    day = {"shifts": [{"start_time": begin, "end_time": finish}], "breaks": []}
    cycle = [{**span, "work_days": list(d), "default_shifts": [], "default_breaks": [],
              "per_day": {str(x): day for x in d}} for d in weeks]
    c["work_patterns"] = [{**span, "pattern_type": "cyclic", "work_days": list(weeks[0]),
                           "default_shifts": [], "default_breaks": []}]
    c["pattern_sources"] = [{**span, "type": "cyclic", "level_b_data": {"cycle_length": len(cycle), "cycle": cycle}}]
    return c


def _friday_case(industry: str, wage_type: str, wage: int, *, days=(0, 1, 2, 3, 4), friday=(0, 1, 2, 3, 4, 5),
                 is_global: bool | None = None, label: str = "", **kw) -> dict:
    """Three weeks of nine-hour days on `days` and a fourth on `friday`, in turn; the holidays worked."""
    start, end = "2020-03-01", "2023-08-31"
    c = _period_case(start, end, industry=industry, wage=wage, wage_type=wage_type,
                     name=f"order overtime, {industry}, {wage_type}{label}", **({"birth_year": 1985} | kw))
    day = {"shifts": [{"start_time": "07:00:00", "end_time": "16:00:00"}], "breaks": []}
    cycle = [{"id": "wp0", "start": start, "end": end, "work_days": list(d), "default_shifts": [], "default_breaks": [],
              "per_day": {str(x): day for x in d}} for d in (days, days, days, friday)]
    c["work_patterns"] = [{"id": "wp0", "start": start, "end": end, "pattern_type": "cyclic", "work_days": list(days),
                           "default_shifts": [], "default_breaks": []}]
    c["pattern_sources"] = [{"id": "wp0", "type": "cyclic", "start": start, "end": end,
                             "level_b_data": {"cycle_length": 4, "cycle": cycle}}]
    c["worked_on_holidays"] = True
    if is_global is not None:
        c["salary_tiers"][0]["is_global"] = is_global
    return c


def _on_site_case(industry: str, pattern: str, nights: int, cost: str = "80", cycle: int = 1,
                  place: str | None = "sites", **kw) -> dict:
    """Slept away from home for the whole employment, one return home every week / month / cycle."""
    start, end = "2021-02-01", "2024-05-31"
    c = _period_case(start, end, industry=industry, birth_year=1985, **kw)
    c["claim_document"] |= {"home_travel_cost": cost, "lodging_demand": "employer"} | ({"lodging_place": place} if place else {})
    c["lodging_input"] = {"periods": [{"id": "l", "start": start, "end": end, "pattern_type": pattern, "cycle_weeks": cycle,
                                       "visit_groups": [{"id": "g", "nights_per_visit": nights, "count": 1}]}]}
    return c


def _global_low_case(name: str, *, days=(0, 1, 2, 3, 4), shifts=(("08:00", "18:00"),), ng="gross", **kw) -> dict:
    """Global pay below the minimum wage, days of 10 hours."""
    kw.setdefault("wage", 3000)
    c = _period_case("2022-07-01", "2023-12-31", name=f"global below the minimum, {name}", **kw)
    c["work_patterns"][0].update({"work_days": list(days),
                                  "default_shifts": [{"start_time": f"{a}:00", "end_time": f"{b}:00"} for a, b in shifts]})
    c["salary_tiers"][0].update({"is_global": True, "net_or_gross": ng})
    return c


def _net_case(start: str, end: str, **kw) -> dict:
    """A net daily wage, a six-day week of 8.5 hours (as חמאיל, 22.12.2026)."""
    wage, wage_type = str(kw.pop("wage", 500)), kw.pop("wage_type", "daily")
    c = _period_case(start, end, filing_date=kw.pop("filing_date", "2025-03-01"), **kw)
    c["work_patterns"][0].update({"work_days": [0, 1, 2, 3, 4, 5],
                                  "default_shifts": [{"start_time": "07:00:00", "end_time": "16:00:00"}],
                                  "default_breaks": [{"start_time": "12:00:00", "end_time": "12:30:00"}]})
    c["salary_tiers"][0].update({"amount": wage, "type": wage_type, "net_or_gross": "net"})
    return c


def _night_case(start: str, end: str, **kw) -> dict:
    """_period_case with night shifts: most of the hours of each fall on the next day."""
    c = _period_case(start, end, **kw)
    c["work_patterns"][0]["default_shifts"] = [{"start_time": "22:00:00", "end_time": "06:00:00"}]
    return c


def _night_break_case(shift: tuple[str, str], brk: tuple[str, str], **kw) -> dict:
    """_period_case with one shift a day and one break, both as clock times."""
    c = _period_case("2023-01-01", "2024-06-30", **kw)
    c["work_patterns"][0]["default_shifts"] = [{"start_time": f"{shift[0]}:00", "end_time": f"{shift[1]}:00"}]
    c["work_patterns"][0]["default_breaks"] = [{"start_time": f"{brk[0]}:00", "end_time": f"{brk[1]}:00"}]
    return c


def _short_pattern_case(start: str, end: str, own_day: bool = False, **kw) -> dict:
    """Half-time (21 weekly hours, 3,500 a month) from 1.1.2024; from `start` to `end`, the end of the
    employment, the same hours an hour later (a second pattern)."""
    c = _period_case("2024-01-01", end, wage=kw.pop("wage", 3500), **kw)
    first = c["work_patterns"][0]
    second = {**first, "id": "wp1", "start": start,
              "default_shifts": [{"start_time": "09:00:00", "end_time": "13:12:00"}]}
    if own_day:
        second["per_day"] = {"0": {"shifts": [{"start_time": "09:00:00", "end_time": "13:42:00"}],
                                   "breaks": [{"start_time": "11:00:00", "end_time": "11:30:00"}]}}
    c["work_patterns"] = [{**first, "end": iso(date.fromisoformat(start) - timedelta(days=1)),
                           "default_shifts": [{"start_time": "08:00:00", "end_time": "12:12:00"}]}, second]
    return c


WEEK5, DAY10 = [0, 1, 2, 3, 4], [("08:00", "18:00")]
ONE_TIER = [("2022-02-10", "2024-05-20")]
TWO_TIERS = [("2022-02-10", "2023-06-30"), ("2023-07-01", "2024-05-20")]


MONTHLY_DAY_CASES = [
    ("6 days, 9-16 h", (9, 9, 9, 16, 16, 12), {}),
    ("6 days, 9-16 h, net", (9, 9, 9, 16, 16, 12), {"net": True}),
    ("5 days, 8-12 h", (8, 8, 8, 12, 12), {}),
    ("5 days of 11 h", (11,) * 5, {}),
    ("part time, 4-6 h", (6, 6, 4, 4, 6), {"wage": 5000}),
    ("6 days, construction", (9, 9, 9, 12, 12, 7), {"industry": "construction", "wage": 12000}),
    ("6 days, cleaning", (9, 9, 9, 12, 12, 7), {"industry": "cleaning", "wage": 9000}),
    ("6 days, absence deduction", (9, 9, 9, 12, 12, 7), {"absence": 24}),
]


def _monthly_day_case(name: str, days: tuple, net: bool = False, absence: int | None = None, **kw) -> dict:
    """A monthly wage; days = the hours of each work day from Sunday (no breaks)."""
    c = _period_case("2022-07-21", "2024-06-30", name=f"monthly wage day, {name}", **{"wage": 11000, **kw})
    c["work_patterns"][0].update(work_days=list(range(len(days))), per_day={
        str(i): {"shifts": [{"start_time": "06:00:00", "end_time": f"{6 + h:02d}:00:00"}], "breaks": []}
        for i, h in enumerate(days)})
    if net:
        c["salary_tiers"][0]["net_or_gross"] = "net"
    if absence:
        c["salary_tiers"][0].update(absence_deduction=True, absence_divisor_days=str(absence))
    return c


def _supplements_case(industry: str, wage_type: str, wage: int, reason: str = "fired", spouse: str = "not_working", **kw) -> dict:
    """Six and a half years with overtime, the family allowance claimed (where the order has one)."""
    return _long_day_case("2018-01-01", "2024-06-30", industry=industry, wage=wage, wage_type=wage_type, birth_year=1985,
                          termination_reason=reason, right_specific_inputs={"family_allowance": {"spouse_status": spouse}},
                          name=kw.pop("name", f"wage supplements, {industry} {wage_type} {reason} {spouse}"), **kw)


def _two_jobs_case(first: tuple, second: tuple, reason: str = "fired", **kw) -> dict:
    """Two employments at the same employer; with more than six months between them, not continuous."""
    c = _long_day_case(first[0], second[1], birth_year=1985, termination_reason=reason, **kw)
    c["employment_periods"] = [{"id": f"ep{i}", "start": a, "end": b} for i, (a, b) in enumerate((first, second))]
    return c


def _wages_case(wages: list[tuple], reason: str = "fired", **kw) -> dict:
    """One employment whose wage changes: (first day, last day, amount, type[, net or gross])."""
    c = _period_case(wages[0][0], wages[-1][1], termination_reason=reason, birth_year=1985, **kw)
    c["salary_tiers"] = [{"id": f"st{i}", "start": w[0], "end": w[1], "amount": str(w[2]), "type": w[3],
                          "net_or_gross": w[4] if len(w) > 4 else "gross"} for i, w in enumerate(wages)]
    return c


def _seven_day_case(rest_day: str, work_days: tuple = (0, 1, 2, 3, 4, 5, 6), **kw) -> dict:
    c = _period_case("2021-06-01", "2024-08-31", birth_year=1985, **{"wage": 45, "wage_type": "hourly", **kw})
    c["rest_day"] = rest_day
    c["work_patterns"][0]["work_days"] = list(work_days)
    return c


# Real-case bugs and their neighbours. 21.12.2026: the pension cause counted months before the
# 6-month waiting period ended (the age-21 date, from the birth year, fell before it), and the
# vacation cause said 16 months for 14.6 months worked. Neighbours: the age date after the
# waiting period, a woman (age 20), the industries with day-one pension,
# an insured worker, a break between periods, limitation cutting the period.
def _lodging_break_case(pattern: str, back: str, nights: int, cycle: int, name: str = "") -> dict:
    """Construction, slept on site; off from 2022-03-08 until `back`. The pattern, the wage and the
    lodging are entered as one period across the break."""
    return {**_period_case("2021-01-01", "2023-12-31", industry="construction", name=name),
            "employment_periods": [{"id": "ep0", "start": "2021-01-01", "end": "2022-03-07"},
                                   {"id": "ep1", "start": back, "end": "2023-12-31"}],
            "claim_document": {"lodging_place": "sites", "lodging_demand": "employer"},
            "lodging_input": {"periods": [{"id": "l", "start": "2021-01-01", "end": "2023-12-31",
                                           "pattern_type": pattern, "cycle_weeks": cycle,
                                           "visit_groups": [{"id": "v", "nights_per_visit": nights, "count": 1}]}]}}


_WAGES = {"daily": {"amount": "400", "type": "daily", "is_global": True}, "hourly": {"amount": "50", "type": "hourly"},
          "monthly": {"amount": "9000", "type": "monthly"}}

FAR_SITES = [
    {"place": "תל אביב", "days": 3, "distance_km": 120, "travel_minutes": 80},
    {"place": "חיפה", "start": "2023-06-01", "end": "2023-09-30", "days": 4, "days_unit": "month", "distance_km": 150,
     "travel_minutes": 110, "estimated": True, "origin": "pickup"},
    {"place": "לוד", "distance_km": 45},  # up to 50 km: nothing is due
    {"place": "עפולה", "days": 1},  # the distance was not stated: not claimed
]

# From an apartment on most days, from home on the day he came for the week
APARTMENT_SITES = [
    {"place": "אשדוד", "days": 1, "distance_km": 130, "travel_minutes": 95, "origin": "home"},
    {"place": "אשדוד", "end": "2023-12-31", "distance_km": 70, "travel_minutes": 50, "origin": "employer_apartment"},
    {"place": "אשדוד", "start": "2024-01-01", "distance_km": 65, "travel_minutes": 45, "origin": "own_apartment"},
]

REGRESSION_CASES: list[dict] = [
    _period_case("2022-07-21", "2023-10-07", birth_year=2002, name="pension waiting, age 21 before its end"),
    _period_case("2022-07-21", "2023-10-07", birth_year=2002, industry="cleaning", name="day-one industry"),
    _period_case("2022-07-21", "2023-10-07", birth_year=2002, industry="metal", name="metal, first months"),
    _period_case("2022-07-21", "2023-10-07", birth_year=2002, industry="agriculture", name="agriculture"),
    _period_case("2022-07-21", "2023-10-07", birth_year=2002, industry="garages", name="garages"),
    _period_case("2022-07-21", "2024-10-07", birth_year=2003, name="age 21 after the waiting period"),
    _period_case("2022-07-21", "2024-10-07", birth_year=2003, gender="female", name="woman, age 20"),
    _period_case("2022-07-21", "2023-10-07", birth_year=1990, name="insured at start",
                 right_specific_inputs={"pension": {"insured_at_start": True}}),
    _period_case("2016-03-15", "2023-10-07", birth_year=1990, filing_date="2026-12-01", name="limitation cuts the period"),
    _period_case("2022-07-21", "2023-10-07", birth_year=1990, termination_reason="resigned", name="resigned"),
    {**_period_case("2021-02-10", "2024-05-20", birth_year=1985, name="a break between periods"),
     "employment_periods": [{"id": "ep0", "start": "2021-02-10", "end": "2022-03-31"},
                            {"id": "ep1", "start": "2022-06-01", "end": "2024-05-20"}]},
    _period_case("2022-07-21", "2023-10-07", birth_year=2002, industry="cleaning", wage=38, wage_type="hourly",
                 name="cleaning hourly: pension and severance additions"),
    # 21.12.2026, צופאן: "כ-21 חודשים (1.73 שנים)" (days ÷ 30 and days ÷ 365; 21 ÷ 12 = 1.75), and
    # each period's months (user: "לסכם בסוף כל תקופה את מספר החודשים"). Neighbours: two salary
    # periods (net daily, as the real case), three (the table), a whole year, 360 days, a break,
    # limitation ("מתוכם ... שלא התיישנו").
    {**_period_case("2022-01-12", "2023-10-04", name="employment length: two salary periods"),
     "salary_tiers": [{"id": "st0", "start": "2022-01-12", "end": "2022-05-31", "amount": "500", "type": "daily",
                       "net_or_gross": "net"},
                      {"id": "st1", "start": "2022-06-01", "end": "2023-10-04", "amount": "550", "type": "daily",
                       "net_or_gross": "net"}]},
    {**_period_case("2022-01-12", "2023-10-04", name="employment length: three salary periods"),
     "salary_tiers": [{"id": "st0", "start": "2022-01-12", "end": "2022-05-31", "amount": "6500", "type": "monthly",
                       "net_or_gross": "gross"},
                      {"id": "st1", "start": "2022-06-01", "end": "2022-12-15", "amount": "7000", "type": "monthly",
                       "net_or_gross": "gross"},
                      {"id": "st2", "start": "2022-12-16", "end": "2023-10-04", "amount": "7500", "type": "monthly",
                       "net_or_gross": "gross"}]},
    _period_case("2022-03-01", "2023-02-28", name="employment length: a whole year"),
    _period_case("2022-03-01", "2023-02-23", name="employment length: 360 days"),
    {**_period_case("2021-02-10", "2024-05-20", name="employment length: a break"),
     "employment_periods": [{"id": "ep0", "start": "2021-02-10", "end": "2022-03-14"},
                            {"id": "ep1", "start": "2022-06-01", "end": "2024-05-20"}]},
    _period_case("2017-05-17", "2023-10-04", filing_date="2026-12-01", name="employment length: limitation"),
    # 22.12.2026: permit costs deducted from the wage (a cause with no calculation sheet) followed by a
    # cause with one: the checker read both as one cause and refused a right claim. Neighbours: every
    # cause that can come next (each industry's additions, the minimum wage, travel, lodging), a woman.
    *({**_period_case(start, "2025-10-04", birth_year=1990, industry=industry, gender=gender, wage=wage,
                      name=f"permit costs deducted, {industry}, {gender}, wage {wage}"),
       "claim_document": {"plaintiff_gender": gender, "defendant_gender": "female",
                          "permit_deduction": {"monthly_amount": 1500, "start": "", "end": ""}}}
      for start, industry, gender, wage in (
          ("2018-01-12", "cleaning", "male", 7000), ("2018-01-12", "metal", "male", 7000),
          ("2018-01-12", "garages", "female", 7000), ("2018-01-12", "construction", "male", 7000),
          ("2018-01-12", "halls", "male", 7000), ("2020-01-12", "agriculture", "female", 4000),
          ("2022-01-12", "general", "male", 4000))),
    # 22.12.2026: the travel cost below the cap, and the vacation threshold of a five-day week
    {**_period_case("2021-02-10", "2024-05-20", birth_year=1985, name="travel cost below the cap"),
     "travel_daily_fare": "17.5", "travel_route": "אוטובוס (6.50 ₪) ומונית שירות (11 ₪)"},
    {**_period_case("2021-02-10", "2024-05-20", birth_year=1985, industry="construction", name="far site, cost between the caps"),
     "travel_daily_fare": "30", "travel_distance_km": 45},
    {**_period_case("2015-02-10", "2024-05-20", birth_year=1985, industry="construction", name="sleeping on site, cheap trip home"),
     "claim_document": {"lodging_place": "sites", "lodging_demand": "employer", "home_travel_cost": "36"},
     "lodging_input": {"periods": [{"id": "l", "start": "2022-03-10", "end": "2023-06-30", "pattern_type": "weekly",
                                    "cycle_weeks": 1, "visit_groups": [{"id": "g", "nights_per_visit": 3, "count": 1}]}]},
     "travel_daily_fare": "15"},
    # 24.12.2026: slept on site outside construction, the travel was counted for every work day. The
    # reported case (general, home once a month) and its neighbours: every industry, weekly visits
    # with days travelled from home, a cycle, an apartment, a fare above the general rate, limitation
    *(_on_site_case(ind, "monthly", 22, name=f"sleeping on site, home once a month, {ind}")
      for ind in ("general", "cleaning", "agriculture", "gardening", "metal", "garages", "wood", "wood_large", "halls")),
    *(_on_site_case(ind, "weekly", 3, cost=cost, name=f"sleeping on site, home every week, {ind}, {cost}")
      for ind in ("general", "cleaning", "agriculture", "wood") for cost in ("36", "80")),
    _on_site_case("general", "weekly", 20, cycle=4, name="sleeping on site, a cycle of 4 weeks"),
    _on_site_case("general", "monthly", 22, place="employer_apartment", name="an apartment of the employer, general"),
    _on_site_case("general", "monthly", 22, place=None, name="lodging periods, place not stated, general"),
    _on_site_case("general", "monthly", 22, filing_date="2029-01-17", name="sleeping on site, general, limitation"),
    # 22.12.2026: a whole vacation day lost in the digits (125 of 166.67 days × 12 = 8.99999...).
    # Neighbours: a day more and a day less, a six-day week. Two breaks of up to 6 months (a longer one gives 240)
    *({**_period_case("2023-01-01", "2025-12-31", wage=50, wage_type="hourly", filing_date="2026-01-15",
                      name=f"vacation, exactly 9 days: break from {end}, week of {len(days)}"),
       "employment_periods": [{"id": "ep0", "start": "2023-01-01", "end": end},
                              {"id": "ep1", "start": "2024-08-01", "end": "2024-11-02"},
                              {"id": "ep2", "start": "2024-11-14", "end": "2025-12-31"}],
       "work_patterns": [{"id": "wp0", "start": "2023-01-01", "end": "2025-12-31", "pattern_type": "weekly_simple",
                          "work_days": days, "default_shifts": [{"start_time": "08:00:00", "end_time": "16:24:00"}],
                          "default_breaks": [], "per_day": {}}]}
      for end, days in (("2024-02-04", [0, 1, 2, 3, 4]), ("2024-02-05", [0, 1, 2, 3, 4]),
                        ("2024-02-01", [0, 1, 2, 3, 4]), ("2024-02-04", [0, 1, 2, 3, 4, 5]))),
    # 22.12.2026: fired near a year (recreation). Neighbours: both edges, an earlier employment
    # before a break of more than 6 months
    *(_period_case("2023-03-01", end, wage=50, wage_type="hourly", name=f"fired near a year: {end}")
      for end in ("2024-01-24", "2024-01-25", "2024-02-22", "2024-02-24", "2024-02-28", "2024-02-29")),
    *({**_period_case(a, d, wage=50, wage_type="hourly", name=f"fired near a year after a long break: {a}"),
       "employment_periods": [{"id": "ep0", "start": a, "end": b}, {"id": "ep1", "start": c, "end": d}]}
      for a, b, c, d in (("2021-01-01", "2022-12-31", "2023-09-01", "2024-08-10"),
                         ("2022-01-01", "2022-05-31", "2023-02-01", "2023-08-15"))),
    # 25.12.2026: fired near a year without notice in kind = a whole first year of recreation.
    # Neighbours: notice in kind, the toggle off, part time, a change of the day value, an industry
    # with no waiting period, a resignation, limitation
    *({**_period_case("2023-03-01", "2024-02-20", wage=8000, wage_type="monthly", name=f"first year of recreation: {name}"), **more}
      for name, more in (
          ("whole", {}), ("notice in kind", {"claim_document": {"no_prior_notice": False}}),
          ("off", {"right_specific_inputs": {"near_year_dismissal": {"recreation": False}}}),
          ("cleaning", {"industry": "cleaning"}), ("agriculture", {"industry": "agriculture"}),
          ("resigned", {"termination_reason": "resigned"}), ("limitation", {"filing_date": "2030-09-15"}))),
    _period_case("2023-03-01", "2024-02-20", wage=50, wage_type="hourly", name="first year of recreation: part time",
                 work_patterns=[{"id": "wp0", "start": "2023-03-01", "end": "2024-02-20", "pattern_type": "weekly_simple",
                                 "work_days": [0, 1, 2], "default_breaks": [],
                                 "default_shifts": [{"start_time": "08:00:00", "end_time": "16:24:00"}]}]),
    # 22.12.2026: monthly lodging that ends or starts in the middle of a week
    *({**_period_case("2024-01-01", "2024-04-30", industry="construction", wage=60, wage_type="hourly",
                      name=f"monthly lodging {start} to {end}"),
       "claim_document": {"lodging_place": "sites", "lodging_demand": "employer"},
       "lodging_input": {"periods": [{"id": "l", "start": start, "end": end, "pattern_type": "monthly",
                                      "cycle_weeks": 1, "visit_groups": [{"id": "v", "nights_per_visit": 4, "count": 4}]}]}}
      for start, end in (("2024-01-01", "2024-01-30"), ("2024-02-01", "2024-02-29"), ("2024-01-01", "2024-03-31"))),
    # 22.12.2026: cleaning, a right that is not claimed stays in the pension base
    *({**_period_case("2020-01-01", "2026-10-31", industry="cleaning", wage=40, wage_type="hourly",
                      name=f"cleaning, {off} not claimed"), "right_toggles": {off: {"enabled": False}}}
      for off in ("travel", "seniority_bonus", "recreation", "overtime")),
    # 22.12.2026: a worker under 18 below the youth minimum: the claim's minimum-wage table named the
    # construction order as its source ("שכר תעריפי, דרגה youth"). Neighbours: monthly pay, construction.
    {**_period_case("2022-02-10", "2024-05-20", birth_year=2007, name="youth below the minimum, hourly"),
     "salary_tiers": [{"id": "st0", "start": "2022-02-10", "end": "2024-05-20", "amount": "18", "type": "hourly",
                       "net_or_gross": "gross"}]},
    _period_case("2022-02-10", "2024-05-20", birth_year=2007, wage=3000, name="youth below the minimum, monthly"),
    # 24.12.2026: the form refused a worker who started under 18, so such a case was never calculated.
    # He starts at 13-14 and passes 16, 17, 18 and the pension age (21) within one employment.
    _period_case("2020-01-15", "2026-10-31", birth_year=2006, wage=200, wage_type="daily",
                 name="started at 13-14, birth year only"),
    # Vacation under 18 (§27, 24.12.2026): the claim period holds minor years, the split year and adult years
    *({**_period_case("2022-02-10", "2025-05-20", birth_year=2006, wage=250, wage_type="daily", industry=ind,
                      name=f"turned 18 inside the claim period, {ind}"),
       "personal_details": {"id_number": "000000018", "first_name": "משה", "last_name": "כהן",
                            "birth_year": 2006, "birth_date": "2006-06-15"}} for ind in ("general", "construction")),
    {**_period_case("2022-02-10", "2024-05-20", birth_year=2007, industry="construction", name="youth, construction"),
     "salary_tiers": [{"id": "st0", "start": "2022-02-10", "end": "2024-05-20", "amount": "18", "type": "hourly",
                       "net_or_gross": "gross"}]},
    # 24.12.2026: the gross-up deducted national insurance and health tax from a resident under 18.
    # Neighbours: every residency (the others pay at any age), wage types, credit points that cover
    # the tax (nothing is deducted), fictitious payslips (pension share), birth year only
    *({**_period_case("2021-06-01", "2024-05-20", birth_year=2005, wage_type=t,
                      name=f"net wage, turned 18 in 09/2023, {res}, {t} {w}, {pts} points, {slips}, {born}"),
       "personal_details": {"id_number": "000000018", "first_name": "משה", "last_name": "כהן", "birth_year": 2005,
                            "birth_date": born, "residency": res, "tax_credit_points": pts},
       "salary_tiers": [{"id": "st0", "start": "2021-06-01", "end": "2024-05-20", "amount": str(w), "type": t,
                         "net_or_gross": "net"}],
       "claim_document": {"plaintiff_gender": "male", "defendant_gender": "female", "payslips": slips}}
      for res, t, w, pts, slips, born in (
          ("resident", "monthly", 9000, 0, "none", "2005-09-14"),
          ("resident", "daily", 450, 2.25, "fictitious", "2005-09-14"),
          ("resident", "monthly", 4000, 3.25, "none", "2005-09-14"),
          ("resident", "hourly", 45, 2.25, "none", None),
          ("non_resident", "monthly", 9000, 0, "none", "2005-09-14"),
          ("area", "monthly", 9000, 0, "none", "2005-09-14"))),
    # 24.12.2026: a full birth date: the youth share changes in the middle of a month (16, 17 and 18),
    # with every wage type, a wage between two shares, and an industry minimum
    *({**_period_case("2022-02-10", "2024-05-20", birth_year=2006, wage=w, wage_type=t, industry=ind,
                      name=f"birthday in the middle of a month, {ind}, {t} {w}"),
       "personal_details": {"id_number": "000000018", "first_name": "משה", "last_name": "כהן",
                            "birth_year": 2006, "birth_date": "2006-03-11"}}
      for w, t, ind in ((18, "hourly", "general"), (24, "hourly", "general"), (150, "daily", "general"),
                        (3000, "monthly", "general"), (18, "hourly", "construction"), (18, "hourly", "cleaning"))),
    # 24.12.2026: a minor's monthly wage was divided by 182 hours, so his hourly wage was up to 5% below
    # the youth hourly minimum (1/173). Neighbours: 40 / 42 / 48 weekly hours and part time, a wage below,
    # just above and far above the minimum, net, not global, turning 18 inside a month, construction
    *({**_period_case("2022-02-10", "2024-05-20", birth_year=2006, wage=w, industry=ind,
                      name=f"minor, monthly {w} {ng}, {len(days)} days to {end}, {ind}, global {glob}"),
       "personal_details": {"id_number": "000000018", "first_name": "משה", "last_name": "כהן",
                            "birth_year": 2006, "birth_date": "2006-03-11"},
       "work_patterns": [{"id": "wp0", "start": "2022-02-10", "end": "2024-05-20", "pattern_type": "weekly_simple",
                          "work_days": days, "default_shifts": [{"start_time": "08:00:00", "end_time": f"{end}:00"}],
                          "default_breaks": []}],
       "salary_tiers": [{"id": "st0", "start": "2022-02-10", "end": "2024-05-20", "amount": str(w), "type": "monthly",
                         "net_or_gross": ng, "is_global": glob}]}
      for w, ng, end, days, ind, glob in (
          (3000, "gross", "16:00", [0, 1, 2, 3, 4], "general", None), (3000, "gross", "18:00", [0, 1, 2, 3, 4], "general", None),
          (4700, "gross", "16:24", [0, 1, 2, 3, 4], "general", None), (9000, "gross", "18:00", [0, 1, 2, 3, 4], "general", None),
          (9000, "net", "18:00", [0, 1, 2, 3, 4], "general", None), (9000, "gross", "16:00", [0, 1, 2, 3, 4, 5], "general", False),
          (1500, "gross", "12:00", [0, 1, 2, 3, 4], "general", None), (9000, "gross", "18:00", [0, 1, 2, 3, 4], "construction", None))),
    # 24.12.2026: a minor's daily / per-shift wage was divided by 8.4 hours in a 5-day week although his full
    # day is 8. Neighbours: global, net, below the minimum, two shifts a day, the pattern average, six days,
    # part time, a minor throughout, turning 18 inside a month, two wage tiers
    *({**_period_case("2022-02-10", "2024-05-20", birth_year=int(born[:4]), wage=w, industry=ind,
                      name=f"minor, {t} {w} {ng}, {len(days)} days, {'+'.join(a + '-' + b for a, b in shifts)}, "
                           f"{ind}, global {glob}, {basis}, born {born}, {len(tiers)} tiers"),
       "personal_details": {"id_number": "000000018", "first_name": "משה", "last_name": "כהן",
                            "birth_year": int(born[:4]), "birth_date": born},
       "work_patterns": [{"id": "wp0", "start": "2022-02-10", "end": "2024-05-20", "pattern_type": "weekly_simple",
                          "work_days": days, "default_breaks": [],
                          "default_shifts": [{"start_time": f"{a}:00", "end_time": f"{b}:00"} for a, b in shifts]}],
       "salary_tiers": [{"id": f"st{k}", "start": a, "end": b, "amount": str(w + 50 * k), "type": t,
                         "net_or_gross": ng, "is_global": glob, "day_hours_basis": basis}
                        for k, (a, b) in enumerate(tiers)]}
      for w, t, ng, days, shifts, ind, glob, basis, born, tiers in (
          (400, "daily", "gross", WEEK5, DAY10, "general", False, None, "2006-03-12", ONE_TIER),
          (400, "daily", "gross", WEEK5, DAY10, "general", True, None, "2006-03-12", ONE_TIER),
          (400, "daily", "gross", WEEK5, DAY10, "general", False, None, "2006-12-12", ONE_TIER),
          (400, "daily", "gross", WEEK5, DAY10, "general", True, None, "2006-12-12", ONE_TIER),
          (400, "daily", "net", WEEK5, DAY10, "general", True, None, "2006-03-12", ONE_TIER),
          (400, "daily", "net", WEEK5, DAY10, "general", False, None, "2006-12-12", TWO_TIERS),
          (400, "daily", "gross", WEEK5, DAY10, "construction", True, None, "2006-03-12", TWO_TIERS),
          (150, "daily", "gross", WEEK5, DAY10, "general", False, None, "2006-03-12", ONE_TIER),
          (400, "daily", "gross", WEEK5, DAY10, "general", True, "average", "2006-03-12", ONE_TIER),
          (400, "daily", "gross", [0, 1, 2, 3, 4, 5], DAY10, "general", True, None, "2006-03-12", ONE_TIER),
          (250, "daily", "gross", WEEK5, [("08:00", "13:00")], "general", False, None, "2006-03-12", ONE_TIER),
          (400, "per_shift", "gross", WEEK5, DAY10, "general", True, None, "2006-03-12", ONE_TIER),
          (220, "per_shift", "gross", WEEK5, [("06:00", "11:00"), ("13:00", "18:00")], "general", True, None,
           "2006-03-12", ONE_TIER),
          # a day of an hourly wage (vacation, holidays) too: 8 hours, not 8.4
          (40, "hourly", "gross", WEEK5, DAY10, "general", None, None, "2006-03-12", ONE_TIER),
          (40, "hourly", "gross", WEEK5, DAY10, "general", None, None, "2006-12-12", TWO_TIERS),
          (40, "hourly", "net", WEEK5, DAY10, "general", None, None, "2006-03-12", ONE_TIER),
          (18, "hourly", "gross", WEEK5, DAY10, "cleaning", None, None, "2006-12-12", ONE_TIER),
          (40, "hourly", "gross", [0, 1, 2, 3, 4, 5], DAY10, "general", None, None, "2006-03-12", ONE_TIER),
          (40, "hourly", "gross", WEEK5, [("08:00", "13:00")], "general", None, None, "2006-03-12", ONE_TIER))),
    # 24.12.2026: overtime under 18 counts from 8 hours a day and 40 a week. He turns 18 on a Tuesday
    # inside the period; every wage type, five and six days, night shifts, halls (night day of 6 hours)
    *({**(_night_case if night else _period_case)("2023-01-01", "2024-12-31", wage=w, wage_type=t, industry=ind,
                                                  name=f"overtime under 18, {ind}, {t}, {len(days)} days, night {night}"),
       "personal_details": {"id_number": "000000018", "first_name": "משה", "last_name": "כהן",
                            "birth_year": 2006, "birth_date": "2006-03-12"},
       **({} if night else {"work_patterns": [{
           "id": "wp0", "start": "2023-01-01", "end": "2024-12-31", "pattern_type": "weekly_simple", "work_days": days,
           "default_shifts": [{"start_time": "07:00:00", "end_time": "16:30:00"}], "default_breaks": [], "per_day": {}}]})}
      for w, t, ind, days, night in (
          (40, "hourly", "general", [0, 1, 2, 3, 4], False), (400, "daily", "general", [0, 1, 2, 3, 4], False),
          (7000, "monthly", "general", [0, 1, 2, 3, 4, 5], False), (40, "hourly", "construction", [0, 1, 2, 3, 4, 5], False),
          (40, "hourly", "general", [0, 1, 2, 3, 4], True), (40, "hourly", "halls", [0, 1, 2, 3, 4], True))),
    # 22.12.2026: recreation in metal with more than 20 workers, never below the general table
    _period_case("2018-01-01", "2025-12-31", industry="metal", name="metal, more than 20 workers",
                 right_specific_inputs={"industry": {"employer_size": "large"}}),
    # 22.12.2026: the last night shift of a period that ends with its month, assigned to the next day,
    # made a row for a month the period does not have. Neighbours: every wage type, an end in the middle
    # of a month, a break, a wage rise and a new pattern on the 1st, monthly lodging, limitation
    *(_night_case("2023-01-01", "2024-01-31", wage=w, wage_type=t, name=f"last night of a month, {t}")
      for t, w in (("monthly", 7000), ("hourly", 40), ("daily", 400), ("per_shift", 400))),
    _night_case("2023-01-01", "2024-01-31", industry="cleaning", name="last night of a month, cleaning"),
    _night_case("2023-01-01", "2024-01-17", name="last night in the middle of a month"),
    *({**_night_case("2022-01-02", "2024-06-30", name=f"last night before a break until {b}"),
       "employment_periods": [{"id": "ep0", "start": "2022-01-02", "end": "2024-01-31"},
                              {"id": "ep1", "start": b, "end": "2024-06-30"}]}
      for b in ("2024-02-15", "2024-03-03")),
    {**_night_case("2023-01-01", "2024-06-30", name="last night before a wage rise"),
     "salary_tiers": [{"id": "st0", "start": "2023-01-01", "end": "2024-01-31", "amount": "7000", "type": "monthly",
                       "net_or_gross": "gross"},
                      {"id": "st1", "start": "2024-02-01", "end": "2024-06-30", "amount": "9000", "type": "monthly",
                       "net_or_gross": "gross"}]},
    {**_night_case("2023-01-01", "2024-06-30", name="last night before a day pattern"),
     "work_patterns": [_night_case("2023-01-01", "2024-01-31")["work_patterns"][0],
                       {**_period_case("2024-02-01", "2024-06-30")["work_patterns"][0], "id": "wp1"}]},
    {**_night_case("2024-01-01", "2024-04-30", industry="construction", name="last night of a month, monthly lodging"),
     "claim_document": {"lodging_place": "sites", "lodging_demand": "employer"},
     "lodging_input": {"periods": [{"id": "l", "start": "2024-01-01", "end": "2024-04-30", "pattern_type": "monthly",
                                    "cycle_weeks": 1, "visit_groups": [{"id": "v", "nights_per_visit": 4, "count": 4}]}]}},
    _night_case("2017-01-01", "2024-01-31", name="last night of a month, limitation"),
    # 22.12.2026: a weekly pattern with no whole calendar week had a distorted job scope (half-time
    # for 5 days = 70%, and a wage completion that is not due). Neighbours: a whole week, two days,
    # days without a work day, an employment of 5 days, own shifts and breaks per day, a daily wage
    *(_short_pattern_case(a, b, name=f"short pattern {a} to {b}")
      for a, b in (("2024-06-02", "2024-06-06"), ("2024-06-02", "2024-06-08"), ("2024-06-05", "2024-06-06"),
                   ("2024-06-07", "2024-06-08"), ("2024-06-05", "2024-06-14"))),
    _short_pattern_case("2024-06-02", "2024-06-06", wage=250, wage_type="daily", name="short pattern, daily wage"),
    _short_pattern_case("2024-06-02", "2024-06-06", name="short pattern, own shifts and breaks", own_day=True),
    {**_period_case("2024-06-02", "2024-06-06", wage=3500, name="short pattern, the whole employment"),
     "work_patterns": _short_pattern_case("2024-06-02", "2024-06-06")["work_patterns"][1:]},
    # 22.12.2026, חמאיל: the gross wage layout the user approved on 21.12 (one line per tax year,
    # gross values only) reached only a net wage with several salary periods; one net wage got the
    # whole gross-up step by step, the net repeated in every tax year. Neighbours: every wage type,
    # a net wage below the minimum, two periods, a break, limitation, the employee pension share
    *(_net_case(start, end, wage=w, wage_type=t, name=f"net wage grossed up, {t} {w}, {start}")
      for start, end, t, w in (("2019-07-01", "2024-12-31", "daily", 500), ("2021-03-01", "2024-06-30", "hourly", 40),
                               ("2021-03-01", "2024-06-30", "monthly", 9000), ("2022-01-01", "2024-06-30", "per_shift", 450),
                               ("2019-07-01", "2024-12-31", "daily", 200), ("2016-01-01", "2024-12-31", "daily", 500))),
    {**_net_case("2019-07-01", "2024-12-31", name="net wage grossed up, two periods"),
     "salary_tiers": [{"id": "st0", "start": "2019-07-01", "end": "2022-06-30", "amount": "450", "type": "daily",
                       "net_or_gross": "net"},
                      {"id": "st1", "start": "2022-07-01", "end": "2024-12-31", "amount": "500", "type": "daily",
                       "net_or_gross": "net"}]},
    {**_net_case("2019-07-01", "2024-12-31", name="net wage grossed up, a break"),
     "employment_periods": [{"id": "ep0", "start": "2019-07-01", "end": "2021-03-31"},
                            {"id": "ep1", "start": "2021-07-01", "end": "2024-12-31"}]},
    {**_net_case("2021-03-01", "2024-06-30", name="net wage grossed up, fictitious payslips"),
     "claim_document": {"plaintiff_gender": "male", "defendant_gender": "female", "payslips": "fictitious"}},
    # 24.12.2026: a break after midnight was placed on the day the shift started, outside the shift,
    # and was never subtracted. Neighbours: every wage type, a break before / across midnight, a
    # break late in the night, a shift that starts after midnight, industries
    *(_night_break_case(("18:00", "06:30"), ("00:00", "00:30"), wage=w, wage_type=t, name=f"break after midnight, {t}")
      for t, w in (("monthly", 9000), ("hourly", 45), ("daily", 450), ("per_shift", 450))),
    *(_night_break_case(shift, brk, wage=9000, name=f"night break {brk[0]} in {shift[0]}-{shift[1]}")
      for shift, brk in ((("18:00", "06:30"), ("22:00", "22:30")), (("18:00", "06:30"), ("23:45", "00:15")),
                         (("22:00", "07:00"), ("02:15", "02:45")), (("00:30", "10:00"), ("05:00", "05:30")))),
    *(_night_break_case(("19:00", "07:00"), ("00:45", "01:15"), wage=9000, industry=ind,
                        name=f"break after midnight, {ind}") for ind in ("construction", "cleaning", "halls")),
    # 24.12.2026: global pay below the minimum: overtime hours claimed in full on the minimum-based wage
    # were also in the salary completion, so their gap was claimed twice. Neighbours: every wage type,
    # five and six days, work on the rest day, two shifts a day, net, a tariff and an industry minimum,
    # a minor, part time with a long day, limitation
    *(_global_low_case(name, **kw) for name, kw in (
        ("monthly 3000, 5 days", {}),
        ("monthly 3000, 6 days", {"days": [0, 1, 2, 3, 4, 5]}),
        ("monthly 3000, rest day", {"days": [0, 1, 2, 3, 4, 6]}),
        ("daily 200, 5 days", {"wage": 200, "wage_type": "daily"}),
        ("daily 180, 6 days", {"wage": 180, "wage_type": "daily", "days": [0, 1, 2, 3, 4, 5]}),
        ("daily 180, rest day", {"wage": 180, "wage_type": "daily", "days": [0, 1, 2, 3, 4, 6]}),
        ("per shift 200", {"wage": 200, "wage_type": "per_shift"}),
        ("per shift 100, two a day", {"wage": 100, "wage_type": "per_shift", "shifts": [("06:00", "11:00"), ("14:00", "19:00")]}),
        ("monthly 2500 net", {"wage": 2500, "ng": "net"}),
        ("monthly 5000, construction tariff", {"wage": 5000, "industry": "construction"}),
        ("monthly 3000, cleaning", {"industry": "cleaning"}),
        ("monthly 2000, minor", {"wage": 2000, "birth_year": 2006}),
        ("monthly 1500, three long days", {"wage": 1500, "days": [0, 2, 4], "shifts": [("07:00", "19:00")]}),
        ("monthly 3000, limitation", {"filing_date": "2029-12-01"}),
    )),
    # worked on some of the holidays, one of them in one year only (user, 24.12.2026)
    *[_period_case("2021-06-01", "2024-08-31", birth_year=1985, industry=ind, wage=wage, wage_type=kind,
                   name=f"some holidays worked, {ind} {kind}", worked_holidays=["pesach", "yom_haatzmaut"],
                   worked_holiday_exceptions=[{"year": 2023, "holiday_id": "pesach", "worked": False},
                                              {"year": 2024, "holiday_id": "shavuot", "worked": True}])
      for ind, wage, kind in (("general", 40, "hourly"), ("construction", 400, "daily"), ("garages", 9000, "monthly"))],
    # 24.12.2026: monthly lodging entered across a break got nights inside the break. Neighbours:
    # weekly lodging, two weeks a cycle, a break inside one month, a break of over 6 months
    *(_lodging_break_case(pat, back, nights, cycle, name=f"{pat} lodging over a break until {back}, cycle {cycle}")
      for pat, back, nights, cycle in (("monthly", "2022-06-01", 15, 1), ("monthly", "2022-03-20", 15, 1),
                                       ("monthly", "2022-12-01", 15, 1), ("weekly", "2022-06-01", 3, 1),
                                       ("monthly", "2022-03-09", 15, 1), ("monthly", "2022-03-20", 5, 1),
                                       ("weekly", "2022-03-09", 3, 1), ("weekly", "2022-03-20", 13, 3), ("weekly", "2022-06-01", 13, 3),
                                       ("weekly", "2022-03-20", 8, 2))),
    # a day of a monthly wage is a legal full day, not the pattern average (user, 24.12.2026).
    # Neighbours: net / gross, days of different lengths, one long length, part time, 5 and 6 days,
    # industries, a wage cut for absences
    *[_monthly_day_case(name, days, **kw) for name, days, kw in MONTHLY_DAY_CASES],
    # 24.12.2026, survey of the templates against the skills. The vacation week in which the pattern
    # changed was the union of both patterns; the wording read time-barred or irrelevant data
    {**_period_case("2021-03-01", "2024-07-31", name="the pattern changes in mid-week"),
     "work_patterns": [{"id": f"wp{i}", "start": a, "end": b, "pattern_type": "weekly_simple", "work_days": days,
                        "default_shifts": [{"start_time": "08:00:00", "end_time": "16:24:00"}], "default_breaks": []}
                       for i, (a, b, days) in enumerate((("2021-03-01", "2022-06-14", [0, 1, 2, 3, 4]),
                                                         ("2022-06-15", "2024-07-31", [1, 2, 3, 4, 5])))]},
    {**_long_day_case("2021-03-01", "2024-07-31", name="monthly wage marked not global"),
     "salary_tiers": [{"id": "st0", "start": "2021-03-01", "end": "2024-07-31", "amount": "9000", "type": "monthly",
                       "net_or_gross": "gross", "is_global": False}]},
    *({**_long_day_case("2021-03-01", "2024-07-31", name=f"net wage in the {name} period only", gender=gender),
       "salary_tiers": [{"id": f"st{i}", "start": a, "end": b, "amount": "480", "type": "daily", "net_or_gross": kind}
                        for i, (a, b, kind) in enumerate((("2021-03-01", "2022-06-30", kinds[0]),
                                                          ("2022-07-01", "2024-07-31", kinds[1])))]}
      for name, gender, kinds in (("first", "male", ("net", "gross")), ("second", "female", ("gross", "net")))),
    _long_day_case("2022-01-10", "2023-08-20", birth_year=1985, gender="female", termination_reason="resigned",
                   name="a woman who resigned"),
    {**_on_site_case("construction", "monthly", 20, name="one month of lodging"),
     "lodging_input": {"periods": [{"id": "l", "start": "2023-02-01", "end": "2023-02-28", "pattern_type": "monthly",
                                    "cycle_weeks": 1, "visit_groups": [{"id": "g", "nights_per_visit": 5, "count": 4}]}]}},
    # 24.12.2026, the conflicts decided after Nevo. A break of more than six months: the order's severance
    # contributions for the short employment, notice by the last employment only, no severance delay on
    # contributions. Neighbours: the short one first or last, resigned, a short break, limitation
    *(_two_jobs_case(a, b, reason, name=f"two employments, {name}", **kw) for name, a, b, reason, kw in (
        ("short second", ("2020-01-01", "2022-06-30"), ("2023-03-01", "2023-10-31"), "fired", {}),
        ("short first", ("2021-01-01", "2021-09-30"), ("2022-06-01", "2024-05-31"), "fired", {}),
        ("short second, resigned", ("2020-01-01", "2022-06-30"), ("2023-03-01", "2023-10-31"), "resigned", {}),
        ("short second, construction", ("2020-01-01", "2022-06-30"), ("2023-03-01", "2023-10-31"), "fired",
         {"industry": "construction", "wage": 9000}),
        ("short second, metal", ("2020-01-01", "2022-06-30"), ("2023-03-01", "2023-10-31"), "fired", {"industry": "metal"}),
        ("short second, cleaning", ("2020-01-01", "2022-06-30"), ("2023-03-01", "2023-10-31"), "fired", {"industry": "cleaning"}),
        ("short first, partly barred", ("2019-06-01", "2020-04-30"), ("2021-01-01", "2024-05-31"), "fired", {}),
        ("a short break", ("2020-01-01", "2022-06-30"), ("2022-10-01", "2023-05-31"), "fired", {}))),
    # an uninsured worker's first six months, a duty of the industry order from the first day
    *(_period_case("2016-04-01", "2018-06-30", birth_year=1985, industry=ind, filing_date="2022-12-01",
                   name=f"first months in 2016, {ind}") for ind in ("metal", "garages", "agriculture", "gardening")),
    # a seven-day worker is paid for a holiday on his own rest day, whichever day it is
    *(_seven_day_case(rest, name=f"seven days, rest day {rest}") for rest in ("saturday", "friday", "sunday")),
    _seven_day_case("friday", (0, 1, 2, 3, 4, 6), name="six days, rest day friday"),
    _seven_day_case("saturday", industry="construction", wage=400, wage_type="daily", name="seven days, construction"),
    # a global daily wage with long days: some overtime at the base rate, some not paid at all
    {**_seven_day_case("saturday", (0, 1, 2, 3, 4, 5), name="global daily wage, some overtime at the base rate"),
     "work_patterns": [{"id": "wp0", "start": "2021-06-01", "end": "2024-08-31", "pattern_type": "weekly_simple",
                        "work_days": [0, 1, 2, 3, 4, 5], "default_breaks": [],
                        "default_shifts": [{"start_time": "07:00:00", "end_time": "17:00:00"}]}],
     "salary_tiers": [{"id": "st0", "start": "2021-06-01", "end": "2024-08-31", "amount": "450", "type": "daily",
                       "net_or_gross": "gross", "is_global": True}]},
    # the whole work ended more than seven years before the claim
    _long_day_case("2014-01-01", "2017-06-30", birth_year=1980, name="wholly time-barred"),
    # a monthly wage cut for the holidays, with holiday pay claimed
    {**_period_case("2021-03-01", "2024-07-31", birth_year=1985, name="monthly wage cut for absences"),
     "salary_tiers": [{"id": "st0", "start": "2021-03-01", "end": "2024-07-31", "amount": "9000", "type": "monthly",
                       "net_or_gross": "gross", "absence_deduction": True, "absence_divisor_days": "21"}]},
    # monthly lodging in a part of a month: only the trips made, the other days from home
    *({**_on_site_case(ind, "monthly", n, name=f"lodging in a part of a month, {name}"),
       "lodging_input": {"periods": [{"id": "l", "start": a, "end": b, "pattern_type": "monthly", "cycle_weeks": 1,
                                      "visit_groups": [{"id": "g", "nights_per_visit": n, "count": k}]}]}}
      for name, ind, a, b, n, k in (
          ("construction", "construction", "2022-03-10", "2022-05-20", 5, 4), ("general", "general", "2022-03-10", "2022-05-20", 22, 1),
          ("halls", "halls", "2022-03-01", "2022-04-12", 5, 2), ("two weeks", "construction", "2022-03-06", "2022-03-19", 5, 4))),
    # 24.12.2026: prior notice gave every worker the monthly-wage table (§3). An hourly / daily worker is
    # under §4 of the law. Neighbours: every wage type, each year of §4, under and over a year for §3
    *[_period_case("2022-01-01", end, wage=wage, wage_type=kind, name=f"prior notice, {kind} until {end}")
      for kind, wage in (("hourly", 45), ("daily", 400), ("per_shift", 400), ("monthly", 9000))
      for end in ("2022-08-31", "2023-05-31", "2024-06-30", "2025-03-31")],
    # 25.12.2026: with no cause left between "פיצויי פיטורים שלא כדין" and the causes the program adds
    # after the template's, dropping the first deleted the added ones: the claim summed the travel
    # and had no cause for it. Neighbours: every added cause, by a short employment or by the toggles
    *({**_long_day_case("2023-01-01", "2023-01-25", termination_reason="other_stop", name=f"only added causes, {name}", **kw),
       "worked_on_holidays": True}
      for name, kw in (("travel", {}), ("below the minimum wage", {"wage": 25, "wage_type": "hourly"}),
                       ("construction", {"industry": "construction", "wage": 25, "wage_type": "hourly"}),
                       ("metal", {"industry": "metal", "wage": 9000}))),
    # 25.12.2026: the severance's determining wage was the average of 12 months when the wage changed in the
    # last year. It is the last wage for the whole employment; before a reduction, the wage on its eve.
    # Neighbours: every wage type, net pay, a mid-month and a last-month rise, two reductions, a reduction
    # made up for later, a rise of the minimum wage alone, the industries, a break, each termination reason
    *[_wages_case([("2019-01-01", "2023-06-30", a, kind), ("2023-07-01", "2023-12-31", b, kind)],
                  name=f"last wage, {kind} {a} to {b}")
      for kind, a, b in (("monthly", 7000, 8000), ("monthly", 9000, 8000), ("hourly", 45, 55), ("hourly", 55, 45),
                         ("daily", 400, 480), ("daily", 480, 400), ("per_shift", 400, 480), ("per_shift", 480, 400))],
    *[_wages_case([("2019-01-01", "2023-06-30", a, "monthly"), ("2023-07-01", "2023-12-31", b, "monthly")],
                  industry=ind, name=f"last wage, {ind} {a} to {b}")
      for ind in ("construction", "cleaning", "agriculture", "metal") for a, b in ((8000, 9500), (9500, 8000))],
    *[_wages_case([("2019-01-01", "2023-06-30", 9000, "monthly"), ("2023-07-01", "2023-12-31", 8000, "monthly")],
                  reason, name=f"last wage, reduced, {reason}") for reason in ("resigned_as_fired", "resigned")],
    _wages_case([("2020-01-01", "2024-06-30", 6000, "monthly", "net")], name="last wage, same net, gross by tax year"),
    _wages_case([("2020-01-01", "2023-06-30", 7000, "monthly", "net"), ("2023-07-01", "2024-06-30", 6000, "monthly", "net")],
                name="last wage, net reduced"),
    _wages_case([("2020-01-01", "2023-08-14", 7000, "monthly"), ("2023-08-15", "2023-08-31", 8000, "monthly")],
                name="last wage, rise in the middle of the last month"),
    _wages_case([("2020-01-01", "2023-07-31", 7000, "monthly"), ("2023-08-01", "2023-08-10", 8000, "monthly")],
                name="last wage, rise in a partial last month"),
    _wages_case([("2018-01-01", "2020-06-30", 10000, "monthly"), ("2020-07-01", "2022-06-30", 9000, "monthly"),
                 ("2022-07-01", "2023-08-31", 8000, "monthly")], name="last wage, two reductions"),
    _wages_case([("2018-01-01", "2020-06-30", 8000, "monthly"), ("2020-07-01", "2022-06-30", 7000, "monthly"),
                 ("2022-07-01", "2023-08-31", 8500, "monthly")], name="last wage, a reduction made up for"),
    _wages_case([("2020-01-01", "2023-06-30", 25, "hourly")], name="last wage, only the minimum wage rose"),
    {**_wages_case([("2018-01-01", "2020-06-30", 9000, "monthly"), ("2020-07-01", "2021-12-31", 8000, "monthly"),
                    ("2022-01-01", "2024-06-30", 7500, "monthly")], name="last wage, a break of seven months"),
     "employment_periods": [{"id": "ep0", "start": "2018-01-01", "end": "2021-05-31"},
                            {"id": "ep1", "start": "2022-01-01", "end": "2024-06-30"}]},
    # 25.12.2026, the edge bank (edge_bank.py). A training fund deposit was taken off twice in the Excel,
    # so the file was refused. Neighbours: every industry with a fund
    *({**_period_case("2021-01-01", "2022-12-31", industry=ind, wage=10000, birth_year=1985, name=f"training fund deposit, {ind}"),
       "seniority_input": {"method": "prior_plus_pattern", "prior_months": 40},
       "right_toggles": {"training_fund": {"enabled": True}}, "deductions_input": {"training_fund": 500}}
      for ind in ("construction", "cleaning", "agriculture", "gardening")),
    # a short employment before a long break, its severance contributions partly or wholly time-barred:
    # the Excel's total was the full sum. Neighbours: a woman, construction (its own rate)
    *({**_period_case(a, d, wage=10000, birth_year=1985, filing_date=filed, name=f"short employment barred, {name}", **kw),
       "employment_periods": [{"id": "ep0", "start": a, "end": b}, {"id": "ep1", "start": c, "end": d}]}
      for name, a, b, c, d, filed, kw in (
          ("partly", "2018-09-01", "2019-07-31", "2020-03-01", "2022-02-28", "2026-12-01", {}),
          ("partly, a woman", "2018-09-01", "2019-07-31", "2020-03-01", "2022-02-28", "2026-12-01", {"gender": "female"}),
          ("partly, construction", "2018-09-01", "2019-07-31", "2020-03-01", "2022-02-28", "2026-12-01", {"industry": "construction"}),
          ("wholly", "2021-01-01", "2021-09-30", "2022-05-01", "2024-04-30", "2029-06-10", {}))),
    # yearly additions, a year of a monthly wage beside a year paid by work days: the claim's own check
    # left out the first kind of line and refused a right claim. Neighbours: the order, the industries
    *({**_period_case("2021-03-01", "2024-06-30", industry=ind, birth_year=1985, name=f"additions by month and by day, {ind}, {x[2]} first"),
       "salary_tiers": [{"id": f"st{i}", "start": s, "end": e, "amount": amount, "type": kind, "net_or_gross": "gross"}
                        for i, (s, e, amount, kind) in enumerate((("2021-03-01", "2022-08-15", *x[1:3]), ("2022-08-16", "2024-06-30", *x[3:5])))]}
      for ind in ("agriculture", "gardening")
      for x in ((0, "7000", "monthly", "45", "hourly"), (0, "400", "daily", "7500", "monthly"))),
    # a woman: who resigned as dismissed ("ממנה כי ימשיך"), whose net wage is grossed up, who was paid for
    # a part of the overtime of a global daily wage ("לא קיבל כל תשלום" beside a payment)
    _long_day_case("2021-02-10", "2024-05-20", gender="female", birth_year=1985, termination_reason="resigned_as_fired",
                   name="a woman who resigned as dismissed", claim_document={
                       "plaintiff_gender": "female", "defendant_gender": "female", "resignation_reason": "wage_withholding"}),
    *({**_period_case("2021-06-01", "2024-08-31", gender=gender, birth_year=1985, name=f"global daily wage, overtime paid in part, {gender}"),
       "work_patterns": [{"id": "wp0", "start": "2021-06-01", "end": "2024-08-31", "pattern_type": "weekly_simple",
                          "work_days": [0, 1, 2, 3, 4, 5], "default_breaks": [],
                          "default_shifts": [{"start_time": "07:00:00", "end_time": "17:00:00"}]}],
       "salary_tiers": [{"id": "st0", "start": "2021-06-01", "end": "2024-08-31", "amount": "450", "type": "daily",
                         "net_or_gross": "gross", "is_global": True}],
       "deductions_input": {"overtime": 3000}} for gender in ("male", "female")),
    # 25.12.2026: renovation worker (his own grades, אש"ל per work day) and who demanded the lodging.
    # Neighbours: every grade, both orders, meals not stated, a foreman, limitation, each lodging basis
    *(_period_case(start, end, industry="construction", wage=wage, wage_type=t, birth_year=1985, gender=gender,
                   is_renovation_worker=True, employer_meal_days=meals, is_construction_foreman=foreman,
                   seniority_input={"method": "prior_plus_pattern", "prior_months": prior},
                   name=f"renovation, {prior} months before, {wage} {t}, meals {meals}, foreman {foreman}, from {start}")
      for start, end, wage, t, gender, meals, foreman, prior in (
          ("2021-02-01", "2025-10-31", 25, "hourly", "male", 0, False, 0),
          ("2021-02-10", "2025-10-20", 250, "daily", "female", None, False, 70),
          ("2016-01-01", "2022-05-31", 5000, "monthly", "male", 3, False, 100),
          ("2023-01-01", "2025-06-30", 300, "daily", "male", 5, True, 130))),
    # 25.12.2026: a renovation worker's travel time beyond 50 km. Neighbours: every wage kind, several sites, apartments, limitation,
    # days a week / a month, near and unfinished sites, an estimate, a pick-up place, lodging, a sum paid
    *(_period_case(start, "2024-12-30", industry="construction", wage=wage, wage_type=t, birth_year=1985, gender=gender,
                   is_renovation_worker=True, employer_meal_days=0, work_sites=sites, deductions_input=paid,
                   name=f"travel time, {wage} {t}, {len(sites)} sites, from {start}")
      for start, wage, t, gender, paid, sites in (
          ("2016-01-01", 35, "hourly", "male", {}, FAR_SITES),
          ("2023-05-10", 350, "daily", "female", {"travel_time": 500}, FAR_SITES[:1]),
          ("2023-01-01", 9000, "monthly", "female", {}, [FAR_SITES[1], FAR_SITES[3]]),
          ("2023-01-01", 50, "hourly", "female", {}, APARTMENT_SITES))),
    *({**_on_site_case("construction", pattern, nights, is_renovation_worker=True, name=f"travel time, sleeping at the site, {pattern}"),
       "work_sites": FAR_SITES[:1]} for pattern, nights in (("weekly", 3), ("monthly", 15))),
    *({**(c := _on_site_case("construction", "weekly", 3, gender=gender, is_renovation_worker=reno, travel_distance_km=km,
                             name=f"lodging demand {demand}, transport {ride}, {km} km, anyway {anyway}, renovation {reno}")),
       "claim_document": {**c["claim_document"], "lodging_demand": demand, "employer_transport": ride, "lodging_claim_anyway": anyway,
                          "lodging_demand_details": "מנהל העבודה אמר שאין הסעה הביתה" if gender == "male" else None},
       "work_patterns": [{**c["work_patterns"][0], "default_shifts": [tr("07:00", "17:30")]}]}
      for demand, ride, km, anyway, reno, gender in (
          ("employer", None, None, False, False, "female"), ("employer", None, 60, False, True, "male"),
          ("no_way_home", False, 60, False, False, "male"), (None, False, 60, False, True, "female"),
          (None, True, 60, False, True, "male"), ("no_way_home", None, 60, True, False, "female"),
          ("own_choice", False, 60, True, False, "male"))),
    # 25.12.2026: rates and thresholds of the industry orders (overtime SKILL §Industry Overrides). A Friday
    # every fourth week, worked holidays; every wage type, a woman, a minor. Neighbours: the general industry
    *(_friday_case(ind, kind, amount, **kw) for ind in ("agriculture", "gardening", "wood", "wood_large", "metal_large", "general")
      for kind, amount, kw in (("hourly", 45, {}), ("monthly", 9000, {"gender": "female"}), ("daily", 420, {"is_global": True}))),
    _friday_case("agriculture", "hourly", 45, birth_year=2004, label=", under 18"),
    _friday_case("agriculture", "hourly", 45, days=(0, 1, 2, 3, 6), friday=(0, 1, 2, 3, 6), label=", Saturdays worked"),
    # construction from 12/2025: grade 1 is 6,300 and the order's table leaves grade 2 at 6,200 (user
    # decision 25.12.2026: never below). Neighbours: grade 1, part of the wage types, a minor, a foreman
    *(_period_case("2025-06-01", "2026-05-31", industry="construction", wage=wage, wage_type=t, birth_year=born,
                   seniority_input={"method": "prior_plus_pattern", "prior_months": prior}, is_construction_foreman=foreman,
                   name=f"construction tariff 2025-26, {prior} months before, {wage} {t}, born {born}, foreman {foreman}")
      for prior, wage, t, born, foreman in (
          (96, 34, "hourly", 1985, False), (96, 6200, "monthly", 1985, False), (96, 270, "daily", 1985, False),
          (0, 34, "hourly", 1985, False), (96, 28, "hourly", 2009, False), (96, 50, "hourly", 1985, True))),
    # 25.12.2026, the edge bank: amounts corrected by the user's decisions (sums: test_edge_amounts_2512.py).
    # A night with a break, for each kind of wage; the wage kind changes in the middle of a night
    *({**_period_case("2024-01-07", "2024-06-30", wage=wage, wage_type=t, birth_year=1985, name=f"a break in the night, {t}"),
       "work_patterns": [{"id": "wp0", "start": "2024-01-07", "end": "2024-06-30", "pattern_type": "weekly_simple",
                          "work_days": [0, 1, 2, 3, 4], "default_shifts": [tr("15:00", "00:30")], "default_breaks": [tr("22:00", "23:00")]}]}
      for wage, t in ((50, "hourly"), (400, "daily"), (9000, "monthly"))),
    *({**_period_case("2024-01-07", "2024-06-30", birth_year=1985, name=f"wage kind changes during a night, {a} to {b}"),
       "work_patterns": [{"id": "wp0", "start": "2024-01-07", "end": "2024-06-30", "pattern_type": "weekly_simple",
                          "work_days": [0, 1, 2, 3], "default_shifts": [tr("20:00", "06:00")], "default_breaks": []}],
       "salary_tiers": [{"id": f"st{i}", "start": s, "end": e, "net_or_gross": "gross", **_WAGES[k]}
                        for i, (s, e, k) in enumerate((("2024-01-07", "2024-03-12", a), ("2024-03-13", "2024-06-30", b)))]}
      for a, b in (("daily", "hourly"), ("hourly", "daily"), ("monthly", "daily"), ("daily", "monthly"))),
    # averages with nights: every placement and rest day, with and without a break
    *({**_period_case("2024-01-07", "2024-12-31", wage=50, wage_type="hourly", birth_year=1985, rest_day=rest,
                      name=f"averages, {n} nights a week, {place}, rest {rest}, break {brk}"),
       "work_patterns": [{"id": "wp0", "start": "2024-01-07", "end": "2024-12-31", "pattern_type": "statistical",
                          "work_days": [], "default_shifts": [], "default_breaks": []}],
       "pattern_sources": [{"id": "wp0", "type": "statistical", "start": "2024-01-07", "end": "2024-12-31", "level_c_data": {
           "night_placement": place, "day_types": [
               {"type_id": "regular", "count": 5, "count_period": "weekly", "hours": 8, "break_minutes": 0},
               {"type_id": "night", "count": n, "count_period": "weekly", "hours": 9, "break_minutes": brk}]}}]}
      for place in ("employer_favor", "employee_favor", "average") for rest in ("saturday", "sunday") for n, brk in ((1, 0), (1, 60), (2, 0))),
    # a break in the employment: a five- / six-day week, a short first part-time job, agriculture under a month
    *({**_period_case("2022-01-01", "2023-12-31", industry=ind, birth_year=1985, name=f"a break of months, {len(days)} days a week, {ind}"),
       "employment_periods": [{"id": "ep0", "start": "2022-01-01", "end": "2023-03-29"}, {"id": "ep1", "start": "2023-08-01", "end": "2023-12-31"}],
       "work_patterns": [{"id": "wp0", "start": "2022-01-01", "end": "2023-12-31", "pattern_type": "weekly_simple",
                          "work_days": days, "default_shifts": [tr("08:00", "15:00")], "default_breaks": []}]}
      for ind in ("general", "construction", "cleaning") for days in ([0, 1, 2, 3, 4], [0, 1, 2, 3, 4, 5])),
    *({**_period_case("2022-03-15", "2023-12-31", industry=ind, wage=50, wage_type="hourly", birth_year=1985, name=f"a short first job, half time, {ind}"),
       "employment_periods": [{"id": "ep0", "start": "2022-03-15", "end": "2022-04-20"}, {"id": "ep1", "start": "2023-01-01", "end": "2023-12-31"}],
       "work_patterns": [{"id": "wp0", "start": "2022-03-15", "end": "2023-12-31", "pattern_type": "weekly_simple",
                          "work_days": [0, 1, 2, 3, 4], "default_shifts": [tr("08:00", "12:12")], "default_breaks": []}]}
      for ind in ("general", "cleaning", "agriculture")),
    *(_period_case("2023-05-01", "2023-05-25", industry=ind, wage=9100, birth_year=1985, name=f"under a month, {ind}")
      for ind in ("agriculture", "gardening")),
    # a wage above the ceiling that changes inside a month, with the severance contributions
    *({**_period_case("2023-01-01", "2024-06-30", birth_year=1985, termination_reason=reason, name=f"a raise inside a month, {reason}"),
         "salary_tiers": [{"id": "a", "start": "2023-01-01", "end": "2023-09-14", "amount": "10000", "type": "monthly", "net_or_gross": "gross"},
                          {"id": "b", "start": "2023-09-15", "end": "2024-06-30", "amount": "20000", "type": "monthly", "net_or_gross": "gross"}]}
      for reason in ("resigned", "fired")),
    # 25.12.2026: 1 May in wood was paid as a holiday and counted as a work day too. Neighbours: the
    # industries without it, and a worker who worked on every holiday
    *(_period_case("2023-01-01", "2024-12-31", industry=ind, wage=50, wage_type="hourly", birth_year=1985, worked_on_holidays=worked,
                   name=f"1 May, {ind}, holidays worked {worked}")
      for ind in ("wood", "wood_large", "metal") for worked in (False, True)),
    # 25.12.2026: two shifts with a short break around midnight are one work day. Neighbours: a gap of more
    # than 3 hours, every kind of wage, averages of long nights
    *({**_period_case("2024-01-07", "2024-06-30", wage=wage, wage_type=t, birth_year=1985,
                      name=f"shifts around midnight, the second from {again}, {t}"),
       "work_patterns": [{"id": "wp0", "start": "2024-01-07", "end": "2024-06-30", "pattern_type": "weekly_simple",
                          "work_days": [0, 1, 2, 3], "default_shifts": [], "default_breaks": [],
                          "per_day": {"0": {"shifts": [tr("15:00", "23:00")]}, "1": {"shifts": [tr(again, "07:00")]},
                                      "2": {"shifts": [tr("15:00", "23:00")]}, "3": {"shifts": [tr(again, "07:00")]}}}]}
      for wage, t in ((50, "hourly"), (400, "daily"), (400, "per_shift"), (9000, "monthly")) for again in ("01:00", "03:00")),
    # weekly lodging that starts and ends inside a week and over month ends; then another lodging
    *({**_period_case("2023-01-01", "2024-06-30", industry=ind, birth_year=1985, name=f"weekly lodging from {a} to {b}, {ind}"),
       "claim_document": {"lodging_place": "sites", "lodging_demand": "employer"},
       "lodging_input": {"periods": [
           {"id": "l0", "start": a, "end": b, "pattern_type": "weekly", "cycle_weeks": 1, "visit_groups": [{"id": "v", "nights_per_visit": 4, "count": 1}]},
           *([{"id": "l1", "start": "2024-01-17", "end": "2024-06-30", "pattern_type": then, "cycle_weeks": 1,
               "visit_groups": [{"id": "w", "nights_per_visit": 2, "count": 1}]}] if then else [])]}}
      for ind in ("construction", "general")
      for a, b, then in (("2023-01-01", "2024-01-14", None), ("2023-03-08", "2024-01-16", "weekly"), ("2023-03-08", "2024-01-16", "monthly"))),
    # 25.12.2026: the minimum on the holidays inside a monthly wage. Neighbours: the industries with a minimum of
    # their own, a wage that does not cover the holiday, a worker under 18
    *(_period_case("2023-01-01", "2024-12-31", industry=ind, wage=wage, wage_type=t, birth_year=1985, name=f"below the minimum, {ind}, {t}")
      for ind in ("general", "construction", "cleaning") for wage, t in ((5000, "monthly"), (200, "daily"))),
    _born(_period_case("2023-01-01", "2024-12-31", wage=3000, name="below the minimum, monthly, under 18"), "2006-06-15"),
    # deposits for severance before the order's age, with and without a full birth date
    *({**(_born(c, born) if born else c), "deductions_input": {"severance": deposits}}
      for deposits in ("8640", "9000", "12000", "20000") for born in (None, "2003-05-16") for g in ("male", "female")
      for c in [_period_case("2023-01-01", "2024-12-31", wage=6000, birth_year=2003, gender=g,
                             name=f"severance deposits {deposits} before 21, {g}, born {born}")]),
    # the duty to deposit starts inside a month (age, waiting period), and the deposits with it or a week later
    *({**(_born(c, "2003-05-08") if young else c), "deductions_input": {"severance": deposits},
       "right_specific_inputs": {"pension": {"insured_at_start": young}, "severance": {"deposit_periods": [{"start": day, "end": "2024-12-31"}]}}}
      for young, days in ((True, ("2024-05-08", "2024-05-15")), (False, ("2023-07-15", "2023-07-22"))) for day in days
      for deposits in ("3500", "9000")
      for c in [_period_case("2023-01-15", "2024-12-31", wage=6000, birth_year=2003 if young else 1990,
                             name=f"severance deposits {deposits} from {day}, young {young}")]),
    # a break of more than six months inside a calendar year, and a shorter one
    *({**_period_case("2022-06-01", "2024-06-30", birth_year=1985, name=f"vacation, a break until {back}"),
       "employment_periods": [{"id": "ep0", "start": "2022-06-01", "end": "2023-03-31"}, {"id": "ep1", "start": back, "end": "2024-06-30"}]}
      for back in ("2023-06-01", "2023-11-01")),
    # 25.12.2026: the 3% of a temporary worker follows the definition of a break. Neighbours: a short break in the
    # six months and after them, a break of exactly six months, a longer one, a first part of a few days
    *({**_period_case(spans[0][0], spans[-1][1], industry=ind, wage=9100, birth_year=1985, name=f"{ind}, 3% and a break: {spans}"),
       "employment_periods": [{"id": f"ep{i}", "start": a, "end": b} for i, (a, b) in enumerate(spans)]}
      for ind in ("agriculture", "gardening")
      for spans in ([("2023-01-01", "2023-02-28"), ("2023-06-01", "2024-12-31")], [("2023-01-01", "2023-08-31"), ("2023-11-01", "2024-10-15")],
                    [("2022-01-01", "2022-04-30"), ("2022-11-01", "2023-08-31")], [("2022-01-01", "2022-04-30"), ("2023-01-01", "2023-08-31")],
                    [("2022-01-10", "2022-01-20"), ("2022-03-15", "2022-11-20")])),
    # 25.12.2026: prior notice counts a part of a month. Neighbours: whole months, four days short of a year,
    # a year, the second and third year, a short break, less than a month
    *({**_period_case(start, "2024-05-31", wage=wage, wage_type=t, birth_year=1985, name=f"notice, work from {start}, {t}"),
       **({"employment_periods": [{"id": "ep0", "start": start, "end": "2023-12-10"}, {"id": "ep1", "start": "2024-02-01", "end": "2024-05-31"}]}
          if gap else {})}
      for wage, t in ((50, "hourly"), (9000, "monthly"))
      for start, gap in (("2023-08-11", False), ("2023-09-01", False), ("2023-06-05", False), ("2023-06-01", False), ("2022-10-20", False),
                         ("2021-12-23", False), ("2023-08-11", True), ("2024-05-15", False))),
    # 25.12.2026: without a clear notice of the rest hours, Saturday night until midnight is rest. Neighbours:
    # a notice, the other rest days, Friday work until the evening, every kind of wage
    *({**_period_case("2024-01-07", "2024-06-30", wage=wage, wage_type=t, birth_year=1985, rest_day=rest, rest_hours_notice=notice,
                      name=f"Saturday night, rest {rest}, notice {notice}, Friday {friday}, {t}"),
       "work_patterns": [{"id": "wp0", "start": "2024-01-07", "end": "2024-06-30", "pattern_type": "weekly_simple",
                          "work_days": [1, 2, 3, 5, 6] if friday else [1, 2, 3, 6], "default_shifts": [tr("08:00", "17:00")],
                          "default_breaks": [], "per_day": {"6": {"shifts": [tr("20:00", "02:00")]}}}]}
      for wage, t, rest, notice, friday in (
          (50, "hourly", "saturday", False, False), (50, "hourly", "saturday", True, False), (50, "hourly", "saturday", False, True),
          (50, "hourly", "saturday", True, True), (50, "hourly", "friday", False, True), (50, "hourly", "sunday", False, True),
          (400, "daily", "saturday", False, True), (9000, "monthly", "saturday", False, True))),
    # a six-day worker who starts or ends in a week with a holiday on the eve of rest
    *({**_period_case("2023-01-01", "2024-12-31", industry=ind, wage=50, wage_type="hourly", birth_year=1985,
                      name=f"{len(days)} days a week, back at work on {back}, {ind}"),
       "employment_periods": [{"id": "ep0", "start": "2023-01-01", "end": "2024-06-30"}, {"id": "ep1", "start": back, "end": "2024-12-31"}],
       "work_patterns": [{"id": "wp0", "start": "2023-01-01", "end": "2024-12-31", "pattern_type": "weekly_simple", "work_days": days,
                          "default_shifts": [tr("08:00", "15:00")], "default_breaks": []}]}
      for ind in ("general", "construction") for days in ([0, 1, 2, 3, 4], [0, 1, 2, 3, 4, 5]) for back in ("2024-10-02", "2024-09-29")),
    # a minor whose wage is below the industry's minimum, over the 18th birthday
    *(_born(_period_case("2024-01-01", "2025-06-30", industry=ind, wage=wage, wage_type=t,
                         name=f"a minor below the industry minimum, {ind}, {t}"), "2007-01-15")
      for ind in ("construction", "cleaning") for wage, t in ((26, "hourly"), (210, "daily"), (4500, "monthly"))),
    # 25.12.2026: the order's seniority bonus and family allowance in the wage of overtime, severance and
    # pension. Every industry that has them, each wage type, contributions only, a woman; neighbours without
    *(_supplements_case(ind, kind, wage, reason)
      for ind in ("agriculture", "gardening", "cleaning", "metal", "metal_large", "garages", "halls")
      for kind, wage in (("monthly", 7000), ("hourly", 45), ("daily", 420)) for reason in ("fired", "resigned")),
    _supplements_case("garages", "monthly", 5900),
    _supplements_case("agriculture", "daily", 420, spouse="working", gender="female"),
    _supplements_case("agriculture", "monthly", 7000, spouse="none"),
    {**_supplements_case("metal", "hourly", 50, name="wage supplements, the bonus not claimed"),
     "right_toggles": {"seniority_bonus": {"enabled": False}}},
    # 25.12.2026: limitation by the payment date. The window starts inside a month, before and after the
    # summer of the year, on the 1st, in a break; every industry's recreation, a monthly cleaning worker
    *(_long_day_case("2017-03-01", "2023-11-15", industry=ind, wage=45, wage_type="hourly", birth_year=1985, filing_date=filed,
                     termination_reason=reason, name=f"limitation by payment date, {ind}, filed {filed}, {reason}")
      for ind in ("general", "construction", "cleaning", "agriculture", "halls", "metal")
      for filed, reason in (("2026-05-20", "fired"), ("2027-01-12", "resigned"))),
    *(_long_day_case("2017-01-01", "2023-11-15", industry=ind, wage=9000, birth_year=1985, filing_date=filed,
                     name=f"limitation by payment date, monthly, {ind}, filed {filed}")
      for ind, filed in (("cleaning", "2026-12-20"), ("general", "2026-12-01"), ("construction", "2027-04-18"))),
    {**_long_day_case("2018-01-01", "2023-11-15", wage=9000, birth_year=1985, filing_date="2026-12-20", name="limitation, the window starts in a break"),
     "employment_periods": [{"id": "ep0", "start": "2018-01-01", "end": "2019-06-10"}, {"id": "ep1", "start": "2019-06-25", "end": "2023-11-15"}]},
    # 25.12.2026: section 14 by the periods deposited for: part and whole, a wage that rose or fell, a
    # month deposited in part, too little deposited, a short employment after a long break
    *({**_long_day_case("2018-01-01", "2023-11-15", industry=ind, wage=9000, birth_year=1985, filing_date="2024-06-01",
                        termination_reason=reason, name=f"section 14 by deposit periods, {ind}, {deposits}, {reason}"),
       "deductions_input": {"severance": deposits},
       "salary_tiers": [{"id": "a", "start": "2018-01-01", "end": "2020-12-31", "amount": first, "type": "monthly", "net_or_gross": "gross"},
                        {"id": "b", "start": "2021-01-01", "end": "2023-11-15", "amount": "9000", "type": "monthly", "net_or_gross": "gross"}],
       "right_specific_inputs": {"severance": {"deposit_periods": periods}}}
      for ind in ("general", "construction", "cleaning", "agriculture", "metal")
      for first, deposits, reason, periods in (
          ("7000", "26000", "fired", [{"start": "2018-01-10", "end": "2020-12-31"}]),
          ("10000", "9000", "resigned_as_fired", [{"start": "2022-01-01", "end": "2022-12-31"}, {"start": "2018-03-01", "end": "2018-05-15"}]),
          ("7000", "1000", "fired", [{"start": "2018-01-01", "end": "2020-12-31"}]),
          ("10000", "70000", "fired", [{"start": "2018-01-01", "end": "2020-12-31"}]),
          ("7000", "21000", "fired", [{"start": "2018-01-01", "end": "2020-12-31"}]),  # 8.33%, above the order's 6%
          ("9000", "52500", "fired", []))),
    {**_long_day_case("2018-01-01", "2023-11-15", wage=9000, birth_year=1985, filing_date="2024-06-01",
                      name="section 14 by deposit periods, a short employment after a long break"),
     "employment_periods": [{"id": "ep0", "start": "2018-01-01", "end": "2021-06-30"}, {"id": "ep1", "start": "2023-02-01", "end": "2023-11-15"}],
     "deductions_input": {"severance": "26000"},
     "right_specific_inputs": {"severance": {"deposit_periods": [{"start": "2018-07-01", "end": "2020-12-31"}, {"start": "2023-08-01", "end": "2023-08-20"}]}}},
    # 25.12.2026, shift supplement (metal, more than 20 workers): two kinds of shift, limitation inside the
    # period, a paid sum, a wage change, short and overtime shifts. Neighbour: the switch is off.
    {**_period_case("2017-02-15", "2023-08-20", wage=45, wage_type="hourly", industry="metal", filing_date="2025-06-15",
                    name="metal shifts: night, then second",
                    right_specific_inputs={"industry": {"employer_size": "large", "shift_work": True}},
                    deductions_input={"shift_supplement": "5000"}),
     "work_patterns": [_shift_pattern("wp0", "2017-02-15", "2020-12-31", "22:00:00", "06:00:00"),
                       _shift_pattern("wp1", "2021-01-01", "2023-08-20", "14:00:00", "23:30:00")]},
    {**_period_case("2022-01-01", "2023-08-20", wage=9500, industry="metal", gender="female",
                    name="metal shifts: monthly wage, short night",
                    right_specific_inputs={"industry": {"employer_size": "large", "shift_work": True}}),
     "work_patterns": [_shift_pattern("wp0", "2022-01-01", "2023-08-20", "23:00:00", "05:45:00")]},
    # Overtime of a shift on a holiday and in the weekly rest: the first two hours still count 125% (26.12.2026)
    {**_period_case("2022-01-01", "2023-08-20", wage=45, wage_type="hourly", industry="metal",
                    name="metal shifts: night overtime on holidays and on Friday",
                    right_specific_inputs={"industry": {"employer_size": "large", "shift_work": True}}),
     "worked_on_holidays": True,
     "work_patterns": [{**_shift_pattern("wp0", "2022-01-01", "2023-08-20", "20:00:00", "07:00:00"), "work_days": [0, 1, 2, 5]}]},
    # The permit-cost cause has no calculation sheet, so its lines ran into the shifts cause after it and the
    # self-check refused a right claim (26.12.2026)
    {**_period_case("2022-01-01", "2023-08-20", wage=45, wage_type="hourly", industry="metal",
                    name="metal shifts: with the permit cost deducted",
                    right_specific_inputs={"industry": {"employer_size": "large", "shift_work": True}},
                    claim_document={"permit_deduction": {"monthly_amount": 2000, "start": "2022-05", "end": "2023-04"}}),
     "work_patterns": [_shift_pattern("wp0", "2022-01-01", "2023-08-20", "22:00:00", "07:00:00")]},
    {**_period_case("2022-01-01", "2023-08-20", wage=45, wage_type="hourly", industry="metal",
                    name="metal shifts: not marked", right_specific_inputs={"industry": {"employer_size": "large"}}),
     "work_patterns": [_shift_pattern("wp0", "2022-01-01", "2023-08-20", "22:00:00", "06:00:00")]},
    # 25.12.2026, the Shabbat check against an independent recalculation: a pattern that runs over a break
    # (the break's weeks were counted in the vacation), weeks of 5 and 6 days in turn with an employment that
    # starts mid-week, an employment that begins or ends on a day off (the month has no work: it is not a
    # month of seniority, and the last wage of the severance keeps the seniority supplement)
    *({**_long_day_case("2012-05-02", "2014-01-04", industry=ind, wage=65, wage_type="hourly", birth_year=1970, filing_date="2019-01-06",
                        name=f"a break inside a pattern, 5 and 6 work days, {ind}"),
       "employment_periods": [{"id": "ep0", "start": "2012-05-02", "end": "2013-03-01"}, {"id": "ep1", "start": "2013-05-30", "end": "2014-01-04"}],
       "work_patterns": [
           {"id": "wp0", "start": "2012-05-02", "end": "2013-04-10", "pattern_type": "weekly_simple", "work_days": [0, 1, 2, 3, 4, 5],
            "default_shifts": [{"start_time": "08:00", "end_time": "16:00"}], "default_breaks": []},
           {"id": "wp1", "start": "2013-04-11", "end": "2014-01-04", "pattern_type": "weekly_simple", "work_days": [0, 1, 2, 3, 4],
            "default_shifts": [{"start_time": "08:00", "end_time": "16:24"}], "default_breaks": []}]}
      for ind in ("general", "construction", "cleaning", "metal")),
    *(_long_day_case("2013-07-31", "2020-08-01", industry=ind, wage=wage, wage_type=kind, birth_year=1980, filing_date="2024-01-01",
                     termination_reason=reason, name=f"the employment ends on a Saturday, the 1st, {ind}, {kind}, {reason}")
      for ind, wage, kind in (("cleaning", 200, "daily"), ("cleaning", 6000, "monthly"), ("garages", 300, "daily"), ("agriculture", 250, "daily"))
      for reason in ("fired", "resigned")),
    *(_long_day_case("2019-08-31", "2025-06-30", industry=ind, wage=45, wage_type="hourly", birth_year=1980, filing_date="2026-01-01",
                     name=f"the employment begins on a Saturday, the 31st, {ind}") for ind in ("general", "construction", "wood_large", "gardening")),
    # 26.12.2026, the user's answers to the open questions of the Shabbat check. Five and six days in turn: a day
    # of 8 hours in every wage period (it was 8 or 8.4 by the number of weeks in each)
    *({**_cyclic(_period_case("2021-03-10", "2024-06-20", wage=400, wage_type=kind, industry=ind, birth_year=1985,
                              filing_date="2025-01-01", name=f"5 and 6 days in turn, {len(weeks)} weeks, {ind}, {kind}"), weeks),
       "salary_tiers": [{"id": f"st{i}", "start": a, "end": b, "amount": str(w), "type": kind, "net_or_gross": "gross"}
                        for i, (a, b, w) in enumerate((("2021-03-10", "2021-03-27", 400), ("2021-03-28", "2022-04-14", 420),
                                                       ("2022-04-15", "2024-06-20", 440)))]}
      for weeks, ind, kind in (((range(5), range(6)), "general", "daily"), ((range(6), range(5)), "construction", "per_shift"),
                               ((range(5), range(6), range(5)), "cleaning", "daily"))),
    # A week of work and a week off, a short employment: the job scope by the whole cycle
    *(_cyclic(_period_case("2024-01-04", "2024-04-23", wage=wage, wage_type=kind, birth_year=1985, filing_date="2025-01-01",
                           name=f"a week on and a week off, {kind}, {len(weeks)} weeks"), weeks)
      for wage, kind, weeks in ((400, "daily", (range(5), ())), (5000, "monthly", (range(5), ())), (400, "daily", (range(5), range(5), ())))),
    # Small carpentry, Independence Day on 1 May 2025: one holiday; the neighbour years and a marked holiday
    *({**_period_case("2023-01-01", "2025-08-31", wage=400, wage_type="daily", industry="wood", birth_year=1985, filing_date="2026-01-01",
                      name=f"1 May and Independence Day, {label}"), **marks}
      for label, marks in (("not worked", {}), ("all worked", {"worked_on_holidays": True}),
                           ("Independence Day worked", {"worked_holidays": ["yom_haatzmaut"]}))),
    # No day of choice on a monthly wage: metal up to 20 workers and wood above 20; a wage that changed from
    # monthly to daily and back, limitation inside the year; the neighbours, where nothing changed
    *(_period_case("2022-01-01", "2024-08-31", wage=9000, industry=ind, birth_year=1985, name=f"day of choice, monthly wage, {ind}{label}", **kw)
      for ind, label, kw in (("metal", "", {}), ("wood_large", "", {}), ("garages", "", {}), ("construction", "", {}),
                             ("metal", ", large", {"right_specific_inputs": {"industry": {"employer_size": "large"}}}),
                             ("metal", ", holidays claimed", {"right_toggles": {"holidays": {"include_monthly": True}}}))),
    *({**_period_case("2016-01-01", "2024-08-31", industry=ind, birth_year=1985, filing_date="2026-12-01",
                      name=f"day of choice, {' then '.join(kinds)}, {ind}"),
       "salary_tiers": [{"id": f"st{i}", "start": a, "end": b, "amount": "9000" if k == "monthly" else "450", "type": k,
                         "net_or_gross": "gross"}
                        for i, (k, (a, b)) in enumerate(zip(kinds, (("2016-01-01", "2019-05-31"), ("2019-06-01", "2022-06-30"),
                                                                    ("2022-07-01", "2024-08-31"))))]}
      for ind in ("metal", "wood_large")
      for kinds in (("daily", "monthly", "daily"), ("monthly", "daily", "monthly"))),
]
