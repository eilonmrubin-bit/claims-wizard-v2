"""The normative framework of the statement of claim ("המסגרת הנורמטיבית") as a library of
paragraphs (user approved 13.12.2026, Claude Doc "מאגר פסקאות המסגרת הנורמטיבית"):

1. an opening paragraph by industry, "על צדדי היחסים חלים/חל ...";
2. one paragraph for each right actually claimed, and only for it;
3. rates and values of the claim period only (the part not time-barred);
4. seniority tables only up to the plaintiff's seniority.

Sources: the legal-source map (frontend/src/legal/sources.ts), checked against Nevo AI
11.12 and 13.12.2026. Plaintiff masculine, defendant feminine, as the template: the gender
pass of the claim agrees the words afterwards.
"""

from __future__ import annotations

from datetime import date

LAWS = {
    "hours": 'חוק שעות עבודה ומנוחה, התשי"א-1951',
    "vacation": 'חוק חופשה שנתית, התשי"א-1951',
    "severance": 'חוק פיצויי פיטורים, התשכ"ג-1963',
    "min_wage": 'חוק שכר מינימום, התשמ"ז-1987',
    "wage_protection": 'חוק הגנת השכר, התשי"ח-1958',
    "notice": 'חוק הודעה לעובד ולמועמד לעבודה (תנאי עבודה והליכי מיון וקבלה לעבודה), התשס"ב-2002',
}

# The order named in the opening paragraph (sources.ts ORDERS)
ORDER_NAME = {
    "construction": "צו ההרחבה בענף הבנייה ועבודות ציבוריות, כפי שתוקן בצו ההרחבה מ-2018",
    "cleaning": "צו ההרחבה בענף הניקיון",
    "agriculture": "צו ההרחבה בענף החקלאות",
    "gardening": "צו ההרחבה בענף החקלאות, החל גם על גננות נוי ומשתלות",
    "metal": "צו ההרחבה בענף תעשיית המתכת, החשמל והאלקטרוניקה",
    "garages": "צו ההרחבה בענף המוסכים",
    "wood": "צו ההרחבה בענף העץ, נגרות בנין ורהיטים",
    "wood_large": "צו ההרחבה בענף העץ",
    "metal_large": "צו ההרחבה בענף תעשיית המתכת, החשמל והאלקטרוניקה (1979), וצו ההרחבה לביטוח פנסיוני בענף (2006)",
    # No Yalkut number in Nevo (checked twice, 13.12.2026): the official name only
    "halls": "צו הרחבה בענף אולמות וגני אירועים בישראל 2008",
}
CONSTRUCTION_2025 = "ובצו ההרחבה מ-2025"

