"""How the travel days of the claim were counted (statement of claim, cause "דמי נסיעות").

User decisions, 16.12.2026: the claim does not only state "N ימים * rate"; it says how N was
reached, by the plaintiff's pattern in the claim period:
  * travelled from home every day (option A): the work days and the monthly average;
  * slept on site and went home every month / week (option B): "4 ימי נסיעה בחודש (יציאה לביתו
    וחזרה לאתר, פעמיים בחודש)" and "4 ימי נסיעה * 22 חודשים = 88 ימים";
  * went home once in several weeks: "ויצא לביתו אחת ל-9 שבועות עבודה (כחודשיים)" and
    "11 יציאות * 2 ימי נסיעה = 22 ימים", per day "בעד יום הנסיעה לאתר ויום החזרה לביתו";
  * several periods (or rates): one line per period (option A), no extra appendix reference
    (the cause's total line already has one).

Pure functions: the caller (claim_docx.ClaimBuilder) adds the paragraphs.
"""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, timedelta

from app.export import claim_wording as W
from app.export import claim_wording_causes as WC
from app.export import claim_wording_facts as WF
from app.export.claim_periods import fmt_date, money, num
from app.modules.travel_cost import FARE_INDUSTRIES


def _d(s) -> date | None:
    try:
        return date.fromisoformat(str(s)[:10]) if s else None
    except ValueError:
        return None


# --- the way to work and its cost, in the facts (travel/SKILL.md §Daily Cost, 22.12.2026) -----------
def daily_cost_words(c) -> str:
    """", בעלות יומית של X ₪" after "נסע מדי יום ... וחזרה"; a cost that is claimed but not entered
    stays a [placeholder]. Wood / agriculture / gardening: a fare that is never the rate used is not
    mentioned (user, 13.12.2026)."""
    fare = c.inp.get("travel_daily_fare")
    if fare not in (None, "") and float(fare) > 0:
        if c.industry in FARE_INDUSTRIES and not (c.rr.get("travel") or {}).get("actual_fare"):
            return ""
        return WF.at_daily_cost(money(float(fare)))
    return WF.at_daily_cost("[עלות הנסיעה היומית]") if c.claimed("travel") else ""


def route_words(c) -> str:
    """" מסלול הנסיעה: ..." at the end of the fact, when travel is claimed."""
    route = str(c.inp.get("travel_route") or "").strip().rstrip(".")
    if not c.claimed("travel"):
        return ""
    return " " + WF.travel_route(" ".join(route.split()) or "[קטעי הדרך והעלות של כל קטע]")


def commute_words(c) -> str:
    """After the paragraph on lodging away from home: slept in an apartment, he travelled to work
    every day; slept on site, the route is of the trip home."""
    if c.claimed("travel") and c.cd.get("lodging_place") in ("employer_apartment", "own_apartment"):
        return " " + WF.commuted_from_lodging(daily_cost_words(c)) + route_words(c)
    return route_words(c)


@dataclass
class Segment:
    """Consecutive claim months with the same pattern (daily / one lodging period) and rate."""
    kind: str                     # "daily" | "lodging"
    period: dict | None           # the lodging period (input) of a lodging segment
    rate: float
    months: list = field(default_factory=list)
    days: float = 0.0             # travel days in the claim period
    commute: float = 0.0          # of them: daily trips from home (outside lodging visits)
    month_units: list = field(default_factory=list)  # (month, days, employed fraction)
    start: date | None = None
    end: date | None = None
    # a day of leaving the site or returning to it is one way and may cost less than a day
    # travelled from home (§Daily Cost); 0 = the segment has no such days
    trip_rate: float = 0.0
    commute_rate: float = 0.0
    average: bool = False

    @property
    def two_rates(self) -> bool:
        return bool(self.trip_rate and self.commute_rate) and self.trip_rate != self.commute_rate

    def same_rates(self, other: "Segment") -> bool:
        if self.average or other.average:
            return False
        if not (self.trip_rate and other.trip_rate):
            return self.rate == other.rate
        return self.trip_rate == other.trip_rate and (
            not self.commute_rate or not other.commute_rate or self.commute_rate == other.commute_rate)

    @property
    def visit_days(self) -> float:
        return self.days - self.commute

    def visits(self) -> int | None:
        """Lodging visits (each = 2 travel days), when the days add up to whole visits."""
        v2 = self.visit_days
        if self.kind != "lodging" or v2 <= 0 or v2 != int(v2) or int(v2) % 2:
            return None
        return int(v2) // 2

    def employed_months(self) -> float:
        return sum(f for _, _, f in self.month_units)


