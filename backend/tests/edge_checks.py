"""What must be true in every case of the edge bank (edge_bank.py), whatever the case is.

Nothing is calculated again by the program's own rules: these are limits no right can pass, sums
that must agree between the calculation, the results screen, the claim, the affidavit and the Excel
files, and text that never belongs in a document. problems() returns what is broken, [] = nothing.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from datetime import date

CENT = 0.011  # sums of printed agorot
AFFIDAVIT = {"document": "main", "verification": "physical", "language": "arabic"}
# text that shows a value the program failed to write
BROKEN_TEXT = re.compile(r"\bNone\b|\bnan\b|\binf\b|\bNaN\b|\{\w*\}|Decimal\(|(?<![\dא-ת.])-\d[\d,]*\.\d\d ₪")
# the claim's "he" about a woman, next to the plaintiff's own name for herself
MASCULINE = re.compile(r"(?<![א-ת])(?:התובע|לתובע|שהתובע|מהתובע)(?![א-ת])|(?<!עובד ש)(?<!עובד כאמור ש)טרם מלאו לו|ממנה כי ימשיך")
RULING = re.compile(r"(?:סע\"ש|ע\"ע|ד\"מ) .*\d-\d\d")  # a ruling about another worker, in its own words


def _rights(ssot: dict) -> dict[str, dict]:
    return {r["right_id"]: r for r in ssot["claim_summary"]["per_right"]}


def _number(v) -> float:
    return float(v or 0)


def _not_finite(o, path: str = "") -> list[str]:
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        return [path]
    items = o.items() if isinstance(o, dict) else enumerate(o) if isinstance(o, list) else ()
    return [p for k, v in items for p in _not_finite(v, f"{path}.{k}")]


# ------------------------------------------------------------------------------- the calculation

def check_amounts(ssot: dict) -> list[str]:
    """Each right: 0 ≤ claimed ≤ full, the deduction taken once, and the totals are the rows' sums."""
    out = [f"מספר לא סופי: {p}" for p in _not_finite(ssot)[:3]]
    rows = _rights(ssot)
    for rid, r in rows.items():
        full, after, net, paid = (_number(r[k]) for k in ("full_amount", "after_limitation", "after_deductions", "deduction_amount"))
        if not -CENT <= after <= full + CENT:
            out.append(f"{rid}: נתבע {after:.2f} מתוך {full:.2f}")
        if abs(net - max(0.0, after - paid)) > CENT:
            out.append(f"{rid}: {after:.2f} פחות {paid:.2f} אינו {net:.2f}")
    for total, key in (("total_before_limitation", "full_amount"), ("total_after_limitation", "after_limitation"),
                       ("total_after_deductions", "after_deductions")):
        if abs(_number(ssot["claim_summary"][total]) - sum(_number(r[key]) for r in rows.values())) > CENT:
            out.append(f"{total} אינו סכום הרכיבים")
    return out


def check_hours(ssot: dict) -> list[str]:
    """Hours are neither lost nor counted twice: the shift, its breaks, its tiers, the months."""
    from datetime import datetime
    out, total = [], 0.0
    for s in ssot["shifts"]:
        worked = sum((datetime.fromisoformat(x["end"]) - datetime.fromisoformat(x["start"])).total_seconds() / 3600
                     for x in s["segments"])
        off = sum((datetime.fromisoformat(x["end"]) - datetime.fromisoformat(x["start"])).total_seconds() / 3600
                  for x in s["breaks"])
        net = s["net_hours"]
        total += net
        span = (datetime.fromisoformat(s["end"]) - datetime.fromisoformat(s["start"])).total_seconds() / 3600
        tiers = s["regular_hours"] + s["ot_tier1_hours"] + s["ot_tier2_hours"]
        rest = sum(s[f"{a}_{b}_hours"] for a in ("rest_window", "non_rest") for b in ("regular", "ot_tier1", "ot_tier2"))
        priced = sum(p["hours"] for p in s["pricing_breakdown"])
        day = s["date"]
        if not 0 <= net <= 24.001 or net > span + 1e-6:
            out.append(f"{day}: {net:.2f} שעות נטו במשמרת של {span:.2f} שעות")
        if abs(worked - net) > 1e-6 and abs(worked - off - net) > 1e-6:
            out.append(f"{day}: {worked:.2f} שעות פחות {off:.2f} הפסקה אינן {net:.2f}")
        for name, value in (("הדרגות", tiers), ("חלון המנוחה", rest), ("התמחור", priced)):
            if abs(value - net) > 1e-6 and not (name == "התמחור" and not s["pricing_breakdown"]):
                out.append(f"{day}: סכום {name} {value:.3f} אינו שעות המשמרת {net:.3f}")
        if s["ot_tier1_hours"] > 2 + 1e-6:
            out.append(f"{day}: {s['ot_tier1_hours']:.2f} שעות בדרגה הראשונה")
    for name, items in (("month_aggregates", ssot["month_aggregates"]), ("period_month_records", ssot["period_month_records"])):
        got = sum(m["total_regular_hours"] + m["total_ot_hours"] for m in items)
        if abs(got - total) > 1e-4:
            out.append(f"{name}: {got:.2f} שעות, ובמשמרות {total:.2f}")
    return out[:5]


