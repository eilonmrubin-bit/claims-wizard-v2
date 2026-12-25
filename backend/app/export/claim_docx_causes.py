"""Sentences of the severance and holiday causes, a part of the claim builder (claim_docx.Builder)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from app.export import claim_layer8 as L8
from app.export import claim_wording as W, claim_wording_causes as WC
from app.export.claim_periods import EVE_NAME, REST_NAME, absence_divisor, d, fmt_date, money, num
from app.modules.holidays import get_industry_rules


class CauseSentences:
    def short_period_lines(self, rp: dict, sv: dict, interest: bool) -> list[ET.Element]:
        """After a break of more than six months, the order's contributions for an employment short of a
        year (layer 8 "short"), and the total with the statutory severance above it."""
        from app.export.claim_docx import pct
        rows = L8.lines(rp, "short")
        if not rows:
            return []
        spans = " ו".join(f"מיום {fmt_date(d(s['start']))} ועד יום {fmt_date(d(s['end']))}"
                          for s in sv["short_period_contributions"]["period_summaries"])
        out = [self.item(WC.short_period(spans, self.c.barred()))]
        out += [self.calc_line(f"{self.months_txt(L8.value(ln, 'months'))} * {money(L8.value(ln, 'salary'))} ₪ * "
                               f"{self.scope_txt(L8.value(ln, 'scope'))} * {pct(L8.value(ln, 'rate'))} = {money(L8.amount(ln))} ₪")
                for ln in rows]
        out.append(self.calc_line(f'סה"כ: {money(L8.fact(rp, "with_short"))} ₪'
                                  + (", בתוספת ריבית והצמדה כדין." if interest else ".")))
        return out

    def holidays_cut(self) -> str:
        """A monthly wage cut for the holidays (user, 24.12.2026): the claim is for the sums cut, in "all"
        the wages claimed or in a "part" of them; else ""."""
        tiers = self.c.claimed_tiers()
        cut = sum(1 for t in tiers if absence_divisor(t))
        return "" if not cut else "all" if cut == len(tiers) else "part"

    def holidays_by_deduction(self, body: list[ET.Element]) -> None:
        """All the wages were cut so: no days "by the order", which gives a monthly worker none, and the
        sum is the deduction due back."""
        if self.holidays_cut() != "all":
            return
        from app.export.claim_docx import ptext, replace_text_in_para
        for p in [x for x in body if ptext(x).strip().startswith(("על פי הוראות צו ההרחבה זכאי התובע", "במהלך "))]:
            self.doc.remove(p)
            body.remove(p)
        for p in body:
            replace_text_in_para(p, f"{WC.ENTITLED_} לדמי חגים", f"{WC.ENTITLED_} להשבת הניכוי בגין ימי החג")

    def holidays_basis(self, body: list[ET.Element], only_election: bool = False) -> None:
        """Why holidays are claimed (user, 12.12.2026): every industry, construction included, claims by
        the Hebrew calendar for want of an agreement (the "forced leave" sentence is gone), and a
        seven-day worker for every holiday. The days around a holiday always follow, when one is claimed."""
        from app.export.claim_docx import clone_para, first_rpr
        p = self.para_in(body, "פעילות הנתבעת נעשתה על פי לוח החגים")
        if p is None:
            return
        self._set_text(p, WC.HOLIDAYS_BASIS if self.no_contract() else WC.HOLIDAYS_BASIS_ONLY)
        extra = []
        cut = self.holidays_cut()
        if cut:
            extra.append(WC.holidays_cut(cut == "all"))
        if self.seven_day_week():
            extra.append(WC.SEVEN_DAYS_A_WEEK)
        if not only_election:  # work before and after a holiday: only when a holiday is claimed
            extra.append(WC.DAYS_AROUND_HOLIDAY)
        self.doc.insert_after(p, [clone_para(p, [(t, first_rpr(p))]) for t in extra])

    def holiday_days_sentence(self) -> str | None:
        """"התובע עבד כ-5.5 ימים בשבוע במהלך התקופה שלא התיישנה" (user, 12.12.2026):
        the pattern's days a week, averaged over the claim period. Constant whole days keep the
        template's sentence (None)."""
        from app.export.claim_docx import PERIOD
        c = self.c
        got = self.days_per_week()
        if got is None:
            return None
        avg, constant = got
        if constant and abs(avg - round(avg)) < 1e-9:
            return None
        when = PERIOD if c.barred() else WC.ALL_EMPLOYMENT
        return f"{W.WORKED_} כ-{num(avg, 1)} ימים בשבוע {when}."

    def holidays_check_sentence(self, per_year: list[dict], due: float, only_election: bool = False) -> str:
        """ "מבדיקה שערך התובע בלוח השנה העברי עולה כי במהלך התקופה הרלוונטית זכאי הוא ל-X ימי חג
        אשר לא חלו בימי המנוחה (ימי שישי ושבת) וכמפורט בנספח X" (user, 12.12.2026). The rest
        days are the form's rest day, and its eve when a holiday there was not due because the
        week had five work days (holidays/SKILL.md)."""
        c = self.c
        rest_day = c.inp.get("rest_day") or "saturday"
        rest, eve = REST_NAME.get(rest_day, "שבת"), EVE_NAME.get(rest_day, "שישי")
        reasons = [x.get("exclude_reason") or "" for y in per_year for x in y.get("holidays") or []
                   if x.get("employed_on_date") and not x.get("before_seniority")]
        eve_out = any("ערב מנוחה" in r for r in reasons)
        days = [b.text.days_num for b in self.tl.blocks if b.text is not None and b.text.days_num is not None
                and float(b.facts.get("claim_share") or 0) > 0]
        five_only = bool(days) and max(days) <= 5 + 1e-9
        if only_election:  # no holiday is claimed, so nothing fell on a rest day
            return f"{WC.HOLIDAYS_CHECKED}{num(due)} {'יום בחירה' if due == 1 else 'ימי בחירה'}."
        s = f"{WC.HOLIDAYS_CHECKED}{num(due)} ימי חג"
        # a seven-day worker is paid for a holiday on his rest day too (user, 24.12.2026)
        on_rest = any(x.get("entitled") and x.get("is_rest_day") for y in per_year for x in y.get("holidays") or [])
        rest_out = any(r == "חג שחל ביום המנוחה" for r in reasons)
        if on_rest and rest_out and not get_industry_rules(c.industry).pay_on_rest_day:
            s += f" אשר לא חלו ביום המנוחה (ימי {rest}), ובשבועות של שבעה ימי עבודה גם ימי חג שחלו ביום זה"
        elif not get_industry_rules(c.industry).pay_on_rest_day and not self.seven_day_week() and not on_rest:
            if five_only:
                s += f" אשר לא חלו בימי המנוחה (ימי {eve} ו{rest})"
            elif eve_out:
                s += f" אשר לא חלו בימי המנוחה (ימי {rest}, וימי {eve} בשבועות של חמישה ימי עבודה)"
            else:
                s += f" אשר לא חלו ביום המנוחה (ימי {rest})"
        return s + "."  # the appendix: a line of its own at the section's end (appendix_refs)
