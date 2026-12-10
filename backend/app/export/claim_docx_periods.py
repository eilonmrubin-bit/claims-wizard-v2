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

from app.export.claim_periods import (
    Run, Timeline, approx, day_type_list, fmt_date, money, num, salary_change, salary_full, salary_short, scope_txt,
)

if TYPE_CHECKING:  # pragma: no cover
    from app.export.claim_docx import Builder  # noqa: F401

TAIL = "כך למעשה ביצע התובע כעניין שבשגרה (למעט חריגים) שעות נוספות רבות במהלך חודשי עבודתו."
BY_TABLE = "כמפורט בטבלה לעיל"


def money3(x: float) -> str:
    """An hourly wage derived from a daily one: three decimals, as in the office's claims."""
    return f"{x:,.3f}"


def _and(lead: str) -> str:
    return "ו" + lead


class PeriodSections:
    """Mixin: needs self.doc, self.c and the claim_docx helpers (imported lazily)."""

    @property
    def tl(self) -> Timeline:
        if not hasattr(self, "_tl"):
            self._tl = Timeline(self.c.s)
        return self._tl

    # ------------------------------------------------------------------ §2
    def employment_sentence(self, p: ET.Element) -> bool:
        """Several employment periods: defined inline by name, gap explanation placeholder."""
        from app.export.claim_docx import replace_text_in_para
        txt = self.tl.employment_text()
        if not txt:
            return False
        replace_text_in_para(p, "החל מ- [תחילת העבודה] ועד לחודש [סיום העבודה] אז", f"{txt}, אז")
        replace_text_in_para(p, "[נסיבות סיום העבודה].",
                             "[נסיבות סיום העבודה]. בין התקופות [הסבר להפסקה בעבודה].")
        return True

    # ------------------------------------------------------------------ salary + hours
    def _salary_key(self, b) -> tuple:
        t = b.tier
        return (t.get("type"), float(t.get("amount") or 0), t.get("net_or_gross"), bool(t.get("is_global")))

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

    def varying_daily_paragraphs(self) -> tuple[list[str], str, list[str], list[str]] | None:
        """A global net daily wage above the minimum, on a pattern with days of different
        lengths, divided by the regular day (user wording, 10.12.2026):
        (salary paragraphs, the pattern's lead-in, its items א', ב'..., the paragraphs after
        them). None when the case is not exactly that, or the pattern can't be listed."""
        tl = self.tl
        runs = tl.runs(self._salary_key)
        pats = tl.runs(lambda b: b.pattern.get("id"))
        if len(runs) != 1 or len(pats) != 1:
            return None
        b = runs[0].blocks[0]
        t = b.tier
        if (t.get("type") != "daily" or not t.get("is_global") or t.get("net_or_gross") != "net"
                or (t.get("day_hours_basis") or "regular") != "regular"):
            return None
        rel = [r for r in self._tier_records(t) if float(r.get("salary_hourly") or 0) > 0]
        if not rel or any(r.get("minimum_applied") or r.get("no_regular_day") for r in rel):
            return None
        hours, hourly = self._daily_detail(t)
        if not hours or not hourly:
            return None
        listed = day_type_list(b.pattern, tl.sources)
        if listed is None:
            return None
        lead, items = listed
        r0 = rel[0]
        daily, monthly = float(r0["salary_daily"]), float(r0["salary_monthly"])
        base_hours = monthly / float(r0["salary_hourly"])
        amt = float(t.get("amount") or 0)
        h = num(hours)
        salary = [f"בפועל, השתכר התובע שכר יומי גלובלי נטו של {money(amt)} ₪ נטו ליום עבודה."]
        after = [
            "לצרכי התביעה יבסס התובע תביעתו על ערכי ברוטו וימיר שכר הנטו שקיבל לשכר ברוטו על דרך הוספת 12% "
            f"משכר זה וכן על בסיס דפוס העבודה העיקרי בו עבד (קרי, עבודה בהיקף של {h} שעות ביום). "
            f"משכך, עמד שכרו השעתי (נטו) של התובע על {money3(amt / hours)} ₪ נטו לשעה.",
            f"משכך עמד שכרו השעתי ברוטו של התובע על {money3(hourly)} ₪, שכרו היומי (לפי {h} שעות עבודה) "
            f"על {money(daily)} ₪ ברוטו ושכר יסוד חודשי ברוטו (לפי {num(base_hours)} שעות) על {money(monthly)} ₪ ברוטו.",
        ]
        return salary, lead, items, after

    def daily_salary_paragraphs(self) -> list[str] | None:
        """One daily wage above the minimum throughout: the wage, the hours it is divided
        by (the regular day, or the hours the user chose), the hourly wage it makes, and for
        net pay the gross values (wording by the user, 10.12.2026).

        None (the general sentence stays) when the salary changes, the minimum was applied
        in any month, there is no regular day, the day's pay is capped at a full day
        (a global wage on a longer day), or the pattern average of unequal days was chosen."""
        runs = self.tl.runs(self._salary_key)
        if len(runs) != 1:
            return None
        b = runs[0].blocks[0]
        t = b.tier
        if t.get("type") != "daily" or b.text is None:
            return None
        rel = [r for r in self._tier_records(t) if float(r.get("salary_hourly") or 0) > 0]
        if not rel or any(r.get("minimum_applied") or r.get("no_regular_day") for r in rel):
            return None
        hours, hourly = self._daily_detail(t)
        if not hours or not hourly:
            return None
        covers = rel[0].get("daily_pay_covers_hours")
        if covers is not None and hours >= float(covers) - 0.005:
            return None  # a global wage capped at a full day: the day was longer
        if (t.get("day_hours_basis") or "regular") == "average":
            # the pattern average is a day's length only when all days are alike
            try:
                day_hours = b.text.weekly_hours / float(b.text.days)
            except (TypeError, ValueError, ZeroDivisionError):
                return None
            if b.text.averaged or abs(day_hours - hours) > 0.005:
                return None
        r0 = rel[0]
        daily, monthly = float(r0["salary_daily"]), float(r0["salary_monthly"])
        base_hours = monthly / float(r0["salary_hourly"])
        amt = float(t.get("amount") or 0)
        glob = " גלובלי" if t.get("is_global") else ""
        h = num(hours)
        if t.get("net_or_gross") != "net":
            return [f"בפועל, השתכר התובע שכר יומי{glob} של {money(amt)} ₪ ליום עבודה בן {h} שעות עבודה. "
                    f"משכך, עמד שכרו השעתי של התובע על {money3(hourly)} ₪ לשעה."]
        return [
            f"בפועל, השתכר התובע שכר יומי{glob} נטו של {money(amt)} ₪ נטו ליום עבודה בן {h} שעות עבודה. "
            f"משכך, עמד שכרו השעתי (נטו) של התובע על {money3(amt / hours)} ₪ נטו לשעה.",
            "התובע יבסס תביעתו על ערכי ברוטו וימיר שכר הנטו שקיבל לשכר ברוטו על דרך הוספת 12% משכר זה "
            f"ומשכך עמד שכרו השעתי ברוטו של התובע על {money3(hourly)} ₪, שכרו היומי (לפי {h} שעות עבודה) "
            f"על {money(daily)} ₪ ברוטו ושכר יסוד חודשי ברוטו (לפי {num(base_hours)} שעות) על {money(monthly)} ₪ ברוטו.",
        ]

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
            return f"ככלל, עבד התובע {runs[0].blocks[0].text.body}. {TAIL}"
        leads = tl.leads(runs)
        parts = []
        for lead, r in zip(leads, runs):
            body = r.blocks[0].text.body if r.blocks[0].text else "[שעות העבודה]"
            parts.append(f"{lead} עבד התובע {body}.")
        return " ".join(parts) + " " + TAIL

    def conditions(self) -> None:
        """The salary and work-hours sentences, or one table when there are more than two changes."""
        from app.export.claim_docx import clone_para, first_rpr, q
        dd, tl = self.doc, self.tl
        sal = dd.starts("בפועל, השתכר התובע")
        pat = dd.starts("ככלל, עבד התובע")
        if not tl.blocks or sal is None or pat is None:
            return
        rpr = first_rpr(sal)
        if tl.use_table:
            intro = clone_para(sal, [("תנאי עבודתו של התובע השתנו במהלך תקופת עבודתו, וכדלהלן:", rpr)])
            tail = clone_para(pat, [(TAIL, first_rpr(pat))])
            dd.insert_after(sal, [intro, self.conditions_table(), tail])
            dd.remove(sal, pat)
            return
        varying = self.varying_daily_paragraphs()
        if varying:
            salary, lead, items, after = varying
            dd.insert_after(sal, [clone_para(sal, [(x, rpr)]) for x in salary])
            prpr = first_rpr(pat)
            new = [clone_para(pat, [(lead, prpr)])]
            for x in items:
                item = clone_para(pat, [(x, prpr)])
                lvl = item.find(f"{q('pPr')}/{q('numPr')}/{q('ilvl')}")
                if lvl is not None:
                    lvl.set(q("val"), "1")  # א., ב. under the lead-in
                new.append(item)
            new += [clone_para(pat, [(x, prpr)]) for x in after]
            dd.insert_after(pat, new)
            dd.remove(sal, pat)
            return
        st = self.daily_salary_paragraphs() or ([self.salary_text()] if self.salary_text() else [])
        if st:
            dd.insert_after(sal, [clone_para(sal, [(x, rpr)]) for x in st])
            dd.remove(sal)
        ht = self.hours_text()
        if ht:
            dd.insert_after(pat, [clone_para(pat, [(ht, first_rpr(pat))])])
            dd.remove(pat)

    def _scope_runs(self) -> list[Run]:
        return self.tl.runs(lambda b: None if b.scope is None else round(b.scope, 3))

    def conditions_table(self) -> ET.Element:
        """מס' / מיום / עד יום / שכר / ימי עבודה בשבוע / שעות [/ היקף משרה], in the
        min-wage table's design."""
        from app.export.claim_docx import q, _strip_ids, make_run, runs as runs_of
        tl = self.tl
        with_scope = len(self._scope_runs()) > 1
        head = ["מס'", "מיום", "עד יום", "שכר", "ימי עבודה בשבוע", "שעות"] + (["היקף משרה"] if with_scope else [])
        widths = [560, 1380, 1380, 1300, 700, 1716] + ([800] if with_scope else [])
        widths[5] += 7836 - sum(widths)
        rows = []
        for k, b in enumerate(tl.blocks, 1):
            t = b.text
            rows.append([str(k), fmt_date(b.start), fmt_date(b.end), salary_short(b.tier),
                         t.days if t else "[ימים]", t.hours_short if t else "[שעות]"]
                        + ([scope_txt(b.scope) if b.scope is not None else ""] if with_scope else []))
        tbl = copy.deepcopy(self.proto_table)
        _strip_ids(tbl)
        tpr = tbl.find(q("tblPr"))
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
            for w, text in zip(widths, cells):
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
                rpr = copy.deepcopy(rpr) if rpr is not None else ET.Element(q("rPr"))
                for tag in ("sz", "szCs"):
                    el = rpr.find(q(tag))
                    if el is None:
                        el = ET.SubElement(rpr, q(tag))
                    el.set(q("val"), "20")
                p.append(make_run(rpr, text))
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
    def ot_salary_sentence(self, p: ET.Element, per_day: float | None) -> None:
        """The overtime salary sentence: the daily / hourly wage of each period (original wording)."""
        from app.export.claim_docx import fill, replace_text_in_para, runs as runs_of, q, _parent_of
        tl = self.tl
        replace_text_in_para(p, "כששכרו היומי עומד על [שכר שעתי]", "כששכרו השעתי עומד על [שכר שעתי]")
        if per_day:
            replace_text_in_para(p, "(וסה\"כ [שעות נוספות ליום] שעות", f"(וסה\"כ בממוצע {approx(per_day, 2)} שעות")
        pmrs = self.c.s.get("period_month_records") or []

        def wage(b) -> tuple[float, float, bool]:
            rel = [r for r in pmrs if r.get("effective_period_id") in b.ep_ids]
            w = sum(int(r.get("work_days_count") or 0) for r in rel) or 1
            dl = {round(float(r.get("salary_daily") or 0), 2) for r in rel}
            hr = {round(float(r.get("salary_hourly") or 0), 2) for r in rel}
            avg_d = sum(float(r.get("salary_daily") or 0) * int(r.get("work_days_count") or 0) for r in rel) / w
            avg_h = sum(float(r.get("salary_hourly") or 0) * int(r.get("work_days_count") or 0) for r in rel) / w
            return (dl.pop() if len(dl) == 1 else avg_d), (hr.pop() if len(hr) == 1 else avg_h), len(dl) > 1 or len(hr) > 1

        runs = tl.runs(lambda b: wage(b)[:2])
        if not runs:
            return
        if len(runs) == 1:
            dly, hrl, avg = wage(runs[0].blocks[0])
            pre = "בממוצע כ-" if avg else ""
            fill(p, "שכר יומי", pre + money(dly) if dly else None)
            fill(p, "שכר שעתי", pre + money(hrl) if hrl else None)
            fill(p, "תוספת לשעה", pre + money(hrl * 0.25) if hrl else None)
            return
        if tl.use_table:
            text = (f"כאמור, עמד שכרו של התובע (בניגוד לנרשם בתלוש השכר) {BY_TABLE}, והתוספת החוקית עבור כל שעה "
                    f"נוספת שביצע (וסה\"כ בממוצע {approx(per_day or 0, 2)} שעות מדי יום) היא 25% משכרו השעתי.")
        else:
            leads = tl.leads(runs)
            vals = [r.value for r in runs]
            dpart = f"{leads[0]} על {money(vals[0][0])} ₪" + "".join(
                f" {_and(lead)} על {money(v[0])} ₪" for lead, v in zip(leads[1:], vals[1:]))
            hours = [v[1] for v in vals]
            if len({round(h, 2) for h in hours}) == 1:
                hpart, add = f"{money(hours[0])} ₪", f"{money(hours[0] * 0.25)} ₪"
            else:
                hpart = ", ".join(f"{money(h)} ₪" for h in hours[:-1]) + f" ו-{money(hours[-1])} ₪ בהתאמה"
                add = ", ".join(f"{money(h * 0.25)} ₪" for h in hours[:-1]) + f" ו-{money(hours[-1] * 0.25)} ₪ בהתאמה"
            text = (f"כאמור, עמד שכרו היומי של התובע (בניגוד לנרשם בתלוש השכר) {dpart}, כששכרו השעתי עומד על "
                    f"{hpart} וכשהתוספת החוקית עבור כל שעה נוספת שביצע (וסה\"כ בממוצע "
                    f"{approx(per_day or 0, 2)} שעות מדי יום) הינה {add}.")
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
