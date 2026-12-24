"""Net → gross (גילום שכר נטו) module.

A net wage is grossed up "in real time" (ע"ע 3393-02-17 גב, 24.6.2018): the gross is the
wage from which the employee's compulsory deductions of that month leave exactly the net
that was paid. The deductions:
- income tax by Income Tax Regulations (Deduction from Salary and Wages), 1993, reg. 3(a) and First Schedule (תוספת א'):
  the month's salary × 12, the annual brackets of the tax year, less the annual credit
  points and the 35% credit on the employee's pension contribution (Ordinance §45A), ÷ 12;
- national insurance and health tax, employee share (resident or non-resident), each on the
  part up to the reduced-rate threshold and on the part above it;
- the employee's pension contribution, as part of the wage (user decision 13.12.2026).
A resident under 18 pays neither national insurance nor health tax (net-to-gross SKILL §Under 18).

net(gross) is piecewise linear and strictly increasing, so it is inverted exactly: the
segment between two breakpoints (bracket ceilings, NI threshold, the point where the tax
before credits passes the credits) is found, and the gross is solved on it. The result is
checked back: gross − deductions = net. No coefficient, no iteration, no rounding.

See docs/skills/net-to-gross/SKILL.md.
"""

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent.parent / "data"

# Credit on the employee's pension contribution (Income Tax Ordinance §45A): 35%.
PENSION_CREDIT_RATE = Decimal("0.35")
TWELVE = Decimal("12")
ZERO = Decimal("0")


@dataclass(frozen=True)
class TaxYear:
    year: int
    credit_point: Decimal                                  # monthly value of one point
    brackets: tuple[tuple[Decimal | None, Decimal], ...]   # (annual ceiling or None, rate)


@dataclass(frozen=True)
class NiRates:
    effective_date: date
    threshold: Decimal                 # monthly reduced-rate threshold (60% of the average wage)
    resident_ni_reduced: Decimal
    resident_ni_full: Decimal
    resident_health_reduced: Decimal
    resident_health_full: Decimal
    non_resident_ni_reduced: Decimal
    non_resident_ni_full: Decimal
    area_ni_reduced: Decimal = ZERO   # a Palestinian employed in the Area (settlements, military sites)
    area_ni_full: Decimal = ZERO

    def rates(self, residency: bool | str, minor: bool = False) -> tuple[Decimal, Decimal, Decimal, Decimal]:
        """(NI reduced, NI full, health reduced, health full) for "resident" (or True), "area" (a resident
        of the territories employed in the Area: BTL's own table, user 20.12.2026) or a non-resident.
        Only a resident pays health tax. minor (under 18): a resident pays nothing; the others' share is
        maternity insurance, which the law charges at any age (National Insurance Law §335(a), §342(c))."""
        if residency is True or residency == "resident":
            if minor:
                return ZERO, ZERO, ZERO, ZERO
            return (self.resident_ni_reduced, self.resident_ni_full,
                    self.resident_health_reduced, self.resident_health_full)
        if residency == "area":
            return self.area_ni_reduced, self.area_ni_full, ZERO, ZERO
        return self.non_resident_ni_reduced, self.non_resident_ni_full, ZERO, ZERO


@dataclass(frozen=True)
class BracketPart:
    low: Decimal        # annual
    high: Decimal | None
    rate: Decimal
    income: Decimal     # annual income taxed in this bracket
    tax: Decimal        # annual


@dataclass(frozen=True)
class Deductions:
    gross: Decimal
    annual_income: Decimal              # gross × 12 (reg. 3(a), First Schedule)
    brackets: tuple[BracketPart, ...]
    annual_tax_before_credits: Decimal
    annual_credit_points: Decimal       # points × point value × 12
    annual_pension_credit: Decimal      # 35% × employee pension × 12
    income_tax: Decimal                 # monthly: max(0, annual tax − credits) ÷ 12
    ni_reduced_part: Decimal            # the monthly wage up to the threshold
    ni_full_part: Decimal               # above it
    national_insurance: Decimal
    health: Decimal
    employee_pension: Decimal

    @property
    def total(self) -> Decimal:
        return self.income_tax + self.national_insurance + self.health + self.employee_pension

    @property
    def net(self) -> Decimal:
        return self.gross - self.total