# Holidays (sources.ts holidays topic)
HOLIDAYS = {
    "general": 'על פי סעיף 7 לצו ההרחבה (הסכם מסגרת), עובד שאינו עובד חודשי זכאי, '
               "לאחר שלושה חודשי עבודה, לתשלום עבור 9 ימי חג בשנה, ובלבד שלא חלו ביום המנוחה השבועית שלו.",
    "construction": "על פי סעיף 41 לצו ההרחבה, עובד זכאי לתשלום עבור 9 ימי חג בשנה, ובלבד שלא חלו ביום המנוחה "
                    "השבועית שלו, וליום בחירה נוסף בשנה.",
    "metal": "על פי צו ההרחבה, עובד שאינו עובד חודשי זכאי, לאחר שלושה חודשי עבודה, לתשלום עבור 9 ימי חג ויום "
             "בחירה אחד בשנה, ובלבד שלא חלו ביום המנוחה השבועית שלו.",
    "garages": "על פי פרק 10 לצו ההרחבה, עובד שעבד שלושה חודשים לפחות זכאי לתשלום עבור 10 ימי חג בשנה (9 ימי חג "
               "ויום לבחירת העובד), גם כשהם חלים בשבת.",
    "wood": "על פי סעיף 13 לצו ההרחבה, עובד שעבד 75 ימי עבודה בפועל זכאי, למפרע מתחילת עבודתו, לתשלום עבור 9 ימי "
            "חג ועבור יום 1 במאי, ובלבד שלא חלו בשבת.",
    "wood_large": "על פי צו ההרחבה, עובד זכאי מיום עבודתו הראשון לתשלום עבור 10 ימי חג בשנה (9 ימי חג ויום בחירה), "
                  "גם כשהם חלים בשבת.",
    "metal_large": "על פי צו ההרחבה, עובד שעבד במפעל שלושה חודשים לפחות זכאי לתשלום מלא עבור 10 ימי חג בשנה "
                   "(9 ימי חג ויום לפי בחירת העובדים), גם כשהם חלים בשבת.",
    "halls": "על פי סעיפים 30–33 לצו ההרחבה, עובד שאינו עובד חודשי זכאי, לאחר שלושה חודשי עבודה, לתשלום עבור 9 ימי "
             "חג בשנה, ובלבד שלא חלו ביום המנוחה השבועית שלו.",
    "agriculture": "על פי סעיף 28 לצו ההרחבה, עובד קבוע זכאי לשכר בעד 10 ימי חג בשנה, גם כשהם חלים בשבת, ובששת "
                   "החודשים הראשונים לעבודתו (עובד זמני) זכאי הוא ל-2% משכרו הרגיל במקום ימי החג.",
}
HOLIDAYS["gardening"] = HOLIDAYS["agriculture"]

# Section of each industry order with the recreation / vacation table (sources.ts)
RECREATION_SRC = {"construction": "סעיף 40 לצו ההרחבה", "cleaning": "סעיף 11 לצו ההרחבה",
                  "agriculture": "סעיף 32 לצו ההרחבה", "gardening": "סעיף 32 לצו ההרחבה",
                  "metal": "פרק ו' ה' לצו ההרחבה", "garages": "פרק 12 לצו ההרחבה", "wood": "סעיף 15 לצו ההרחבה",
                  "halls": "סעיפים 42–43 לצו ההרחבה", "metal_large": "צו ההרחבה"}
VACATION_SRC = {"construction": "סעיף 38 לצו ההרחבה", "cleaning": "סעיף 15 לצו ההרחבה",
                "agriculture": "סעיפים 24–25 לצו ההרחבה", "gardening": "סעיפים 24–25 לצו ההרחבה",
                "metal": "פרק ו' ד' לצו ההרחבה", "garages": "פרק 11 לצו ההרחבה", "wood": "סעיף 14 לצו ההרחבה",
                "wood_large": "צו ההרחבה", "halls": "סעיף 36 לצו ההרחבה", "metal_large": "סעיף 3 לצו ההרחבה"}
SENIORITY_BASIS = {"construction": "לפי הוותק בענף", "cleaning": "לפי הוותק אצל המעסיק או במקום העבודה",
                   "metal": "לפי הוותק במפעל", "metal_large": "לפי הוותק במפעל",
                   "garages": "לפי הוותק במוסך"}

SENIORITY_BONUS = {
    "cleaning": "על פי סעיף 7 לצו ההרחבה, זכאי התובע לתוספת ותק בסך 0.35 ₪ לכל שעת עבודה החל מהשנה השנייה "
                "לעבודתו, ובסך 0.46 ₪ לכל שעת עבודה החל מהשנה השישית.",
    "metal": "על פי פרק ה' ג' לצו ההרחבה, זכאי התובע לתוספת ותק בשיעור 0.5% משכרו לכל שנת ותק אצל המעסיק.",
    "garages": "על פי פרק 8 ג' לצו ההרחבה, זכאי התובע לתוספת ותק בשיעור 1% משכר התעריף של דרגה 1 (1,485 ₪) לכל "
               "שנת ותק החל מהשנה השנייה.",
    "agriculture": "על פי סעיף 21 ונספח ב' לצו ההרחבה, זכאי התובע לתוספת ותק בסך 17.50 ₪ לחודש לכל שנת ותק "
                   "החל מהשנה השנייה, בהתאם להיקף משרתו.",
}
SENIORITY_BONUS["gardening"] = SENIORITY_BONUS["agriculture"]
ANNUAL_GRANT = ("על פי סעיף 36 ונספח ב' לצו ההרחבה, זכאי התובע למענק שנתי בסך 4 ₪ לכל יום עבודה "
                "(ועובד בשכר חודשי, למחצית משכרו בשנה).")
