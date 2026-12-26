"""The normative framework of the statement of claim ("המסגרת הנורמטיבית") as a library of
paragraphs (user approved 13.12.2026, Claude Doc "מאגר פסקאות המסגרת הנורמטיבית"):

1. an opening paragraph by industry, "על צדדי היחסים חלים/חל ...";
2. one paragraph for each right actually claimed, and only for it;
3. rates and values of the claim period only (the part not time-barred);
4. seniority tables only up to the plaintiff's seniority.

The text itself is in docs/legal/LEGAL_TEXT.md ("כתב התביעה" of every topic; user, 22.12.2026).
Here: which paragraph appears, and the values it is filled with. Plaintiff masculine, defendant
feminine, as the template: the gender pass of the claim agrees the words afterwards.
"""

from __future__ import annotations

from datetime import date

from app.export.layout import is_youth_shift, shift_month
from app.export import claim_layer8 as L8
from app.export.wage_supplements import present
from app.export.legal_text import claim_text, has_claim_text, legal_text, name
from app.utils.pension_eligibility import DAY_ONE_INDUSTRIES

# Gardening is under the agriculture order: the same sections and the same text
def meal_receipts(ma: dict, frac) -> bool:
    """A claimed night from 01.04.2025 on, when the construction order of 2025 asks for receipts."""
    return any(tuple(m["month"]) >= (2025, 4) and float(m.get("nights") or 0) > 0 and frac(tuple(m["month"])) > 0
               for m in ma.get("monthly_breakdown") or [])


_SAME_ORDER = {"gardening": "agriculture"}


def _by_industry(right: str, ind: str) -> str | None:
    """The key of the right's own paragraph in the industry's order, when it has one."""
    if ind == "general":
        return None
    key = f"{right}.{_SAME_ORDER.get(ind, ind)}"
    return key if has_claim_text(key) else None


def _basis(ind: str) -> str:
    return claim_text(_by_industry("seniority_basis", ind) or "seniority_basis.general")


def _pct(r: float) -> str:
    s = f"{r * 100:.2f}".rstrip("0").rstrip(".")
    return f"{s}%"


def _values_in(rows: list[tuple[date, float]], start: date | None, end: date | None) -> str:
    """'418 ₪, ומיום 01.07.2026 – 451.50 ₪': the value at the start and each change up to the end."""
    from app.export.claim_docx import fmt_date, money
    rows = sorted(rows)
    if not rows:
        return ""
    if start is None or end is None:
        return f"{money(rows[-1][1])} ₪"
    first = next((v for d0, v in reversed(rows) if d0 <= start), rows[0][1])
    t = f"{money(first)} ₪"
    for d0, v in rows:
        if start < d0 <= end:
            t += f", ומיום {fmt_date(d0)} – {money(v)} ₪"
    return t


def youth_days_words(years: list[dict]) -> str:
    """The youth vacation days as work days, for the week types of these years (vacation SKILL, §Under 18)."""
    kinds = {sg.get("week_type") for y in years for sg in y.get("week_type_segments") or []}
    return " ו-".join(claim_text(f"vacation.youth.{k}") for k in ("six_day", "five_day") if k in kinds)


