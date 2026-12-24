"""Rows of the net → gross gross-up for the exports (claim section, Excel sheet).

The calculation is done by the salary conversion (modules/net_to_gross.py) on every
period × month record with a net wage; here consecutive months with the same gross-up
are joined into one row (net-to-gross SKILL §Display).
"""

from __future__ import annotations

from dataclasses import dataclass, field

UNIT = {"daily": "ליום", "hourly": "לשעה", "monthly": "לחודש", "per_shift": "למשמרת"}
RESIDENCY = {"resident": "תושב ישראל", "non_resident": "תושב זר",
             "area": "תושב שטחים שעבד באזור (ביישובים או באתרים צבאיים)"}
MARITAL = {"single": "רווק", "married": "נשוי", "divorced": "גרוש", "widowed": "אלמן"}


@dataclass
class GrossUpRow:
    first: tuple[int, int]
    last: tuple[int, int]
    tax_year: int
    input_amount: float
    input_type: str
    net_month: float
    credit_points: float
    credit_point_value: float
    income_tax: float
    annual_income: float
    brackets: list[dict]
    annual_tax_before_credits: float
    annual_credit_points: float
    annual_pension_credit: float
    ni_reduced_part: float
    ni_full_part: float
    health_reduced_rate: float
    health_full_rate: float
    health: float
    check_net: float
    other_income: float
    national_insurance: float
    ni_threshold: float
    ni_reduced_rate: float
    ni_full_rate: float
    employee_pension: float
    employee_pension_rate: float
    gross_month: float
    ratio: float
    residency: str
    ni_minor: bool        # a resident under 18: no national insurance and no health tax
    weekly_hours: float
    avg_day_hours: float
    avg_shift_hours: float
    months: list[tuple[int, int]] = field(default_factory=list)

    gross_amount: float = 0.0          # the wage as entered, grossed up (layer 8)
    total_deductions: float = 0.0
    units_per_month: float | None = None  # hours / days / shifts a month; None for a monthly wage
    segment: object = None                # the stretch the net was solved on (layer 8), attributes in float
    derivation: dict | None = None        # the derivation table's figures (layer 8), in float


def _f(x) -> float:
    return float(x or 0)


def claim_rows(ssot: dict) -> list["GrossUpRow"]:
    """The gross-up rows of the claim period (layer 8 presentation.gross_up): from the earliest
    limitation window start, as the Excel salary sheet. The appendix sheet and its letter go by them."""
    return gross_up_rows(ssot, keep_expired=False)


