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

import re
from dataclasses import dataclass
from datetime import date

from app.export import claim_wording as W
from app.export import claim_layer8 as L8
from app.export import claim_wording_causes as WC
from app.export import claim_wording_facts as WF
from app.export.claim_periods import fmt_date, money, num
from app.modules.travel_cost import FARE_INDUSTRIES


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
    """Consecutive claim months with the same pattern (daily / one lodging period) and rate: a
    line of layer 8 group "segments" (presentation_payments.travel_lines)."""
    kind: str                     # "daily" | "lodging"
    period: dict | None           # the lodging period (input) of a lodging segment
    line: dict

    def f(self, kind: str, basis: str | None = None) -> float:
        for x in self.line.get("factors") or []:
            if x.get("kind") == kind and x.get("basis") == basis:
                return float(x["value"])  # exact: the wording rounds it once (num)
        return 0.0

    @property
    def rate(self) -> float:
        return L8.value(self.line, "value")

    @property
    def days(self) -> float:
        return self.f("days")

    @property
    def commute(self) -> float:
        return self.f("days", "commute")

    @property
    def months(self) -> int:
        return int(self.f("count", "calendar_months"))

    @property
    def start(self) -> date | None:
        return L8.day(self.line.get("start"))

    @property
    def end(self) -> date | None:
        return L8.day(self.line.get("end"))

    def visits(self) -> int | None:
        """Lodging visits (each = 2 travel days), when the days add up to whole visits."""
        has = any(x.get("basis") == "visits" for x in self.line.get("factors") or [])
        return int(self.f("count", "visits")) if has else None

    @property
    def two_rates(self) -> bool:
        return self.f("value", "trip") > 0

    def employed_months(self) -> float:
        return self.f("months", "employed")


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


_ONE = {"חודשים": "חודש אחד", "שבועות": "שבוע אחד", "יציאות": "יציאה אחת", "ימי נסיעה": "יום נסיעה אחד",
        "ימי עבודה": "יום עבודה אחד", "ימים": "יום אחד"}


def singular(text: str) -> str:
    """"1 חודשים" → "חודש אחד": one of a thing is never written with its plural."""
    return re.sub(rf"(?<![\d.,\-])1 ({'|'.join(_ONE)})(?![א-ת])", lambda m: _ONE[m.group(1)], text)


def _count(x: float) -> str:
    """A count of months: whole when it is (to a tenth), else one decimal."""
    return num(round(x)) if abs(x - round(x)) < 0.05 else num(x, 1)