def check_limits(case: dict, ssot: dict) -> list[str]:
    """Limits no right can pass. A right's formula is not repeated: only its order of magnitude."""
    out, rows = [], _rights(ssot)
    pmr, rr = ssot["period_month_records"], ssot["rights_results"]
    scope = {tuple(m["month"]): _number(m["job_scope"]) for m in ssot["month_aggregates"]}
    top_wage = max((_number(p["salary_monthly"]) for p in pmr), default=0.0)
    top_hour = max((_number(p["salary_hourly"]) for p in pmr), default=0.0)
    days = sum((date.fromisoformat(p["end"]) - date.fromisoformat(p["start"])).days + 1 for p in case["employment_periods"])
    months, years = days / 30.4 + 2, days / 365 + 1
    hours = sum(s["net_hours"] for s in ssot["shifts"])
    calendar_years = {int(p[k][:4]) for p in case["employment_periods"] for k in ("start", "end")}
    calendar_years = max(calendar_years) - min(calendar_years) + 1

    def at_most(rid: str, limit: float, why: str) -> None:
        if (got := _number(rows.get(rid, {}).get("full_amount"))) > limit + 1:
            out.append(f"{rid}: {got:,.2f} מעל {limit:,.2f} ({why})")

    at_most("overtime", 2.0 * top_hour * hours, "200% על כל שעה")
    at_most("severance", 1.4 * top_wage * years + 0.13 * top_wage * 12, "שכר חודשי לשנה")
    at_most("pension", 0.085 * top_wage * 1.8 * months, "שיעור ההפרשה הגבוה")
    if not case.get("training_fund_tiers"):
        at_most("training_fund", 0.08 * top_wage * 1.8 * months, "שיעור ההפרשה הגבוה")
    at_most("salary_completion", top_hour * hours, "כל השעות בשכר המינימום")
    at_most("travel", max(45.0, _number(case.get("travel_daily_fare"))) * (days + 7), "תקרה יומית, או העלות בפועל")
    at_most("meal_allowance", 140 * (days + 7), "תעריף ללילה")
    if (rr.get("holidays") or {}).get("grand_total_days", 0) > 10 * calendar_years:
        out.append("יותר מעשרה ימי חג בשנה")
    for y in (rr.get("vacation") or {}).get("years") or []:
        if _number(y["entitled_days"]) > 28:
            out.append(f"{y['entitled_days']} ימי חופשה בשנת {y['year']}")
    for m, v in scope.items():
        if not 0 <= v <= 1:
            out.append(f"היקף משרה {v} בחודש {m}")
    for p in pmr:
        if min(_number(p["salary_hourly"]), _number(p["salary_daily"]), _number(p["salary_monthly"])) < 0:
            out.append(f"שכר שלילי בחודש {p['month']}")
    off = {r for r, t in case.get("right_toggles", {}).items() if t.get("enabled") is False}
    out += [f"{r} כובה ובכל זאת נתבע" for r in off if _number(rows.get(r, {}).get("after_deductions")) > 0]
    return out


def _day_hours(day: dict) -> float:
    def length(x: dict) -> float:
        a, b = (int(x[k][:2]) + int(x[k][3:5]) / 60 for k in ("start_time", "end_time"))
        return b - a if b > a else b - a + 24
    return sum(map(length, day["shifts"])) - sum(map(length, day["breaks"] or []))


