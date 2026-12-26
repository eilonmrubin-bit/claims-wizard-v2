"""Seniority bonus and the industry allowances (annual grant, meal money, family allowance) in the
statement of claim: a mixin of claim_docx.Builder, every sum from layer 8 (seniority-bonus and
industry-bonuses SKILL)."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from app.export import claim_layer8 as L8, claim_paid as CP
from app.export import claim_wording_causes as WC
from app.export.claim_periods import money, num


class AllowanceSections:
    """Mixin: needs self.c, self.heading, self.item, self.calc_line and self.totals."""

    def seniority_bonus_lines(self) -> list[ET.Element]:
        """Seniority bonus by the industry order (seniority-bonus/SKILL.md, cleaning §7:
        user decision 11.12.2026). Per-hour bonus: hours × rate, grouped by rate."""
        from app.utils.static_data import get_static_data
        c = self.c
        sb = c.rr.get("seniority_bonus") or {}
        rp = L8.right(c.s, "seniority_bonus")
        cfg = get_static_data().settings.seniority_bonus_config.get(c.industry) or {}
        lines = [self.heading("תוספת ותק:")]
        if sb.get("unit") == "hour":
            used = {round(L8.value(ln, "value"), 4) for ln in L8.lines(rp, "hours")}  # the claimed tiers only
            tiers = [t for t in cfg.get("tiers") or [] if round(float(t["amount"]), 4) in used] or cfg.get("tiers") or []
            ordinal = {2: "השנייה", 3: "השלישית", 4: "הרביעית", 5: "החמישית", 6: "השישית"}
            rates = ", ו".join(f"בסך {money(float(t['amount']))} ₪ לכל שעת עבודה החל מהשנה "
                               f"{ordinal.get(int(t['from_year']), str(t['from_year']))} {WC.TO_HIS_WORK}" for t in tiers)
            src = cfg.get("claim_source", "צו ההרחבה")
            lines.append(self.item(WC.by_order(src, f"לתוספת ותק {rates}", CP.unpaid_name(c, "seniority_bonus", "תוספת ותק"))))
            lines += [self.calc_line(f"כ-{num(L8.value(ln, 'hours'))} שעות * {money(L8.value(ln, 'value'))} ₪"
                                     f" = {money(L8.amount(ln))} ₪") for ln in L8.lines(rp, "hours")]
        else:
            # Per-year units (new industries, user 11.12.2026): the order's rule, then a line per year
            src = cfg.get("claim_source", "צו ההרחבה")
            unit = sb.get("unit")
            amount = float(cfg.get("amount") or 0)
            cap = int(cfg.get("max_years") or 0)
            if unit == "percent":
                rule = (f"בשיעור של {num(amount * 100)}% {WC.OF_HIS_WAGE} אצל הנתבעת"
                        + (f", עד {cap} שנות ותק" if cap else ""))
            elif unit == "month_fixed":
                rule = (f"בסך {money(amount)} ₪ לחודש בגין כל שנת ותק אצל הנתבעת, החל מהשנה השנייה {WC.TO_HIS_WORK}"
                        + (f" ועד לסך של {money(amount * cap)} ₪ לחודש" if cap else "")
                        + f", {WC.BY_JOB_SCOPE}")
            elif unit == "tariff_gap":
                rule = (f"בשיעור של {num(amount * 100)}% מהשכר התעריפי בגין כל שנת ותק, החל מהשנה השנייה {WC.TO_HIS_WORK}"
                        + (f" ועד {num(amount * cap * 100)}%" if cap else "")
                        + ", וזאת מעבר לשכר המינימום")
            else:
                rule = ""
            lines.append(self.item(WC.by_order(src, "לתוספת ותק" + (f" {rule}" if rule else ""), CP.unpaid_name(c, "seniority_bonus", "תוספת ותק"))))
            lines += [self.calc_line(f"{L8.day(ln['start']).year}: {money(L8.amount(ln))} ₪") for ln in L8.lines(rp, "years")]
        lines += self.totals("seniority_bonus", suffix=" בתוספת ריבית והצמדה כדין.")
        return lines

    def shift_supplement_lines(self) -> list[ET.Element]:
        """Metal plant with more than 20 workers (industry-bonuses/SKILL.md §5): the shifts worked, the
        order's rates, a line per year and kind of shift, the total."""
        from app.utils.static_data import get_static_data
        c = self.c
        cfg = (get_static_data().settings.industry_allowances_config.get("shift_supplement") or {}).get(c.industry) or {}
        rows = L8.lines(L8.right(c.s, "shift_supplement"), "years")
        kinds = {ln["key"] for ln in rows}
        rates = [f"בשיעור של {num(float(cfg[k]['rate']) * 100)}% {words}"
                 for k, words in (("second_shift", "במשמרת שנייה"), ("night_shift", "במשמרת לילה")) if k in kinds]
        lines = [self.heading("תוספת משמרות:"), self.item(WC.worked_shifts(kinds))]
        if c.claimed("overtime"):
            lines.append(self.item(WC.SHIFTS_APART))
        lines.append(self.item(WC.by_order(cfg.get("claim_source", "צו ההרחבה"), f"לתוספת משמרות {' ו'.join(rates)}",
                                           CP.unpaid_name(c, "shift_supplement", "תוספת משמרות"))))
        for ln in rows:
            n = L8.value(ln, "count")
            one, many = (("משמרת שנייה אחת", "משמרות שנייה") if ln["key"] == "second_shift"
                         else ("משמרת לילה אחת", "משמרות לילה"))
            lines.append(self.calc_line(f"{L8.day(ln['start']).year}, {one if n == 1 else f'{num(n)} {many}'}: "
                                        f"{money(L8.amount(ln))} ₪"))
        lines += self.totals("shift_supplement", suffix=" בתוספת ריבית והצמדה כדין.")
        return lines

    ALLOWANCE_NAMES = {"annual_grant": "מענק שנתי", "meal_money": "דמי כלכלה", "family_allowance": "תוספת משפחה",
                       "daily_meals": 'אש"ל ליום עבודה'}

    def allowance_lines(self, rid: str) -> list[ET.Element]:
        """Annual grant / meal money / family allowance by the industry order
        (industry-bonuses/SKILL.md, user 11.12.2026): the rule, a line per year, the total."""
        from app.utils.static_data import get_static_data
        c = self.c
        ar = c.rr.get(rid) or {}
        cfg = (get_static_data().settings.industry_allowances_config.get(rid) or {}).get(c.industry) or {}
        name = self.ALLOWANCE_NAMES[rid]
        src = cfg.get("claim_source", "צו ההרחבה")
        rows = sorted(ar.get("monthly_breakdown") or [], key=lambda m: tuple(m["month"]))
        bases = {m.get("basis") for m in rows}
        lines = [self.heading(f"{name}:")]
        rule = []
        if rid == "daily_meals":
            n = c.inp.get("employer_meal_days")
            lines.append(self.item(WC.MEALS_NOT_STATED if n is None else WC.NO_MEALS if not n
                                   else WC.some_meals("יום עבודה אחד" if n == 1 else f"{n} ימי עבודה")))
            if c.claimed("meal_allowance"):
                lines.append(self.item(WC.NIGHTS_NOT_COUNTED))
        if rid == "family_allowance":
            status = ar.get("spouse_status")
            amounts = cfg.get(status) or {}
            lines.append(self.item(WC.SPOUSE["not_working" if status == "not_working" else "working"]))
            if "work_days" in bases:
                rule.append(f"בסך {money(float(amounts.get('daily') or 0))} ₪ לכל יום עבודה")
            if "job_scope" in bases:
                rule.append(f"בסך {money(float(amounts.get('monthly') or 0))} ₪ לחודש, {WC.BY_JOB_SCOPE}")
        else:
            if "work_days" in bases:
                rule.append(f"בסך {money(float(cfg.get('per_work_day') or 0))} ₪ לכל יום עבודה")
            if "monthly_wage" in bases:
                rule.append(WC.HALF_MONTHLY_WAGE)
        noun = {"annual_grant": "למענק שנתי", "meal_money": "לדמי כלכלה", "family_allowance": "לתוספת משפחה",
                "daily_meals": 'לתשלום הוצאות אש"ל'}[rid]
        lines.append(self.item(WC.by_order(src, f"{noun} {' ובתקופת השכר החודשי '.join(rule)}", CP.unpaid_name(c, rid, name))))
        for ln in L8.lines(L8.right(c.s, rid), "years"):
            yy = L8.day(ln["start"]).year
            if ln["key"] == "work_days":
                base = L8.exact(ln, "days")
                about = "" if abs(base - round(base)) < 1e-9 else "כ-"
                lines.append(self.calc_line(f"{yy}: {about}{num(L8.value(ln, 'days'))} ימי עבודה * "
                                            f"{money(L8.value(ln, 'value'))} ₪ = {money(L8.amount(ln))} ₪"))
            else:
                lines.append(self.calc_line(f"{yy}: {money(L8.amount(ln))} ₪"))
        lines += self.totals(rid, suffix=" בתוספת ריבית והצמדה כדין.")
        return lines