def _floats(x):
    """Layer 8 numbers arrive as JSON numbers; keep flags and texts as they are."""
    if isinstance(x, dict):
        return {k: _floats(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_floats(v) for v in x]
    if isinstance(x, (bool, str, int)) or x is None:
        return x
    return float(x)


def _seg(d: dict | None):
    from types import SimpleNamespace
    if not d:
        return None
    return SimpleNamespace(**{k: (v if isinstance(v, str) or v is None else float(v)) for k, v in d.items()})


def gross_up_rows(ssot: dict, keep_expired: bool = False) -> list[GrossUpRow]:
    """The rows as layer 8 joined them (modules/presentation_gross.py): the claim period's, or with
    `keep_expired` every month's."""
    pres = ssot.get("presentation") or {}
    items = pres.get("gross_up_all" if keep_expired else "gross_up") or []
    rows: list[GrossUpRow] = []
    for it in items:
        g = it.get("details") or {}
        ym = lambda x: (int(x[0]), int(x[1]))
        upm = it.get("units_per_month")
        rows.append(GrossUpRow(
            first=ym(it["first"]), last=ym(it["last"]), tax_year=int(it.get("tax_year") or 0),
            input_amount=_f(it.get("input_amount")), input_type=str(it.get("input_type")),
            net_month=_f(it.get("net_month")),
            credit_points=_f(g.get("credit_points")), credit_point_value=_f(g.get("credit_point_value")),
            income_tax=_f(g.get("income_tax")), national_insurance=_f(g.get("national_insurance")),
            annual_income=_f(g.get("annual_income")),
            brackets=[{k: (None if v is None else float(v)) for k, v in b.items()} for b in g.get("brackets") or []],
            annual_tax_before_credits=_f(g.get("annual_tax_before_credits")),
            annual_credit_points=_f(g.get("annual_credit_points")),
            annual_pension_credit=_f(g.get("annual_pension_credit")),
            ni_reduced_part=_f(g.get("ni_reduced_part")), ni_full_part=_f(g.get("ni_full_part")),
            health_reduced_rate=_f(g.get("health_reduced_rate")), health_full_rate=_f(g.get("health_full_rate")),
            health=_f(g.get("health")), check_net=_f(g.get("check_net")), other_income=_f(g.get("other_income")),
            ni_threshold=_f(g.get("ni_threshold")), ni_reduced_rate=_f(g.get("ni_reduced_rate")),
            ni_full_rate=_f(g.get("ni_full_rate")), employee_pension=_f(g.get("employee_pension")),
            employee_pension_rate=_f(g.get("employee_pension_rate")), gross_month=_f(it.get("gross_month")),
            ratio=_f(it.get("ratio")), residency=str(it.get("residency") or "non_resident"),
            ni_minor=bool(g.get("ni_minor")),
            weekly_hours=_f(g.get("weekly_hours")), avg_day_hours=_f(g.get("avg_day_hours")),
            avg_shift_hours=_f(g.get("avg_shift_hours")), months=[ym(m) for m in it.get("months") or []],
            gross_amount=_f(it.get("gross_amount")), total_deductions=_f(it.get("total_deductions")),
            units_per_month=None if upm is None else float(upm),
            segment=_seg(it.get("segment")), derivation=_floats(it.get("derivation")),
        ))
    return rows


def month_txt(m: tuple[int, int]) -> str:
    return f"{m[1]:02d}/{m[0]}"


def span_txt(row: GrossUpRow) -> str:
    return month_txt(row.first) if row.first == row.last else f"{month_txt(row.first)}–{month_txt(row.last)}"


def pct(x: float, digits: int = 2) -> str:
    s = f"{x * 100:.{digits}f}".rstrip("0").rstrip(".")
    return s + "%"


def _m(x: float) -> str:
    return f"{x:,.2f}"


def _num(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".")


# The rates table above the per-period calculation (user, 20.12.2026): for each tax year of the
# claim, the gross ranges the plaintiff's wage passes through, from 0 to the range it falls in,
# with the income tax, NI, health and employee pension rate on each shekel inside the range.
# Only the plaintiff's own ranges; the full tables stay in backend/data (income_tax.csv,
# national_insurance_employee.csv).
# The paragraph under "שיטת חישוב שכר הברוטו" in the user's wording (20.12.2026), one sentence a line
RATES_INTRO = ("לשם חילוץ ערכי הברוטו המדויקים יש לאתר את שיעורי הניכויים המחויבים (מס הכנסה וביטוח לאומי) בכל אחת "
               "משנות עבודת התובע, כפי שעודכנו על ידי הרשויות.\n"
               "שיעורי הניכוי מדורגים לפי גובה השכר וכל שיעור חל רק על חלק השכר שבתוך המדרגה שלו.\n\n"
               "בטבלאות שלהלן מוצגות מדרגות הניכויים שנכללות בשכר התובע, והשורה הצבועה "
               "בכל טבלה מסמנת את המדרגה שבה מסתיים שכרו ברוטו (אין זו שורת סיכום).")


def credits_sentence(points: float | None, pension: bool, residency: str) -> str:
    """Credit points and NI status in the user's wording; points None = they differ between the tax years."""
    pts = ("לתובע נקודות זיכוי לפי שנת המס" if points is None
           else f"לתובע {points:g} נקודות זיכוי" if points else "לתובע אין נקודות זיכוי")
    if pension:
        pts += " (ומהמס מנוכה גם זיכוי של 35% מחלק העובד בפנסיה)"
    return f"{pts} ומעמדו לעניין ביטוח לאומי הינו: {residency}."


RATES_HEADS = ["שכר ברוטו חודשי (₪)", "מס הכנסה", "ביטוח לאומי", "ביטוח בריאות", "פנסיה (חלק העובד)"]


@dataclass
class RateBand:
    low: float
    high: float | None   # None = and above
    tax: float
    ni: float
    health: float
    pension: float
    plaintiff: bool      # the plaintiff's gross falls in this band


@dataclass
class RateTable:
    title: str
    bands: list[RateBand]
    note: str
    pension: bool = True   # the employee pension share is in the gross-up


def rate_tables(rows: list[GrossUpRow]) -> list[RateTable]:
    groups: dict[tuple, list[GrossUpRow]] = {}
    for r in rows:
        key = (r.tax_year, r.residency, r.ni_threshold, r.ni_reduced_rate, r.ni_full_rate,
               r.health_reduced_rate, r.health_full_rate, r.employee_pension_rate)
        groups.setdefault(key, []).append(r)
    out = []
    for key, rs in groups.items():
        top = max(rs, key=lambda r: r.gross_month)
        th = top.ni_threshold
        by_th = not top.ni_minor   # nothing is deducted under 18, so the threshold splits no band
        brackets = [(float(b["low"]) / 12, None if b.get("high") is None else float(b["high"]) / 12, float(b["rate"]))
                    for b in top.brackets]
        end = brackets[-1][1]
        points = sorted({0.0, *(lo for lo, _, _ in brackets), *(hi for _, hi, _ in brackets if hi is not None)}
                        | ({th} if by_th and (end is None or th < end) else set()))
        if end is not None:
            points = [p for p in points if p <= end]
        edges = list(zip(points, points[1:] + ([None] if end is None else [])))
        if end is not None:
            edges = list(zip(points[:-1], points[1:]))
        grosses = [r.gross_month for r in rs]
        bands = []
        for lo, hi in edges:
            mid = lo + 0.005 if hi is None else (lo + hi) / 2
            tax = next(rate for blo, bhi, rate in brackets if blo <= mid and (bhi is None or mid < bhi))
            below = mid < th
            bands.append(RateBand(lo, hi, tax,
                                  top.ni_reduced_rate if below else top.ni_full_rate,
                                  top.health_reduced_rate if below else top.health_full_rate,
                                  top.employee_pension_rate,
                                  any(lo <= g and (hi is None or g < hi) for g in grosses)))
        first, last = min(r.first for r in rs), max(r.last for r in rs)
        span = month_txt(first) if first == last else f"{month_txt(first)}–{month_txt(last)}"
        pension = top.employee_pension_rate > 0
        note = credits_sentence(top.credit_points, pension, RESIDENCY.get(top.residency, top.residency))
        out.append(RateTable(f"מדרגות הניכויים - שנת המס {key[0]} (לתקופת {span})", bands, note, pension))
    return out
