"""Sanity rules over generated cases: what must hold in every case, whatever the amounts are.

test_golden_rules.py recomputes the amounts; here nothing is recomputed, so a wrong rule that both
the program and the golden test share is still caught (22.12.2026: switching off the travel claim
lowered the pension of a cleaning worker). Every exception is written with its reason.
"""

import os
import random
from copy import deepcopy
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.qa_cases import make_case

client = TestClient(app)
N_CASES = int(os.environ.get("SANITY_CASES", "60"))
CENT = 0.01
RIGHTS = ["pension", "recreation", "severance", "overtime", "holidays", "vacation", "travel",
          "training_fund", "seniority_bonus"]
AXES = ("employment_periods", "work_patterns", "salary_tiers")

# A higher wage lowers these rights, by their own definition
WAGE_LOWERS = {
    "salary_completion": "ההשלמה היא הפער עד שכר המינימום או התעריף, והוא קטן כשהשכר עולה",
    "seniority_bonus": "במוסכים מה ששולם מעל שכר המינימום מתקזז מתוספת הוותק (seniority-bonus)",
}
# One more month of work lowers these rights
MONTH_LOWERS = {
    "vacation": "ערך יום הוא לפי השכר בסיום העבודה, ושנה שבה העבודה ממשיכה נמדדת בסף אחר (vacation)",
}


def _calc(case: dict) -> dict[str, tuple[float, float]]:
    r = client.post("/calculate", json=case)
    assert r.status_code == 200, r.text[:300]
    return {x["right_id"]: (float(x["full_amount"]), float(x["after_limitation"]))
            for x in r.json()["ssot"]["claim_summary"]["per_right"]}


def _split(case: dict, axis: str, r: random.Random) -> dict:
    """The same axis item written as two that follow each other."""
    out = deepcopy(case)
    i = r.randrange(len(out[axis]))
    item = out[axis][i]
    start, end = date.fromisoformat(item["start"]), date.fromisoformat(item["end"])
    if (end - start).days < 3:
        return out
    at = start + timedelta(days=r.randrange(1, (end - start).days))
    out[axis][i:i + 1] = [{**item, "end": (at - timedelta(days=1)).isoformat()},
                          {**item, "id": item["id"] + "b", "start": at.isoformat()}]
    return out


def _reversed(case: dict) -> dict:
    return deepcopy(case) | {axis: deepcopy(case[axis])[::-1] for axis in AXES}


def _every_day_written(case: dict) -> dict:
    """The default hours typed again for each day."""
    out = deepcopy(case)
    for p in out["work_patterns"]:
        if p["pattern_type"] == "weekly_simple":
            own = p.get("per_day") or {}
            p["per_day"] = {str(d): own.get(str(d)) or {"shifts": p["default_shifts"], "breaks": p["default_breaks"]}
                            for d in p["work_days"]}
    return out


def _wage_up(case: dict) -> dict:
    out = deepcopy(case)
    for t in out["salary_tiers"]:
        t["amount"] = str(float(t["amount"]) * 1.1)
    return out


def _month_more(case: dict) -> dict | None:
    out = deepcopy(case)
    end = max(p["end"] for p in out["employment_periods"])
    later = (date.fromisoformat(end) + timedelta(days=30)).isoformat()
    if later > min(out["filing_date"], "2026-11-30"):
        return None
    for item in (x for axis in (*AXES, "pattern_sources") for x in out.get(axis) or []):
        if item["end"] == end:
            item["end"] = later
    return out


def _has_night(case: dict) -> bool:
    """A shift that crosses midnight, so a split can fall inside it."""
    shifts = [s for p in case["work_patterns"] for d in (p, *(p.get("per_day") or {}).values())
              for s in d.get("default_shifts") or d.get("shifts") or []]
    return any(p["pattern_type"] != "weekly_simple" for p in case["work_patterns"]) or \
        any(s["end_time"] < s["start_time"] for s in shifts)


def _pairs(a: dict, b: dict):
    for right in sorted(set(a) | set(b)):
        yield right, a.get(right, (0, 0)), b.get(right, (0, 0))


def _changed(a: dict, b: dict, share: float = 0) -> list:
    return [x for x in _pairs(a, b) if max(abs(p - q) - p * share for p, q in zip(x[1], x[2])) > CENT]


def _lower(a: dict, b: dict, except_for: dict) -> list:
    """Rights whose full amount fell. Up to 0.1% is the averages (holidays, a cyclic pattern)."""
    return [x for x in _pairs(a, b) if x[2][0] < x[1][0] * 0.999 - CENT and x[0] not in except_for]


@pytest.mark.parametrize("i", range(N_CASES))
def test_sanity_rules(i):
    case, r = make_case(i), random.Random(i)
    base = _calc(case)
    bad: dict[str, list] = {}

    for right, (full, claim) in base.items():
        if not -CENT <= claim <= full + CENT:
            bad.setdefault("התביעה בין 0 לסכום המלא", []).append((right, full, claim))

    # The same facts written differently. A night shift cut by the split counts as a work day on both
    # sides of it, which moves the monthly averages a little (known, 22.12.2026)
    night = 0.02 if _has_night(case) else 0
    bad["תקופת עבודה מפוצלת לשתיים"] = _changed(base, _calc(_split(case, "employment_periods", r)), night)
    bad["תקופת שכר מפוצלת לשתיים"] = _changed(base, _calc(_split(case, "salary_tiers", r)), night)
    bad["סדר הפוך של התקופות"] = _changed(base, _calc(_reversed(case)))
    if not case.get("lodging_input"):
        bad["שעות כל יום מוקלדות בנפרד"] = _changed(base, _calc(_every_day_written(case)))

    # A right that is not claimed is still due: the others do not move
    off = r.choice(RIGHTS)
    toggled = deepcopy(case)
    toggled["right_toggles"] = {**case.get("right_toggles", {}), off: {"enabled": False}}
    bad[f"כיבוי {off}"] = [x for x in _changed(base, _calc(toggled)) if x[0] != off]

    # More wage, more work: never less
    bad["שכר גבוה ב-10%"] = _lower(base, _calc(_wage_up(case)), WAGE_LOWERS)
    if longer := _month_more(case):
        bad["עוד 30 ימי עבודה"] = _lower(base, _calc(longer), MONTH_LOWERS)

    # A later filing date never changes what was due
    late = deepcopy(case) | {"filing_date": (date.fromisoformat(case["filing_date"]) + timedelta(days=200)).isoformat()}
    bad["הגשה מאוחרת"] = [x for x in _pairs(base, _calc(late)) if abs(x[1][0] - x[2][0]) > CENT]

    assert {rule: rows for rule, rows in bad.items() if rows} == {}
