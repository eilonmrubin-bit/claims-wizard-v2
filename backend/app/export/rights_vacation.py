"""The vacation sheet of the Excel appendix (vacation SKILL; layout rules in rights.py)."""

from ..modules.vacation_tables import VACATION_DAYS_TABLES, _lookup_table_days
from .claim_framework import youth_days_words
from .layout import (
    FMT_DATE, FMT_FRAC, FMT_INT, FMT_MONEY, FMT_NUM2, Col, Ctx, RightSheet, claim_formula, d, lim_col, order_name,
)
from .rule_sources import excel_note
from .rights_seniority import SeniorityTable, _claimed_seniority, seniority_note, seniority_tiers, year_share


def _other_quota(ctx: Ctx, v: dict) -> list[str]:
    """The days table shows the industry order's own quota: when a year was calculated by another
    one (the law's floor, construction at age 55), the sheet says so."""
    industry = ctx.inp.get("industry") or "general"
    if industry == "general":
        return []
    floor = older = False
    for y in v["years"]:
        if year_share(y) <= 0:
            continue
        parts = y.get("seniority_parts") or [y]
        for sg in y.get("week_type_segments") or []:
            shown = max(_lookup_table_days(industry, int(p["seniority_years"]), sg["week_type"]) for p in parts)
            if y.get("is_55_plus") or y.get("age_55_split"):
                older = older or max(int(p["seniority_years"]) for p in parts) >= 11
            elif not y.get("youth_days") and sg.get("base_days", shown) > shown:
                floor = True
    out = []
    if older:
        out.append("מתחילת השנה שבה מלאו לעובד 55 שנים, ובוותק של 11 שנים ומעלה, חושבו הימים לפי המכסה הקבועה בצו "
                   "לעובדים בני 55 ומעלה.")
    if floor:
        out.append("בשנה שבה המכסה שבצו (בטבלה משמאל) נמוכה מהמכסה שבחוק חופשה שנתית לפי הוותק אצל הנתבעת, "
                   "חושבו הימים לפי המכסה שבחוק.")
    return out