def _week_hours(week: dict) -> float:
    own = week.get("per_day") or {}
    default = {"shifts": week["default_shifts"], "breaks": week["default_breaks"]}
    return sum(_day_hours(own.get(str(d), default)) for d in week["work_days"])


# Differences already found, whose fix changes amounts and waits for the user's approval
# (docs/skills/claims-wizard-spec/SKILL.md, "מאגר מקרי הקצה"). A line here is removed with its fix.
WAITING = (
    # averages: a night placed on the date of a day shift loses its break (pattern_translator.translate_level_c)
    lambda case, problem: "הוזנו" in problem and any(
        t["type_id"] == "night" and t["break_minutes"] for s in case.get("pattern_sources") or []
        for t in (s.get("level_c_data") or {}).get("day_types") or []),
    # a global daily wage beside another wage on the day of the change (overtime/stage8_pricing)
    lambda case, problem: "שאינו גלובלי" in problem and len({(t["type"], t.get("is_global")) for t in case["salary_tiers"]}) > 1,
)


def waiting(case: dict, problem: str) -> bool:
    return any(known(case, problem) for known in WAITING)


def check_entered_hours(case: dict, ssot: dict) -> list[str]:
    """The weekly hours the program works with are the hours entered, for every kind of pattern."""
    if len(case["work_patterns"]) != 1:
        return []
    pattern = case["work_patterns"][0]
    days = (date.fromisoformat(pattern["end"]) - date.fromisoformat(pattern["start"])).days
    source = (case.get("pattern_sources") or [None])[0]
    if days < 60 or max((date.fromisoformat(b["start"]) - date.fromisoformat(a["end"])).days for a, b in zip(
            [*case["employment_periods"], {"end": pattern["end"]}], [*case["employment_periods"][1:], {"start": pattern["end"]}])) > 1:
        return []  # cut weeks and breaks have a rule of their own (job-scope)
    if source is None:
        entered = _week_hours(pattern)
    elif source["type"] == "cyclic":
        weeks = source["level_b_data"]["cycle"]
        entered = sum(map(_week_hours, weeks)) / len(weeks)
    else:
        entered = sum(float(t["count"]) * (12 / 52 if t["count_period"] == "monthly" else 1) * (
            _day_hours(t) if t.get("shifts") else float(t["hours"]) - t["break_minutes"] / 60) for t in source["level_c_data"]["day_types"])
    got = {round(_number(m["pattern_weekly_hours"]), 2) for m in ssot["month_aggregates"]}
    slack = 0.02 if source is None else 0.03 * entered  # a translated pattern rounds its days
    return [f"הוזנו {entered:.2f} שעות בשבוע, והחישוב עובד לפי {sorted(got)}"] if any(abs(g - entered) > slack for g in got) else []


def check_global_only(ssot: dict) -> list[str]:
    """Only a wage marked global leaves the overtime hour itself unpaid."""
    marked = {t["id"]: t.get("is_global") is not False if t["type"] == "monthly" else bool(t.get("is_global"))
              for t in ssot["input"]["salary_tiers"]}  # a monthly wage is global unless turned off
    tier = {e["id"]: e["salary_tier_id"] for e in ssot["effective_periods"]}
    return [f"{s['date']}: שעות נוספות במלואן, בשכר שאינו גלובלי" for s in ssot["shifts"]
            if not marked[tier[s["effective_period_id"]]] and any(p["unpaid_base"] for p in s["pricing_breakdown"])][:2]