@dataclass(frozen=True)
class GrossUp:
    """One gross-up: the monthly net and the gross that leaves it, with every step."""
    net: Decimal
    gross: Decimal
    ratio: Decimal                # gross ÷ net (a result, never an input)
    tax_year: int
    deductions: Deductions
    credit_points: Decimal
    credit_point_value: Decimal
    ni_threshold: Decimal
    ni_rates: tuple[Decimal, Decimal, Decimal, Decimal]
    employee_pension_rate: Decimal
    residency: str                # "resident" | "non_resident" | "area"
    check_net: Decimal            # gross − deductions, = net
    ni_minor: bool = False        # a resident under 18: no national insurance and no health tax


_tax_cache: dict[int, TaxYear] | None = None
_ni_cache: list[NiRates] | None = None
_pension_cache: list[tuple[date, Decimal]] | None = None
_status_points_cache: list[tuple[str, int | None, int | None, Decimal, Decimal]] | None = None

# Worker status for tax credit points (hidden feature, user 13.12.2026): personal_details.worker_status
WORKER_STATUSES = ("resident", "foreign_care", "foreign_other", "palestinian", "no_permit")


def _load_tax() -> dict[int, TaxYear]:
    global _tax_cache
    if _tax_cache is None:
        out = {}
        with open(DATA_DIR / "income_tax.csv", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                brackets = [(Decimal(row[f"b{i}"]), Decimal(row[f"r{i}"])) for i in range(1, 7)]
                brackets.append((None, Decimal(row["r7"])))
                out[int(row["year"])] = TaxYear(int(row["year"]), Decimal(row["credit_point_monthly"]),
                                                tuple(brackets))
        _tax_cache = out
    return _tax_cache


def _load_ni() -> list[NiRates]:
    global _ni_cache
    if _ni_cache is None:
        with open(DATA_DIR / "national_insurance_employee.csv", encoding="utf-8") as f:
            rows = [NiRates(date.fromisoformat(r["effective_date"]), Decimal(r["threshold"]),
                            Decimal(r["resident_ni_reduced"]), Decimal(r["resident_ni_full"]),
                            Decimal(r["resident_health_reduced"]), Decimal(r["resident_health_full"]),
                            Decimal(r["non_resident_ni_reduced"]), Decimal(r["non_resident_ni_full"]),
                            Decimal(r["area_ni_reduced"]), Decimal(r["area_ni_full"]))
                    for r in csv.DictReader(f)]
        _ni_cache = sorted(rows, key=lambda r: r.effective_date)
    return _ni_cache


def _load_pension() -> list[tuple[date, Decimal]]:
    global _pension_cache
    if _pension_cache is None:
        with open(DATA_DIR / "employee_pension_rate.csv", encoding="utf-8") as f:
            rows = [(date.fromisoformat(r["effective_date"]), Decimal(r["rate"])) for r in csv.DictReader(f)]
        _pension_cache = sorted(rows)
    return _pension_cache


def _load_status_points():
    global _status_points_cache
    if _status_points_cache is None:
        with open(DATA_DIR / "credit_points_by_status.csv", encoding="utf-8") as f:
            _status_points_cache = [
                (r["status"], int(r["from_year"]) if r["from_year"] else None,
                 int(r["to_year"]) if r["to_year"] else None, Decimal(r["male"]), Decimal(r["female"]))
                for r in csv.DictReader(f)]
    return _status_points_cache


def status_credit_points(status: str, year: int, gender: str = "male") -> Decimal:
    """The basic tax credit points of a worker status in a tax year (credit_points_by_status.csv):
    residents 2.25 (woman 2.75, without children's points); legal foreign workers per the foreign-worker
    credit regulations 2014 (care 2.25; other sectors 1 from 2018); Palestinians (area residents credits order 1995) 2.25;
    no permit 0. Unknown status → 0."""
    for st, lo, hi, male, female in _load_status_points():
        if st == status and (lo is None or year >= lo) and (hi is None or year <= hi):
            return female if gender == "female" else male
    return ZERO


def tax_year(year: int) -> TaxYear:
    """The tax tables of a year; before the first / after the last year, the nearest one."""
    data = _load_tax()
    return data[min(max(year, min(data)), max(data))]


def ni_rates(target: date) -> NiRates:
    rows = _load_ni()
    found = rows[0]
    for r in rows:
        if r.effective_date <= target:
            found = r
    return found


def employee_pension_rate(target: date) -> Decimal:
    rows = _load_pension()
    found = rows[0][1]
    for d, rate in rows:
        if d <= target:
            found = rate
    return found


def deductions(g: Decimal, ty: TaxYear, ni: NiRates, resident: bool | str, points: Decimal,
               pension_rate: Decimal, minor: bool = False) -> Deductions:
    """Every compulsory deduction from the monthly gross g."""
    annual = g * TWELVE
    parts = []
    raw = ZERO
    low = ZERO
    for ceiling, rate in ty.brackets:
        top = annual if ceiling is None else min(annual, ceiling)
        if top > low:
            parts.append(BracketPart(low, ceiling, rate, top - low, (top - low) * rate))
            raw += (top - low) * rate
        if ceiling is None or annual <= ceiling:
            break
        low = ceiling
    pension = g * pension_rate
    credit_points = points * ty.credit_point * TWELVE
    pension_credit = pension * PENSION_CREDIT_RATE * TWELVE
    tax = max(ZERO, raw - credit_points - pension_credit) / TWELVE
    nr, nf, hr, hf = ni.rates(resident, minor)
    reduced = min(g, ni.threshold)
    full = max(ZERO, g - ni.threshold)
    return Deductions(
        gross=g, annual_income=annual, brackets=tuple(parts), annual_tax_before_credits=raw,
        annual_credit_points=credit_points, annual_pension_credit=pension_credit, income_tax=tax,
        ni_reduced_part=reduced, ni_full_part=full, national_insurance=reduced * nr + full * nf,
        health=reduced * hr + full * hf, employee_pension=pension,
    )


@dataclass(frozen=True)
class Segment:
    """The stretch of gross wages where net(gross) is one straight line and the net falls.
    kind: "zero" | "ni" (the NI reduced-rate threshold) | "bracket" (an annual bracket ceiling ÷ 12)
    | "credits" (where the tax before credits passes the credits) | "open" (above the last breakpoint)."""
    low: Decimal
    high: Decimal
    net_low: Decimal
    net_high: Decimal
    low_kind: str
    high_kind: str
    low_ceiling: Decimal | None = None    # the annual ceiling, for kind "bracket"
    high_ceiling: Decimal | None = None
    low_rate: Decimal | None = None       # the rate of the bracket that ends at the point, for "bracket"
    high_rate: Decimal | None = None

    @property
    def net_per_gross(self) -> Decimal:
        """Net added by each shekel of gross on the segment."""
        return (self.net_high - self.net_low) / (self.high - self.low)


def _segment(net: Decimal, ded, ty: TaxYear, ni: NiRates, ni_applies: bool = True) -> Segment:
    """Monthly breakpoints of net(g): bracket ceilings ÷ 12 and the NI threshold, plus the point
    where the tax before credits passes the credits (the tax stops being 0). ni_applies False: no
    national insurance is deducted, so its threshold is not a breakpoint."""
    kinds: dict[Decimal, tuple] = {ZERO: ("zero", None, None)}
    if ni_applies:
        kinds.setdefault(ni.threshold, ("ni", None, None))
    for c, rate in ty.brackets:
        if c is not None:
            kinds[c / TWELVE] = ("bracket", c, rate)
    pts = sorted(kinds)
    for a, b in zip(pts, pts[1:]):
        da, db = ded(a), ded(b)
        ea = da.annual_tax_before_credits - da.annual_credit_points - da.annual_pension_credit
        eb = db.annual_tax_before_credits - db.annual_credit_points - db.annual_pension_credit
        if ea < 0 < eb:
            kinds.setdefault(a + (b - a) * (-ea) / (eb - ea), ("credits", None, None))
    pts = sorted(kinds)
    seg = next(((a, b) for a, b in zip(pts, pts[1:]) if ded(b).net >= net), None)
    if seg is None:  # above the last breakpoint net(g) is linear (the top rates)
        seg = (pts[-1], pts[-1] * 2 + Decimal("100000"))
        kinds[seg[1]] = ("open", None, None)
    a, b = seg
    ka, kb = kinds[a], kinds[b]
    return Segment(low=a, high=b, net_low=ded(a).net, net_high=ded(b).net, low_kind=ka[0], high_kind=kb[0],
                   low_ceiling=ka[1], high_ceiling=kb[1], low_rate=ka[2], high_rate=kb[2])


def segment_of(net: Decimal, target: date, residency: str = "non_resident", credit_points: Decimal = ZERO,
               include_employee_pension: bool = True, minor: bool = False) -> Segment | None:
    """The segment on which gross_up solved `net` (for the displays: how the gross was found)."""
    if net <= 0:
        return None
    ty = tax_year(target.year)
    ni = ni_rates(target)
    p_rate = employee_pension_rate(target) if include_employee_pension else ZERO
    resident = residency if residency in ("resident", "area") else False
    return _segment(net, lambda g: deductions(g, ty, ni, resident, credit_points, p_rate, minor), ty, ni,
                    any(ni.rates(resident, minor)))


def gross_up(net: Decimal, target: date, residency: str = "non_resident",
             credit_points: Decimal = ZERO, include_employee_pension: bool = True, minor: bool = False) -> GrossUp:
    """The monthly gross that leaves `net` after the deductions of `target`'s month.
    minor: the worker was under 18 in that month."""
    ty = tax_year(target.year)
    ni = ni_rates(target)
    resident = residency if residency in ("resident", "area") else False
    p_rate = employee_pension_rate(target) if include_employee_pension else ZERO

    def ded(g: Decimal) -> Deductions:
        return deductions(g, ty, ni, resident, credit_points, p_rate, minor)

    if net <= 0:
        gross = ZERO
    else:
        seg = _segment(net, ded, ty, ni, any(ni.rates(resident, minor)))
        gross = seg.low + (net - seg.net_low) * (seg.high - seg.low) / (seg.net_high - seg.net_low)
    final = ded(gross)
    return GrossUp(
        net=net, gross=gross, ratio=(gross / net if net > 0 else Decimal("1")), tax_year=ty.year,
        deductions=final, credit_points=credit_points, credit_point_value=ty.credit_point,
        ni_threshold=ni.threshold, ni_rates=ni.rates(resident, minor), employee_pension_rate=p_rate,
        residency=residency, check_net=final.net, ni_minor=minor and residency == "resident",
    )


def monthly_net_basis(amount: Decimal, salary_type: str, weekly_hours: Decimal,
                      avg_day_hours: Decimal, avg_shift_hours: Decimal) -> Decimal:
    """The net paid in a month for the pattern's work (skill §Monthly Net): hourly × weekly
    hours, daily × days a week, per-shift × shifts a week (× 52 ÷ 12); a monthly wage is itself."""
    if salary_type == "monthly":
        return amount
    if salary_type == "hourly":
        units = weekly_hours
    elif salary_type == "daily":
        units = weekly_hours / avg_day_hours if avg_day_hours > 0 else ZERO
    elif salary_type == "per_shift":
        units = weekly_hours / avg_shift_hours if avg_shift_hours > 0 else ZERO
    else:
        raise ValueError(f"Unknown salary type: {salary_type}")
    return amount * units * Decimal("52") / TWELVE


def to_record(gu: GrossUp) -> dict:
    """The gross-up as stored on the period × month record (net_to_gross), for the displays."""
    dd = gu.deductions
    nr, nf, hr, hf = gu.ni_rates
    return {
        "tax_year": gu.tax_year, "residency": gu.residency, "ni_minor": gu.ni_minor,
        "credit_points": gu.credit_points, "credit_point_value": gu.credit_point_value,
        "other_income": ZERO,  # assumption: the worker had no other income (skill §Assumptions)
        "annual_income": dd.annual_income,
        "brackets": [{"low": b.low, "high": b.high, "rate": b.rate, "income": b.income, "tax": b.tax}
                     for b in dd.brackets],
        "annual_tax_before_credits": dd.annual_tax_before_credits,
        "annual_credit_points": dd.annual_credit_points, "annual_pension_credit": dd.annual_pension_credit,
        "income_tax": dd.income_tax,
        "ni_threshold": gu.ni_threshold, "ni_reduced_part": dd.ni_reduced_part, "ni_full_part": dd.ni_full_part,
        "ni_reduced_rate": nr, "ni_full_rate": nf, "health_reduced_rate": hr, "health_full_rate": hf,
        "national_insurance": dd.national_insurance, "health": dd.health,
        "employee_pension_rate": gu.employee_pension_rate, "employee_pension": dd.employee_pension,
        "total_deductions": dd.total, "check_net": gu.check_net,
    }