MEAL_MONEY = "על פי סעיף 37 ונספח ב' לצו ההרחבה, זכאי התובע לדמי כלכלה בסך 4 ₪ לכל יום עבודה."
FAMILY_ALLOWANCE = {
    "agriculture": "על פי סעיף 29 ונספח ב' לצו ההרחבה, עובד נשוי שבת זוגו אינה עובדת זכאי לתוספת משפחה בסך 29 ₪ "
                   "לחודש, ועובד שבת זוגו עובדת למחצית מזה.",
    "halls": "על פי צו ההרחבה, עובד נשוי שבת זוגו אינה עובדת זכאי לתוספת משפחה בסך 30 ₪ לחודש, בהתאם להיקף משרתו.",
}
FAMILY_ALLOWANCE["gardening"] = FAMILY_ALLOWANCE["agriculture"]

REST_RULING = "ע\"ע (ארצי) 300175/97 דניאל כהן נ' עיריית נהריה (30.10.2001)"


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
        from app.export.claim_docx import d
        c = self.c
        short = rest = rest_ot = False
        for sh in c.s.get("shifts") or []:
            day = d(sh.get("assigned_day") or sh.get("date"))
            if day is None or c.mfrac((day.year, day.month)) <= 0:
                continue
            reason = str(sh.get("threshold_reason") or "")
            if ("night" in reason or "eve" in reason) and any(
                    float(pb.get("claim_amount") or 0) > 0 and not pb.get("in_rest")
                    for pb in sh.get("pricing_breakdown") or []):
                short = True
            for pb in sh.get("pricing_breakdown") or []:
                if pb.get("in_rest") and float(pb.get("claim_amount") or 0) > 0:
                    rest = True
                    if float(pb.get("rate_multiplier") or 0) > 1.5 + 1e-9:
                        rest_ot = True
        return short, rest, rest_ot

    def _fw_laws(self) -> list[str]:
        c = self.c
        laws = []
        if c.claimed("overtime"):
            laws.append(LAWS["hours"])
        if c.claimed("vacation"):
            laws.append(LAWS["vacation"])
        if c.claimed("severance"):
            laws.append(LAWS["severance"])
        if c.claimed("salary_completion"):
            laws.append(LAWS["min_wage"])
        if c.amount("section_26") > 0:
            laws.append(LAWS["wage_protection"])
        if c.amount("notice_law") > 0:
            laws.append(LAWS["notice"])
        return laws

    # ------------------------------------------------------------------ paragraphs
    def framework_texts(self) -> list[str]:
        c = self.c
        ind = c.industry if c.industry in ORDER_NAME else "general"
        start, end = self._fw_window()
        out: list[str] = []
        # 1. opening
        if ind == "general":
            laws = self._fw_laws()
            lead = ("על צדדי היחסים חלים חוקי המגן, ובהם " + (", ".join(laws[:-1]) + " ו" + laws[-1] if len(laws) > 1 else laws[0])
                    + ", וכן " if laws else "על צדדי היחסים חלים חוקי המגן, וכן ")
            out.append(lead + "צווי ההרחבה הכלליים החלים על כלל העובדים במשק מכוח חוק הסכמים קיבוציים, "
                              "התשי\"ז-1957.")
        else:
            name = ORDER_NAME[ind]
            if ind == "construction" and end and end >= date(2025, 4, 1):
                name += " " + CONSTRUCTION_2025
            out.append(f'על צדדי היחסים חל {name} (להלן: "צו ההרחבה"), וזאת בנוסף לחוקי המגן ולצווי ההרחבה '
                       "הכלליים במשק.")
        # 2. overtime and the weekly rest
        short, rest, rest_ot = self._fw_shift_flags()
        if c.claimed("overtime"):
            t = ("על פי סעיף 2 ל" + LAWS["hours"] + " וצו ההרחבה בדבר קיצור שבוע העבודה במשק, "
                 "שבוע העבודה המלא הוא 42 שעות, ויום העבודה הוא 8.4 שעות בשבוע של חמישה ימים ו-8 שעות בשבוע של "
                 "שישה ימים")
            if short:
                t += (", ובעבודת לילה – 6 שעות (סעיף 16 לצו ההרחבה), ובערב המנוחה השבועית – 7 שעות" if ind == "halls"
                      else ", ובעבודת לילה ובערב המנוחה השבועית – 7 שעות")
            t += (". על פי סעיף 16(א) לחוק, עובד שעבד שעות נוספות זכאי לגמול בשיעור 125% משכרו הרגיל עבור שתי "
                  "השעות הנוספות הראשונות ביום, ובשיעור 150% עבור כל שעה נוספת שמעבר להן.")
            out.append(t)
            if rest:
                t = ("על פי סעיף 17(א) לחוק שעות עבודה ומנוחה, עובד שעבד במנוחה השבועית זכאי לגמול בשיעור 150% "
                     "לפחות משכרו הרגיל")
                if rest_ot:
                    t += (", ועבור שעות נוספות שעבד במנוחה השבועית – לגמול בשיעור 175% עבור שתי השעות הראשונות "
                          f"ובשיעור 200% עבור כל שעה שמעבר להן ({REST_RULING})")
                out.append(t + ".")
        # 3. severance
        if c.claimed("severance"):
            # resigned / work stopped otherwise: no severance under the law, the order's
            # contributions only (user, 15.12.2026)
            # less than a year (user, 20.12.2026) is contributions only too: path "contributions"
            by_law = (c.termination not in ("resigned", "other_stop")
                      and (c.rr.get("severance") or {}).get("path") != "contributions")
            if by_law:
                out.append("על פי סעיף 1 ל" + LAWS["severance"] + ", עובד שעבד ברציפות שנה אחת לפחות אצל מעביד אחד "
                           "ופוטר, זכאי לפיצויי פיטורים בשיעור משכורת חודש לכל שנת עבודה, לפי שכרו האחרון (תקנה 4(1) "
                           "לתקנות פיצויי פיטורים (חישוב הפיצויים והתפטרות שרואים אותה כפיטורים), התשכ\"ד-1964).")
            if c.termination == "resigned_as_fired" and by_law:
                out.append("על פי סעיף 11(א) לחוק, התפטרות עקב הרעה מוחשית בתנאי העבודה, או נסיבות אחרות שביחסי "
                           "העבודה שבהן אין לדרוש מהעובד שימשיך בעבודתו, רואים אותה כפיטורים.")
            if ind == "construction":
                out.append("על פי סעיפים 24–25 ו-31 לצו ההרחבה, היה על הנתבעת להפריש עבור התובע לרכיב הפיצויים "
                           "8.33% משכרו, מיום עבודתו הראשון.")
            elif ind == "cleaning":
                adds = []
                if c.claimed("overtime"):
                    adds.append("6% מהתשלום בעד שעות נוספות ועבודה במנוחה")
                if c.claimed("recreation"):
                    adds.append("8.33% מדמי ההבראה")
                out.append("על פי סעיף 9 לצו ההרחבה, היה על הנתבעת להפריש עבור התובע לרכיב הפיצויים 8.33% משכרו "
                           "מיום עבודתו הראשון" + (", וכן " + " ו-".join(adds) if adds else "") + ".")
            elif self._fw_severance_alternative() or not by_law:
                out.append("על פי צו ההרחבה לביטוח פנסיוני מקיף במשק, היה על הנתבעת להפריש עבור התובע לרכיב "
                           "הפיצויים 6% משכרו" + self._fw_pension_start(ind) + ".")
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
            out.append(HOLIDAYS.get(ind, HOLIDAYS["general"]))
        # 8. travel
        if c.claimed("travel"):
            out.append(self._fw_travel(ind))
        # 9. lodging (construction)
        if c.claimed("meal_allowance") and ind == "construction":
            out.append(self._fw_meal(end))
        # 10. industry additions
        if c.claimed("seniority_bonus") and ind in SENIORITY_BONUS:
            t = SENIORITY_BONUS[ind]
            if ind == "cleaning" and c.first_day and end and (end - c.first_day).days < 5 * 365:
                t = t.replace(", ובסך 0.46 ₪ לכל שעת עבודה החל מהשנה השישית", "")
            out.append(t)
        if c.claimed("annual_grant") and ind in ("agriculture", "gardening"):
            out.append(ANNUAL_GRANT)
        if c.claimed("meal_money") and ind in ("agriculture", "gardening"):
            out.append(MEAL_MONEY)
        if c.claimed("family_allowance") and ind in FAMILY_ALLOWANCE:
            out.append(FAMILY_ALLOWANCE[ind])
        # 11. minimum wage
        if c.claimed("salary_completion"):
            out.append(self._fw_min_wage(ind, start, end))
        return [t for t in out if t]

    def _fw_severance_alternative(self) -> bool:
        sv = self.c.rr.get("severance") or {}
        return self.c.industry == "general" and sv.get("path") == "section_14_falls"

    def _fw_pension_start(self, ind: str) -> str:
        """From when the order's contributions are due (user, 21.12.2026; general order §6(ה),
        pension/SKILL.md §Waiting Period): a worker not insured in a pension fund when he
        started, from the end of six months of work; insured, or an industry order that insures
        from the first day, from his first day."""
        from app.utils.pension_eligibility import DAY_ONE_INDUSTRIES
        pin = ((self.c.inp.get("right_specific_inputs") or {}).get("pension") or {})
        if ind in DAY_ONE_INDUSTRIES or pin.get("insured_at_start") is True:
            return ", מיום עבודתו הראשון"
        return (", וזאת, בהיעדר ביטוח פנסיוני שבו היה מבוטח התובע עם תחילת עבודתו, החל מתום שישה חודשי "
                "עבודתו בנתבעת")

    def _fw_pension(self, ind: str, start: date | None, end: date | None) -> str:
        from app.modules.pension import PENSION_RATES
        if ind == "cleaning":
            t = ("על פי סעיף 9 לצו ההרחבה, היה על הנתבעת להפריש עבור התובע לתגמולים 7.5% משכרו מיום עבודתו "
                 "הראשון")
            adds = []
            if self.c.claimed("seniority_bonus"):
                adds.append("מתוספת הוותק")
            if self.c.claimed("recreation"):
                adds.append("מדמי ההבראה")
            if adds:
                t += ", לרבות " + " ו".join(adds)
            more = []
            if self.c.claimed("overtime"):
                more.append("7.5% מהתשלום בעד שעות נוספות ועבודה במנוחה")
            if self.c.claimed("travel"):
                more.append("5% מדמי הנסיעות")
            if more:
                t += ", וכן " + " ו-".join(more)
            return t + "."
        rates = PENSION_RATES.get(ind, PENSION_RATES["general"])
        if start and end:
            first = next(r for d0, r in reversed(rates) if d0 <= start)
            later = [(d0, r) for d0, r in rates if start < d0 <= end]
        else:
            first, later = rates[-1][1], []
        from app.export.claim_docx import fmt_date
        rate_txt = _pct(float(first))
        if later:
            rate_txt += "".join(f", ומיום {fmt_date(d0)} – {_pct(float(r))}" for d0, r in later)
        if ind == "construction":
            src = "צו ההרחבה בענף הבנייה"
        else:
            src = ("צו ההרחבה לביטוח פנסיוני מקיף במשק, כפי שתוקן בצו ההרחבה בדבר הגדלת "
                   "ההפרשות לביטוח פנסיוני במשק")
        start_txt = "" if ind == "construction" else self._fw_pension_start(ind)
        return f"על פי {src}, היה על הנתבעת להפריש עבור התובע לתגמולים {rate_txt} משכרו{start_txt}."

    def _fw_training_fund(self, ind: str) -> str:
        c = self.c
        if ind == "construction" and not c.inp.get("training_fund_tiers"):
            if c.inp.get("is_construction_foreman"):
                return ("על פי סעיף 35 לצו ההרחבה, מנהל עבודה מוסמך זכאי להפרשת מעסיק לקרן השתלמות בשיעור 7.5% "
                        "משכרו מיום עבודתו הראשון.")
            t = ("על פי סעיף 35 לצו ההרחבה, עובד שצבר 3 שנות ותק בענף זכאי להפרשת מעסיק לקרן השתלמות בשיעור 2.5% "
                 "משכרו")
            if self.training_6y_clause():
                t += ", ולאחר 6 שנות ותק בענף – בשיעור 5%"
            return t + "."
        if ind == "cleaning" and not c.inp.get("training_fund_tiers"):
            return ("על פי סעיף 10 לצו ההרחבה, זכאי היה התובע להפרשת מעסיק לקרן השתלמות בשיעור 7.5% משכרו ומדמי "
                    "ההבראה.")
        if ind in ("agriculture", "gardening") and not c.inp.get("training_fund_tiers"):
            return "על פי סעיף 38 לצו ההרחבה, זכאי היה התובע להפרשת מעסיק לקרן השתלמות בשיעור 1% משכרו."
        return "על פי הסכם העבודה בין הצדדים, [מקור הזכאות לקרן השתלמות]."

    def _fw_claimed_years(self, rid: str, key: str | None = None) -> list[int]:
        from app.export.claim_docx import d
        c = self.c
        ys = []
        for y in (c.rr.get(rid) or {}).get("years") or []:
            if not y.get("seniority_years"):
                continue
            if c.frac(d(y.get("year_start")) or d(y.get("year_end")), d(y.get("year_end"))) <= 0:
                continue
            if key and float(y.get(key) or y.get("entitled_days") or 0) <= 0:
                continue
            ys.append(int(y["seniority_years"]))
        return ys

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
        return "בשנים שלא התיישנו" if self.c.barred() else "במהלך תקופת עבודתו"

    def _fw_recreation(self, ind: str) -> str | None:
        from app.export.claim_docx import d, fmt_date
        from app.utils.static_data import get_static_data
        c = self.c
        years = [y for y in (c.rr.get("recreation") or {}).get("years") or []
                 if y.get("seniority_years") and float(y.get("base_days") or 0) > 0
                 and float(y.get("claimable_fraction") if y.get("claimable_fraction") is not None else 1) > 0
                 and c.frac(d(y.get("year_start")) or d(y.get("year_end")), d(y.get("year_end"))) > 0]
        if not years:
            return None
        rows = [(d(y["year_start"]), d(y["year_end"]),
                 f"בשנת העבודה שמיום {fmt_date(d(y['year_start']))} ועד ליום {fmt_date(d(y['year_end']))}",
                 int(y["seniority_years"]), float(y["base_days"])) for y in years]
        per = self._fw_per_year(rows, "ימי הבראה", lambda a, b: f"בשנות העבודה שמיום {fmt_date(a[0])} ועד ליום {fmt_date(b[1])}")
        if ind in RECREATION_SRC:
            lead = f"על פי {RECREATION_SRC[ind]}"
            if ind == "cleaning":
                return (f"{lead}, זכאי עובד לדמי הבראה מיום עבודתו הראשון, ללא תקופת המתנה, ומספר ימי ההבראה נקבע "
                        f"לפי ותקו. משכך, {self._fw_when()} היה התובע זכאי לימי הבראה כדלהלן: {per}.")
            if ind in ("agriculture", "gardening"):
                # order 2001 §32(ד) (user decision 17.12.2026)
                return (f"{lead}, בששת החודשים הראשונים לעבודתו (עובד זמני) זכאי עובד ל-3% משכרו הרגיל במקום "
                        "דמי הבראה, ומהחודש השביעי, כעובד קבוע, הוא זכאי לדמי הבראה ללא תקופת המתנה, ומספר ימי "
                        f"ההבראה נקבע לפי ותקו. משכך, {self._fw_when()} היה התובע זכאי לימי הבראה כדלהלן: {per}.")
            basis = " " + SENIORITY_BASIS[ind] if ind in SENIORITY_BASIS else " לפי הוותק"
            return (f"{lead}, מספר ימי ההבראה נקבע{basis}. משכך, {self._fw_when()} היה התובע זכאי לימי הבראה "
                    f"כדלהלן: {per}.")
        sd = get_static_data()
        start, end = self._fw_window()
        vals = _values_in([(r.effective_date, float(r.value)) for r in sd._recreation_day_value
                           if r.industry == "general"], start, end)
        return ("על פי צו ההרחבה בדבר השתתפות המעביד בהוצאות הבראה ונופש, עובד שהשלים שנת עבודה אצל מעסיקו "
                f"זכאי לדמי הבראה לפי ותקו. משכך, {self._fw_when()} היה התובע זכאי לימי הבראה כדלהלן: {per}."
                + (f" ערך יום הבראה בתקופת התביעה עמד על {vals}." if vals else ""))

    def _fw_vacation(self, ind: str) -> str | None:
        c = self.c
        from app.export.claim_docx import d
        vac = [y for y in (c.rr.get("vacation") or {}).get("years") or []
               if y.get("seniority_years") and float(y.get("weighted_base_days") or 0) > 0
               and float(y.get("claimable_fraction") if y.get("claimable_fraction") is not None else 1) > 0
               and c.frac(d(y.get("year_start")) or d(y.get("year_end")), d(y.get("year_end"))) > 0]
        if not vac:
            return None
        weeks = {s_.get("week_type") for y in vac for s_ in (y.get("week_type_segments") or [])}
        if weeks == {"six_day"}:
            who = "התובע עבד שישה ימים בשבוע, ו"
        elif weeks == {"five_day"}:
            who = "התובע עבד חמישה ימים בשבוע, ו"
        else:
            who = ""  # the week changed: each year's days already weigh both (vacation module)
        rows = [(d(y.get("year_start")), d(y.get("year_end")), f"בשנת {y['year']}", int(y["seniority_years"]),
                 float(y.get("weighted_base_days") or 0)) for y in vac]
        per = self._fw_per_year(rows, "ימי חופשה", lambda a, b: f"בשנים {a[0].year}–{b[0].year}")
        tail = f"{who}{self._fw_when()} היה {'' if who else 'התובע '}זכאי לימי חופשה כדלהלן: {per}."
        # Annual Leave Law §3(ב)-(ג) and §13 (user decision 17.12.2026)
        if any(y.get("partial_fraction") is not None and float(y["partial_fraction"]) < 1 for y in vac):
            tail += (" בשנה שבה עבד התובע פחות מ-200 ימים, או פחות מ-240 ימים כשלא הועסק כל השנה, זכאי הוא לחלק "
                     f"יחסי מימי החופשה, וחלק של יום אינו בא במניין (סעיף 3(ב)-(ג) ל{LAWS['vacation']}).")
        tail += f" פדיון החופשה מחושב לפי שכרו של התובע במועד סיום עבודתו (סעיף 13 ל{LAWS['vacation']})."
        if ind in VACATION_SRC:
            basis = " " + SENIORITY_BASIS[ind] if ind in SENIORITY_BASIS else " לפי הוותק"
            law = "" if ind in ("construction", "cleaning") else f", ובכל מקרה לא פחות מהקבוע ב{LAWS['vacation']}"
            return (f"על פי {VACATION_SRC[ind]}, מספר ימי החופשה נקבע{basis} ולפי מספר ימי העבודה בשבוע{law}. "
                    + tail)
        return (f"על פי סעיף 3(א) ל{LAWS['vacation']}, עובד זכאי לחופשה שנתית לפי ותקו אצל המעסיק ולפי מספר ימי "
                f"העבודה בשבוע. שנת העבודה לעניין זה היא שנת הלוח (סעיף 1 לחוק). " + tail)

    def _fw_travel(self, ind: str) -> str:
        from decimal import Decimal
        from app.export.claim_docx import money
        from app.utils.static_data import get_static_data
        c = self.c
        tr = c.rr.get("travel") or {}
        if ind in ("agriculture", "gardening"):
            return "על פי סעיף 39 לצו ההרחבה, זכאי התובע להחזר הוצאות נסיעה מלאות לפי תעריף התחבורה הציבורית."
        if ind in ("wood",):
            return ("על פי סעיף 16 לצו ההרחבה, זכאי התובע להחזר הוצאות נסיעה במחירי התחבורה הציבורית, עד ארבע "
                    "נסיעות ביום.")
        sd = get_static_data()
        rate_ind = "construction" if ind == "construction" else "general"
        try:
            base = float(sd.get_travel_rate(rate_ind, None, c.last_day))
        except Exception:  # noqa: BLE001 - no rate table: the order's text without the value
            base = 0.0
        t = ("על פי צו ההרחבה בדבר השתתפות מעסיק בהוצאות נסיעה לעבודה וממנה, זכאי התובע "
             "להחזר הוצאות נסיעה לכל יום עבודה" + (f", עד {money(base)} ₪ ליום" if base else ""))
        if ind == "construction" and tr.get("distance_tier") == "far":
            far = float(sd.get_travel_rate("construction", Decimal(40), c.last_day))
            t += (f", ועובד שמקום עבודתו מרוחק למעלה מ-40 ק\"מ ממקום מגוריו – עד {money(far)} ₪ ליום")
        if ind == "halls" and tr.get("split_days"):
            t += ", וביום עבודה מפוצל (שתי משמרות) – פעמיים (סעיף 60 לצו ההרחבה)"
        return t + "."

    def _fw_meal(self, end: date | None) -> str:
        from app.export.claim_docx import num
        from app.utils.static_data import get_static_data
        c = self.c
        rate = float(get_static_data().get_meal_allowance_rate(c.last_day, "construction")) if c.last_day else 0.0
        t = ("על פי סעיף 47 לצו ההרחבה, עובד שנדרש ללון מחוץ לביתו עקב דרישת המעסיק זכאי לארוחות או לתמורתן, "
             "לפי שיעורי קצובת הכלכלה שמעדכן ומפרסם הממונה על השכר והסכמי עבודה במשרד האוצר "
             "(פסקה 26.231 לתקשי\"ר)" + (f", ובמועד סיום העבודה בסך {num(rate)} ₪ ללילה" if rate else "") + ".")
        if end and end >= date(2025, 4, 1):
            t += " על פי סעיף 16 לצו ההרחבה משנת 2025, התשלום מותנה בהצגת קבלות ובדרישה בכתב בתוך 6 חודשים."
        return t

    def _fw_min_wage(self, ind: str, start: date | None, end: date | None) -> str:
        from app.utils.static_data import get_static_data
        t = "על פי " + LAWS["min_wage"] + ", לא יפחת שכרו של עובד משכר המינימום."
        vals = _values_in([(m.effective_date, float(m.hourly)) for m in get_static_data()._minimum_wage], start, end)
        if vals:
            t += f" שכר המינימום לשעה בתקופת התביעה עמד על {vals}."
        if ind == "construction":
            t += (" על פי סעיף 16 לצו ההרחבה, לא יפחת שכרו של עובד מהשכר התעריפי של דרגתו, והעובד מקודם בדרגה כל "
                  "3 שנות ותק בענף")
            if end and end >= date(2025, 4, 1):
                t += "; ומיום 01.04.2025 – לפי סעיפים 8–10 ו-16 לצו ההרחבה מ-2025"
            t += "."
        elif ind == "cleaning":
            t += (" על פי צו ההרחבה, בענף הניקיון לא יפחת השכר משכר המינימום הענפי, כשהוא גבוה משכר המינימום "
                  "הכללי.")
        return t