class FrameworkSections:
    """Mixin of the claim Builder: the framework paragraphs (texts only)."""

    # ------------------------------------------------------------------ helpers
    def _fw_window(self) -> tuple[date | None, date | None]:
        c = self.c
        ws = c.win_start("general")
        start = max(ws, c.first_day) if ws and c.first_day else (ws or c.first_day)
        return start, c.last_day

    def _fw_shift_flags(self) -> tuple[bool, bool, bool]:
        """(a 7-hour night/eve day, rest-day hours claimed, overtime on the rest day) in the claim period."""
        c = self.c
        short = rest = rest_ot = False
        for sh in c.s.get("shifts") or []:
            if c.mfrac(shift_month(sh)) <= 0:
                continue
            reason = str(sh.get("threshold_reason") or "")
            if ("night" in reason or "eve" in reason) and any(
                    float(pb.get("claim_amount") or 0) > 0 and not pb.get("in_rest")
                    for pb in sh.get("pricing_breakdown") or []):
                short = True
            for pb in sh.get("pricing_breakdown") or []:
                if pb.get("in_rest") and float(pb.get("claim_amount") or 0) > 0:
                    rest = True
                    if int(pb.get("tier") or 0) > 0:
                        rest_ot = True
        return short, rest, rest_ot

    def _fw_youth_shifts(self) -> tuple[bool, bool]:
        """(shifts before the 18th birthday, shifts from it on) in the claim period."""
        c = self.c
        young = [is_youth_shift(sh) for sh in c.s.get("shifts") or [] if c.mfrac(shift_month(sh)) > 0]
        return any(young), not all(young)

    def _fw_order_adds(self, rest: bool) -> bool:
        """The industry's order gives more than the law for hours in the claim: the wood day, the
        rest-window rate and the Friday of agriculture and gardening (overtime SKILL §Industry Overrides)."""
        c = self.c
        ind = c.s["input"].get("industry")
        return bool(_by_industry("overtime.day", ind) or (rest and _by_industry("overtime.rest", ind))
                    or (_by_industry("overtime.friday", ind) and self._fw_order_friday()))

    def _fw_order_friday(self) -> bool:
        c = self.c
        return any(sh.get("order_friday") and c.mfrac(shift_month(sh)) > 0 for sh in c.s.get("shifts") or [])

    def _fw_laws(self) -> list[str]:
        c = self.c
        laws = []
        if c.claimed("overtime"):
            youth, adult = self._fw_youth_shifts()
            if adult or not youth:  # does not apply under 18 (§44 of the youth law)
                laws.append(name("law.hours"))
            if youth:
                laws.append(name("law.youth"))
        if c.claimed("vacation"):
            laws.append(name("law.vacation"))
        if c.claimed("severance"):
            laws.append(name("law.severance"))
        if c.claimed("salary_completion"):
            laws.append(name("law.min_wage"))
        if c.amount("section_26") > 0:
            laws.append(name("law.wage_protection"))
        if c.amount("notice_law") > 0:
            laws.append(name("law.notice"))
        return laws

    # ------------------------------------------------------------------ paragraphs
    def framework_texts(self) -> list[str]:
        c = self.c
        ind = c.industry if f"claim_order.{c.industry}" in legal_text().names else "general"
        start, end = self._fw_window()
        out: list[str] = []
        # 1. opening
        if ind == "general":
            laws = self._fw_laws()
            if laws:
                listed = ", ".join(laws[:-1]) + " ו" + laws[-1] if len(laws) > 1 else laws[0]
                out.append(claim_text("opening.general_laws", laws=listed))
            else:
                out.append(claim_text("opening.general"))
        else:
            order = "construction_2025" if ind == "construction" and end and end >= date(2025, 4, 1) else ind
            out.append(claim_text("opening.industry", order=name(f"claim_order.{order}")))
        # 2. overtime and the weekly rest
        short, rest, rest_ot = self._fw_shift_flags()
        if c.claimed("overtime"):
            youth, adult = self._fw_youth_shifts()
            if adult or not youth:
                short_key = _by_industry("overtime.short_day", ind) or "overtime.short_day.general"
                out.append(claim_text(_by_industry("overtime.day", ind) or "overtime.day", short_day=claim_text(short_key) if short else ""))
            if youth:
                out.append(claim_text("overtime.youth"))
                if short and ind == "halls" and not adult:  # the order's shorter night holds for a minor too
                    out.append(claim_text("overtime.youth_night.halls"))
            if rest:
                holiday = " או בחג" if "חג" in self.rest_when() else ""
                by_law = "overtime.rest" if adult or not youth else "overtime.rest_youth"
                out.append(claim_text(_by_industry("overtime.rest", ind) or by_law,
                                      holiday=holiday, rest_overtime=claim_text(
                                          _by_industry("overtime.rest_overtime", ind) or "overtime.rest_overtime", holiday=holiday) if rest_ot else ""))
            friday = _by_industry("overtime.friday", ind)  # agriculture and gardening, §17(ג)
            if friday and self._fw_order_friday():
                out.append(claim_text(friday))
        # 3. severance
        if c.claimed("severance"):
            # resigned / work stopped otherwise: no severance under the law, the order's
            # contributions only (user, 15.12.2026)
            # less than a year (user, 20.12.2026) is contributions only too: path "contributions"
            by_law = (c.termination not in ("resigned", "other_stop")
                      and (c.rr.get("severance") or {}).get("path") != "contributions")
            if by_law:
                out.append(claim_text("severance.by_law"))
                if (c.rr.get("severance") or {}).get("section_3_presumption"):  # fired after 11 months
                    out.append(claim_text("severance.near_year"))
            if c.termination == "resigned_as_fired" and by_law:
                out.append(claim_text("severance.as_fired"))
            if ind == "construction":
                out.append(claim_text("severance.contributions.construction"))
            elif ind == "cleaning":
                # what the calculation adds, claimed on its own or not (pension SKILL, cleaning)
                keys, adds = self._fw_additions("severance"), []
                if "ot" in keys:
                    adds.append(claim_text("severance.cleaning_overtime"))
                if "recreation" in keys:
                    adds.append(claim_text("severance.cleaning_recreation"))
                out.append(claim_text("severance.contributions.cleaning",
                                      additions=", וכן " + " ו-".join(adds) if adds else ""))
            elif self._fw_severance_alternative() or not by_law:
                if ind in DAY_ONE_INDUSTRIES:
                    out.append(claim_text("severance.contributions.day_one"))
                else:
                    out.append(claim_text("severance.contributions.general", start=self._fw_pension_start(ind)))
        # 4. pension
        if c.claimed("pension"):
            out.append(self._fw_pension(ind, start, end))
        # 5. training fund
        if c.claimed("training_fund"):
            out.append(self._fw_training_fund(ind))
        # 6. recreation, vacation (tables up to the plaintiff's seniority)
        if c.claimed("recreation"):
            t = self._fw_recreation(ind)
            if t:
                out.append(t)
        if c.claimed("vacation"):
            t = self._fw_vacation(ind)
            if t:
                out.append(t)
        # 7. holidays
        if c.claimed("holidays"):
            # a monthly wage cut for the holidays: the sums cut are claimed, not the order's holiday pay
            out.append(claim_text("holidays.cut" if self.holidays_cut() == "all"
                                  else _by_industry("holidays", ind) or "holidays.general"))
        # 8. travel
        if c.claimed("travel"):
            out.append(self._fw_travel(ind))
        # 9. lodging (construction)
        if c.claimed("meal_allowance") and ind == "construction":
            out.append(self._fw_meal())
        # 10. industry additions
        if ind == "wood":  # not calculated: a placeholder for the lawyer (industry-bonuses SKILL)
            out.append(claim_text("seniority_bonus.wood"))
        if c.claimed("seniority_bonus") and ind == "cleaning":
            under_six = c.first_day and end and (end - c.first_day).days < 5 * 365
            out.append(claim_text("seniority_bonus.cleaning",
                                  six_years="" if under_six else claim_text("seniority_bonus.cleaning_six_years")))
        elif c.claimed("seniority_bonus") and _by_industry("seniority_bonus", ind):
            out.append(claim_text(_by_industry("seniority_bonus", ind)))
        for right in ("daily_meals", "travel_time", "shift_supplement", "annual_grant", "meal_money", "family_allowance"):
            if c.claimed(right) and _by_industry(right, ind):
                out.append(claim_text(_by_industry(right, ind)))
        out.append(self._fw_supplements(ind))
        # 11. minimum wage
        if c.claimed("salary_completion"):
            out.append(self._fw_min_wage(ind, start, end))
        return [t for t in out if t]

    def _fw_supplements(self, ind: str) -> str:
        """The seniority bonus and the family allowance are part of the wage that other rights are
        counted by (seniority-bonus/SKILL.md §In the base of other rights)."""
        c = self.c
        names = present([r for r in c.s.get("period_month_records") or [] if c.mfrac(r["month"]) > 0])
        rights = []
        if c.claimed("overtime"):
            rights.append("overtime")
        if c.claimed("severance"):
            by_order = (c.rr.get("severance") or {}).get("path") == "contributions"
            rights.append("contributions" if by_order else "severance")
        if c.claimed("pension") and ind != "cleaning":  # the cleaning order's own sentence names it
            rights.append("pension")
        if not names or not rights:
            return ""
        texts = [claim_text(f"seniority_bonus.in_wage.{r}") for r in rights]
        many = len(names) > 1
        return claim_text(
            "seniority_bonus.in_wage",
            supplements=" ו".join({"תוספת ותק": "תוספת הוותק", "תוספת משפחה": "תוספת המשפחה"}[n] for n in names),
            to_them="להן" if many else "לה", are_part="הן חלק" if many else "היא חלק",
            rights=f"{', '.join(texts[:-1])} ו{texts[-1]}" if texts[1:] else texts[0])

    def _fw_severance_alternative(self) -> bool:
        sv = self.c.rr.get("severance") or {}
        return self.c.industry == "general" and sv.get("path") == "section_14_falls"

    def _fw_pension_start(self, ind: str) -> str:
        """From when the order's contributions are due (user, 21.12.2026; general order §6(ה),
        pension/SKILL.md §Waiting Period): a worker not insured in a pension fund when he
        started, from the end of six months of work; insured, or an industry order that insures
        from the first day, from his first day."""
        from app.export.claim_docx import d
        pin = ((self.c.inp.get("right_specific_inputs") or {}).get("pension") or {})
        day_one = ind in DAY_ONE_INDUSTRIES or pin.get("insured_at_start") is True
        pn = self.c.rr.get("pension") or {}
        age_from, waiting_end = d(pn.get("age_from")), d(pn.get("waiting_end"))
        born = d(self.c.inp.get("personal_details", {}).get("birth_date"))
        year = born.year if born else self.c.inp.get("personal_details", {}).get("birth_year")
        if age_from and year and self.c.first_day and age_from > max(waiting_end or self.c.first_day, self.c.first_day):
            # the order's minimum age came after the start and after the waiting period
            return claim_text("pension.start.age", age=str(age_from.year - int(year)))
        return claim_text("pension.start.day_one" if day_one else "pension.start.waiting")

    def _fw_pension(self, ind: str, start: date | None, end: date | None) -> str:
        from app.modules.pension import PENSION_RATES
        if ind == "cleaning":
            keys, included = self._fw_additions("pension"), []
            if "seniority_bonus" in keys:
                included.append(claim_text("pension.cleaning_seniority_bonus"))
            if "recreation" in keys:
                included.append(claim_text("pension.cleaning_recreation"))
            more = []
            if "ot" in keys:
                more.append(claim_text("pension.cleaning_overtime"))
            if "travel" in keys:
                more.append(claim_text("pension.cleaning_travel"))
            return claim_text("pension.cleaning",
                              included=", לרבות " + " ו".join(included) if included else "",
                              additions=", וכן " + " ו-".join(more) if more else "")
        rates = PENSION_RATES.get(ind, PENSION_RATES["general"])
        if start and end:
            first = next(r for d0, r in reversed(rates) if d0 <= start)
            later = [(d0, r) for d0, r in rates if start < d0 <= end]
        else:
            first, later = rates[-1][1], []
        from app.export.claim_docx import fmt_date
        rate = _pct(float(first)) + "".join(f", ומיום {fmt_date(d0)} – {_pct(float(r))}" for d0, r in later)
        if ind == "construction":
            return claim_text("pension.construction", rate=rate)
        if L8.fact(L8.right(self.c.s, "pension"), "first_months") > 0:
            # an uninsured worker's first six months are claimed: the duty is the industry order's, the
            # rate not lower than the general order's (pension SKILL, user 24.12.2026); each rate of the lines
            runs_ = [(L8.day(ln.get("start")), L8.value(ln, "rate")) for ln in L8.lines(L8.right(self.c.s, "pension"), "rates")]
            if runs_:
                rate = _pct(runs_[0][1]) + "".join(f", ומיום {fmt_date(d0)} – {_pct(r)}" for d0, r in runs_[1:])
            return claim_text("pension.first_months", rate=rate)
        return claim_text("pension.general", rate=rate, start=self._fw_pension_start(ind))

    def _fw_additions(self, right: str) -> set[str]:
        """The cleaning order's components (section 9(b)) that the calculation adds to the right."""
        return {ln["key"] for ln in L8.lines(L8.right(self.c.s, right), "additions")}

    def _fw_training_fund(self, ind: str) -> str:
        c = self.c
        if not c.inp.get("training_fund_tiers"):
            if ind == "construction":
                if c.inp.get("is_construction_foreman"):
                    return claim_text("training_fund.foreman")
                six = claim_text("training_fund.construction_six_years") if self.training_6y_clause() else ""
                return claim_text("training_fund.construction", six_years=six)
            if _by_industry("training_fund", ind):
                return claim_text(_by_industry("training_fund", ind))
        return claim_text("training_fund.contract")

    @staticmethod
    def _fw_num(x: float) -> str:
        x = round(float(x), 2)
        return f"{x:g}" if x == int(x) else f"{x:.2f}".rstrip("0")

    def _fw_per_year(self, rows: list[tuple[date, date, str, int, float]], unit: str, years_word: str) -> str:
        """rows (start, end, label, seniority, days) of the years that are not time-barred →
        "בשנים 2017–2019 (שנות ותק 1–3) – 12 ימי חופשה בשנה; ובשנת 2020 (שנת ותק 4) – 14 ימי
        חופשה" (user, 15.12.2026: the plaintiff's own entitlement, not the order's whole table).
        Neighbouring years with the same days read as one."""
        groups: list[list] = []
        for r in rows:
            if groups and groups[-1][-1][4] == r[4] and groups[-1][-1][3] + 1 == r[3]:
                groups[-1].append(r)
            else:
                groups.append([r])
        ind = "ענפי " if self.c.industry == "construction" else ""
        parts = []
        for g in groups:
            n = self._fw_num(g[0][4])
            if len(g) == 1:
                parts.append(f"{g[0][2]} (שנת ותק {ind}{g[0][3]}) – {n} {unit}")
            else:
                parts.append(f"{years_word(g[0], g[-1])} (שנות ותק {ind}{g[0][3]}–{g[-1][3]}) – {n} {unit} בכל שנה")
        return parts[0] if len(parts) == 1 else "; ".join(parts[:-1]) + "; ו" + parts[-1]

    def _fw_when(self) -> str:
        return claim_text("entitled_when.barred" if self.c.barred() else "entitled_when.all")

    def _fw_recreation(self, ind: str) -> str | None:
        from app.export.claim_docx import d, fmt_date
        from app.utils.static_data import get_static_data
        c = self.c
        years = [y for y in (c.rr.get("recreation") or {}).get("years") or []
                 if y.get("seniority_years") and float(y.get("base_days") or 0) > 0
                 and float(y.get("claimable_fraction") if y.get("claimable_fraction") is not None else 1) > 0]
        if not years:
            # agriculture / gardening, temporary work only: 3% of the wage and no days
            if L8.lines(L8.right(c.s, "recreation"), "temp") and _by_industry("recreation", ind):
                return claim_text("recreation.agriculture_temporary", section=claim_text(f"recreation.section.{ind}"))
            return None
        rows = [(d(y["year_start"]), d(y["year_end"]),
                 f"בשנת העבודה שמיום {fmt_date(d(y['year_start']))} ועד ליום {fmt_date(d(y['year_end']))}",
                 int(y["seniority_years"]), float(y["base_days"])) for y in years]
        per = self._fw_per_year(rows, "ימי הבראה", lambda a, b: f"בשנות העבודה שמיום {fmt_date(a[0])} ועד ליום {fmt_date(b[1])}")
        if has_claim_text(f"recreation.section.{ind}"):
            section = claim_text(f"recreation.section.{ind}")
            own = _by_industry("recreation", ind)  # agriculture: order 2001 §32(ד) (user, 17.12.2026)
            if own:
                return claim_text(own, section=section, when=self._fw_when(), days=per)
            # the general order is the floor (recreation SKILL): said when it sets a claimed year's days
            floor = any(float(y["base_days"]) == get_static_data().get_recreation_days("general", int(y["seniority_years"]))
                        for y in years) and ind not in ("construction", "cleaning")
            return claim_text("recreation.industry", section=section, basis=_basis(ind), when=self._fw_when(), days=per,
                              minimum=claim_text("recreation.minimum") if floor else "")
        sd = get_static_data()
        start, end = self._fw_window()
        vals = _values_in([(r.effective_date, float(r.value)) for r in sd._recreation_day_value
                           if r.industry == "general"], start, end)
        near_year = (c.rr.get("recreation") or {}).get("near_year_presumption") is True
        parts = [claim_text("recreation.general", when=self._fw_when(), days=per,
                            near_year=claim_text("recreation.near_year") if near_year else "")]
        if vals:
            parts.append(claim_text("recreation.day_value", values=vals))
        return " ".join(parts)

    def _fw_vacation(self, ind: str) -> str | None:
        c = self.c
        from app.export.claim_docx import d, fmt_date
        vac = [y for y in (c.rr.get("vacation") or {}).get("years") or []
               if y.get("seniority_years") and float(y.get("weighted_base_days") or 0) > 0
               and float(y.get("claimable_fraction") if y.get("claimable_fraction") is not None else 1) > 0]
        if not vac:
            return None
        weeks = {s_.get("week_type") for y in vac for s_ in (y.get("week_type_segments") or [])}
        # the week changed: each year's days already weigh both (vacation module)
        week = next(iter(weeks)) if weeks in ({"six_day"}, {"five_day"}) else None
        # "worked five / six days a week" is a fact: only when every week had exactly that many
        days_ = {b.text.days_num for b in self.tl.blocks if b.text is not None}
        if days_ != {5.0 if week == "five_day" else 6.0}:
            week = None
        rows = [(d(y.get("year_start")), d(y.get("year_end")), f"בשנת {y['year']}", int(y["seniority_years"]),
                 float(y.get("weighted_base_days") or 0)) for y in vac]
        per = self._fw_per_year(rows, "ימי חופשה", lambda a, b: f"בשנים {a[0].year}–{b[0].year}")
        if has_claim_text(f"vacation.section.{ind}"):
            parts = [claim_text("vacation.industry", section=claim_text(f"vacation.section.{ind}"),
                                basis=_basis(ind), minimum=claim_text("vacation.minimum"))]
        else:
            parts = [claim_text("vacation.general")]
        # vacation has its own limitation: said only when a year of the vacation itself is cut
        cut = any(y.get("claimable_fraction") is not None and float(y["claimable_fraction"]) < 1
                  for y in c.rr["vacation"]["years"])
        parts.append(claim_text(f"vacation.days.{week}" if week else "vacation.days", days=per,
                                when=claim_text("entitled_when.barred" if cut else "entitled_when.all")))
        # Youth Labour Law §27 (user, 24.12.2026): only when it gave more days in a claimed year
        young = [y for y in vac if y.get("youth_days")]
        if young:
            parts.append(claim_text("vacation.youth", days=youth_days_words(young)))
            parts.extend(claim_text("vacation.youth.turned_18", date=fmt_date(d(y["turned_18"])))
                         for y in young if y.get("turned_18"))
        # Annual Leave Law §3(ב)-(ג) and §13 (user decision 17.12.2026)
        if any(y.get("partial_fraction") is not None and float(y["partial_fraction"]) < 1 for y in vac):
            parts.append(claim_text("vacation.partial_year"))
            if any(float(y.get("five_day_share") or 0) > 0 for y in vac):
                parts.append(claim_text("vacation.partial_year.five_day"))
        parts.append(claim_text("vacation.redemption"))
        return " ".join(parts)

    def _fw_travel(self, ind: str) -> str:
        from decimal import Decimal
        from app.utils.static_data import get_static_data
        c = self.c
        tr = c.rr.get("travel") or {}
        # the order's own section refunds the fare: only when a fare is the rate (user, 13.12.2026)
        if _by_industry("travel", ind) and tr.get("actual_fare"):
            return claim_text(_by_industry("travel", ind))
        sd = get_static_data()
        rate_ind = "construction" if ind == "construction" else "general"

        def ceilings(km) -> str:
            """The ceiling at the start of the claim period and each change in it."""
            start, end = self._fw_window()
            dates = sorted({r.effective_date for r in sd.travel_rate_rows()})
            return _values_in([(x, float(sd.get_travel_rate(rate_ind, km, x))) for x in dates], start, end).removesuffix(" ₪")
        base, far = ceilings(None), ""
        if ind == "construction" and tr.get("distance_tier") == "far":
            far = claim_text("travel.far", amount=ceilings(Decimal(40)))
        split = claim_text("travel.split") if ind == "halls" and tr.get("split_days") else ""
        return claim_text("travel.general", ceiling=claim_text("travel.ceiling", amount=base) if base else "",
                          far=far, split=split)

    def _fw_meal(self) -> str:
        from app.export.claim_docx import num
        from app.utils.static_data import get_static_data
        c = self.c
        rate = float(get_static_data().get_meal_allowance_rate(c.last_day, "construction")) if c.last_day else 0.0
        parts = [claim_text("meal_allowance.rate",
                            amount=claim_text("meal_allowance.amount", amount=num(rate)) if rate else "")]
        if meal_receipts(c.rr.get("meal_allowance") or {}, c.mfrac):
            parts.append(claim_text("meal_allowance.receipts"))
        if (c.rr.get("meal_allowance") or {}).get("demand_basis") == "circumstances":
            parts.append(claim_text("meal_allowance.way_home"))
        return " ".join(parts)

    def _fw_min_wage(self, ind: str, start: date | None, end: date | None) -> str:
        from app.utils.static_data import get_static_data
        parts = [claim_text("min_wage.general")]
        vals = _values_in([(m.effective_date, float(m.hourly)) for m in get_static_data()._minimum_wage], start, end)
        if vals:
            parts.append(claim_text("min_wage.hourly", values=vals))
        if any(g["source"] == "youth" for g in (self.c.s.get("presentation") or {}).get("minimum_wages") or []):
            parts.append(claim_text("min_wage.youth"))
        if ind == "construction":
            # the order of 2025 replaced the wage tables on 1.4.2025 (construction-tariff SKILL): a claim
            # period on both sides of that day states both rules, each with its dates
            new, c_ = date(2025, 4, 1), self.c.inp
            key = "_from_2025" if start and start >= new else "_both" if end and end >= new else ""
            # a renovation worker has his own grades (order 2015 §61-62, order 2025 §12-14)
            renovation = c_.get("is_renovation_worker") and not c_.get("is_construction_foreman")
            parts.append(claim_text("min_wage.renovation" + key) if renovation
                         else claim_text("min_wage.construction" + key))
        elif ind == "cleaning":
            parts.append(claim_text("min_wage.cleaning"))
        return " ".join(parts)