def _visits_per_unit(p: dict) -> int:
    return sum(int(g.get("count") or 0) for g in p.get("visit_groups") or [])


def frequency(p: dict) -> str:
    """How often the plaintiff went home, in the claim's words."""
    v = _visits_per_unit(p)
    if p.get("pattern_type") == "monthly":
        return {1: "פעם בחודש", 2: "פעמיים בחודש"}.get(v, f"{v} פעמים בחודש")
    k = max(1, int(p.get("cycle_weeks") or 1))
    if k == 1:
        return {1: "פעם בשבוע", 2: "פעמיים בשבוע"}.get(v, f"{v} פעמים בשבוע")
    if v == 1:
        return f"אחת ל-{k} שבועות עבודה"
    return f"{v} פעמים בכל {k} שבועות עבודה"


def months_word(k: int) -> str | None:
    """'כחודשיים' for a cycle of about two months (only for cycles of a month or more)."""
    months = round(k / 4.33)
    if k < 4 or months < 1:
        return None
    return {1: "כחודש", 2: "כחודשיים", 3: "כשלושה חודשים"}.get(months, f"כ-{months} חודשים")


def _count(x: float) -> str:
    """A count of months: whole when it is (to a tenth), else one decimal."""
    return num(round(x)) if abs(x - round(x)) < 0.05 else num(x, 1)