def sheet_vacation(wb, ctx: Ctx) -> RightSheet | None:
    v = ctx.s["rights_results"].get("vacation")
    if not v or not v.get("entitled") or not v.get("grand_total_value"):
        return None
    used = bool(v.get("deduct_used_days"))
    rs = RightSheet(wb, "חופשה", "פדיון חופשה", ctx)

    def cut(y: dict) -> bool:
        """A proportional share of the year's days: a part of a day is dropped (vacation SKILL, step 6)."""
        part = y.get("partial_fraction")
        return bool(y.get("is_partial")) and part is not None and float(part) < 1
    method = ["לכל שנה: ימי החופשה לשנה מלאה (בטבלה משמאל) × חלק השנה היחסי = ימי זכאות; "
              "ימי זכאות × השכר היומי במועד סיום העבודה.",
              "ימי החופשה לשנה מלאה נקבעים לפי הוותק וסוג שבוע העבודה (5/6 ימים). הוותק נספר לפי "
              "שנות לוח: שנת תחילת העבודה היא השנה הראשונה (סעיפים 1 ו-3(א) לחוק חופשה שנתית)."]
    young = [y for y in v["years"] if y.get("youth_days") and year_share(y) > 0]
    if young:
        method.append(f"עד שמלאו לתובע 18 שנים: 18 ימים קלנדריים לשנה מלאה לפחות, שהם {youth_days_words(young)} "
                      '(סעיף 27(א) לחוק עבודת הנוער, התשי"ג-1953).')
    if used:
        order = "מהשנה הישנה לחדשה, מתוך תקופת התביעה בלבד" if v.get("used_days_order") != "oldest_first" \
            else "מהשנה הישנה לחדשה, כולל שנים שהתיישנו"
        method.append(f"נוכו {v.get('used_days_input', 0):g} ימי חופשה שנוצלו ({order}).")
    note = seniority_note(ctx, _claimed_seniority(ctx, v["years"], "vacation"), v.get("seniority_basis"), "vacation")
    if note:
        method.append(note)
    if any(cut(y) for y in v["years"]):
        method.append("בשנה שבה ימי העבודה אינם מזכים במלוא החופשה, חלק של יום אינו בא במניין, ולכן ימי הזכאות של "
                      "השנה הם ימים שלמים (סעיף 3(ב)-(ג) לחוק חופשה שנתית).")
        if any(cut(y) and float(y.get("five_day_share") or 0) > 0 for y in v["years"]):
            method.append(excel_note("vacation", "five_day"))
    method += _other_quota(ctx, v)
    # the general rule's section is already in the seniority line above
    rs.header(method, ctx.lim_line("vacation"),
              stated=("days",) if (ctx.inp.get("industry") or "general") == "general" else ())
    # No column stays empty (user, 12.12.2026): the used-days columns only when some used days
    # fall on the claim period
    used = used and any(abs(y["entitled_days"] * (y.get("claimable_fraction") or 0.0) - y["claimable_days"]) > 1e-12
                        for y in v["years"])
    cols = [Col("year", "שנה", 8), Col("from", "מיום", 13, FMT_DATE), Col("to", "עד יום", 13, FMT_DATE),
            Col("sen", "ותק ענפי" if v.get("seniority_basis") == "industry" else "שנת ותק", 7, FMT_INT),
            Col("part", "חלק שנה יחסי", 11, FMT_FRAC)]
    # a year only partly in the claim period (a freeze): its whole days are counted first
    in_claim = any(0 < year_share(y) < 1 for y in v["years"])
    if in_claim:
        cols.append(Col("inside", "חלק השנה בתקופת התביעה", 11, FMT_FRAC))
    cols += [
            Col("days", "ימי זכאות", 10, FMT_NUM2, total=True),
            Col("daily", "שכר יומי (₪)", 12, FMT_MONEY)]
    if used:
        # only the claim period (user, 11.12.2026): days of the claim period, the used days
        # charged to it, the rest
        cols += [Col("usedc", "ימים שנוצלו", 10, FMT_NUM2, total=True),
                 Col("cdays", "ימים לתביעה", 10, FMT_NUM2, total=True),
                 Col("claim", "שווי (₪)", 14, FMT_MONEY, total=True)]
    else:
        cols += [Col("amount", "שווי (₪)", 13, FMT_MONEY, total=True)] + lim_col("vacation")
    rs.table(cols)

    # Days by seniority: a table left of the main one, only the rows of the worker's seniority in
    # the claim period and only his week types (user, 11.12.2026); each row's days refer to its cells
    single = (ctx.inp.get("industry") or "general") in ("agriculture", "gardening", "wood", "wood_large", "metal_large")
    kinds = {sg.get("week_type") for y in v["years"] for sg in (y.get("week_type_segments") or [])}
    five = not single and ("five_day" in kinds or not kinds)
    six = single or "six_day" in kinds
    wcols = (["five_day"] if five else []) + (["six_day"] if six else [])
    yrs = _claimed_seniority(ctx, v["years"], "vacation") + [
        int(p["seniority_years"]) for y in v["years"] for p in (y.get("seniority_parts") or [])
        if year_share(y) > 0]
    st = None
    if yrs:
        table = VACATION_DAYS_TABLES.get(ctx.inp.get("industry") or "general", VACATION_DAYS_TABLES["general"])
        heads = ("ותק ענפי (שנים)" if v.get("seniority_basis") == "industry" else "ותק (שנים)",) + tuple("ימים בשנה" if single else ("שבוע 5 ימים" if w == "five_day" else "שבוע 6 ימים")
                                       for w in wcols)
        ind_v = ctx.inp.get("industry") or "general"
        src = "חוק חופשה שנתית" if ind_v == "general" or ind_v not in VACATION_DAYS_TABLES else order_name(ind_v)
        st = SeniorityTable(rs, f"ימי חופשה לשנה מלאה לפי ותק – {src}", heads, seniority_tiers(
            [(a, b) + tuple(d5 if w == "five_day" else d6 for w in wcols) for a, b, d6, d5 in table],
            min(yrs), max(yrs)))

    def base_expr(y: dict, seniority: int, expected: float) -> str:
        """Days for a full year as a formula over the table's cells (week types weighted); the
        number itself when the app's days are not the table's (e.g. the statutory floor)."""
        terms = []
        for sg in y.get("week_type_segments") or []:
            kind = "six_day" if single else sg.get("week_type")
            cell = None
            if st and kind in wcols:
                col = wcols.index(kind)
                for (a, b, *days), refs in zip(st.tiers, st.refs):
                    if a <= seniority <= b:
                        cell = (refs[col], float(days[col]))
            if cell is None:
                return repr(float(expected))
            terms.append((float(sg.get("weight") or 0), *cell))
        if not terms or abs(sum(w * val for w, _, val in terms) - float(expected)) > 1e-9:
            return repr(float(expected))
        if len(terms) == 1 and abs(terms[0][0] - 1) < 1e-12:
            return terms[0][1]
        return "(" + "+".join(f"{w!r}*{ref}" for w, ref, _ in terms) + ")"

    full = claim = 0.0
    for y in v["years"]:
        part = y["partial_fraction"] if y.get("is_partial") and y.get("partial_fraction") is not None else 1.0
        fr = y.get("claimable_fraction")
        fr = 0.0 if fr is None else fr
        parts = y.get("seniority_parts") or [{
            "part_start": y["year_start"], "part_end": y["year_end"], "seniority_years": y.get("seniority_years"),
            "fraction": part, "weighted_base_days": y["weighted_base_days"]}]
        # One row per number of days: neighbouring parts with the same days are one row ("1–2")
        rows_ = []
        for p in parts:
            if rows_ and abs(float(rows_[-1]["weighted_base_days"]) - float(p["weighted_base_days"])) < 1e-9:
                rows_[-1] = {**rows_[-1], "part_end": p["part_end"], "sen_to": p["seniority_years"],
                             "fraction": rows_[-1]["fraction"] + p["fraction"]}
            else:
                rows_.append(dict(p))
        first_row = rs.row
        bases = [base_expr(y, int(p["seniority_years"] or 0), p["weighted_base_days"]) for p in rows_]
        for i, p in enumerate(rows_):
            last = i == len(rows_) - 1
            sen = p.get("seniority_years")
            if p.get("sen_to") and p["sen_to"] != sen:
                sen = f"{sen}–{p['sen_to']}"

            def days(r, L, b=bases[i], bases=bases, last=last, y=y, first=first_row):
                """The year's days, whole when it is a proportional share: rounded once for the whole
                year, so the last row of a split year completes the year's whole days."""
                f = f"{b}*{L['part']}{r}"
                inside = f"*{L['inside']}{r}" if in_claim else ""
                if not (cut(y) and last):
                    return f"={f}{inside}"
                above = [f"{bk}*{L['part']}{k}" for k, bk in enumerate(bases[:-1], start=first)]
                whole = f"ROUNDDOWN(ROUND({'+'.join(above + [f])},8),0)"
                return f"=({'-'.join([whole] + above)}){inside}" if above else f"={whole}{inside}"
            row = {"year": y["year"], "from": d(p["part_start"]), "to": d(p["part_end"]),
                   "sen": sen, "part": p["fraction"], "inside": fr, "days": days,
                   "daily": y["avg_daily_salary"], "frac": 1.0}
            if used:
                # the used days charged to the claim period, on the year's last row
                used_c = y["entitled_days"] * fr - y["claimable_days"]
                row["usedc"] = used_c if last and abs(used_c) > 1e-12 else None
                row["cdays"] = lambda r, L: f"={L['days']}{r}-{L['usedc']}{r}"
                row["claim"] = lambda r, L: f"={L['cdays']}{r}*{L['daily']}{r}"
            else:
                row["amount"] = lambda r, L: f"={L['days']}{r}*{L['daily']}{r}"
                row["claim"] = claim_formula("amount")
            rs.add(row, shade=fr == 0)
        full += y["net_value"]
        claim += y["claimable_value"]
    rs.totals("year")
    rs.result = rs.summary_block(rs.tcell("claim"), rs.tcell("claim"), ctx.deduction("vacation"))
    rs.check = ("vacation", full, claim)
    rs.finish(landscape=True)
    return rs
