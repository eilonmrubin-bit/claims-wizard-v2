"""Rows of the net → gross gross-up for the exports (claim section, Excel sheet).

The calculation is done by the salary conversion (modules/net_to_gross.py) on every
period × month record with a net wage; here consecutive months with the same gross-up
are joined into one row (net-to-gross SKILL §Display).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

UNIT = {"daily": "ליום", "hourly": "לשעה", "monthly": "לחודש", "per_shift": "למשמרת"}
RESIDENCY = {"resident": "תושב ישראל", "non_resident": "תושב חוץ",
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
    weekly_hours: float
    avg_day_hours: float
    avg_shift_hours: float
    months: list[tuple[int, int]] = field(default_factory=list)

    @property
    def gross_amount(self) -> float:
        """The wage as entered, grossed up."""
        return self.input_amount * self.ratio

    @property
    def total_deductions(self) -> float:
        return self.income_tax + self.national_insurance + self.health + self.employee_pension

    @property
    def units_per_month(self) -> float | None:
        """Hours / days / shifts a month of the pattern (weekly × 52 ÷ 12); None for a monthly wage."""
        w = self.weekly_hours
        if self.input_type == "hourly":
            return w * 52 / 12
        if self.input_type == "daily" and self.avg_day_hours:
            return w / self.avg_day_hours * 52 / 12
        if self.input_type == "per_shift" and self.avg_shift_hours:
            return w / self.avg_shift_hours * 52 / 12
        return None


def _f(x) -> float:
    return float(x or 0)


def claim_rows(ssot: dict) -> list["GrossUpRow"]:
    """The gross-up rows of the claim period: from the earliest limitation window start, as the
    Excel salary sheet. The appendix sheet and its letter go by them."""
    from datetime import date as _date
    starts = [w.get("effective_window_start") for w in (ssot.get("limitation_results") or {}).get("windows", [])]
    starts = [_date.fromisoformat(str(x)[:10]) for x in starts if x]
    return gross_up_rows(ssot.get("period_month_records") or [], min(starts) if starts else None)


def gross_up_rows(pmrs: list[dict], start: date | None = None) -> list[GrossUpRow]:
    """One row per run of consecutive months with the same net wage and gross-up.
    `start`: only the months from it (the claim period)."""
    recs = [r for r in pmrs or [] if r.get("salary_input_net_or_gross") == "net" and r.get("net_to_gross")]
    if start is not None:
        recs = [r for r in recs if tuple(r["month"]) >= (start.year, start.month)]
    recs.sort(key=lambda r: (tuple(r["month"]), str(r.get("effective_period_id"))))
    rows: list[GrossUpRow] = []
    for r in recs:
        m = (int(r["month"][0]), int(r["month"][1]))
        g = r["net_to_gross"]
        key = (round(_f(r.get("salary_input_amount")), 6), r.get("salary_input_type"),
               round(_f(r.get("net_monthly_basis")), 6), round(_f(r.get("gross_monthly_basis")), 6))
        prev = rows[-1] if rows else None
        if prev is not None:
            pkey = (round(prev.input_amount, 6), prev.input_type, round(prev.net_month, 6), round(prev.gross_month, 6))
            adjacent = prev.last == m or prev.last[0] * 12 + prev.last[1] + 1 == m[0] * 12 + m[1]
            if pkey == key and adjacent:
                prev.last = m
                if m not in prev.months:
                    prev.months.append(m)
                continue
        rows.append(GrossUpRow(
            first=m, last=m, tax_year=int(g.get("tax_year") or m[0]),
            input_amount=_f(r.get("salary_input_amount")), input_type=str(r.get("salary_input_type")),
            net_month=_f(r.get("net_monthly_basis")),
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
            employee_pension_rate=_f(g.get("employee_pension_rate")), gross_month=_f(r.get("gross_monthly_basis")),
            ratio=_f(r.get("net_to_gross_ratio")), residency=str(g.get("residency") or "non_resident"),
            weekly_hours=_f(g.get("weekly_hours")), avg_day_hours=_f(g.get("avg_day_hours")),
            avg_shift_hours=_f(g.get("avg_shift_hours")), months=[m],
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


def detail_lines(r: GrossUpRow) -> list[str]:
    """The calculation of one row, from the net to the gross and back (user, 13.12.2026):
    reg. 3(a) + First Schedule (the month × 12, the brackets, credit points, ÷ 12), NI, health, pension and the
    reverse check. Shared by the claim and the results."""
    lines = [
        f"שכר נטו חודשי ששולם: {_m(r.net_month)} ₪.",
        f"שכר ברוטו חודשי שנגזר ממנו (הכנסה חייבת במס): {_m(r.gross_month)} ₪; "
        f"הכנסה שנתית לחישוב המס (× 12, תקנה 3(א) ותוספת א'): {_m(r.annual_income)} ₪.",
    ]
    parts = []
    for b in r.brackets:
        parts.append(f"{_m(b['income'])} × {pct(b['rate'])} = {_m(b['tax'])}")
    lines.append(f"מס הכנסה לפי מדרגות המס לשנת {r.tax_year}: " + "; ".join(parts)
                 + f"; סה\"כ {_m(r.annual_tax_before_credits)} ₪ לשנה.")
    lines.append(
        f"בניכוי נקודות זיכוי: {_num(r.credit_points)} × {_m(r.credit_point_value)} ₪ × 12 = {_m(r.annual_credit_points)} ₪, "
        f"ובניכוי זיכוי של 35% מחלק העובד בהפרשות לפנסיה: {_m(r.annual_pension_credit)} ₪ לשנה.")
    lines.append(
        f"מס הכנסה לחודש: ({_m(r.annual_tax_before_credits)} − {_m(r.annual_credit_points)} − "
        f"{_m(r.annual_pension_credit)}) ÷ 12 = {_m(r.income_tax)} ₪.")
    ni = f"{_m(r.ni_reduced_part)} × {pct(r.ni_reduced_rate, 3)}"
    if r.ni_full_part > 0:
        ni += f" + {_m(r.ni_full_part)} × {pct(r.ni_full_rate, 3)}"
    lines.append(f"דמי ביטוח לאומי (עד {_m(r.ni_threshold)} ₪ בשיעור מופחת): {ni} = {_m(r.national_insurance)} ₪.")
    if r.health > 0 or r.residency == "resident":
        h = f"{_m(r.ni_reduced_part)} × {pct(r.health_reduced_rate, 3)}"
        if r.ni_full_part > 0:
            h += f" + {_m(r.ni_full_part)} × {pct(r.health_full_rate, 3)}"
        lines.append(f"דמי ביטוח בריאות: {h} = {_m(r.health)} ₪.")
    else:
        lines.append("דמי ביטוח בריאות: אין (התובע אינו תושב ישראל).")
    lines.append(f"חלק העובד בהפרשות לפנסיה: {_m(r.gross_month)} × {pct(r.employee_pension_rate)} = "
                 f"{_m(r.employee_pension)} ₪.")
    lines.append(
        f"בדיקה: {_m(r.gross_month)} (ברוטו) − {_m(r.income_tax)} (מס הכנסה) − {_m(r.national_insurance)} "
        f"(ביטוח לאומי) − {_m(r.health)} (ביטוח בריאות) − {_m(r.employee_pension)} (חלק העובד בפנסיה) = "
        f"{_m(r.check_net)} ₪ נטו, השווה לשכר הנטו ששולם.")
    return lines


def _num(x: float) -> str:
    return f"{x:.2f}".rstrip("0").rstrip(".")


# The rates table above the per-period calculation (user, 20.12.2026): for each tax year of the
# claim, the gross ranges the plaintiff's wage passes through, from 0 to the range it falls in,
# with the income tax, NI, health and employee pension rate on each shekel inside the range.
# Only the plaintiff's own ranges; the full tables stay in backend/data (income_tax.csv,
# national_insurance_employee.csv).
# One short paragraph under "שיטת חישוב שכר הברוטו": the intro and the tables' note merged
# (user, 20.12.2026: "אחד אותם בתחביר תמציתי ובהיר")
RATES_INTRO = ("לשם חילוץ ערכי הברוטו המדויקים יש לאתר את שיעורי הניכויים (מס הכנסה וביטוח לאומי) בכל אחת "
               "משנות עבודת התובע, כפי שעודכנו על ידי הרשויות. השיעורים מדורגים לפי גובה השכר, וכל שיעור חל רק "
               "על חלק השכר שבתוך המדרגה שלו. בטבלאות שלהלן מוצגות רק המדרגות ששכר התובע עובר בהן, והמדרגה "
               "העליונה, שבה מסתיים שכרו, מודגשת בצבע כהה.")


def credits_sentence(points: float | None, pension: bool) -> str:
    """What is credited against the tax; points None = they differ between the tax years."""
    pts = ("נקודות הזיכוי של התובע בכל שנת מס" if points is None
           else f"{points:g} נקודות זיכוי" if points else "")
    if pension:
        return ("מהמס מנוכים זיכוי של 35% מחלק העובד בפנסיה" + (f" ו-{pts}" if pts else " (לתובע אין נקודות זיכוי)") + ".")
    return f"מהמס מנוכות {pts}." if pts else "לתובע אין נקודות זיכוי."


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
        brackets = [(float(b["low"]) / 12, None if b.get("high") is None else float(b["high"]) / 12, float(b["rate"]))
                    for b in top.brackets]
        end = brackets[-1][1]
        points = sorted({0.0, *(lo for lo, _, _ in brackets), *(hi for _, hi, _ in brackets if hi is not None)}
                        | ({th} if end is None or th < end else set()))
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
        cp = top.credit_points
        pension = top.employee_pension_rate > 0
        note = (f"{credits_sentence(top.credit_points, pension)} "
                f"מעמד התובע לעניין ביטוח לאומי: {RESIDENCY.get(top.residency, top.residency)}.")
        out.append(RateTable(f"שנת המס {key[0]} ({span})", bands, note, pension))
    return out