class TravelExplainer:
    def __init__(self, ctx, tr: dict):
        self.c = ctx
        self.tr = tr
        self.periods = [p for p in ((ctx.inp.get("lodging_input") or {}).get("periods") or [])
                        if p.get("pattern_type") in ("weekly", "monthly") and _visits_per_unit(p) > 0]
        self.emp = [(_d(e.get("start")), _d(e.get("end"))) for e in ctx.inp.get("employment_periods") or []]
        self.win = ctx.win_start("general")
        self.segments = self._segments()

    # --- data -------------------------------------------------------------------------------
    def _employed(self, ms: date, me: date) -> tuple[date | None, date | None, float]:
        """First / last employed day of a month inside the claim period, and the month's share."""
        first = last = None
        n = 0
        for s, e in self.emp:
            a = max(x for x in (ms, s, self.win) if x)
            b = min(x for x in (me, e) if x)
            if a <= b:
                n += (b - a).days + 1
                first = a if first is None else min(first, a)
                last = b if last is None else max(last, b)
        return first, last, n / monthrange(ms.year, ms.month)[1]

    def _period_of(self, ms: date, me: date) -> dict | None:
        for p in self.periods:
            s, e = _d(p.get("start")), _d(p.get("end"))
            if (s is None or s <= me) and (e is None or e >= ms):
                return p
        return None

    def _segments(self) -> list[Segment]:
        out: list[Segment] = []
        rows = sorted(self.tr.get("monthly_breakdown") or [], key=lambda m: tuple(m["month"]))
        for m in rows:
            n = float(m.get("travel_days") or 0)
            if n <= 0:
                continue
            u = self.c.month_units("travel", m["month"], n)
            if u <= 0:
                continue
            rate = round(float(m.get("claim_amount") or 0) / n, 4)
            trip_rate, commute_rate = (round(float(m.get(k) or 0), 4) for k in ("trip_rate", "commute_rate"))
            commute = float(m.get("commute_days") or 0)
            commute = commute if u == n else min(commute, round(commute * u / n))
            ms = date(int(m["month"][0]), int(m["month"][1]), 1)
            me = date(ms.year, ms.month, monthrange(ms.year, ms.month)[1])
            period = None if commute >= u else self._period_of(ms, me)
            kind = "lodging" if period else "daily"
            first, last, f = self._employed(ms, me)
            seg = out[-1] if out else None
            new = Segment(kind, period, rate, trip_rate=trip_rate, commute_rate=commute_rate)
            # a month cut by the limitation at two rates is claimed at its average: a line of its own
            new.average = new.two_rates and u != n
            if seg and seg.kind == kind and seg.period is period and seg.same_rates(new):
                seg.trip_rate, seg.commute_rate = seg.trip_rate or trip_rate, seg.commute_rate or commute_rate
            else:
                seg = new
                out.append(seg)
            seg.months.append(tuple(m["month"]))
            seg.days += u
            seg.commute += commute
            seg.month_units.append((tuple(m["month"]), u, f))
            seg.start = seg.start or first or ms
            seg.end = last or me
        return out

    def weekly_days(self) -> int | None:
        """Work days a week, when every work pattern is a plain week with the same number of days."""
        counts = set()
        for p in self.c.inp.get("work_patterns") or []:
            if p.get("pattern_type") not in (None, "weekly_simple") or p.get("level_b"):
                return None
            counts.add(len(p.get("work_days") or []))
        return counts.pop() if len(counts) == 1 and 0 not in counts else None

    def span_months(self, seg: Segment) -> float:
        """Employed months from the segment's first to last day (months without travel days, in
        the middle of a long lodging cycle, included)."""
        total, ms = 0.0, date(seg.start.year, seg.start.month, 1)
        while ms <= seg.end:
            me = date(ms.year, ms.month, monthrange(ms.year, ms.month)[1])
            first, last, f = self._employed(ms, me)
            if first and last:
                a, b = max(first, seg.start), min(last, seg.end)
                total += max(0, (b - a).days + 1) / ((me - ms).days + 1)
            ms = me + timedelta(days=1)
        return total

    # --- wording ----------------------------------------------------------------------------
    def _average(self, seg: Segment) -> tuple[str, str]:
        """(months, days a month): exact when every full month has the same days, else "כ-"."""
        m = seg.employed_months()
        full = {u for _, u, f in seg.month_units if f > 0.999}
        partial = any(f <= 0.999 for _, _, f in seg.month_units)
        if len(full) == 1 and not partial:
            return _count(m), num(next(iter(full)))
        return _count(m), f"כ-{num(seg.days / m, 1)}" if m else "",

    def _lodging_formula(self, seg: Segment) -> tuple[str, float] | None:
        """(formula up to "= N ימים", N) for the lodging visits of a segment, or None."""
        visits = seg.visits()
        if visits is None:
            return None
        p = seg.period
        v = _visits_per_unit(p)
        base = 2 * visits
        if p["pattern_type"] == "monthly" and visits == v * len(seg.months) and seg.employed_months() > len(seg.months) - 0.05:
            return f"{2 * v} ימי נסיעה * {len(seg.months)} חודשים = {num(base)} ימים", base
        if p["pattern_type"] == "weekly" and int(p.get("cycle_weeks") or 1) == 1 and visits % v == 0:
            return f"{2 * v} ימי נסיעה * {visits // v} שבועות = {num(base)} ימים", base
        return f"{visits} יציאות * 2 ימי נסיעה = {num(base)} ימים", base

    def _two_rates(self, seg: Segment) -> str:
        """The segment's calculation when a day travelled from home costs more than a day of
        leaving the site or returning to it (§Daily Cost)."""
        if seg.average:
            return f"{num(seg.days)} ימי נסיעה, ובסה\"כ {money(seg.days * seg.rate)} ₪"
        total = seg.visit_days * seg.trip_rate + seg.commute * seg.commute_rate
        return (f"{num(seg.visit_days)} ימי נסיעה * {money(seg.trip_rate)} ₪ + {num(seg.commute)} ימים "
                f"{WC.FROM_HOME} * {money(seg.commute_rate)} ₪ = {money(total)} ₪")

    def _line_tail(self, seg: Segment) -> str:
        return f" * {money(seg.rate)} ₪ = {money(seg.days * seg.rate)} ₪"

    def plan(self, head: str, rates_daily: str, rates_trip: str) -> list[tuple[str, str]] | None:
        """[("item" | "calc", text)] for the cause, after its first ("לא שילמה") paragraph.
        head = the entitlement sentence up to "בסך"; rates_* = the rate(s) with their unit.
        None: no explanation (the caller keeps the plain "N ימים * rate" lines)."""
        segs = self.segments
        if not segs or int(self.tr.get("split_days") or 0) > 0:
            return None
        two = next((s for s in segs if s.two_rates and not s.average), None) or next((s for s in segs if s.two_rates), None)
        if len(segs) == 1 and not two:
            return self._single(segs[0], head)
        any_lodging = any(s.kind == "lodging" for s in segs)
        rates = rates_trip if any_lodging else rates_daily
        if two:
            rates = WC.two_travel_rates(money(two.trip_rate), money(two.commute_rate))
        out = [("item", f"{head} {rates}, וסה\"כ:")]
        for s in segs:
            label = f"מיום {fmt_date(s.start)} ועד יום {fmt_date(s.end)}"
            if s.kind == "daily":
                months, avg = self._average(s)
                desc = f"{WC.WENT_DAILY}, {avg} ימי עבודה בחודש" if avg else WC.WENT_DAILY
                # an average ("כ-19") does not multiply out to the days counted: the days are
                # stated as counted, the average stays in the description (21.12.2026 audit:
                # "25 חודשים * כ-19 ימים = 474 ימים")
                formula = (f"{months} חודשים * {avg} ימים = {num(s.days)} ימים"
                           if avg and not avg.startswith("כ-") else f"{num(s.days)} ימים")
            else:
                desc = f"{WC.STAYED_ON_SITE} {frequency(s.period)}"
                if s.two_rates:
                    out.append(("calc", f"{label} ({desc}): {self._two_rates(s)}"))
                    continue
                lf = self._lodging_formula(s)
                if lf is None:
                    formula = f"{num(s.days)} ימים"
                elif s.commute > 0:
                    formula = f"{lf[0]} + {num(s.commute)} ימים {WC.FROM_HOME} = {num(s.days)} ימים"
                else:
                    formula = lf[0]
            out.append(("calc", f"{label} ({desc}): {formula}{self._line_tail(s)}"))
        return out

    def _single(self, s: Segment, head: str) -> list[tuple[str, str]] | None:
        rate = f"{money(s.rate)} ₪"
        if s.kind == "daily":
            months, avg = self._average(s)
            wd = self.weekly_days()
            week = f"{wd} ימים בשבוע, ובסה\"כ " if wd else ""
            per = f"{avg} ימים בכל חודש" if not avg.startswith("כ-") else f"{avg} ימים בחודש בממוצע"
            return [("item", f"{head} {rate} לכל יום עבודה. בתקופת התביעה ({months} חודשים) {W.WORKED} "
                             f"{week}{num(s.days)} ימי עבודה ({per}), וסה\"כ:"),
                    ("calc", f"{num(s.days)} ימים{self._line_tail(s)}")]
        lf = self._lodging_formula(s)
        if lf is None:
            return None
        p = s.period
        k = int(p.get("cycle_weeks") or 1)
        if p["pattern_type"] == "weekly" and k > 1 or lf[0].startswith(f"{s.visits()} יציאות"):
            about = months_word(k) if p["pattern_type"] == "weekly" else None
            months = _count(self.span_months(s))
            out = [("item", f"{WC.STAYED_ON_SITES} {frequency(p)}{f' ({about})' if about else ''}, ובמשך "
                            f"{months} חודשי תקופת התביעה – {s.visits()} יציאות. {head} {rate} בעד יום הנסיעה "
                            f"לאתר {WC.AND_BACK_HOME}, וסה\"כ:")]
        else:
            unit = "בחודש" if p["pattern_type"] == "monthly" else "בשבוע"
            n = 2 * _visits_per_unit(p)
            out = [("item", f"{head} {rate} ליום נסיעה, בעד {n} ימי נסיעה {unit} ({WC.TRIP_HOME} וחזרה לאתר, "
                            f"{frequency(p)}), וסה\"כ:")]
        if s.commute > 0:
            out += [("calc", lf[0]),
                    ("item", f"ובנוסף, {num(s.commute)} ימי עבודה {WC.DAYS_NOT_ON_SITE}, וסה\"כ:"),
                    ("calc", f"{num(lf[1])} ימים + {num(s.commute)} ימים = {num(s.days)} ימים{self._line_tail(s)}")]
        else:
            out.append(("calc", lf[0] + self._line_tail(s)))
        return out
