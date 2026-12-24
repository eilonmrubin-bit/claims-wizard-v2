"""Layer 8 lines of overtime (presentation/SKILL.md, step 5).

Every priced hour of a shift (layer 2 pricing_breakdown) inside the claim period, in part for a
month cut by limitation, summed by category: rest day or not, base paid or not, the hour's rate
(100% to 200%) and the claimed part of it (25% to 100%). Two groups: `wages` (a line per category
and hourly wage, by the first day the wage was seen) and `average` (a line per category at its
average hourly wage, for a claim of many wages).
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal

from ..ssot import CalcLine, Factor, OvertimeResult, RightPresentation
from .overtime.day_names import is_holiday_rest
from .presentation import ZERO, MonthShare, group, shown

ONE = Decimal(1)
# basis of the "hours" factor of a rest line: whose rest the hours fell in (the claim names it)
REST_OF = {(True, False): "weekly", (False, True): "holiday", (True, True): "weekly_holiday"}
HALF_SHEKEL = Decimal("0.5")


def _kind(in_rest: bool, rate: Decimal) -> str:
    if in_rest:
        return "rest_ot" if rate > Decimal("1.5") else "rest"
    return "regular" if rate <= ONE else "ot"


def _wage_places(hours: Decimal, wage: Decimal, claim: Decimal, amount: Decimal) -> int:
    """3 digits for the hourly wage, or 4 to 5 when thousands of hours times a wage of 3 digits
    miss the amount by more than half a shekel (a wage like 33.3333)."""
    h = shown(hours, 2)
    if h <= 0 or claim <= 0 or abs(h * shown(wage, 3) * claim - amount) <= HALF_SHEKEL:
        return 3
    exact = amount / (hours * claim)
    for places in (4, 5):
        if abs(h * shown(exact, places) * claim - amount) <= HALF_SHEKEL:
            return places
    return 3


def overtime_lines(ot: OvertimeResult, shifts: list, share: MonthShare) -> RightPresentation:
    cats: dict[tuple, list[Decimal]] = {}
    by_wage: dict[tuple, list[Decimal]] = {}
    rests: dict[tuple, set[bool]] = {}  # of a rest category: a weekly rest day's (False), a holiday's (True)
    first_seen: dict[Decimal, date] = {}
    for sh in shifts or []:
        day = sh.assigned_day or sh.date
        if day is None:
            continue
        f = share.claimed(sh.month or (day.year, day.month))
        if f <= 0:
            continue
        holiday = is_holiday_rest(sh)
        for pb in sh.pricing_breakdown or []:
            if pb.claim_amount <= 0:
                continue
            key = (bool(pb.in_rest), bool(pb.unpaid_base), pb.rate_multiplier, pb.claim_multiplier)
            # wages that differ past the third digit are one wage on the line
            wage = pb.hourly_wage.quantize(Decimal("0.001"), rounding=ROUND_HALF_EVEN)
            for k in (key, key + (wage,)):
                v = (cats if len(k) == 4 else by_wage).setdefault(k, [ZERO, ZERO])
                v[0] += pb.hours * f
                v[1] += pb.claim_amount * f
                if pb.in_rest:
                    rests.setdefault(k, set()).add(holiday)
            first_seen.setdefault(wage, day)
    cats = {k: v for k, v in cats.items() if v[1] > Decimal("0.005")}
    order = sorted(cats, key=lambda k: (k[0], not k[1], k[2]))

    def line(k: tuple, hours: Decimal, amount: Decimal, wage: Decimal, basis: str, places: int,
             start: date | None = None, period_wage: Decimal | None = None, seen: set[bool] | None = None) -> CalcLine:
        status = "unpaid" if k[1] else "base_paid"
        # numerator: the period's hourly wage, when the line prints the exact wage instead
        return CalcLine(key=f"{_kind(k[0], k[2])}:{status}", start=start, end=start,
                        factors=[Factor("hours", hours, 2, basis=REST_OF.get((False in (seen or ()), True in (seen or ())))),
                                 Factor("rate", k[3], 4),
                                 Factor("salary", wage, places, basis=basis, numerator=period_wage)],
                        amount=amount)

    wages_lines: list[CalcLine] = []
    average: list[CalcLine] = []
    for k in order:
        rows = sorted(((kw[-1], v) for kw, v in by_wage.items() if kw[:-1] == k and v[1] > Decimal("0.005")),
                      key=lambda r: first_seen.get(r[0], date.max))
        for w, (hrs, amt) in rows:
            wage = w
            places = _wage_places(hrs, w, k[3], amt)
            if places > 3:
                wage = amt / (hrs * k[3])
            wages_lines.append(line(k, hrs, amt, wage, "hourly", places, first_seen.get(w), w, rests.get(k + (w,))))
        hrs, amt = cats[k]
        avg = amt / (hrs * k[3]) if hrs > 0 and k[3] > 0 else ZERO
        average.append(line(k, hrs, amt, avg, "hourly_average", 3, seen=rests.get(k)))

    # the facts sentence: the days worked in the claim period (a month cut by limitation in
    # part, rounded to whole days) and the overtime hours of those months
    months = [(m, share.claimed(m.month)) for m in ot.monthly_breakdown]
    months = [(m, f) for m, f in months if f > 0]
    shifts_count = sum((Decimal(m.shifts_count) * f for m, f in months), ZERO)
    facts = {
        "shifts": shifts_count.quantize(ONE, rounding=ROUND_HALF_EVEN),
        "ot_hours": sum((m.ot_hours for m, _ in months), ZERO),
        "wages": Decimal(len(first_seen)),
    }
    return RightPresentation(right_id="overtime", groups=[group("wages", wages_lines), group("average", average)],
                             facts=facts)
