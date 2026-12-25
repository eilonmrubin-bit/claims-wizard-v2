"""A renovation worker's travel time in the statement of claim: the sites, the distance and the time of
the trip, then hours × wage (travel/SKILL.md §Travel Time). A mixin of claim_docx.Builder; every sum
is from layer 8."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from app.export import claim_layer8 as L8, claim_paid as CP
from app.export import claim_wording_causes as WC
from app.export.claim_periods import fmt_date, money, num


class TravelTimeSections:
    """Mixin: needs self.c, self.heading, self.item, self.calc_line and self.totals."""

    def travel_time_lines(self) -> list[ET.Element]:
        from app.utils.static_data import get_static_data
        c = self.c
        cfg = get_static_data().settings.travel_time_config[c.industry]
        by_site: dict[int, list[dict]] = {}
        for ln in L8.lines(L8.right(c.s, "travel_time"), "sites"):
            by_site.setdefault(int(ln["key"].split(":")[1]), []).append(ln)
        out = [self.heading("זמן נסיעה:")]
        out += [self.item(self._site_fact(i, lines)) for i, lines in by_site.items()]
        if (c.rr.get("travel") or {}).get("has_lodging"):
            out.append(self.item(WC.ONLY_TRIPS_HOME))
        out.append(self.item(WC.by_order(cfg["claim_source"], WC.TRAVEL_TIME_BEYOND,
                                         CP.unpaid_name(c, "travel_time", "עבור זמן הנסיעה"))))
        for i, lines in by_site.items():
            for ln in lines:
                name = [self._place(i)] if len(by_site) > 1 else []
                if len(lines) > 1:  # the wage changed: a line per wage, with its dates
                    name.append(f"{fmt_date(L8.day(ln['start']))} עד {fmt_date(L8.day(ln['end']))}")
                lead = ", ".join(name) + ": " if name else ""
                out.append(self.calc_line(f"{lead}כ-{num(L8.value(ln, 'hours'))} שעות * {L8.text(ln, 'value')} ₪"
                                          f" = {money(L8.amount(ln))} ₪"))
        return out + self.totals("travel_time", suffix=" בתוספת ריבית והצמדה כדין.")

    def _place(self, i: int) -> str:
        return self.c.inp["work_sites"][i].get("place") or "[מקום האתר]"

    def _site_fact(self, i: int, lines: list[dict]) -> str:
        """An estimate that nobody checked stays a [placeholder] for the lawyer."""
        site = self.c.inp["work_sites"][i]
        shown = (lambda x: f"[{x}]") if site.get("estimated") else (lambda x: x)
        n = int(site.get("days") or 0)
        unit = "בחודש" if site.get("days_unit") == "month" else "בשבוע"
        days = "" if not n else f"יום אחד {unit}" if n == 1 else f"{n} ימים {unit}"
        shared = any(j != i and s.get("days") and (s.get("start") or "") <= (site.get("end") or "9999")
                     and (site.get("start") or "") <= (s.get("end") or "9999") for j, s in enumerate(self.c.inp["work_sites"]))
        start, end = min(L8.day(ln["start"]) for ln in lines), max(L8.day(ln["end"]) for ln in lines)
        beyond = (self.c.rr["travel_time"]["sites"][i])["minutes_beyond"]
        return WC.worked_at_site(
            f"מיום {fmt_date(start)} ועד יום {fmt_date(end)}", days, shared, self._place(i),
            shown(num(float(site["distance_km"]))), site.get("origin") or "home",
            shown(num(float(site["travel_minutes"]))), shown(num(float(beyond), 0)))