class TravelExplainer:
    def __init__(self, ctx, tr: dict):
        self.c = ctx
        self.tr = tr
        lodging = (ctx.inp.get("lodging_input") or {}).get("periods") or []
        self.segments = []
        for ln in L8.lines(L8.right(ctx.s, "travel"), "segments"):
            k = int(ln["key"].split(":")[1]) if ln["key"].startswith("lodging:") else None
            self.segments.append(Segment("daily" if k is None else "lodging", lodging[k] if k is not None else None, ln))

    def weekly_days(self) -> int | None:
        """Work days a week, when every work pattern is a plain week with the same number of days."""
        counts = set()
        for p in self.c.inp.get("work_patterns") or []:
            if p.get("pattern_type") not in (None, "weekly_simple") or p.get("level_b"):
                return None
            counts.add(len(p.get("work_days") or []))
        return counts.pop() if len(counts) == 1 and 0 not in counts else None

    # --- wording ----------------------------------------------------------------------------
    def entitlement(self, source: tuple[str, str] | None) -> str:
        """The entitlement sentence up to "בסך". source = the section of an order that refunds the
        actual fare (wood / agriculture / gardening; user, 13.12.2026): cited when the fare is the
        rate of the claimed days, with the general order when that is higher on part of them; a
        fare that is never the rate is not mentioned ("לא לציין מה שלא בשימוש")."""
        on_site = any(s.kind == "lodging" for s in self.segments)

        day = self.tr.get("cost_day")
        if not source or day is None:
            return WC.TRAVEL_BY_ORDER
        costs = [float(day), float(self.tr["cost_one_way"])] if on_site else [float(day)]
        values = [v for s in self.segments
                  for v in ((s.f("value", "trip"), s.f("value", "commute")) if s.two_rates else (s.rate,))]
        used = [any(abs(v - x) < 0.005 for x in costs) for v in values]
        if used and all(used):
            return f"{WC.travel_by_section(*source)}, בסך"
        if not any(used):
            return WC.TRAVEL_BY_GENERAL_ORDER
        part = ("ובחלק מימי הנסיעה הסכום הקבוע בו גבוה מעלות הנסיעה באותם ימים" if on_site
                else "ובחלק מתקופת התביעה הסכום הקבוע בו גבוה מעלות זו")
        return (f"{WC.travel_by_section(*source)}. {WC.my_daily_fare(money(float(day)))} ואולם, על הצדדים חל גם צו ההרחבה הכללי במשק בדבר "
                f"השתתפות המעביד בהוצאות נסיעה לעבודה, {part}. {WC.ENTITLED} לגבוה מבין השניים, בסך")

    def _average(self, seg: Segment) -> tuple[str, str]:
        """(months, days a month): exact when every full month has the same days, else "כ-"."""
        m = seg.employed_months()
        if seg.f("days", "per_month"):
            return _count(m), num(seg.f("days", "per_month"))
        return _count(m), f"כ-{num(seg.f('days', 'per_month_average'), 1)}" if m else "",

    def _lodging_formula(self, seg: Segment) -> tuple[str, float] | None:
        """(formula up to "= N ימים", N) for the lodging visits of a segment, or None."""
        visits = seg.visits()
        if visits is None:
            return None
        p = seg.period
        v = _visits_per_unit(p)
        base = 2 * visits
        if p["pattern_type"] == "monthly" and visits == v * seg.months and seg.employed_months() > seg.months - 0.05:
            return f"{2 * v} ימי נסיעה * {seg.months} חודשים = {num(base)} ימים", base
        if p["pattern_type"] == "weekly" and int(p.get("cycle_weeks") or 1) == 1 and visits % v == 0:
            return f"{2 * v} ימי נסיעה * {visits // v} שבועות = {num(base)} ימים", base
        return f"{visits} יציאות * 2 ימי נסיעה = {num(base)} ימים", base

    def _two_rates(self, seg: Segment) -> str:
        """The segment's calculation when a day travelled from home costs more than a day of
        leaving the site or returning to it (§Daily Cost)."""
        amount = money(L8.amount(seg.line))
        if not seg.f("days", "trip"):  # a month cut by the limitation, claimed at its average
            return f"{num(seg.days)} ימי נסיעה, ובסה\"כ {amount} ₪"
        return (f"{num(seg.f('days', 'trip'))} ימי נסיעה * {money(seg.f('value', 'trip'))} ₪ + {num(seg.commute)} ימים "
                f"{WC.FROM_HOME} * {money(seg.f('value', 'commute'))} ₪ = {amount} ₪")

    def _line_tail(self, seg: Segment) -> str:
        return f" * {money(seg.rate)} ₪ = {money(L8.amount(seg.line))} ₪"

    def plan(self, head: str, rates_daily: str, rates_trip: str) -> list[tuple[str, str]] | None:
        out = self._plan(head, rates_daily, rates_trip)
        return out and [(kind, singular(text)) for kind, text in out]

    def _plan(self, head: str, rates_daily: str, rates_trip: str) -> list[tuple[str, str]] | None:
        """[("item" | "calc", text)] for the cause, after its first ("לא שילמה") paragraph.
        head = the entitlement sentence up to "בסך"; rates_* = the rate(s) with their unit.
        None: no explanation (the caller keeps the plain "N ימים * rate" lines)."""
        segs = self.segments
        if not segs or int(self.tr.get("split_days") or 0) > 0:
            return None
        two = next((s for s in segs if s.two_rates), None)
        if len(segs) == 1 and not two:
            return self._single(segs[0], head)
        any_lodging = any(s.kind == "lodging" for s in segs)
        rates = rates_trip if any_lodging else rates_daily
        if two:
            rates = WC.two_travel_rates(money(two.f("value", "trip")), money(two.f("value", "commute")))
        out = ([("item", f"{head} {rates}."), ("item", WC.LODGED_AT_WORK),
                ("item", f"{WC.ENTITLED} לדמי נסיעות כדלהלן:")] if any_lodging
               else [("item", f"{head} {rates}, וסה\"כ:")])
        for s in segs:
            a, b = s.start, s.end
            if s.period and not s.commute:  # all its days are lodging trips: the lodging's own dates
                a, b = max(a, L8.day(s.period.get("start")) or a), min(b, L8.day(s.period.get("end")) or b)
            label = f"מיום {fmt_date(a)} ועד יום {fmt_date(b)}"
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
            per = f"{avg} ימים בכל חודש" if not avg.startswith("כ-") else f"{avg} ימים בחודש"
            # two items (user, 24.12.2026)
            return [("item", f"{head} {rate} לכל יום עבודה."),
                    ("item", f"בתקופת התביעה ({months} חודשים) {W.WORKED} "
                             f"{week}{num(s.days)} ימי עבודה ({per}), וסה\"כ:"),
                    ("calc", f"{num(s.days)} ימים{self._line_tail(s)}")]
        lf = self._lodging_formula(s)
        if lf is None:
            return None
        p = s.period
        k = int(p.get("cycle_weeks") or 1)
        if p["pattern_type"] == "weekly" and k > 1 or lf[0].startswith(f"{s.visits()} יציאות"):
            about = months_word(k) if p["pattern_type"] == "weekly" else None
            months = _count(s.f("months", "span"))
            out = [("item", f"{head} {rate} בעד יום הנסיעה לאתר {WC.AND_BACK_HOME}."),
                   ("item", WC.LODGED_AT_WORK),
                   ("item", f"בתקופת התביעה ({months} חודשים) {WC.WENT_HOME} {frequency(p)}"
                            f"{f' ({about})' if about else ''}, ובסה\"כ {s.visits()} יציאות, וסה\"כ:")]
        else:
            unit = "בחודש" if p["pattern_type"] == "monthly" else "בשבוע"
            n = 2 * _visits_per_unit(p)
            out = [("item", f"{head} {rate} ליום נסיעה."), ("item", WC.LODGED_AT_WORK),
                   ("item", f"בתקופת התביעה {WC.WENT_HOME} {frequency(p)}, קרי {n} ימי נסיעה {unit} "
                            f"({WC.TRIP_HOME} וחזרה לאתר), וסה\"כ:")]
        if s.commute > 0:
            out += [("calc", lf[0]),
                    ("item", f"ובנוסף, {num(s.commute)} ימי עבודה {WC.DAYS_NOT_ON_SITE}, וסה\"כ:"),
                    ("calc", f"{num(lf[1])} ימים + {num(s.commute)} ימים = {num(s.days)} ימים{self._line_tail(s)}")]
        else:
            out.append(("calc", lf[0] + self._line_tail(s)))
        return out
