"""Period-aware parts of the claim builder (user approvals, 09.12.2026).

A mixin of claim_docx.Builder: employment periods in §2, the salary and work-hours
sentences or the work-conditions table, days a week, job scope, the overtime salary
sentence, and the pension / travel rates by date. Wording rules: claim_periods.py.
"""

from __future__ import annotations

import copy
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from typing import TYPE_CHECKING

from app.export.claim_net_gross import calc_ref, is_fixed, net_basis, ref as gross_up_ref
from app.export.claim_salary import EMPH_CLOSE, EMPH_OPEN, SalarySection, salary_section
from app.export.claim_periods import (
    ORDINALS, Run, Timeline, absence_divisor, approx, fmt_date, hours_inline, in_period, money, months_or_days, num, period_name, salary_change, salary_full, salary_short, scope_txt,
)

if TYPE_CHECKING:  # pragma: no cover
    from app.export.claim_docx import Builder  # noqa: F401

TEXT_WIDTH = 8306  # A4 (11906) less the template's margins (1800 + 1800), twips
TABLE_INDENT = 0  # margin to margin: room for the hours column
# User's wording, 12.12.2026: "רבות" only above 5 overtime hours a week on average (not inclusive)
TAIL = "כך למעשה ביצע התובע כעניין שבשגרה (למעט חריגים) שעות נוספות{many} במהלך חודשי עבודתו{avgs} {paid}."
# the overtime hours a month and their split by rate, between dashes after "במהלך חודשי עבודתו"
# (user approved 21.12.2026; moved here from the overtime cause's opening sentence)
OT_RATES = (("non_rest_ot_tier1_hours", "שעות בשיעור 125%"), ("non_rest_ot_tier2_hours", "שעות בשיעור 150%"),
            ("rest_window_ot_tier1_hours", "שעות נוספות ביום המנוחה בשיעור 175%"),
            ("rest_window_ot_tier2_hours", "שעות נוספות ביום המנוחה בשיעור 200%"))
# what was not paid for the overtime hours, by how the wage was set (user, 21.12.2026): an hourly
# wage paid every hour at the base rate; a global (monthly, or daily / per shift marked global) wage
# paid neither the base nor the premium for the hours beyond it
OT_NOT_PAID = {"hourly": "עבורן לא קיבל תוספת שכר כדין",
               "global": "עבורן לא קיבל כל תשלום (לא את שכר הבסיס ולא את התוספת בגין העבודה בשעות הנוספות)",
               "mixed": "עבורן לא קיבל תוספת שכר כדין (ובתקופות שבהן שולם לו שכר גלובלי אף לא את שכר הבסיס)"}
TAIL_START = "כך למעשה ביצע התובע כעניין שבשגרה"
MANY_OT_WEEKLY = 5.0
BY_TABLE = "כמפורט בטבלה לעיל"


def _and(lead: str) -> str:
    return "ו" + lead



# rPr children that come after <w:u> in the schema order
_AFTER_U = ("effect", "bdr", "shd", "fitText", "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout",
            "specVanish", "oMath")


def emph_rpr(rpr: ET.Element | None) -> ET.Element:
    """rpr plus bold and single underline (both scripts), children kept in schema order."""
    from app.export.claim_docx import q
    r = copy.deepcopy(rpr) if rpr is not None else ET.Element(q("rPr"))
    for tag in ("b", "bCs", "u"):
        for el in r.findall(q(tag)):
            r.remove(el)
    kids = list(r)
    pos = sum(1 for k in kids[:2] if k.tag in (q("rStyle"), q("rFonts")))
    r.insert(pos, ET.Element(q("bCs")))
    r.insert(pos, ET.Element(q("b")))
    u = ET.Element(q("u"), {q("val"): "single"})
    kids = list(r)
    at = next((i for i, k in enumerate(kids) if k.tag in tuple(q(t) for t in _AFTER_U)), len(kids))
    r.insert(at, u)
    return r


def emph_segments(text: str, rpr: ET.Element | None) -> list[tuple[str, ET.Element | None]]:
    """Split text marked by claim_salary.E() into plain and bold+underlined runs."""
    out: list[tuple[str, ET.Element | None]] = []
    bold = None
    while text:
        a = text.find(EMPH_OPEN)
        if a < 0:
            out.append((text, rpr))
            break
        b = text.find(EMPH_CLOSE, a)
        out.append((text[:a], rpr))
        bold = bold if bold is not None else emph_rpr(rpr)
        out.append((text[a + 1:b], bold))
        text = text[b + 1:]
    return out

def gross_short(tier: dict, records: list[dict] | None = None) -> str:
    """The wage as entered, in gross: "448.00 ₪ ליום" (user 12.12.2026). A net wage is grossed
    up per tax year (claim_net_gross): one gross value, or "כ-" and the average by work days
    when the period spans years with different gross-ups."""
    unit = {"daily": "ליום", "hourly": "לשעה", "monthly": "לחודש", "per_shift": "למשמרת"}
    amt = float(tier.get("amount") or 0)
    pre = ""
    if tier.get("net_or_gross") == "net":
        recs = [r for r in records or [] if r.get("net_to_gross_ratio")]
        ratios = {round(float(r["net_to_gross_ratio"]), 9) for r in recs}
        if len(ratios) == 1:
            amt *= ratios.pop()
        elif recs:
            w = sum(int(r.get("work_days_count") or 0) for r in recs) or 1
            amt *= sum(float(r["net_to_gross_ratio"]) * int(r.get("work_days_count") or 0) for r in recs) / w
            pre = "כ-"
    return f"{pre}{money(amt)} ₪ {unit.get(tier.get('type'), '')}".strip()