def check_screen(ssot: dict) -> list[str]:
    """The part each right's screen shows as claimed is the claim (before the employer's payments)."""
    out, rows, screen = [], _rights(ssot), ssot["presentation"]["screen"]
    # agriculture and gardening: the first months' 3% in place of recreation has its own line on the screen
    share = {tuple(m["month"]): _number(m["fraction"]) for m in ssot["limitation_results"]["month_fractions"].get("general") or []}
    temporary = {"recreation": sum(_number(m["amount"]) * share.get(tuple(m["month"]), 0)
                                   for m in (ssot["rights_results"].get("recreation") or {}).get("temp_pay_months") or [])}
    for rid in ("pension", "training_fund", "vacation", "recreation", "holidays", "travel"):
        if rid in screen and rid in rows and screen[rid]["years"]:
            shown = sum(_number(y["claimed"]) for y in screen[rid]["years"]) + temporary.get(rid, 0)
            if abs(shown - _number(rows[rid]["after_limitation"])) > CENT:
                out.append(f"מסך {rid}: {shown:,.2f}, ובתביעה {_number(rows[rid]['after_limitation']):,.2f}")
    tiers = ssot["presentation"]["overtime_screen"]["total"]["tiers"]
    if "overtime" in rows and not (ssot["input"].get("alternative")):
        shown = sum(_number(t["amount_after"]) for t in tiers)
        if abs(shown - _number(rows["overtime"]["after_limitation"])) > CENT:
            out.append(f"מסך overtime: {shown:,.2f}, ובתביעה {_number(rows['overtime']['after_limitation']):,.2f}")
    return out


# --------------------------------------------------------------------------------- the documents

def _lines(data: bytes) -> list[str]:
    from app.export.claim_docx import _load, doc_paragraphs, para_text
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        root, _ = _load(z.read("word/document.xml").decode("utf-8"))
    return [para_text(p) for p in doc_paragraphs(root)]


def _text_problems(name: str, lines: list[str], woman: bool) -> list[str]:
    out = [f"{name}: {m.group(0)!r} בשורה {t[:90]!r}" for t in lines if (m := BROKEN_TEXT.search(t))]
    if woman:
        out += [f"{name}, לשון זכר על התובעת: {t[:120]!r}" for t in lines if MASCULINE.search(t) and not RULING.search(t)]
    return out[:4]


def check_documents(ssot: dict) -> list[str]:
    """The claim, the affidavits, the appendix and the detailed Excel: each is produced, and its own
    check finds no figure that differs from the calculation."""
    from openpyxl import load_workbook

    from app.export.affidavit_docx import build_affidavit_docx_checked, parse_options
    from app.export.claim_docx import build_claim_docx_checked
    from app.export.excel_appendix import build_appendix
    out: list[str] = []
    woman = ssot["input"]["claim_document"].get("plaintiff_gender") == "female"

    def produce(name: str, f) -> bytes | None:
        try:
            data, found = f()
        except Exception as e:
            out.append(f"{name}: קריסה {type(e).__name__}: {e}")
            return None
        out.extend(f"{name}: {p}" for p in found[:3])
        return data

    if claim := produce("כתב תביעה", lambda: build_claim_docx_checked(ssot)):
        out += _text_problems("כתב תביעה", _lines(claim), woman)
    for document in ("main", "discovery"):
        options = parse_options({**AFFIDAVIT, "document": document}, ssot, {})
        if doc := produce(f"תצהיר {document}", lambda: build_affidavit_docx_checked(ssot, options)):
            out += _text_problems(f"תצהיר {document}", _lines(doc), False)
    for kind in ("appendix", "detailed"):
        if book := produce(f"אקסל {kind}", lambda: build_appendix(ssot, **({} if kind == "appendix" else {"kind": kind}))):
            cells = [str(c.value) for ws in load_workbook(io.BytesIO(book)).worksheets
                     for row in ws.iter_rows() for c in row if isinstance(c.value, str) and not c.value.startswith("=")]
            out += _text_problems(f"אקסל {kind}", cells, woman)
    return out


# --------------------------------------------------------------------------------- one whole case

def problems(client, case: dict, documents: bool = True) -> list[str]:
    try:
        r = client.post("/calculate", json=case)
    except Exception as e:
        return [f"קריסה בחישוב: {type(e).__name__}: {e}"]
    if r.status_code != 200:  # every value in the bank is one the form accepts
        detail = r.json().get("detail")
        errors = detail.get("errors") if isinstance(detail, dict) else None
        return [f"החישוב נדחה ({r.status_code}): {e.get('message')}" for e in errors or [{"message": json.dumps(detail, ensure_ascii=False)}]]
    ssot = r.json()["ssot"]
    out = check_amounts(ssot) + check_hours(ssot) + check_entered_hours(case, ssot) + check_global_only(ssot)
    out += check_limits(case, ssot) + check_screen(ssot)
    return out + check_documents(ssot) if documents else out
