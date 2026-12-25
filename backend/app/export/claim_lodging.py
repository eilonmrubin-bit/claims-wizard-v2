"""The אש"ל of the lodging nights in the statement of claim: where the plaintiff slept, on whose demand,
when and how many nights (meal-allowance/SKILL.md §3.1-3.2). A mixin of claim_docx.Builder."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from app.export import claim_wording_causes as WC
from app.export.claim_periods import d, fmt_date, months_or_days


class LodgingSections:
    """Mixin: needs self.c, self.item and self.calc_line."""

    def lodging_lines(self) -> list[ET.Element]:
        """Where, at whose request, when and how many nights (user, 09.12.2026).

        Several lodging periods are listed by dates (dates only where the period has no name).
        """
        # where, by "היכן לן העובד" on the form (user, 12.12.2026)
        where = {"sites": "באתרי הנתבעת", "employer_apartment": WC.IN_EMPLOYER_APARTMENT, "own_apartment": WC.IN_OWN_APARTMENT}.get(self.c.cd.get("lodging_place") or "",
                                                              "[באתר העבודה / בסמוך לאתר העבודה]")
        demand = (self.c.rr.get("meal_allowance") or {}).get("demand_basis") or ""
        where += f" {WC.LODGING_DEMAND.get(demand, WC.LODGING_DEMAND_UNKNOWN)}"
        spans, lodged = [], []
        for p in sorted(((self.c.s.get("input") or {}).get("lodging_input") or {}).get("periods") or [],
                        key=lambda p: p.get("start") or ""):
            n = sum(int(g.get("nights_per_visit") or 0) * int(g.get("count") or 0) for g in p.get("visit_groups") or [])
            if p.get("pattern_type") not in ("weekly", "monthly") or n <= 0:
                continue
            nights = "לילה אחד" if n == 1 else f"{n} לילות"
            weeks = int(p.get("cycle_weeks") or 1)
            if p["pattern_type"] == "monthly":
                unit = "בחודש"
            elif weeks > 1:
                unit = f"בכל {weeks} שבועות עבודה"
            else:
                unit = "בשבוע"
            ls_, le_ = d(p.get('start')), d(p.get('end'))
            dates = f"מיום {fmt_date(ls_)} ועד יום {fmt_date(le_)}"
            if ls_ and le_:  # the months of each period (user, 21.12.2026)
                eps_ = [(d(e.get("start")), d(e.get("end"))) for e in self.c.inp.get("employment_periods") or []
                        if e.get("start") and e.get("end")]
                dates += f" (סה\"כ: {months_or_days(ls_, le_, eps_ or None)})"
            spans.append((dates, f"{nights} {unit}"))
            lodged.append(p)
        if len(spans) == 1:
            # user 09.12.2026: lodging over the whole employment = "during his employment", no dates;
            # a lodging period of its own gets its dates
            eps = (self.c.s.get("input") or {}).get("employment_periods") or []
            first = min((d(e.get("start")) for e in eps if e.get("start")), default=None)
            last = max((d(e.get("end")) for e in eps if e.get("end")), default=None)
            if first and last and d(lodged[0].get("start")) <= first and d(lodged[0].get("end")) >= last:
                return [self.item(f"{WC.DURING_EMPLOYMENT} {WC.STAYED} {where}, {spans[0][1]}.")] + self.demand_lines()
            return [self.item(f"{spans[0][0]} {WC.STAYED} {where}, {spans[0][1]}.")] + self.demand_lines()
        lines = [self.item(f"{WC.STAYED_} {where}, כדלהלן:")]
        lines += [self.calc_line(f"{d}: {t}.") for d, t in spans]
        return lines + self.demand_lines()

    def demand_lines(self) -> list[ET.Element]:
        """Who demanded it, when and how: the worker proves the demand (meal-allowance/SKILL.md
        §3.2). Not entered: a yellow placeholder for the lawyer."""
        from app.export.claim_docx import finish_sentence
        text = (self.c.cd.get("lodging_demand_details") or "").strip()
        facts = []
        if (self.c.rr.get("meal_allowance") or {}).get("demand_basis") == "circumstances":
            facts = [self.item(WC.NO_WAY_HOME)]
        elif not text:
            facts = [self.item(WC.DEMAND_DETAILS_MISSING)]
        return facts + [self.item(finish_sentence(ln)) for ln in text.splitlines() if ln.strip()]