class PeriodSections:
    """Mixin: needs self.doc, self.c and the claim_docx helpers (imported lazily)."""

    @property
    def tl(self) -> Timeline:
        if not hasattr(self, "_tl"):
            self._tl = Timeline(self.c.s)
        return self._tl

    # ------------------------------------------------------------------ §2
    def employment_gaps(self, p: ET.Element) -> None:
        """Employment with real gaps (user wording, 10.12.2026), after the employment paragraph:
        'עקב [סיבת ההפסקה] הוצא התובע לחל"ת.' / 'בפועל, עבד התובע בשירות הנתבעת לסירוגין
        (בעקבות [סיבת ההפסקה]) וזאת בתקופות שלהלן:' and the periods as items א., ב.
        The reason is a placeholder (user)."""
        from app.export.claim_docx import clone_para, first_rpr, q
        items = self.tl.gap_items()
        if not items:
            return
        rpr = first_rpr(p)
        # The employment paragraph continues item 2 (no number of its own); the lead-in is a
        # numbered item like the user's sample ("5."), its periods א., ב. under it
        num = self.doc.starts("התובע, יליד")
        proto = num if num is not None and num.find(f"{q('pPr')}/{q('numPr')}") is not None else p
        lead = clone_para(proto, [('עקב ', rpr), ("[סיבת ההפסקה]", rpr), (' הוצא התובע לחל"ת.', rpr)])
        # a separate paragraph, not a line break: a justified line before a break is stretched
        then = clone_para(p, [("בפועל, עבד התובע בשירות הנתבעת לסירוגין (בעקבות ", rpr), ("[סיבת ההפסקה]", rpr),
                              (") וזאת בתקופות שלהלן:", rpr)])
        new = [lead, then]
        for k, x in enumerate(items):
            item = clone_para(proto, [(x + (";" if k < len(items) - 1 else "."), rpr)])
            lvl = item.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
            if lvl is not None:
                lvl.set(q("val"), "1")  # א., ב. under the lead-in
            new.append(item)
        self.doc.insert_after(p, new)

    # ------------------------------------------------------------------ salary + hours
    def _salary_key(self, b) -> tuple:
        t = b.tier
        return (t.get("type"), float(t.get("amount") or 0), t.get("net_or_gross"), bool(t.get("is_global")),
                absence_divisor(t))

    def _tier_records(self, tier: dict) -> list[dict]:
        amt = float(tier.get("amount") or 0)
        return [r for r in self.c.s.get("period_month_records") or []
                if r.get("salary_input_type") == tier.get("type")
                and abs(float(r.get("salary_input_amount") or 0) - amt) < 0.001]

    def _daily_detail(self, tier: dict) -> tuple[float | None, float | None]:
        """Daily wage: the hours the day's pay is divided by and the gross hourly wage,
        when the same in all its months. The hours are the salary conversion's own divisor
        (gross daily ÷ gross hourly, from the weekly pattern), not the month's actual
        regular hours, so the sentence agrees with the hourly wage it states."""
        if tier.get("type") != "daily":
            return None, None
        rel = [r for r in self._tier_records(tier) if float(r.get("salary_hourly") or 0) > 0]
        hours = {round(float(r["salary_daily"]) / float(r["salary_hourly"]), 4) for r in rel}
        hourly = {round(float(r.get("salary_hourly") or 0), 4) for r in rel}
        if len(hours) == 1 and len(hourly) == 1:
            return hours.pop() or None, hourly.pop() or None
        return None, None

    def salary_section(self) -> SalarySection | None:
        """The detailed salary paragraphs (claim_salary.py): one salary tier and one
        work pattern throughout, above the minimum."""
        tl = self.tl
        runs = tl.runs(self._salary_key)
        pats = tl.runs(lambda b: b.pattern.get("id"))
        if len(runs) != 1 or len(pats) != 1:
            return None
        b = runs[0].blocks[0]
        return salary_section(b.tier, self._tier_records(b.tier), b.pattern, tl.sources,
                              self.c.letters.get("net_gross"))

    def salary_text(self) -> str | None:
        tl = self.tl
        runs = tl.runs(self._salary_key)
        if not runs:
            return None
        t0 = runs[0].blocks[0].tier
        if len(runs) == 1:
            return f"בפועל, השתכר התובע {salary_full(t0, *self._daily_detail(t0))}."
        leads = tl.leads(runs)
        s = f"{leads[0]} השתכר התובע {salary_full(t0, *self._daily_detail(t0))}"
        for k in range(1, len(runs)):
            s += f", {_and(leads[k])} – {salary_change(runs[k - 1].blocks[0].tier, runs[k].blocks[0].tier)}"
        return s + "."

    def hours_text(self) -> str | None:
        tl = self.tl
        runs = tl.runs(lambda b: b.text.body if b.text else f"?{b.pattern.get('id')}")
        if not runs:
            return None
        if len(runs) == 1:
            if runs[0].blocks[0].text is None:
                return None
            return f"ככלל, עבד התובע {runs[0].blocks[0].text.body}." + self._tail()
        leads = tl.leads(runs)
        parts = []
        for lead, r in zip(leads, runs):
            body = r.blocks[0].text.body if r.blocks[0].text else "[שעות העבודה]"
            parts.append(f"{lead} עבד התובע {body}.")
        return " ".join(parts) + self._tail()

    def hours_block(self) -> tuple[str, list[str], str] | None:
        """One work pattern for the whole claim, as a list (lead-in, items, weekly total)."""
        runs = self.tl.runs(lambda b: b.text.body if b.text else f"?{b.pattern.get('id')}")
        if len(runs) != 1 or runs[0].blocks[0].text is None:
            return None
        t = runs[0].blocks[0].text
        return (t.lead, t.items, t.week_total) if t.lead and t.items else None

    def last_item(self, week_total: str) -> str:
        """The list's last item (user, 16.12.2026): "כך למעשה ביצע התובע 71.5 שעות נטו בשבוע
        וכעניין שבשגרה (למעט חריגים) שעות נוספות רבות במהלך חודשי עבודתו, עבורן לא קיבל תוספת
        שכר כדין." Without routine overtime, only the weekly total."""
        if not self.has_overtime():
            return f"כך למעשה ביצע התובע {week_total}."
        rest = self.tail_text()[len(TAIL_START):].lstrip()
        return f"כך למעשה ביצע התובע {week_total} וכעניין שבשגרה {rest}"

    def hours_paras(self, proto: ET.Element, block: tuple[str, list[str], str]) -> list[ET.Element]:
        """The lead-in at the paragraph's level, the items one level down (א., ב.), each ending
        ";", the day labels bold + underlined, and the total as the last item."""
        from app.export.claim_docx import clone_para, first_rpr, q
        lead, items, total = block
        rpr = first_rpr(proto)
        out = [clone_para(proto, [(lead, rpr)])]
        for x in [i + ";" for i in items] + [self.last_item(total)]:
            item = clone_para(proto, emph_segments(x, rpr))
            lvl = item.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
            if lvl is not None:
                lvl.set(q("val"), "1")
            out.append(item)
        return out

    def has_overtime(self) -> bool:
        """Overtime "as a matter of routine" (user, 10.12.2026: the overtime sentence only when
        the work pattern has overtime): at least half of the weeks worked have overtime hours.
        A holiday eve's shorter day alone does not make it routine."""
        if hasattr(self, "_has_ot"):
            return self._has_ot
        worked, ot = set(), set()
        for sh in self.c.s.get("shifts") or []:
            wk = sh.get("assigned_week")
            worked.add(wk)
            if float(sh.get("ot_tier1_hours") or 0) + float(sh.get("ot_tier2_hours") or 0) > 0:
                ot.add(wk)
        self._has_ot = bool(worked) and 2 * len(ot) >= len(worked)
        return self._has_ot

    def tail_text(self) -> str:
        """The overtime sentence; "רבות" when the weeks worked average more than 5 overtime hours."""
        worked: set = set()
        hours = 0.0
        for sh in self.c.s.get("shifts") or []:
            worked.add(sh.get("assigned_week"))
            hours += float(sh.get("ot_tier1_hours") or 0) + float(sh.get("ot_tier2_hours") or 0)
        many = bool(worked) and hours / len(worked) > MANY_OT_WEEKLY + 1e-9
        avgs = self.ot_averages()
        return TAIL.format(many=" רבות" if many else "", avgs=f" – {avgs} –" if avgs else ",",
                           paid=OT_NOT_PAID[self.wage_kind()])

    def ot_averages(self) -> str:
        """"בממוצע כ-121.4 שעות נוספות בחודש, מתוכן כ-50.67 שעות בשיעור 125%, כ-65.82 שעות בשיעור
        150% וכ-4.88 שעות נוספות ביום המנוחה בשיעור 200%" (user approved 21.12.2026). The same
        average as the Excel's "ממוצע שעות חודשי" sheet: each month's hours × its share inside
        the claim period, over the weight of the months that have overtime. Each rate the same way."""
        mh = self.c.monthly_hours()
        avg, weight = float(mh.get("avg_ot_hours") or 0), float(mh.get("ot_weight_total") or 0)
        if avg < 0.05 or weight <= 0:
            return ""
        share = {tuple(r["month"]): float(r.get("claim_share") or 0) for r in mh.get("months") or []}
        tot = {k: 0.0 for k, _ in OT_RATES}
        for sh in self.c.s.get("shifts") or []:
            day = sh.get("assigned_day")
            if not day:
                continue
            day = day if isinstance(day, date) else date.fromisoformat(str(day)[:10])
            f = share.get((day.year, day.month), 0.0)
            for k in tot:
                tot[k] += float(sh.get(k) or 0) * f
        parts = [f"{approx(v / weight, 2)} {label}" for k, label in OT_RATES if (v := tot[k]) / weight >= 0.005]
        head = f"בממוצע {approx(avg, 1)} שעות נוספות בחודש"
        if len(parts) < 2:
            return head
        return f"{head}, מתוכן {', '.join(parts[:-1])} ו{parts[-1]}"

    def wage_kind(self) -> str:
        """"global" when every salary tier is global (monthly, or daily / per shift marked
        global), "hourly" when none is, else "mixed"."""
        flags = {t.get("type") == "monthly" or bool(t.get("is_global")) for t in self.c.inp.get("salary_tiers") or []}
        return "global" if flags == {True} else "mixed" if flags == {True, False} else "hourly"

    def _tail(self) -> str:
        return " " + self.tail_text() if self.has_overtime() else ""

    # ------------------------------------------------------------------ two periods
    def _block_wage(self, b) -> tuple[float, float, bool]:
        """(gross hourly, the hours of a day / shift the input is divided by, averaged)."""
        rel = [r for r in self.c.s.get("period_month_records") or []
               if r.get("effective_period_id") in b.ep_ids and float(r.get("salary_hourly") or 0) > 0]
        if not rel:
            return 0.0, 0.0, False
        hr = {round(float(r["salary_hourly"]), 6) for r in rel}
        w = sum(int(r.get("work_days_count") or 0) for r in rel) or 1
        hourly = hr.pop() if len(hr) == 1 else sum(
            float(r["salary_hourly"]) * int(r.get("work_days_count") or 0) for r in rel) / w
        r0 = rel[0]
        if b.tier.get("type") == "per_shift":
            unit_h = float(r0.get("effective_amount") or 0) / float(r0["salary_hourly"])
        else:
            unit_h = float(r0["salary_daily"]) / float(r0["salary_hourly"])
        return hourly, unit_h, len(hr) > 0

    def _net_values(self, b) -> str:
        """The period's daily and monthly net wage, each with its calculation in brackets
        (user, 21.12.2026), the same numbers as the net items of the wage step by step:
        " / 280.00 ₪ נטו ליום (8 שעות * 35.00 ₪) / 10,844.17 ₪ נטו לחודש (35.00 ₪ * 71.5 שעות
        בשבוע * 52 שבועות ÷ 12 חודשים)"."""
        from app.export.claim_salary import hourly_txt
        r = next((r for r in sorted(self.c.s.get("period_month_records") or [], key=lambda r: tuple(r["month"]))
                  if r.get("effective_period_id") in b.ep_ids and r.get("net_monthly_basis") is not None), None)
        if r is None:
            return ""
        typ = r.get("salary_input_type")
        if typ == "monthly":
            return ""
        amt = float(r.get("salary_input_amount") or 0)
        g = r.get("net_to_gross") or {}
        weekly = float(g.get("weekly_hours") or 0)
        vals = []
        if typ == "hourly":
            units = f"{num(weekly, 4)} שעות בשבוע"
            day_h = float(r.get("salary_day_hours") or 0)
            if day_h > 0:
                vals.append(f"{money(day_h * amt)} ₪ נטו ליום ({num(day_h, 4)} שעות * {hourly_txt(amt)} ₪)")
        else:
            per = float(g.get("avg_day_hours" if typ == "daily" else "avg_shift_hours") or 0)
            what = "ימי עבודה" if typ == "daily" else "משמרות"
            units = f"{num(weekly / per, 4) if per > 0 else 0} {what} בשבוע"
        vals.append(f"{money(float(r['net_monthly_basis']))} ₪ נטו לחודש ({money(amt)} ₪ * {units} * 52 שבועות ÷ 12 חודשים)")
        return "".join(" / " + v for v in vals)  # "/" between the values (user, 21.12.2026)

    def salary_list(self) -> tuple[str, list[str], list[str]] | None:
        """Two periods with different salaries (user, 10.12.2026): "שכרו של התובע נקבע על
        בסיס יומי והשתנה במהלך תקופת עבודתו, וכדלהלן:", one item a period, then the hourly
        wage of each period (a net wage grossed up per tax year, claim_net_gross)."""
        tl = self.tl
        if len(tl.blocks) != 2 or len(tl.runs(self._salary_key)) != 2:
            return None
        types = {b.tier.get("type") for b in tl.blocks}
        word = {"daily": "יומי", "hourly": "שעתי", "monthly": "חודשי", "per_shift": "משמרת"}
        unit = {"daily": "ליום", "hourly": "לשעה", "monthly": "לחודש", "per_shift": "למשמרת"}
        # net or gross, by the case (user, 21.12.2026)
        kinds = {b.tier.get("net_or_gross") or "gross" for b in tl.blocks}
        in_kind = {"net": " ובנטו", "gross": " ובברוטו"}.get(kinds.pop(), "") if len(kinds) == 1 else ""
        if len(types) == 1:
            typ = types.pop()
            glob = " גלובלי" if typ in ("daily", "per_shift") and all(b.tier.get("is_global") for b in tl.blocks) else ""
            lead = f"שכרו של התובע נקבע על בסיס {word.get(typ, '')}{glob}{in_kind} והשתנה במהלך תקופת עבודתו, וכדלהלן:"
        else:
            lead = "שכרו של התובע השתנה במהלך תקופת עבודתו, וכדלהלן:"
        items, hourlies = [], []
        for k, b in enumerate(tl.blocks):
            t = b.tier
            typ = t.get("type")
            net = " נטו" if t.get("net_or_gross") == "net" else ""
            hourly, unit_h, avg = self._block_wage(b)
            hourlies.append((hourly, avg))
            basis = ""
            full = typ == "daily" and unit_h and min(abs(float(unit_h) - 8), abs(float(unit_h) - 8.4)) < 0.005
            if full:
                # a daily wage ÷ a legal full day (user decision 20.12.2026)
                basis = f" (לפי יום עבודה מלא בן {num(unit_h)} שעות)"
            elif typ == "daily" and unit_h:
                basis = f" (לפי {num(unit_h)} שעות עבודה ביום)"
            elif typ == "per_shift" and unit_h:
                basis = f" (לפי {num(unit_h)} שעות למשמרת)"
            elif typ == "monthly":
                basis = " (לפי 182 שעות)"
            from app.export.claim_salary import E as _E  # the wage bold + underlined (user, 15.12.2026)
            extra = self._net_values(b) if net else ""
            items.append(f"{tl.lead(k)} – {_E(money(float(t.get('amount') or 0)) + ' ₪' + net)} {unit.get(typ, '')}{basis}"
                         + extra + (";" if k == 0 else "."))
        # One sentence with every value of each period (user, 12.12.2026), as for one salary:
        # "משכך, עמד שכרו של התובע בתקופה הראשונה על X ₪ נטו לשעה, שכרו השעתי (ברוטו) על Y ₪, ..."
        from app.export.claim_salary import E

        def pre(avg: bool) -> str:
            return "כ-" if avg else ""

        any_net = any(b.tier.get("net_or_gross") == "net" for b in tl.blocks)
        per = []
        for k, b in enumerate(tl.blocks):
            t, typ = b.tier, b.tier.get("type")
            hourly, unit_h, avg = hourlies[k][0], self._block_wage(b)[1], hourlies[k][1]
            vals = []
            if t.get("net_or_gross") == "net" and typ in ("daily", "per_shift") and unit_h:
                vals.append(f"{float(t.get('amount') or 0) / unit_h:,.3f} ₪ נטו לשעה")
            vals.append(f"שכרו השעתי (ברוטו) על {E(pre(avg) + f'{hourly:,.3f} ₪')}")
            if typ in ("daily", "per_shift") and unit_h:
                unit = "עבודה" if typ == "daily" else "למשמרת"
                vals.append(f"שכרו היומי (לפי {num(unit_h)} שעות {unit}) על {E(pre(avg) + money(hourly * unit_h) + ' ₪')} (ברוטו)")
            vals.append(f"שכר יסוד חודשי (לפי 182 שעות) על {E(pre(avg) + money(hourly * 182) + ' ₪')} (ברוטו)")
            if vals[0].startswith("שכרו השעתי"):
                vals[0] = vals[0].replace("שכרו השעתי (ברוטו) על ", "", 1) + " לשעה (ברוטו)"
            body = ", ".join(vals[:-1]) + " ו" + vals[-1]
            per.append(f"{in_period(k)} על {body}")
        text = "משכך, עמד שכרו של התובע " + per[0] + "; ו" + per[1] + "."
        pmr = self.c.s.get("period_month_records")
        if any_net and not is_fixed(pmr):  # the net-basis sentence already says "משכך" (user, 15.12.2026)
            text = "לפיכך" + text[len("משכך"):]
        # the appendix reference ends its paragraph; the values are a new one (user, 16.12.2026)
        after = ([net_basis(pmr, self.c.letters.get("net_gross")) + ".", text] if any_net else [text])
        return lead, items, after

    def hours_list(self) -> tuple[str, list[str]] | None:
        """Two periods with different work patterns: one item a period."""
        tl = self.tl
        if len(tl.blocks) != 2 or len(tl.runs(lambda b: b.pattern.get("id"))) != 2:
            return None
        items = []
        for k, b in enumerate(tl.blocks):
            line = hours_inline(b.pattern)
            if line is None:
                line = f"עבד התובע {b.text.body}" if b.text else "[שעות העבודה]"
            items.append(f"{tl.lead(k)} – {line}" + (";" if k == 0 else "."))
        return "שעות עבודתו של התובע השתנו במהלך תקופת עבודתו, וכדלהלן:", items

    def conditions(self) -> None:
        """The salary and work-hours sentences, or one table when there are more than two changes."""
        from app.export.claim_docx import clone_para, first_rpr, q
        dd, tl = self.doc, self.tl
        sal = dd.starts("בפועל, השתכר התובע")
        pat = dd.starts("ככלל, עבד התובע")
        if not tl.blocks or sal is None or pat is None:
            return
        rpr = first_rpr(sal)

        def level1(proto, lines):
            out = []
            for x in lines:
                item = clone_para(proto, emph_segments(x, first_rpr(proto)))
                lvl = item.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
                if lvl is not None:
                    lvl.set(q("val"), "1")  # א., ב. under the lead-in
                out.append(item)
            return out

        def wage_paras(proto) -> list:
            """The gross wage step by step (user, 17.12.2026), in place of the values sentence."""
            wb = self.wage_block()
            if wb is None:
                return []
            lead, items = wb
            return lines_apart([clone_para(proto, emph_segments(lead, first_rpr(proto)))] + level1(proto, items))

        def lines_apart(paras: list) -> list:
            """A "\n" in a wage item starts a new line (user, 20.12.2026: "שכר נטו -" then
            "שכר ברוטו -"): an unnumbered paragraph under the item's text, so that the
            justified line before it is not stretched as a manual line break would be."""
            out = []
            for p in paras:
                text = "".join(t.text or "" for t in p.iter(q("t")))
                if "\n" not in text:
                    out.append(p)
                    continue
                ilvl = p.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
                indent = str(720 * (int(ilvl.get(q("val"))) + 1)) if ilvl is not None else "720"
                rpr_runs = [(t.text or "", r.find(q("rPr"))) for r in p.iter(q("r")) for t in r.findall(q("t"))]
                chunks: list[list] = [[]]
                for txt, rp in rpr_runs:
                    for k, part in enumerate(txt.split("\n")):
                        if k:
                            chunks.append([])
                        if part:
                            chunks[-1].append((part, rp))
                base = int(ilvl.get(q("val"))) if ilvl is not None else 0
                for k, segs in enumerate(chunks):
                    depth = 0
                    if k and segs and segs[0][0][:1] in ("\u2081", "\u2082"):
                        depth = 1 if segs[0][0][0] == "\u2081" else 2
                        segs[0] = (segs[0][0][1:], segs[0][1])
                    para = clone_para(p, segs)
                    if k:
                        ppr = para.find(q("pPr"))
                        num = ppr.find(q("numPr"))
                        if depth and num is not None:  # i. / 1. below the item (numId 1 levels)
                            num.find(q("ilvl")).set(q("val"), str(base + depth))
                        else:
                            if num is not None:
                                ppr.remove(num)
                            for old in ppr.findall(q("ind")):
                                ppr.remove(old)
                            ind = ET.Element(q("ind"), {q("left"): indent, q("firstLine"): "0"})
                            sp0 = ppr.find(q("spacing"))
                            ppr.insert(list(ppr).index(sp0) + 1 if sp0 is not None else 0, ind)
                        sp = ppr.find(q("spacing"))
                        if sp is not None:
                            sp.set(q("before"), "0")
                    if k < len(chunks) - 1:
                        sp = para.find(f"{q('pPr')}/{q('spacing')}")
                        if sp is not None:
                            sp.set(q("after"), "0")
                    out.append(para)
            return out

        if tl.use_table:
            # an introduction to the table (user, 12.12.2026); the table shows gross values only
            # no parentheses (user, 12.12.2026)
            fixed = is_fixed(self.c.s.get("period_month_records"))
            net_txt = ((", ובתקופות בהן השתכר שכר נטו הוסיף התובע 12% לשכר זה. בטבלה" if fixed else
                        f", ובתקופות בהן השתכר שכר נטו גולם השכר לשכר ברוטו, "
                        f"{calc_ref(self.c.letters.get('net_gross'))}. בטבלה")
                       if any(b.tier.get("net_or_gross") == "net" for b in tl.blocks) else ", ובטבלה")
            text = ("תנאי עבודתו של התובע השתנו במהלך תקופת עבודתו. התובע יבסס תביעתו על ערכי ברוטו"
                    f"{net_txt} שלהלן מפורטים, לכל תקופה, מועדיה, שכרו ברוטו כפי שנקבע, שכרו השעתי "
                    "ברוטו, מספר ימי העבודה בשבוע ושעות העבודה:")
            # the appendix reference ends its paragraph; the table's introduction is a new one (user, 16.12.2026)
            cut = text.find(". בטבלה") if not fixed and "בטבלה" in net_txt else -1
            parts = [text[:cut + 1], text[cut + 2:]] if cut > 0 else [text]
            intro = [clone_para(sal, [(x, rpr)]) for x in parts]
            tail = [clone_para(pat, [(self.tail_text(), first_rpr(pat))])] if self.has_overtime() else []
            dd.insert_after(sal, intro + [self.conditions_table()] + wage_paras(sal) + tail)
            dd.remove(sal, pat)
            return
        def strip_values(lines: list[str]) -> tuple[list[str], bool]:
            """Drop the sentence with the gross values; the wage paragraphs replace it."""
            out, hit = [], False
            for x in lines:
                if x.startswith(("משכך, עמד", "לפיכך, עמד", "משכך, " + EMPH_OPEN, "לפיכך, " + EMPH_OPEN)) \
                        or ("ושכרו ברוטו בכל שנת מס" in x and x.startswith(("משכך", "לפיכך"))):
                    hit = True
                    continue
                if x.startswith("לצרכי התביעה יבסס התובע תביעתו") and " משכך, " in x:
                    x, hit = x.split(" משכך, ")[0], True
                out.append(x)
            return out, hit

        sec = self.salary_section()
        if sec:
            before, hit_b = strip_values(sec.before)
            after, hit_a = strip_values(sec.after)
            sec = SalarySection(before, sec.pattern, after)
            # where the values were: after the pattern when they followed it, else after the salary
            wage_after_pattern = hit_a or (sec.pattern is not None and not hit_b)
            new_sal = [clone_para(sal, emph_segments(x, rpr)) for x in sec.before]
            if not wage_after_pattern:
                new_sal += wage_paras(sal)
            dd.insert_after(sal, new_sal)
            dd.remove(sal)
            prpr = first_rpr(pat)
            block = sec.pattern or self.hours_block()
            if block:
                new = self.hours_paras(pat, block)
            else:
                ht = self.hours_text()
                new = [clone_para(pat, [(ht, prpr)])] if ht else [copy.deepcopy(pat)]
            new += [clone_para(pat, emph_segments(x, prpr)) for x in sec.after]
            if wage_after_pattern:
                new += wage_paras(pat)
            dd.insert_after(pat, new)
            dd.remove(pat)
            return
        def sub_items(proto, lines):
            out = []
            for x in lines:
                item = clone_para(proto, emph_segments(x, first_rpr(proto)))
                lvl = item.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
                if lvl is not None:
                    lvl.set(q("val"), "1")  # א., ב. under the lead-in
                out.append(item)
            return out

        sl = self.salary_list()
        self._compact_wages = bool(sl)  # the net values are in the periods list (user, 21.12.2026)
        if sl:
            lead, items, after = sl
            after = after[:-1]  # the values sentence gives way to the wage step by step (17.12.2026)
            dd.insert_after(sal, [clone_para(sal, [(lead, rpr)])] + sub_items(sal, items)
                            + [clone_para(sal, emph_segments(x, rpr)) for x in after] + wage_paras(sal))
            dd.remove(sal)
            sal = None
        hl = self.hours_list()
        if hl:
            lead, items = hl
            prpr = first_rpr(pat)
            dd.insert_after(pat, [clone_para(pat, [(lead, prpr)])] + sub_items(pat, items)
                            + ([clone_para(pat, [(self.tail_text(), prpr)])] if self.has_overtime() else []))
            dd.remove(pat)
            pat = None
        st = [self.salary_text()] if sal is not None and self.salary_text() else []
        if st:
            dd.insert_after(sal, [clone_para(sal, [(x, rpr)]) for x in st] + wage_paras(sal))
            dd.remove(sal)
        block = self.hours_block() if pat is not None else None
        if block:
            dd.insert_after(pat, self.hours_paras(pat, block))
            dd.remove(pat)
            return
        ht = self.hours_text() if pat is not None else None
        if ht:
            dd.insert_after(pat, [clone_para(pat, [(ht, first_rpr(pat))])])
            dd.remove(pat)

    # ------------------------------------------------------------------ the wage, step by step
    def wage_runs(self) -> list[dict]:
        """The gross wages the causes are computed on (user, 17.12.2026): the period×month records
        of the claim period, consecutive months with the same wage in one run, as the Excel
        salary sheet ("תחשיב שכר") lists them."""
        from app.export.layout import month_bounds as month_bounds_of
        recs = sorted(self.c.s.get("period_month_records") or [],
                      key=lambda r: (tuple(r["month"]), str(r.get("effective_period_id"))))
        recs = [r for r in recs if float(r.get("salary_hourly") or 0) > 0]
        shown = [r for r in recs if self.c.frac(*month_bounds_of(r["month"])) > 0] or recs

        def key(r):
            return (r.get("salary_input_type"), r.get("salary_input_net_or_gross"),
                    round(float(r.get("salary_input_amount") or 0), 4), round(float(r.get("salary_gross_amount") or 0), 6),
                    round(float(r.get("effective_amount") or 0), 6), round(float(r["salary_hourly"]), 6),
                    round(float(r.get("salary_daily") or 0), 4), round(float(r.get("salary_monthly") or 0), 4),
                    bool(r.get("minimum_applied")))
        runs: list[dict] = []
        for r in shown:
            if runs and runs[-1]["key"] == key(r) and tuple(runs[-1]["last"]) != tuple(r["month"]):
                runs[-1]["last"] = r["month"]
            elif not (runs and runs[-1]["key"] == key(r)):
                runs.append({"key": key(r), "rec": r, "first": r["month"], "last": r["month"]})
        return runs

    # A line of its own in a wage item, one level (SUB) or two levels (ITEM) below the item:
    # "i. שכר נטו:" / "1. שכר שעתי: 35.00 ₪;" (user, 20.12.2026); lines_apart numbers them
    SUB, ITEM = "\n\u2081", "\n\u2082"

    def wage_text(self, r: dict) -> str:
        """One record's wage steps joined by "; ". A net wage grossed up by tax brackets is
        laid out as the user wrote it (20.12.2026): "שכר נטו:" and "שכר ברוטו:" (bold +
        underlined) one level below the item, each step a numbered line under them."""
        from app.export.claim_salary import E
        net, steps = self.wage_steps(r)
        if not net:
            return "; ".join(steps)
        return (f"{self.SUB}{E('שכר נטו')}:" + "".join(f"{self.ITEM}{x};" for x in net)
                + f"{self.SUB}{E('שכר ברוטו')}:" + ";".join(f"{self.ITEM}{x}" for x in steps))

    def wage_steps(self, r: dict) -> tuple[list[str], list[str]]:
        """The net steps of a gross-up by tax brackets (else empty), and the gross steps.

        One record's gross wage, as the Excel salary sheet computes it: the wage as paid
        (grossed up when net, raised to the minimum when below it), the hourly wage, then
        hours × hourly wage = the daily and the monthly wage."""
        from app.export.claim_salary import E, hourly_txt
        from app.export.salary_sheet import MONTHLY_HOURS
        typ = r.get("salary_input_type")
        unit = {"daily": "ליום", "hourly": "לשעה", "monthly": "לחודש", "per_shift": "למשמרת"}.get(typ, "")
        name = {"daily": "שכר יומי", "hourly": "שכר שעתי", "monthly": "שכר חודשי", "per_shift": "שכר למשמרת"}.get(typ, "שכר")
        fmt = hourly_txt if typ == "hourly" else money
        amt = float(r.get("salary_input_amount") or 0)
        gross = float(r.get("salary_gross_amount") or amt)
        eff = float(r.get("effective_amount") or gross)
        hourly = float(r["salary_hourly"])
        unit_h = float(r.get("salary_unit_hours") or 0)
        day_h = float(r.get("salary_day_hours") or 0)
        h = hourly_txt(hourly)
        net = r.get("salary_input_net_or_gross") == "net"
        as_gross = bool((self.c.inp.get("alternative") or {}).get("net_as_gross"))
        gross_up: list[str] = []  # the named steps of a gross-up by tax brackets (user, 20.12.2026)
        net_steps: list[str] = []
        if net and not as_gross and r.get("net_to_gross_method") == "fixed_12":
            paid = f"{money(amt)} ₪ נטו * 1.12 = {E(fmt(gross) + ' ₪')} ברוטו"
        elif net and not as_gross and float(r.get("net_monthly_basis") or 0) > 0:
            net_steps, gross_up = self.gross_up_steps(r, name, unit, fmt)
            paid = gross_up.pop()
        else:
            paid = f"{fmt(gross)} ₪" + (" נטו (נחשב כברוטו)" if net else "")
        if r.get("minimum_applied"):
            src = {"tariff": "השכר התעריפי בענף", "cleaning": "שכר המינימום בענף"}.get(r.get("minimum_source"), "שכר המינימום")
            low = f"{fmt(eff)} ₪"
            paid += f", ונוכח {src} החישוב לפי {E(low) if gross_up and typ == 'hourly' else low}"
        steps = []
        if net_steps:  # each step on a line of its own (user, 20.12.2026)
            steps += gross_up
            steps.append(paid if typ in ("hourly", "monthly") else f"{paid} {unit}")
            if typ != "hourly" and unit_h > 0:
                steps.append(f"שכר שעתי: {money(eff)} ₪ ÷ {num(unit_h, 4)} שעות = {E(h + ' ₪')}")
        elif typ == "hourly":
            if r.get("minimum_applied"):
                steps.append(f"{name}: {paid.rsplit(f'{h} ₪', 1)[0]}{E(h + ' ₪')}")
            elif net:
                steps.append(f"{name}: {paid}")
            else:
                steps.append(f"{name}: {E(h + ' ₪')}")
        else:
            steps.append(f"{name}: {paid} {unit}")
            if unit_h > 0:
                steps.append(f"שכר שעתי: {money(eff)} ₪ ÷ {num(unit_h, 4)} שעות = {E(h + ' ₪')}")
        if day_h > 0 and (typ != "daily" or abs(day_h - unit_h) > 1e-6):
            steps.append(f"שכר יומי: {num(day_h, 4)} שעות * {h} ₪ = {E(money(float(r.get('salary_daily') or 0)) + ' ₪')}")
        if typ != "monthly" or unit_h < MONTHLY_HOURS - 1e-6:
            what = "שכר יסוד חודשי" if typ != "monthly" else "שכר יסוד חודשי למשרה מלאה"
            steps.append(f"{what}: {MONTHLY_HOURS} שעות * {h} ₪ = {E(money(float(r.get('salary_monthly') or 0)) + ' ₪')}")
        return net_steps, steps

    def gross_up_steps(self, r: dict, name: str, unit: str, fmt) -> tuple[list[str], list[str]]:
        """A net wage grossed up by tax brackets, in the user's layout (20.12.2026): the net
        items (the wage as paid, the daily net of an hourly wage, the monthly net per the
        net-to-gross SKILL §monthly basis) and the gross items (the monthly gross after the
        gross-up, citing the appendix, then the wage × gross ÷ net). The last gross item is
        the gross wage phrase, which the caller completes (minimum, unit)."""
        from app.export.claim_salary import E, hourly_txt
        typ = r.get("salary_input_type")
        amt = float(r.get("salary_input_amount") or 0)
        gross = float(r.get("salary_gross_amount") or amt)
        net_m = float(r["net_monthly_basis"])
        gross_m = float(r["gross_monthly_basis"])
        ref = gross_up_ref(self.c.letters.get("net_gross"))
        res = fmt(gross) + " ₪"
        res = res if r.get("minimum_applied") else E(res)
        g = r.get("net_to_gross") or {}
        if typ == "monthly":
            return [f"{name}: {money(amt)} ₪"], [f"שכר חודשי לאחר גילום, {ref}: {res}"]
        weekly = float(g.get("weekly_hours") or 0)
        net = [f"{name}: {money(amt)} ₪" + (f" {unit}" if typ != "hourly" else "")]
        if typ == "hourly":
            units = f"{num(weekly, 4)} שעות בשבוע"
            day_h = float(r.get("salary_day_hours") or 0)
            if day_h > 0:  # the daily net beside the daily gross (user, 20.12.2026)
                net.append(f"שכר יומי: {num(day_h, 4)} שעות * {hourly_txt(amt)} ₪ = {money(day_h * amt)} ₪")
        else:
            per = float(g.get("avg_day_hours" if typ == "daily" else "avg_shift_hours") or 0)
            what = "ימי עבודה" if typ == "daily" else "משמרות"
            units = f"{num(weekly / per, 4) if per > 0 else 0} {what} בשבוע"
        net.append(f"שכר חודשי: {money(amt)} ₪ * {units} * 52 שבועות ÷ 12 חודשים = {money(net_m)} ₪")
        gross_steps = [f"שכר חודשי לאחר גילום, {ref}: {money(gross_m)} ₪"]
        # the check: gross - deductions = the net paid (user, 20.12.2026), ASCII "-" (copy-style)
        parts = [(g.get("income_tax"), "מס הכנסה"), (g.get("national_insurance"), "ביטוח לאומי"),
                 (g.get("health"), "ביטוח בריאות"), (g.get("employee_pension"), "חלק העובד בפנסיה")]
        cuts = "".join(f" - {money(float(v))} ₪ ({w})" for v, w in parts if v is not None and float(v) > 0)
        if cuts:
            gross_steps.append(f"בדיקה: {money(gross_m)} ₪ (ברוטו){cuts} = {money(net_m)} ₪ (נטו)")
        gross_steps.append(f"{name}: {money(amt)} ₪ * {money(gross_m)} ₪ ÷ {money(net_m)} ₪ = {res}")
        return net, gross_steps

    def wage_block(self) -> tuple[str, list[str]] | None:
        """The lead-in and one item per run of months: "בחודשים 07.2022–11.2022 – שכר שעתי: ...;
        שכר יומי: 9.5 שעות * 41.869 ₪ = 397.76 ₪; שכר יסוד חודשי: 182 שעות * 41.869 ₪ = 7,620.19 ₪"."""
        from app.export.claim_salary import E
        runs = self.wage_runs()
        if not runs:
            return None

        def label(a, b, count: bool = False) -> str:
            fa, fb = f"{int(a[1]):02d}.{int(a[0])}", f"{int(b[1]):02d}.{int(b[0])}"
            n = (int(b[0]) - int(a[0])) * 12 + int(b[1]) - int(a[1]) + 1
            # "(סה"כ: 5 חודשים)" in the gross-up layout (user, 20.12.2026)
            return f"בחודש {fa}" if fa == fb else f"בחודשים {fa}–{fb}" + (f' (סה"כ: {n} חודשים)' if count else "")
        lead = "לפיכך, עמד שכרו של התובע ברוטו, שעליו מבוססת התביעה, כדלהלן:"
        if getattr(self, "_compact_wages", False) and all(self.compact_gross(x["rec"]) for x in runs):
            # grossed up by tax brackets (user, 21.12.2026)
            lead = ("לפיכך (ובכפוף לשינויי מדרגות המס הרלוונטיים לתקופת עבודת התובע) עמד שכרו של התובע ברוטו, "
                    "שעליו מבוססת התביעה, כדלהלן:")
            # the period's name bold + underlined, then ":" (user, 21.12.2026, on a real claim)
            return lead, [f"{E(self.run_name(x))}: {self.compact_gross(x['rec'])}" + (";" if k < len(runs) - 1 else ".")
                          for k, x in enumerate(runs)]
        if len(runs) == 1:
            return lead[:-len("כדלהלן:")] + "כדלהלן:" + (lambda t: t if t.startswith("\n") else " " + t)(self.wage_text(runs[0]["rec"])) + ".", []
        items = [(lambda t: label(x['first'], x['last'], True) + ":" + t if t.startswith("\n")
                  else label(x['first'], x['last']) + " – " + t)(self.wage_text(x["rec"]))
                 + (";" if k < len(runs) - 1 else ".") for k, x in enumerate(runs)]
        return lead, items

    def run_name(self, x: dict) -> str:
        """A run of months by its period's name (user, 21.12.2026): "התקופה הראשונה"; a period
        split between tax years (the gross differs) adds the run's months in brackets."""
        a, b = x["first"], x["last"]
        first = date(int(a[0]), int(a[1]), 1)
        k = next((k for k, bl in enumerate(self.tl.blocks) if bl.start <= first <= bl.end
                  or (bl.start.year, bl.start.month) == (first.year, first.month)), None)
        if k is None:
            return f"בחודשים {int(a[1]):02d}.{a[0]}–{int(b[1]):02d}.{b[0]}"
        bl = self.tl.blocks[k]
        whole = (bl.start.year, bl.start.month) == (int(a[0]), int(a[1])) and \
                (bl.end.year, bl.end.month) == (int(b[0]), int(b[1]))
        name = period_name(k)
        if whole:
            return name
        fa, fb = f"{int(a[1]):02d}.{a[0]}", f"{int(b[1]):02d}.{b[0]}"
        return f"{name} ({'בחודש ' + fa if fa == fb else f'בחודשים {fa}–{fb}'})"

    def compact_gross(self, r: dict) -> str | None:
        """One period's gross wage in the periods list's style (user, 21.12.2026): the values
        joined by "/", each with its calculation in brackets after it; the hourly, daily and
        monthly results bold + underlined, the brackets plain. Only for a net wage grossed up
        by tax brackets (the net values are in the periods list above); else None."""
        from app.export.claim_salary import E, hourly_txt
        from app.export.salary_sheet import MONTHLY_HOURS
        if (r.get("salary_input_net_or_gross") != "net" or r.get("minimum_applied")
                or r.get("net_to_gross_method") == "fixed_12" or not float(r.get("net_monthly_basis") or 0) > 0
                or (self.c.inp.get("alternative") or {}).get("net_as_gross")):
            return None
        typ = r.get("salary_input_type")
        amt = float(r.get("salary_input_amount") or 0)
        gross = float(r.get("salary_gross_amount") or amt)
        net_m, gross_m = float(r["net_monthly_basis"]), float(r["gross_monthly_basis"])
        hourly = float(r["salary_hourly"])
        unit_h = float(r.get("salary_unit_hours") or 0)
        day_h = float(r.get("salary_day_hours") or 0)
        h = hourly_txt(hourly)
        g = r.get("net_to_gross") or {}
        parts = [(g.get("income_tax"), "מס הכנסה"), (g.get("national_insurance"), "ביטוח לאומי"),
                 (g.get("health"), "ביטוח בריאות"), (g.get("employee_pension"), "חלק העובד בפנסיה")]
        cuts = "".join(f" - {money(float(v))} ₪ {w}" for v, w in parts if v is not None and float(v) > 0)
        # the monthly gross right after the period's name, bold + underlined (user, 21.12.2026)
        vals = [f"{E(money(gross_m) + ' ₪ ברוטו')} לחודש לאחר גילום ({money(gross_m)} ₪{cuts} = {money(net_m)} ₪ נטו)"]
        ratio = f"{money(gross_m)} ₪ ÷ {money(net_m)} ₪"
        if typ == "hourly":
            vals.append(f"{E(h + ' ₪')} ברוטו לשעה ({hourly_txt(amt)} ₪ * {ratio})")
        elif typ in ("daily", "per_shift"):
            unit = "ליום" if typ == "daily" else "למשמרת"
            vals.append(f"{money(gross)} ₪ ברוטו {unit} ({money(amt)} ₪ * {ratio})")
            vals.append(f"{E(h + ' ₪')} ברוטו לשעה ({money(gross)} ₪ ÷ {num(unit_h, 4)} שעות)")
        elif typ == "monthly":
            if unit_h <= 0:
                return None
            vals.append(f"{E(h + ' ₪')} ברוטו לשעה ({money(gross_m)} ₪ ÷ {num(unit_h, 4)} שעות)")
        else:
            return None
        if day_h > 0 and (typ != "daily" or abs(day_h - unit_h) > 1e-6):
            vals.append(f"{E(money(float(r.get('salary_daily') or 0)) + ' ₪')} ברוטו ליום ({num(day_h, 4)} שעות * {h} ₪)")
        elif typ == "daily":
            vals[1] = vals[1].replace(f"{money(gross)} ₪ ברוטו ליום", f"{E(money(gross) + ' ₪')} ברוטו ליום", 1)
        if typ != "monthly" or unit_h < MONTHLY_HOURS - 1e-6:
            what = "שכר יסוד חודשי ברוטו" if typ != "monthly" else "שכר יסוד חודשי ברוטו למשרה מלאה"
            vals.append(f"{E(money(float(r.get('salary_monthly') or 0)) + ' ₪')} {what} ({MONTHLY_HOURS} שעות * {h} ₪)")
        return " / ".join(vals)

    def _scope_runs(self) -> list[Run]:
        return self.tl.runs(lambda b: None if b.scope is None else round(b.scope, 3))

    def conditions_table(self) -> ET.Element:
        """תקופה / מיום / עד יום / שכר / ימי עבודה / שעות [/ היקף משרה], in the min-wage
        table's design, across the full text width (user, 10.12.2026: period names without
        the article, "ראשונה"; short cells centred)."""
        from app.export.claim_docx import q, _strip_ids, make_run, runs as runs_of
        tl = self.tl
        with_scope = len(self._scope_runs()) > 1
        # gross values only, no net (user, 12.12.2026): the wage as entered (grossed up when net) and
        # the gross hourly wage
        # the months of each period (user, 21.12.2026: "לסכם בסוף כל תקופה את מספר החודשים")
        head = ["תקופה", "מיום", "עד יום", "חודשים", "שכר", "שכר שעתי", "ימי עבודה", "שעות עבודה"] + (["היקף משרה"] if with_scope else [])
        widths = [700, 1000, 1000, 800, 1300, 900, 600, 0] + ([800] if with_scope else [])
        widths[7] = TEXT_WIDTH - TABLE_INDENT - sum(widths)
        rows = []
        for k, b in enumerate(tl.blocks, 1):
            t = b.text
            hourly, _, avg = self._block_wage(b)
            rows.append([ORDINALS[k - 1][1:] if k <= len(ORDINALS) else str(k), fmt_date(b.start), fmt_date(b.end),
                         months_or_days(b.start, b.end, tl.periods).replace(" חודשים", "").replace("חודש אחד", "1"),
                         gross_short(b.tier, [r for r in self.c.s.get("period_month_records") or []
                                              if r.get("effective_period_id") in b.ep_ids]),
                         (("כ-" if avg else "") + f"{hourly:,.3f} ₪") if hourly else "",
                         t.days if t else "[ימים]", t.hours_short if t else "[שעות]"]
                        + ([scope_txt(b.scope) if b.scope is not None else ""] if with_scope else []))
        return self.build_table(head, widths, rows, right_cols=(6,))

    def build_table(self, head: list[str], widths: list[int], rows: list[list[str]],
                    right_cols: tuple[int, ...] = ()) -> ET.Element:
        """A compact table in the min-wage table's design (10pt, centred cells; `right_cols`
        aligned as the text; "; " in a cell = a new line)."""
        from app.export.claim_docx import q, _strip_ids, make_run, runs as runs_of
        tbl = copy.deepcopy(self.proto_table)
        _strip_ids(tbl)
        tpr = tbl.find(q("tblPr"))
        if tpr is not None:  # the table ends at the left margin
            tw = tpr.find(q("tblW"))
            if tw is not None:
                tw.set(q("w"), str(sum(widths)))
                tw.set(q("type"), "dxa")
            ti = tpr.find(q("tblInd"))
            if ti is not None:
                ti.set(q("w"), str(TABLE_INDENT))
        if tpr is not None and tpr.find(q("tblCellMar")) is None:  # narrow cell margins: 7 columns
            mar = ET.Element(q("tblCellMar"))
            for side in ("left", "right"):
                ET.SubElement(mar, q(side), {q("w"): "57", q("type"): "dxa"})
            look = tpr.find(q("tblLook"))
            tpr.insert(list(tpr).index(look) if look is not None else len(tpr), mar)
        grid = tbl.find(q("tblGrid"))
        for gc in list(grid):
            grid.remove(gc)
        for w in widths:
            ET.SubElement(grid, q("gridCol"), {q("w"): str(w)})
        trs = tbl.findall(q("tr"))
        proto_head, proto_row = trs[0], trs[1]
        for tr in trs:
            tbl.remove(tr)

        def make_tr(proto: ET.Element, cells: list[str]) -> ET.Element:
            tr = copy.deepcopy(proto)
            tcs = tr.findall(q("tc"))
            cell = tcs[0]
            for tc in tcs:
                tr.remove(tc)
            for col, (w, text) in enumerate(zip(widths, cells)):
                tc = copy.deepcopy(cell)
                tc.find(q("tcPr")).find(q("tcW")).set(q("w"), str(w))
                p = tc.find(q("p"))
                rs = runs_of(p)
                rpr = rs[0].find(q("rPr")) if rs else None
                for r in rs:
                    p.remove(r)
                ppr = p.find(q("pPr"))
                if ppr is not None:  # a compact table: no indent, single spacing, 10pt
                    ind = ppr.find(q("ind"))
                    if ind is not None:
                        ppr.remove(ind)
                    sp = ppr.find(q("spacing"))
                    if sp is not None:
                        sp.attrib.clear()
                        sp.set(q("before"), "40")
                        sp.set(q("after"), "40")
                        sp.set(q("line"), "240")
                        sp.set(q("lineRule"), "auto")
                    jc = ppr.find(q("jc"))
                    if col in right_cols:  # from the right, as the text
                        if jc is not None:
                            ppr.remove(jc)
                    else:
                        if jc is None:  # before pPr's rPr, which must stay last
                            jc = ET.Element(q("jc"))
                            prp = ppr.find(q("rPr"))
                            ppr.insert(list(ppr).index(prp) if prp is not None else len(ppr), jc)
                        jc.set(q("val"), "center")
                rpr = copy.deepcopy(rpr) if rpr is not None else ET.Element(q("rPr"))
                for tag in ("sz", "szCs"):
                    el = rpr.find(q(tag))
                    if el is None:
                        el = ET.SubElement(rpr, q(tag))
                    el.set(q("val"), "20")
                for i, line in enumerate(text.split("; ")):  # a day kind a line
                    if i:
                        br = ET.Element(q("r"))
                        br.append(copy.deepcopy(rpr))
                        ET.SubElement(br, q("br"))
                        p.append(br)
                    p.append(make_run(rpr, line))
                tr.append(tc)
            return tr

        tbl.append(make_tr(proto_head, head))
        for r in rows:
            tbl.append(make_tr(proto_row, r))
        return tbl

    # ------------------------------------------------------------------ days a week, scope
    def days_text(self) -> tuple[str | None, str | None]:
        """(value for [ימי עבודה בשבוע], or a whole replacement sentence)."""
        tl = self.tl
        runs = tl.runs(lambda b: b.text.days if b.text else None)
        if not runs or any(r.value is None for r in runs):
            return None, None
        if tl.use_table and len(runs) > 1:
            return None, f"ימי העבודה של התובע בשבוע {BY_TABLE}."
        if len(runs) == 1:
            return runs[0].blocks[0].text.days_word, None
        leads = tl.leads(runs)
        parts = [f"{r.value} ימים בשבוע {lead}" for lead, r in zip(leads, runs)]
        return None, "התובע עבד " + parts[0] + "".join(f", ו-{x}" for x in parts[1:]) + "."

    def scope_sentence(self) -> str | None:
        """None = full time throughout (the template's sentence stays)."""
        tl = self.tl
        runs = self._scope_runs()
        if not runs or any(r.value is None for r in runs):
            return None
        if len(runs) == 1:
            if runs[0].value >= 0.9995:
                return None
            return f"התובע עבד בשירות הנתבעת בהיקף משרה של {scope_txt(runs[0].value)}."
        if tl.use_table:
            return f"התובע עבד בשירות הנתבעת בהיקף משרה {BY_TABLE}."
        leads = tl.leads(runs)
        s = f"התובע עבד בשירות הנתבעת בהיקף משרה של {scope_txt(runs[0].value)} {leads[0]}"
        for lead, r in zip(leads[1:], runs[1:]):
            s += f", {_and(lead)} – {scope_txt(r.value)}"
        return s + "."

    # ------------------------------------------------------------------ overtime salary
    def ot_salary_sentence(self, p: ET.Element, per_week: float | None) -> None:
        """The overtime salary sentence: the daily / hourly wage of each period (original wording).
        The overtime hours are a weekly average (user, 12.12.2026), not a daily one."""
        per_day = per_week
        from app.export.claim_docx import fill, replace_text_in_para, runs as runs_of, q, _parent_of
        from app.export.claim_salary import hourly_txt as money3
        tl = self.tl
        replace_text_in_para(p, "כששכרו היומי עומד על [שכר שעתי]", "כששכרו השעתי עומד על [שכר שעתי]")
        if per_day and round(per_day, 2) > 0:
            replace_text_in_para(p, "(וסה\"כ [שעות נוספות ליום] שעות מדי יום)", f"(וסה\"כ בממוצע {approx(per_day, 1)} שעות בשבוע)")
        else:
            # No overtime hours (only rest-day / holiday premiums): drop the hours-per-day remark
            replace_text_in_para(p, " (וסה\"כ [שעות נוספות ליום] שעות מדי יום)", "")
        pmrs = self.c.s.get("period_month_records") or []

        def wage(b) -> tuple[float, float, bool]:
            rel = [r for r in pmrs if r.get("effective_period_id") in b.ep_ids]
            w = sum(int(r.get("work_days_count") or 0) for r in rel) or 1
            dl = {round(float(r.get("salary_daily") or 0), 2) for r in rel}
            hr = {round(float(r.get("salary_hourly") or 0), 3) for r in rel}
            avg_d = sum(float(r.get("salary_daily") or 0) * int(r.get("work_days_count") or 0) for r in rel) / w
            avg_h = sum(float(r.get("salary_hourly") or 0) * int(r.get("work_days_count") or 0) for r in rel) / w
            return (dl.pop() if len(dl) == 1 else avg_d), (hr.pop() if len(hr) == 1 else avg_h), len(dl) > 1 or len(hr) > 1

        runs = tl.runs(lambda b: wage(b)[:2])
        if not runs:
            return
        if any(wage(r.blocks[0])[2] for r in runs) and len(self.wage_runs()) > 1:
            # the hourly wage changed within a period (a net wage grossed up month by month): the
            # wages of the salary paragraph, month by month, not their average (user, 17.12.2026)
            wr = self.wage_runs()

            def when(x) -> str:
                a, b = x["first"], x["last"]
                fa, fb = f"{int(a[1]):02d}.{int(a[0])}", f"{int(b[1]):02d}.{int(b[0])}"
                return f"בחודש {fa}" if fa == fb else f"בחודשים {fa}–{fb}"
            parts = [f"{money3(float(x['rec']['salary_hourly']))} ₪ {when(x)}" for x in wr]
            text = (f"כאמור, עמד שכרו השעתי של התובע (בניגוד לנרשם בתלוש השכר) על " + ", ".join(parts[:-1])
                    + f" ו-{parts[-1]}, והתוספת החוקית עבור כל שעה נוספת שביצע (וסה\"כ בממוצע "
                    f"{approx(per_day or 0, 1)} שעות בשבוע) הינה 25% משכרו השעתי.")
            rs = runs_of(p)
            for r in rs[1:]:
                _parent_of(p, r).remove(r)
            t = rs[0].find(q("t"))
            t.text = text
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            return
        if len(runs) == 1:
            dly, hrl, avg = wage(runs[0].blocks[0])
            pre = "כ-" if avg else ""   # "על כ-X ₪" (not "על בממוצע כ-X ₪")
            fill(p, "שכר יומי", pre + money(dly) if dly else None)
            fill(p, "שכר שעתי", pre + money3(hrl) if hrl else None)  # as in the salary section
            fill(p, "תוספת לשעה", pre + money(hrl * 0.25) if hrl else None)
            return
        if tl.use_table:
            text = (f"כאמור, עמד שכרו של התובע (בניגוד לנרשם בתלוש השכר) {BY_TABLE}, והתוספת החוקית עבור כל שעה "
                    f"נוספת שביצע (וסה\"כ בממוצע {approx(per_day or 0, 1)} שעות בשבוע) היא 25% משכרו השעתי.")
        else:
            leads = tl.leads(runs)
            vals = [r.value for r in runs]
            dpart = f"{leads[0]} על {money(vals[0][0])} ₪" + "".join(
                f" {_and(lead)} על {money(v[0])} ₪" for lead, v in zip(leads[1:], vals[1:]))
            hours = [v[1] for v in vals]
            if len({round(h, 2) for h in hours}) == 1:
                hpart, add = f"{money3(hours[0])} ₪", f"{money(hours[0] * 0.25)} ₪"
            else:
                hpart = ", ".join(f"{money3(h)} ₪" for h in hours[:-1]) + f" ו-{money3(hours[-1])} ₪ בהתאמה"
                add = ", ".join(f"{money(h * 0.25)} ₪" for h in hours[:-1]) + f" ו-{money(hours[-1] * 0.25)} ₪ בהתאמה"
            text = (f"כאמור, עמד שכרו היומי של התובע (בניגוד לנרשם בתלוש השכר) {dpart}, כששכרו השעתי עומד על "
                    f"{hpart} וכשהתוספת החוקית עבור כל שעה נוספת שביצע (וסה\"כ בממוצע "
                    f"{approx(per_day or 0, 1)} שעות בשבוע) הינה {add}.")
        rs = runs_of(p)
        for r in rs[1:]:
            _parent_of(p, r).remove(r)
        t = rs[0].find(q("t"))
        t.text = text
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")

    # ------------------------------------------------------------------ rates by date
    @staticmethod
    def rate_runs(items: list[tuple[date, float, float]]) -> list[tuple[date, float, float]]:
        """(start, rate, base) items sorted by date → runs of the same rate (start, rate, summed base)."""
        out: list[list] = []
        for start, rate, base in sorted(items, key=lambda x: x[0]):
            if out and abs(out[-1][1] - rate) < 1e-9:
                out[-1][2] += base
            else:
                out.append([start, rate, base])
        return [tuple(x) for x in out]

    @staticmethod
    def run_label(runs: list[tuple], k: int) -> str:
        """'עד יום X' / 'מיום X ועד יום Y' / 'מיום X' for calculation lines."""
        start = runs[k][0]
        end = runs[k + 1][0] - timedelta(days=1) if k + 1 < len(runs) else None
        if k == 0:
            return f"עד יום {fmt_date(end)}"
        if end is None:
            return f"מיום {fmt_date(start)}"
        return f"מיום {fmt_date(start)} ועד יום {fmt_date(end)}"
