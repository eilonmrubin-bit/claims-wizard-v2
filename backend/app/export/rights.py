"""One sheet builder per right. Each returns a RightSheet (or None when the right has no amount)."""

import math
from functools import partial

from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter

from . import claim_layer8 as L8, section_14
from .claim_periods import REST_NAME as REST_DAY_NAME
from .layout import (
    OT_CLAIM_PARAM, OT_GLOBAL_LINE, OT_YOUTH_LINE, is_youth_shift, ot_column_label, ot_full_hour,
    INDUSTRY, A_NUM, A_RIGHT, F_BODY, FMT_DATE, FMT_INT, FMT_MONEY, FMT_MONTH, FMT_NUM2, FMT_FRAC, FMT_PCT, FMT_PCT0,
    WEEKDAY_HE, Col, Ctx, RightSheet, _monthly_grouped_sheet, claim_formula, d, fmt_d, lim_col,
    month_bounds, order_name, shift_month,
)
from .wage_supplements import supplement_lines
from .overtime_orders import regular_day, regular_day_source, rest_lines
from .ot_method_notes import overtime_method_notes
from .rights_ceiling import ceiling_method, insured_wage
from .rights_severance import determining_wage_lines
from .rights_seniority import (
    SeniorityTable, _claimed_seniority, seniority_note, seniority_tiers, year_share,
)
from .rights_vacation import sheet_vacation
from ..modules.holidays import get_industry_rules
from ..modules.overtime.day_names import WEEKLY_REST_NAMES
from ..utils.static_data import get_static_data

_WEEKLY = set(WEEKLY_REST_NAMES.values())
NOTES_WIDTH = 44  # the holidays column of the overtime sheet


def _holiday_notes(sh: dict) -> list[str]:
    """One line per holiday / holiday eve the shift touched: '08.10 – ערב יום כיפור: סף 7 שעות',
    '21.10 – שמחת תורה: תעריף מנוחה'. Weekly rest days are not listed."""
    day = f"{sh['assigned_day'][8:10]}.{sh['assigned_day'][5:7]}"
    out = []
    rest = sh.get("rest_name") or ""
    if rest and rest not in _WEEKLY:
        out.append(f"{day} – {rest}: תעריף מנוחה")
    eve = sh.get("eve_name") or ""
    if eve and eve.removeprefix("ערב ") not in _WEEKLY:
        out.append(f"{day} – {eve}: סף {float(sh['threshold']):g} שעות")
    return out


def sheet_overtime(wb, ctx: Ctx) -> RightSheet | None:
    shifts = ctx.s.get("shifts") or []
    groups: dict[tuple, dict] = {}
    combos: set[tuple] = set()
    for sh in shifts:
        # Month of the day the shift is assigned to (majority of its hours), as in the
        # pipeline's monthly breakdown, so a night shift crossing a month end matches
        ym = shift_month(sh)
        # a month wholly time-barred is not shown, so it adds no column (user, 12.12.2026)
        shown = ctx.keep_expired or ctx.frac(*month_bounds(ym)) > 0
        seen = set()
        for pb in sh.get("pricing_breakdown") or []:
            if not pb["claim_multiplier"]:
                continue
            combo = (bool(pb["in_rest"]), pb["rate_multiplier"], pb["claim_multiplier"])
            if shown:
                combos.add(combo)
            g = groups.setdefault((ym, pb["hourly_wage"]), {"hours": {}, "shifts": 0, "amount": 0.0, "notes": []})
            g["hours"][combo] = g["hours"].get(combo, 0.0) + pb["hours"]
            g["amount"] += pb["claim_amount"]
            if pb["hourly_wage"] not in seen:
                g["shifts"] += 1
                seen.add(pb["hourly_wage"])
                for note in _holiday_notes(sh):
                    if note not in g["notes"]:
                        g["notes"].append(note)
    if not groups or not combos:
        return None
    combos_sorted = sorted(combos, key=lambda c: (c[0], c[1], c[2]))
    any_full = any(ot_full_hour(rate, claim) for _, rate, claim in combos_sorted)
    rs = RightSheet(wb, "שעות נוספות", "שעות נוספות", ctx)
    shown = [sh for sh in shifts if ctx.keep_expired or ctx.frac(*month_bounds(shift_month(sh))) > 0]
    young = any(is_youth_shift(sh) for sh in shown)
    youth_only = young and all(is_youth_shift(sh) for sh in shown)  # the adult thresholds never applied
    industry = ctx.inp.get("industry")
    rs.header([
        # a detailed explanation that cites the base table (user, 21.12.2026)
        "לכל חודש: מספר השעות בכל קטגוריית שעות נוספות × השכר השעתי × השיעור הנתבע.",
        'בסיס החישוב: השעות שביצע התובע בכל חודש, כמפורט בגיליון "ממוצע שעות חודשי" (עמודת "שעות נוספות"). '
        'הטבלה שלהלן מפרטת את אותן שעות נוספות לפי שיעור התוספת, ולצדן השכר השעתי שחל באותו חודש '
        '(גיליון "תחשיב שכר").',
        *([] if youth_only else [
            "חלוקת השעות: כל משמרת נבדקת בנפרד. השעות שמעבר ליום העבודה הרגיל ("
            f"{regular_day(industry)}, {6 if industry == 'halls' else 7} שעות במשמרת לילה ו-7 "
            "שעות בערב מנוחה או ערב חג) הן שעות נוספות: השעתיים "
            "הראשונות בשיעור 125% והשעות שאחריהן בשיעור 150%. שעות רגילות שמעבר ל-42 שעות בשבוע נוספות "
            "לשעות הנוספות לפי סדר ביצוען.", *regular_day_source(industry)]),
        *rest_lines(industry, shown), *supplement_lines(ctx, "overtime"),
        'השיעור הנתבע (שורת "שיעור נתבע" שמעל הטבלה): כששכר הבסיס שולם, נתבע ההפרש בלבד (25%, 50%, 75%, '
        "100%); כששכר הבסיס לא שולם, נתבע השיעור המלא.",
        "סכום כל חודש = השכר השעתי × (השעות בכל עמודה × השיעור הנתבע שלה), וסך הטבלה הוא הסכום הנתבע "
        "בכתב התביעה בעילת השעות הנוספות.",
        # the shift-by-shift detail is the file's last sheet (user, 21.12.2026)
        'הפירוט היומי, משמרת אחר משמרת (שעות כניסה ויציאה, הסף היומי והשעות בכל שיעור), מופיע בגיליון '
        '"פירוט שעות נוספות יומי" שבסוף הקובץ.',
        *(["ימי חג וערבי חג שעבד בהם מפורטים בעמודה האחרונה: בערב חג הסף היומי הוא 7 שעות, ועבודה בחג "
           "מתומחרת כעבודה ביום המנוחה."]
          if any(g["notes"] for g in groups.values()) else []),
        *([OT_YOUTH_LINE + (" השעתיים הנוספות הראשונות בשיעור 125% והשעות שאחריהן בשיעור 150%." if youth_only else "")]
          if young else []),
        *([OT_GLOBAL_LINE] if any_full else []),
        *overtime_method_notes(ctx.inp, [sh for sh in shifts if ctx.keep_expired
                                         or ctx.frac(*month_bounds(shift_month(sh))) > 0],
                                ctx.s.get("weeks") or []),
    ], ctx.lim_line("general"))
    cols = [Col("month", "חודש", 14, FMT_MONTH, param=OT_CLAIM_PARAM),
            Col("wage", "שכר שעתי (₪)", 11, FMT_MONEY)]
    hkeys = []
    for i, (in_rest, rate, claim) in enumerate(combos_sorted):
        k = f"h{i}"
        hkeys.append((k, (in_rest, rate, claim)))
        label = ot_column_label(in_rest, rate, claim, any_full)
        cols.append(Col(k, label, 12, FMT_NUM2, total=True, param=claim, param_fmt=FMT_PCT0))
    cols.append(Col("amount", "סכום (₪)", 14, FMT_MONEY, total=True))
    cols += lim_col("general")
    # The holidays and holiday eves worked each month (user, 12.12.2026: important; one per line,
    # the row sized to its lines so nothing is hidden)
    has_notes = any(g["notes"] for g in groups.values())
    if has_notes:
        cols.append(Col("notes", "חגים וערבי חג שעבד בהם", NOTES_WIDTH))
    rs.table(cols)

    def amount_f(r, L):
        parts = "+".join(f"{L[k]}{r}*{rs.P(k)}" for k, _ in hkeys)
        return f"={L['wage']}{r}*({parts})"

    check_full = 0.0
    check_claim = 0.0
    for (ym, wage), g in sorted(groups.items()):
        s, e = month_bounds(ym)
        fr = ctx.frac(s, e)
        row = {"month": s, "wage": wage, "amount": amount_f,
               "frac": fr, "claim": claim_formula("amount")}
        for k, combo in hkeys:
            row[k] = g["hours"].get(combo, 0) or None
        if has_notes and g["notes"]:
            row["notes"] = "\n".join(g["notes"])
        rs.add(row, shade=fr == 0)
        if has_notes and g["notes"] and rs.last_data == rs.row - 1:
            lines = sum(max(1, math.ceil(len(n) * 1.15 / NOTES_WIDTH)) for n in g["notes"])
            rs.ws.row_dimensions[rs.last_data].height = max(18.5, 13 * lines + 8)
            rs.ws.cell(rs.last_data, len(cols)).alignment = Alignment(
                horizontal="right", vertical="center", wrap_text=True, readingOrder=2, indent=1)
        check_full += g["amount"]
        check_claim += g["amount"] * fr
    rs.totals("month")
    res = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction("overtime"))
    rs.result = res
    rs.check = ("overtime", check_full, check_claim)
    rs.finish()
    return rs


def sheet_holidays(wb, ctx: Ctx) -> RightSheet | None:
    h = ctx.s["rights_results"].get("holidays")
    if not h or not h.get("grand_total_claim"):
        return None
    rs = RightSheet(wb, "דמי חגים", "דמי חגים", ctx)
    elig = d(h.get("seniority_eligibility_date"))
    paid_rest = get_industry_rules(ctx.inp.get("industry") or "general").pay_on_rest_day
    rest = f"חג שחל ביום המנוחה השבועי ({REST_DAY_NAME.get(ctx.inp.get('rest_day') or 'saturday', 'שבת')})"
    method = ["לכל חג שבגינו קמה זכאות: שווי יום עבודה (השכר היומי בחודש החג).",
              f"{rest} נכלל, כקבוע בצו ההרחבה." if paid_rest else f"{rest} אינו נכלל."]
    if not paid_rest and any(x.get("entitled") and x.get("is_rest_day") for y in h["per_year"] for x in y["holidays"]):
        method.append("בשבוע של שבעה ימי עבודה נכלל גם חג שחל ביום המנוחה.")
    # The qualifying period only when it ends inside the claim period: nothing time-barred is
    # shown (user, 12.12.2026)
    win = ctx.win_start("general")
    if elig and (win is None or elig > win):
        since = f"אינו נכלל. תחילת הזכאות: {fmt_d(elig)}."
        method[1] = (f"{method[1]} חג שחל לפני השלמת תקופת הזכאות {since}" if paid_rest else
                     method[1].removesuffix(" אינו נכלל.") + f", או לפני השלמת תקופת הזכאות, {since}")
    for t in (ctx.s.get("input") or {}).get("salary_tiers") or []:
        if t.get("type") == "monthly" and t.get("absence_deduction") and t.get("absence_divisor_days"):
            n = float(t["absence_divisor_days"])
            method.append(f"שכר חודשי שקוצץ על כל יום היעדרות ({fmt_d(d(t.get('start')))}–{fmt_d(d(t.get('end')))}): "
                          f"שווי יום = השכר החודשי ÷ {n:g} ימים.")
    temp = [(y, t) for y in h["per_year"] for t in y.get("temp_pay_months") or []]
    if temp:
        rate = float(temp[0][1]["rate"])
        method.append(f"עובד זמני (ששת החודשים הראשונים): {rate * 100:g}% מהשכר החודשי הרגיל לכל חודש, "
                      "במקום דמי חגים. בעמודת השווי מופיע השכר החודשי.")
    rs.header(method, ctx.lim_line("general", "holidays"))
    # The weekday column only when holidays are listed (a temporary worker's months have none)
    win0 = ctx.win_start("general")
    dow_col = [Col("dow", "יום", 9)] if any(
        hd.get("entitled") and hd.get("claim_amount")
        and (ctx.keep_expired or win0 is None or win0 <= d(hd["gregorian_date"]) <= ctx.filing)
        for y in h["per_year"] for hd in y.get("holidays") or []) else []
    # The date column only when a dated row is shown (only election days = no dates)
    date_col = [Col("date", "תאריך", 13, FMT_DATE)] if dow_col or any(
        ctx.keep_expired or ctx.frac(*month_bounds(t["month"])) > 0
        for y in h["per_year"] for t in y.get("temp_pay_months") or []) else []
    rs.table([Col("year", "שנה", 8), Col("name", "חג", 18), *date_col,
              *dow_col, Col("value", "שווי יום / שכר (₪)", 12, FMT_MONEY),
              Col("amount", "סכום (₪)", 13, FMT_MONEY, total=True)] + lim_col("general"))
    full = 0.0
    claim = 0.0
    ws_start = ctx.win_start("general")
    lim_claim = ctx.per_right_lim.get("holidays", {}).get("claimable_amount")
    pending_election = []
    for y in h["per_year"]:
        # Temporary worker's monthly pay instead of holidays (agriculture / gardening, holidays SKILL):
        # monthly, a month cut by the limitation is split like pension
        for t in y.get("temp_pay_months") or []:
            s, e = month_bounds(t["month"])
            fr = ctx.frac(s, e)
            rs.add({"year": y["year"], "name": f"עובד זמני – {float(t['rate']) * 100:g}% מהשכר",
                    "date": f"{s.month:02d}.{s.year}", "dow": "", "value": t["monthly_wage"],
                    "amount": (lambda q: lambda r, L: f"={L['value']}{r}*{q!r}")(float(t["rate"])),
                    "frac": fr, "claim": claim_formula("amount")}, shade=fr == 0)
            full += t["amount"]
            claim += t["amount"] * fr
        for hd in y["holidays"]:
            if not hd.get("entitled") or not hd.get("claim_amount"):
                continue
            gd = d(hd["gregorian_date"])
            fr = 1.0 if ws_start <= gd <= ctx.filing else 0.0
            rs.add({"year": y["year"], "name": hd["name"], "date": gd,
                    "dow": WEEKDAY_HE.get(hd["day_of_week"], hd["day_of_week"]),
                    "value": hd["day_value"], "amount": lambda r, L: f"={L['value']}{r}",
                    "frac": fr, "claim": claim_formula("amount")}, shade=fr == 0)
            full += hd["claim_amount"]
            claim += hd["claim_amount"] * fr
        if y.get("election_day_entitled") and y.get("election_day_value"):
            # A year wholly before the claim period is time-barred: not shown, nothing claimed
            barred = ws_start is not None and y["year"] < ws_start.year
            if not barred:
                pending_election.append((rs.row, y))
            rs.add({"year": y["year"], "name": "יום בחירה", "date": None, "dow": "",
                    "value": y["election_day_value"], "amount": lambda r, L: f"={L['value']}{r}",
                    "frac": 0.0 if barred else 1.0, "claim": claim_formula("amount")}, shade=barred)
            full += y["election_day_value"]
            claim += 0.0 if barred else y["election_day_value"]
    # election day in a year split by limitation: the app values it from claimable months only
    if lim_claim is not None and pending_election and abs(claim - lim_claim) > 1e-6:
        diff = claim - lim_claim
        r, y = pending_election[0]
        fr = (y["election_day_value"] - diff) / y["election_day_value"]
        rs.set_frac(r, fr)
        claim -= diff
    rs.totals("name")
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction("holidays"))
    rs.check = ("holidays", full, claim)
    rs.finish()
    return rs


def sheet_recreation(wb, ctx: Ctx) -> RightSheet | None:
    rc = ctx.s["rights_results"].get("recreation")
    if not rc or not rc.get("entitled") or not rc.get("grand_total_value"):
        return None
    rs = RightSheet(wb, "הבראה", "דמי הבראה", ctx)
    rec_note = seniority_note(ctx, _claimed_seniority(ctx, rc["years"], "general"), rc.get("seniority_basis"), "general")
    temp = rc.get("temp_pay_months") or []
    method = [
        "לכל שנת עבודה: ימי הבראה לפי הוותק × החלק היחסי של השנה × היקף המשרה הממוצע × ערך יום הבראה.",
        "כאשר ערך יום ההבראה השתנה במהלך השנה, השנה מחולקת לשורות, וכל שורה מציגה את חלקה בשנה בהתאם לשינוי הערך היומי.",
    ] if rc["years"] else []
    if temp:
        rate = float(temp[0]["rate"])
        method.append(f"עובד זמני (ששת החודשים הראשונים): {rate * 100:g}% מהשכר החודשי הרגיל לכל חודש, במקום "
                      "דמי הבראה; מהחודש השביעי עובד קבוע, ללא שנת המתנה (שנת העבודה הראשונה בחלק היחסי)."
                      + (" לאחר הפסקה של יותר משישה חודשים הם נספרים מחדש." if len(rc["temp_periods"]) > 1 else ""))
    if rc.get("near_year_presumption"):
        who, me = ("התובעת פוטרה", "פוטרה כדי למנוע ממנה") if ctx.female else ("התובע פוטר", "פוטר כדי למנוע ממנו")
        method.append(f"{who} לאחר 11 חודשי עבודה ומעלה: חזקה כי {me} את זכויות השנה, "
                      "ולכן לא הוחלה שנת ההמתנה.")
    rs.header(method + ([rec_note] if rec_note else []), ctx.lim_line("general", "recreation"))
    if not rc["years"]:
        return _recreation_temp_only(rs, ctx, rc, temp)
    # "שנת ותק" only when it differs from the work year (industry seniority, a reset)
    sen_label = "ותק ענפי" if rc.get("seniority_basis") == "industry" else "שנת ותק"
    sen_cols = [Col("sen", sen_label, 7, FMT_INT)] if any(
        y.get("seniority_years") != y.get("year_number") for y in rc["years"]) else []
    # The work year is the seniority year unless they differ (industry seniority, a reset);
    # then both columns are shown (user, 12.12.2026: "שנת ותק" is clearer)
    rs.table([Col("yn", "שנת עבודה" if sen_cols else "שנת ותק", 8, FMT_INT), Col("from", "מיום", 13, FMT_DATE),
              Col("to", "עד יום", 13, FMT_DATE)] + sen_cols + [
              Col("part", "חלק שנה יחסי", 11, FMT_FRAC), Col("scope", "היקף משרה ממוצע", 10, FMT_PCT),
              Col("days", "ימי הבראה", 10, FMT_NUM2, total=True),
              Col("value", "ערך יום (₪)", 10, FMT_MONEY),
              Col("amount", "סכום (₪)", 13, FMT_MONEY, total=True)] + lim_col("general"))
    # Days by seniority: a table left of the main one, only the rows of the worker's seniority
    # in the claim period (user, 11.12.2026); each row's days refer to its cell
    yrs = _claimed_seniority(ctx, rc["years"], "general")
    st = None
    if yrs:
        table = get_static_data()._recreation_days
        industry = ctx.inp.get("industry") or "general"
        ind = industry if any(r.industry == industry for r in table) else "general"
        st = SeniorityTable(rs, f"ימי הבראה לפי ותק – {order_name(ind)}",
                            ("ותק ענפי (שנים)" if rc.get("seniority_basis") == "industry" else "ותק (שנים)",
                             "ימים בשנה"), seniority_tiers(
            [(r.min_years, r.max_years, r.days_per_year) for r in table if r.industry == ind], min(yrs), max(yrs)))
    full = claim = 0.0
    for t in temp:
        ms, me = month_bounds(t["month"])
        fr = ctx.frac(ms, me)
        rs.add({"yn": None, "from": ms, "to": me, "sen": None, "part": None, "scope": None, "days": None,
                "value": t["monthly_wage"],
                "amount": (lambda q: lambda r, L: f"={L['value']}{r}*{q!r}")(float(t["rate"])),
                "frac": fr, "claim": claim_formula("amount")}, shade=fr == 0)
        full += t["amount"]
        claim += t["amount"] * fr
    for y in rc["years"]:
        fr = year_share(y)
        part = y["partial_fraction"] if y.get("is_partial") and y.get("partial_fraction") is not None else 1.0
        base = (st and st.ref(int(y.get("seniority_years") or 0), 0, y["base_days"])) or repr(float(y["base_days"]))
        for sg in y["segments"]:
            rs.add({"yn": y["year_number"], "from": d(sg["segment_start"]), "to": d(sg["segment_end"]),
                    "sen": y.get("seniority_years"),
                    # a year split by a change in the day value: each row is its own share of the year
                    # only the claim period: the share of the year inside it (user, 11.12.2026)
                    "part": part * sg["weight"] * fr, "scope": y["avg_scope"],
                    "days": lambda r, L, b=base: f"={b}*{L['part']}{r}*{L['scope']}{r}",
                    "value": sg["day_value"], "amount": lambda r, L: f"={L['days']}{r}*{L['value']}{r}",
                    "frac": 1.0, "claim": claim_formula("amount")}, shade=fr == 0)
        full += y["entitled_value"]
        claim += y["entitled_value"] * fr
    rs.totals("yn")
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction("recreation"))
    rs.check = ("recreation", full, claim)
    rs.finish(landscape=True)
    return rs


def _recreation_temp_only(rs: RightSheet, ctx: Ctx, rc: dict, temp: list) -> RightSheet:
    """Agriculture/gardening worker of up to 6 months: only the temporary worker's share."""
    rs.table([Col("from", "מחודש", 13, FMT_DATE), Col("value", "שכר חודשי (₪)", 12, FMT_MONEY),
              Col("amount", "סכום (₪)", 13, FMT_MONEY, total=True)] + lim_col("general"))
    full = claim = 0.0
    for t in temp:
        ms, me = month_bounds(t["month"])
        fr = ctx.frac(ms, me)
        rs.add({"from": ms, "value": t["monthly_wage"],
                "amount": (lambda q: lambda r, L: f"={L['value']}{r}*{q!r}")(float(t["rate"])),
                "frac": fr, "claim": claim_formula("amount")}, shade=fr == 0)
        full += t["amount"]
        claim += t["amount"] * fr
    rs.totals("from")
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction("recreation"))
    rs.check = ("recreation", full, claim)
    rs.finish(landscape=True)
    return rs


ELIGIBLE_COL = Col("elig", "החלק המזכה בחודש", 9, FMT_PCT)


def month_factor(amount, *factors) -> float:
    """What the calculation multiplied a month's other factors by, read back from its stored amount
    (the share of the month after the waiting period; the 6% of the first months)."""
    base = math.prod(float(f) for f in factors)
    return round(float(amount) / base, 10) if base > 0 else 0.0


def eligible_from_lines(right: dict, column: bool) -> list[str]:
    """From which day the order's contributions are due (pension SKILL, §Waiting Period and §Age),
    and what the month of that day holds when the sheet shows its share."""
    days = [x for x in (d(right.get("waiting_end")), d(right.get("age_from"))) if x]
    out = [f"ההפרשות מחושבות מיום {fmt_d(max(days))}, שבו החלה חובת ההפרשה לפי הצו."] if days else []
    if column:
        out.append("בחודש שבו החלה חובת ההפרשה נכלל רק החלק שמאותו יום ואילך (העמודה \"החלק המזכה בחודש\").")
    return out


def sheet_pension(wb, ctx: Ctx) -> RightSheet | None:
    p = ctx.s["rights_results"].get("pension")
    if not p or not p.get("entitled") or not p.get("grand_total_value"):
        return None
    # Cleaning order §9(b): contributions also on recreation, OT / rest-day pay and travel
    adds = ("recreation_addition", "ot_addition", "travel_addition", "seniority_bonus_addition")
    has_adds = any(float(it.get(k) or 0) > 0 for it in p["months"] for k in adds)
    method = ["לכל חודש: שכר חודשי × היקף המשרה × שיעור הפרשת המעסיק. חודשים רצופים זהים מוצגים בשורה אחת.",
              "בחודש חלקי היקף המשרה משקף את ימי ההעסקה בחודש."]

    insured = partial(insured_wage, "salary_monthly")

    def eligible(it) -> float:
        """0 in the waiting period or before the order's age, a part in the month it ends."""
        return float(it["eligible_fraction"]) if it.get("eligible_fraction") is not None else 1.0

    def rate_of(it) -> float:
        """The month's rate: 6% in the first months where the industry order says so, weighted by
        days in the month they end (pension SKILL: first_months_share)."""
        if not float(it.get("first_months_share") or 0):
            return float(it["pension_rate"])
        return month_factor(it["base_value"], *insured(it), eligible(it))

    # The exact employer rate in the claim period, next to its source (user, 12.12.2026)
    segs: list[list] = []
    for it in sorted(p["months"], key=lambda x: tuple(x["month"])):
        s0, e0 = month_bounds(it["month"])
        if ctx.frac(s0, e0) <= 0 or eligible(it) <= 0:
            continue
        low = float(it.get("first_months_share") or 0)
        # the month in which the first months end has both rates
        rates = ([rate_of(it)] if low >= 1 else [segs[-1][0] if segs else None, float(it["pension_rate"])]
                 if low else [float(it["pension_rate"])])
        for rate in rates:
            if rate is None:
                continue
            if segs and abs(segs[-1][0] - rate) < 1e-9:
                segs[-1][2] = s0
            else:
                segs.append([rate, s0, s0])
    if segs:
        if len(segs) == 1:
            method.append(f"שיעור הפרשת המעסיק לתגמולים: {segs[0][0] * 100:g}%.")
        else:
            parts = [f"{r * 100:g}% מ-{a.strftime('%m.%Y')} עד {b.strftime('%m.%Y')}" for r, a, b in segs]
            method.append("שיעור הפרשת המעסיק לתגמולים: " + ", ".join(parts) + ".")
    value_cols = [Col("salary", "שכר חודשי (₪)", 12, FMT_MONEY), Col("scope", "היקף משרה", 10, FMT_PCT),
                  Col("rate", "שיעור הפרשה", 9, FMT_PCT)]
    claimed = [it for it in p["months"] if ctx.keep_expired or ctx.frac(*month_bounds(it["month"])) > 0]
    show_elig = any(0 < eligible(it) < 1 for it in claimed)
    if show_elig:
        value_cols.append(ELIGIBLE_COL)
    if any(eligible(it) < 1 for it in claimed):
        method += eligible_from_lines(p, show_elig)
    method.extend(supplement_lines(ctx, "pension"))
    if has_adds:
        method.append("ניקיון (סעיף 9 לצו ההרחבה): בנוסף, לכל חודש 7.5% מדמי ההבראה, 7.5% מהתשלום בעד שעות "
                      "נוספות ועבודה ביום המנוחה ו-5% מדמי הנסיעה, ו-7.5% מתוספת הוותק (הסכומים החודשיים בעמודות).")
        # Only additions paid in the claim period get a column (no empty column, user 12.12.2026)
        shown_adds = [(c, k) for c, k in zip(("rec", "ot", "travel", "sb"), adds) if any(
            float(it.get(k) or 0) > 0 and (ctx.keep_expired or ctx.frac(*month_bounds(it["month"])) > 0) for it in p["months"])]
        labels = {"rec": "על הבראה (₪)", "ot": "על ש\"נ ומנוחה (₪)", "travel": "על נסיעות (₪)",
                  "sb": "על תוספת ותק (₪)"}
        value_cols += [Col(c, labels[c], 11, FMT_MONEY) for c, _ in shown_adds]

    def amount_formula(r, L):
        f = f"={L['n']}{r}*{L['salary']}{r}*{L['scope']}{r}*{L['rate']}{r}"
        if show_elig:
            f += f"*{L['elig']}{r}"
        if has_adds:
            if shown_adds:
                f += f"+{L['n']}{r}*(" + "+".join(f"{L[c]}{r}" for c, _ in shown_adds) + ")"
        return f

    method += ceiling_method(claimed, ctx)

    def row_values(it):
        sal, scope = insured(it)
        v = {"salary": sal, "scope": scope, "rate": rate_of(it), "elig": eligible(it)}
        if has_adds:
            v.update({c: it.get(k) or 0 for c, k in shown_adds})
        return v

    rs, full, claim = _monthly_grouped_sheet(
        wb, ctx, right_id="pension", name="פנסיה", title="הפרשות לפנסיה",
        method=method, items=p["months"], lim_type="general", value_cols=value_cols,
        key=lambda it: insured(it) + (rate_of(it), eligible(it))
        + tuple(it.get(k) or 0 for k in adds),
        amount_formula=amount_formula, row_values=row_values,
        full_of=lambda it: it["month_value"], due=lambda it: eligible(it) > 0)
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction("pension"))
    rs.check = ("pension", full, claim)
    rs.finish(landscape=True)
    return rs


def sheet_severance(wb, ctx: Ctx) -> RightSheet | None:
    sv = ctx.s["rights_results"].get("severance")
    if not sv or not sv.get("eligible") or not sv.get("total_claim"):
        return None
    lim_type = sv.get("limitation_type") or "general"
    path = sv.get("path")
    ls = sv.get("last_salary_info") or {}
    full_b, req_b = sv["full_severance"], sv["required_contributions"]
    # The legal basis and the termination status, with the limitation that follows (user, 11.12.2026)
    female = (ctx.inp.get("claim_document") or {}).get("plaintiff_gender") == "female"
    who = "התובעת" if female else "התובע"
    status = {"fired": "פוטרה" if female else "פוטר",
              "resigned": "התפטרה" if female else "התפטר",
              "resigned_as_fired": "התפטרה בדין מפוטרת" if female else "התפטר בדין מפוטר",
              "other_stop": "עבודתה הופסקה" if female else "עבודתו הופסקה",
              }.get(sv.get("termination_reason") or ctx.inp.get("termination_reason") or "", "")
    industry = ctx.inp.get("industry") or "general"
    order = "צו ההרחבה הכללי" if industry == "general" else f"צו ההרחבה בענף {INDUSTRY.get(industry, industry)}"
    if path == "contributions" and sv.get("contributions_only"):
        basis = (f"{who} {status} לפני שהשלים שנת עבודה, ולכן אינו זכאי לפיצויים על פי חוק, "
                 f"אך נתבעות הפרשות לפיצויים לפי {order} (מתום תקופת ההמתנה של 6 חודשים, או מהיום הראשון "
                 "למי שהיה מבוטח או בענף שמבטח מהיום הראשון). ההפרשות כפופות להתיישנות הכללית.")
        if female:
            basis = basis.replace("שהשלים", "שהשלימה").replace("אינו זכאי", "אינה זכאית")
    elif path == "contributions":
        # the user's wording (21.12.2026): the circumstances, not the termination's label
        basis = (f"עבודת {who} הופסקה בנסיבות אשר אינן מזכות {'אותה' if female else 'אותו'} בקבלת פיצויי פיטורים "
                 f"בהתאם לחוק, ולכן נתבעות הפרשות לפיצויים לפי {order} (שהמעסיק היה חייב להפקיד). "
                 "ההפרשות כפופות להתיישנות הכללית.")
    else:
        basis = (f"{who} {status}, ולכן נתבעים פיצויים על פי חוק (חוק פיצויי פיטורים). "
                 "הזכות נולדה בסיום העבודה, ולכן היא מחושבת על כל תקופת העבודה, "
                 "ותקופת ההתיישנות שלה (7 שנים) נמנית מיום סיום העבודה.")
    if path == "contributions":
        block, rate = req_b, sv["contribution_rate"]
        salary_label, salary_key = "שכר חודשי (₪)", "salary_used"
        method = [basis,
                  f"לכל חודש: שכר החודש × היקף המשרה × {rate:.3%}. חודשים רצופים זהים מוצגים בשורה אחת; "
                  "בחודש חלקי היקף המשרה משקף את ימי ההעסקה."]
    else:
        block, rate = full_b, sv["severance_rate"]
        salary_label, salary_key = "שכר קובע (₪)", "salary_used"
        method = [basis, f"לכל חודש העסקה: שכר קובע × היקף המשרה × {rate:.3%} (1/12). השכר הקובע: "
                  f"{ls.get('last_salary', 0):,.2f} ₪ (השכר האחרון).",
                  *determining_wage_lines(ls),
                  "חודשים רצופים זהים מוצגים בשורה אחת; בחודש חלקי היקף המשרה משקף את ימי ההעסקה."]
        method.extend(section_14.method_lines(sv))
    if sv.get("short_period_contributions"):
        method.append(f"בין תקופות העבודה הייתה הפסקה של יותר משישה חודשים. בגין תקופה שלא הושלמה בה שנת עבודה "
                      f"אין זכאות לפיצויים על פי חוק, ונתבעות הפרשות לפיצויים לפי {order}: שכר החודש × היקף המשרה × "
                      f"{sv['contribution_rate']:.0%}, לחודשים שבהם חלה חובת ההפרשה ושלא התיישנו.")
    detail = block["base_monthly_detail"]
    insured = partial(insured_wage, salary_key)

    for it in detail:
        it["_w"] = ctx.pmr_w.get((it["effective_period_id"], tuple(it["month"])), 1.0)
        # the order's contributions are due only after its waiting period (0, or a part of a month)
        it["_elig"] = month_factor(it["amount"], *insured(it), rate, it["_w"]) if path == "contributions" else 1.0
    show_w = any(abs(it["_w"] - 1) > 1e-12 for it in detail)
    claimed = [it for it in detail if ctx.keep_expired or ctx.frac(*month_bounds(it["month"]), lim_type) > 0]
    show_elig = any(0 < it["_elig"] < 1 for it in claimed)
    if any(it["_elig"] < 1 for it in claimed):
        method += eligible_from_lines(sv if sv.get("waiting_end") else ctx.s["rights_results"].get("pension") or {},
                                      show_elig)
    method += [*supplement_lines(ctx, "severance"), *ceiling_method(claimed, ctx)]
    value_cols = [Col("salary", salary_label, 12, FMT_MONEY), Col("scope", "היקף משרה", 10, FMT_PCT)]
    if show_w:
        value_cols.append(Col("w", "חלק החודש בתקופה זו", 10, FMT_PCT))
    value_cols.append(Col("rate", "שיעור", 9, FMT_PCT))
    if show_elig:
        value_cols.append(ELIGIBLE_COL)
    wterm = lambda r, L: "".join(f"*{L[k]}{r}" for k, on in (("w", show_w), ("elig", show_elig)) if on)
    rs, full, claim = _monthly_grouped_sheet(
        wb, ctx, right_id="severance", name="פיצויי פיטורין", title="פיצויי פיטורין",
        method=method, items=detail, lim_type=lim_type, value_cols=value_cols,
        key=lambda it: (*insured(it), it["_w"], it["_elig"]),
        amount_formula=lambda r, L: f"={L['n']}{r}*{L['salary']}{r}*{L['scope']}{r}*{L['rate']}{r}" + wterm(r, L),
        row_values=lambda it: {"salary": insured(it)[0], "scope": insured(it)[1], "w": it["_w"],
                               "elig": it["_elig"], "rate": rate},
        full_of=lambda it: it["amount"], due=lambda it: it["_elig"] > 0)
    # additions (OT / recreation components in some industries); Section 14 holds → minus required
    # each addition: (label, full value, value inside the claim period). The additions are
    # monthly, so limitation keeps the months inside the window (like the base rows)
    def limited(detail_key: str, full_val: float) -> float:
        if lim_type == "none":
            return full_val
        rows = (sv.get(detail_key) or {}).get("monthly_detail") or []
        return sum(it["amount"] * ctx.frac(*month_bounds(it["month"]), lim_type) for it in rows)

    extra = []
    for k, label, dk in (("ot_total", "תוספת בגין שעות נוספות", "ot_addition"),
                         ("recreation_total", "תוספת בגין דמי הבראה", "recreation_addition")):
        if block.get(k):
            extra.append((label, block[k], limited(dk, block[k])))
    short = sv.get("short_period_contributions")
    if short:
        due = sum(it["amount"] * ctx.frac(*month_bounds(it["month"]), "general") for it in short["base_monthly_detail"])
        spans = ", ".join(f"{fmt_d(d(s['start']))}–{fmt_d(d(s['end']))}" for s in short["period_summaries"])
        if due > 0.005 or ctx.keep_expired:
            extra.append((f"הפרשות לפיצויים ({sv['contribution_rate']:.0%}) בגין תקופת עבודה קצרה משנה: {spans}",
                          short["grand_total"], due))
        else:
            full += short["grand_total"]  # wholly time-barred: part of the full sum, not written here
    if path == "section_14_holds":
        covered = -sv["section_14_covered"]
        extra.append((section_14.deduction_label(sv, L8.fact(L8.right(ctx.s, "severance"), "section_14_rate")), covered, covered))
    base_full = rs.tcell("amount")
    base_claim = rs.tcell("claim") if lim_type != "none" else base_full
    full_ref, claim_ref = base_full, base_claim
    if extra:
        keys = [c.key for c in rs.cols]
        # the court appendix shows the claim period only: one money column, "claim" (layout.table)
        amount_col = keys.index("amount") + 1 if "amount" in keys else None
        claim_col = keys.index("claim") + 1 if "claim" in keys else None
        first_money = min(c for c in (amount_col, claim_col) if c)
        full_cells, claim_cells = [], []
        for label, val, val_claim in extra:
            r = rs.row
            rs.ws.merge_cells(f"A{r}:{get_column_letter(first_money - 1)}{r}")
            rs.ws.cell(r, 1, label).font = F_BODY
            rs.ws.cell(r, 1).alignment = A_RIGHT
            # the court appendix shows the claimed part only, also when it is the "amount" column
            for col, v in ((amount_col, val if claim_col or ctx.keep_expired else val_claim), (claim_col, val_claim)):
                if col is None:
                    continue
                c = rs.ws.cell(r, col, v)
                c.number_format = FMT_MONEY
                c.font = F_BODY
                c.alignment = A_NUM
            full_cells.append(f"{get_column_letter(amount_col or claim_col)}{r}")
            claim_cells.append(repr(float(val_claim)) if not claim_col and ctx.keep_expired and val != val_claim
                               else f"{get_column_letter(claim_col or amount_col)}{r}")
            full += val
            claim += val_claim
            rs.row += 1
        rs.row += 1
        full_ref = f"({base_full}+{'+'.join(full_cells)})"
        claim_ref = f"({base_claim}+{'+'.join(claim_cells)})"
    rs.result = rs.summary_block(full_ref, claim_ref, ctx.deduction("severance"), **section_14.summary_label(sv))
    rs.check = ("severance", full, claim)
    rs.finish(landscape=True)
    return rs


def sheet_travel(wb, ctx: Ctx) -> RightSheet | None:
    t = ctx.s["rights_results"].get("travel")
    if not t or not t.get("grand_total_value"):
        return None
    rs = RightSheet(wb, "נסיעות", "דמי נסיעות", ctx)
    # How the travel days were counted (user, 12.12.2026)
    lodging = t.get("has_lodging")  # not in an apartment: every work day is a travel day there
    method = ["לכל חודש: ימי הנסיעה × התעריף היומי שחל באותה תקופה."
              + (" התעריף היומי הוא הנמוך מבין עלות הנסיעה בפועל לבין התקרה היומית שבצו." if t.get("cost_below_cap") else "")
              + (" ביום יציאה לבית או חזרה לאתר העלות היא של דרך אחת." if t.get("cost_below_cap") and lodging else "")]
    days_rule = "ימי הנסיעה = ימי העבודה בפועל בחודש לפי דפוס העבודה: כל יום עבודה הוא יום נסיעה אחד."
    if lodging:
        days_rule = ("ימי הנסיעה: ביום עבודה בלי לינה, יום נסיעה אחד. בתקופת לינה רק ימי היציאה והחזרה הם ימי נסיעה: "
                     "ימי נסיעה = ימי עבודה + מספר היציאות − מספר הלילות, ולא פחות משני ימים לכל יציאה.")
    method.append(days_rule)
    if t.get("split_days"):
        method.append("יום עבודה מפוצל, שתי משמרות נפרדות באותו יום, נספר כשני ימי נסיעה (סעיף 60 לצו ההרחבה).")
    if any(0 < ctx.frac(*month_bounds(mb["month"])) < 1 for mb in t["monthly_breakdown"]):
        method.append("בחודש שרק חלקו בתקופת התביעה נתבעים ימים שלמים בלבד, בעיגול כלפי מטה.")
    rs.header(method, ctx.lim_line("general"))
    rs.table([Col("month", "חודש", 14, FMT_MONTH), Col("days", "ימי נסיעה", 10, FMT_INT, total=True),
              Col("rate", "תעריף יומי (₪)", 11, FMT_MONEY),
              Col("amount", "סכום (₪)", 14, FMT_MONEY, total=True)] + lim_col("general"))
    weeks = t.get("weekly_detail") or []
    full = claim = 0.0
    for mb in sorted(t["monthly_breakdown"], key=lambda m: tuple(m["month"])):
        s, e = month_bounds(mb["month"])
        rates = {w["daily_rate"] for w in weeks if d(w["week_start"]) <= e and d(w["week_end"]) >= s
                 and w.get("travel_days")}
        fr = ctx.frac(s, e)
        row = {"month": s, "days": mb["travel_days"], "frac": fr, "claim": claim_formula("amount")}
        if 0 < fr < 1:  # a cut month: whole days only (user decision 10.12.2026)
            row["claim"] = lambda r, L: f"=ROUNDDOWN({L['days']}{r}*{L['frac']}{r},0)*{L['amount']}{r}/{L['days']}{r}"
        if len(rates) == 1 and abs(mb["travel_days"] * next(iter(rates)) - mb["claim_amount"]) < 1e-6:
            row["rate"] = next(iter(rates))
            row["amount"] = lambda r, L: f"={L['days']}{r}*{L['rate']}{r}"
        else:  # rate changed inside the month: show the app's amount as is
            row["rate"] = "משתנה"
            row["amount"] = mb["claim_amount"]
        rs.add(row, shade=fr == 0)
        full += mb["claim_amount"]
        claim += (mb["claim_amount"] * math.floor(mb["travel_days"] * fr) / mb["travel_days"]
                  if 0 < fr < 1 and mb["travel_days"] else mb["claim_amount"] * fr)
    rs.totals("month")
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction("travel"))
    rs.check = ("travel", full, claim)
    rs.finish()
    return rs


def meal_rate_note(ctx: Ctx) -> str:
    """Where the nightly rate comes from, with the numbers of the case's sources (user, 21.12.2026)."""
    t = ("התעריף ללילה הוא סכום ארבע הארוחות (בוקר, צהריים, ערב ולילה) לפי תעריפי קצובת הכלכלה "
         "שמפרסם הממונה על השכר והסכמי עבודה במשרד האוצר (פסקה 26.231 לתקשי\"ר)")
    nos = [d.no for d in ctx.extra_docs if d.group == "takshir" and d.no]
    if nos and ctx.sources_sheet:
        span = nos[0] if len(nos) == 1 else f"{nos[0]}–{nos[-1]}"
        t += f"; ראו מקורות {span} בגיליון \"{ctx.sources_sheet}\""
    return t + "."


def sheet_meal(wb, ctx: Ctx) -> RightSheet | None:
    m = ctx.s["rights_results"].get("meal_allowance")
    mbs = (m or {}).get("monthly_breakdown") or []
    if not mbs:
        return None
    rs = RightSheet(wb, "אשל", "אש\"ל (לינה וכלכלה)", ctx)
    rs.header(["לכל חודש: מספר הלילות × התעריף ללילה.", meal_rate_note(ctx)], ctx.lim_line("general"))
    rs.table([Col("month", "חודש", 14, FMT_MONTH), Col("nights", "לילות", 10, FMT_NUM2, total=True),
              Col("rate", "תעריף ללילה (₪)", 11, FMT_MONEY),
              Col("amount", "סכום (₪)", 14, FMT_MONEY, total=True)] + lim_col("general"))
    full = claim = 0.0
    for mb in sorted(mbs, key=lambda x: tuple(x["month"])):
        s, e = month_bounds(mb["month"])
        fr = ctx.frac(s, e)
        cut = 0 < fr < 1 and mb["nights"]
        rs.add({"month": s, "nights": mb["nights"], "rate": mb["nightly_rate"],
                "amount": lambda r, L: f"={L['nights']}{r}*{L['rate']}{r}",
                "frac": fr, "claim": (lambda r, L: f"=ROUNDDOWN({L['nights']}{r}*{L['frac']}{r},0)*{L['rate']}{r}")
                if cut else claim_formula("amount")}, shade=fr == 0)
        full += mb["claim_amount"]
        claim += (mb["claim_amount"] * math.floor(mb["nights"] * fr) / mb["nights"]) if cut else mb["claim_amount"] * fr
    rs.totals("month")
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction("meal_allowance"))
    rs.check = ("meal_allowance", full, claim)
    rs.finish()
    return rs


def sheet_salary_completion(wb, ctx: Ctx) -> RightSheet | None:
    sc = ctx.s["rights_results"].get("salary_completion")
    if not sc or not sc.get("entitled") or not sc.get("grand_total"):
        return None
    rs = RightSheet(wb, "השלמת שכר", "השלמת שכר מינימום", ctx)
    # global pay: the hours claimed in full in overtime are not counted here again
    in_full = any(mb.get("unpaid_hours") for mb in sc["monthly_breakdown"])
    which = "כל שעות העבודה (כולל שעות נוספות)."
    if in_full:
        which = "השעות שהשכר הגלובלי שילם עליהן."
        if ctx.s["rights_results"].get("overtime"):
            which += ' שעות שהשכר לא שילם עליהן נתבעות במלואן בגיליון "שעות נוספות", ולכן אינן נכללות כאן.'
    if any(mb.get("holiday_hours") for mb in sc["monthly_breakdown"]):
        which += " נכללות גם שעות החגים, שהמשכורת החודשית שולמה גם בעדן."
    rs.header([f"לכל חודש: הפער בין שכר המינימום לשעה לבין השכר ששולם לשעה × {which}"],
              ctx.lim_line("general"))
    rs.table([Col("month", "חודש", 14, FMT_MONTH), Col("gap", "פער לשעה (₪)", 11, FMT_MONEY),
              Col("hours", "שעות", 10, FMT_NUM2, total=True),
              Col("amount", "סכום (₪)", 14, FMT_MONEY, total=True)] + lim_col("general"))
    full = claim = 0.0
    for mb in sorted(sc["monthly_breakdown"], key=lambda x: tuple(x["month"])):
        s, e = month_bounds(mb["month"])
        fr = ctx.frac(s, e)
        ok = abs(mb["hourly_gap"] * mb["hours"] - mb["claim_amount"]) < 1e-6
        rs.add({"month": s, "gap": mb["hourly_gap"], "hours": mb["hours"],
                "amount": (lambda r, L: f"={L['gap']}{r}*{L['hours']}{r}") if ok else mb["claim_amount"],
                "frac": fr, "claim": claim_formula("amount")}, shade=fr == 0)
        full += mb["claim_amount"]
        claim += mb["claim_amount"] * fr
    rs.totals("month")
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction("salary_completion"))
    rs.check = ("salary_completion", full, claim)
    rs.finish()
    return rs


def sheet_seniority_bonus(wb, ctx: Ctx) -> RightSheet | None:
    sb = ctx.s["rights_results"].get("seniority_bonus")
    if not sb or not sb.get("entitled") or not sb.get("grand_total"):
        return None
    unit = sb.get("unit")
    rs = RightSheet(wb, "תוספת ותק", "תוספת ותק לפי צו ההרחבה", ctx)
    method = {"hour": "לכל חודש: שעות העבודה (כולל שעות נוספות) × תוספת הוותק לשעה לפי שנות הוותק.",
              "month_fixed": "לכל חודש: סכום לשנת ותק × שנות הוותק × היקף המשרה.",
              "percent": "לכל חודש: שכר × היקף משרה × שיעור לשנת ותק × שנות הוותק.",
              "tariff_gap": "לכל חודש: שכר התעריף × היקף משרה × שיעור לשנת ותק × שנות הוותק, "
                            "פחות החלק של השכר ששולם שמעל שכר המינימום."}.get(unit, "")
    rs.header([method, "הסכומים לפי צו ההרחבה, ללא הצמדה."], ctx.lim_line("general"))
    base_label = {"hour": "שעות", "month_fixed": "היקף משרה", "percent": "שכר × היקף (₪)",
                  "tariff_gap": "תעריף × היקף (₪)"}.get(unit, "בסיס")
    gap = unit == "tariff_gap"
    rs.table([Col("month", "חודש", 14, FMT_MONTH), Col("years", "שנות ותק", 9, FMT_INT),
              Col("counted", "שנים שנספרו", 9, FMT_INT),
              Col("rate", "תעריף", 10, FMT_NUM2), Col("base", base_label, 12, FMT_NUM2)]
             + ([Col("offset", "שכר מעל המינימום (₪)", 12, FMT_MONEY)] if gap else [])
             + [Col("amount", "סכום (₪)", 14, FMT_MONEY, total=True)] + lim_col("general"))
    full = claim = 0.0
    for mb in sorted(sb["monthly_breakdown"], key=lambda x: tuple(x["month"])):
        s, e = month_bounds(mb["month"])
        fr = ctx.frac(s, e)
        off = mb.get("offset") or 0
        ok = abs(mb["rate"] * mb["counted_years"] * mb["base"] - off - mb["claim_amount"]) < 1e-6
        row = {"month": s, "years": mb["completed_years"], "counted": mb["counted_years"], "rate": mb["rate"],
               "base": mb["base"],
               "amount": ((lambda r, L: f"={L['rate']}{r}*{L['counted']}{r}*{L['base']}{r}-{L['offset']}{r}") if gap
                          else (lambda r, L: f"={L['rate']}{r}*{L['counted']}{r}*{L['base']}{r}"))
               if ok else mb["claim_amount"],
               "frac": fr, "claim": claim_formula("amount")}
        if gap:
            row["offset"] = off
        rs.add(row, shade=fr == 0)
        full += mb["claim_amount"]
        claim += mb["claim_amount"] * fr
    rs.totals("month")
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction("seniority_bonus"))
    rs.check = ("seniority_bonus", full, claim)
    rs.finish()
    return rs


ALLOWANCE_SHEETS = {"annual_grant": "מענק שנתי", "meal_money": "דמי כלכלה", "family_allowance": "תוספת משפחה",
                    "daily_meals": 'אש"ל ליום עבודה'}


def _sheet_allowance(wb, ctx: Ctx, rid: str) -> RightSheet | None:
    """Annual grant / meal money / family allowance (industry-bonuses/SKILL.md)."""
    ar = ctx.s["rights_results"].get(rid)
    if not ar or not ar.get("entitled") or not ar.get("grand_total"):
        return None
    name = ALLOWANCE_SHEETS[rid]
    rs = RightSheet(wb, name, f"{name} לפי צו ההרחבה", ctx)
    method = {"annual_grant": ["לכל חודש: ימי העבודה × הסכום ליום עבודה.",
                               "עובד בשכר חודשי: מחצית השכר החודשי לשנה = השכר × היקף המשרה ÷ 24 לכל חודש."],
              "meal_money": ["לכל חודש: ימי העבודה × הסכום ליום עבודה."],
              "daily_meals": ["לכל חודש: ימי העבודה שבהם לא סופקה ארוחה × הסכום ליום עבודה.",
                              "יום עבודה שנתבע עבורו אש\"ל לינה אינו נספר."],
              "family_allowance": ["לכל חודש: ימי העבודה × הסכום ליום, או בשכר חודשי: הסכום לחודש × היקף המשרה."]}[rid]
    rs.header(method + ["הסכומים לפי צו ההרחבה, ללא הצמדה."], ctx.lim_line("general"))
    basis_he = {"work_days": "ימי עבודה", "monthly_wage": "שכר × היקף (₪)", "job_scope": "היקף משרה"}
    rs.table([Col("month", "חודש", 14, FMT_MONTH), Col("basis", "בסיס", 14), Col("base", "כמות", 12, FMT_NUM2),
              Col("rate", "תעריף", 10, FMT_NUM2),
              Col("amount", "סכום (₪)", 14, FMT_MONEY, total=True)] + lim_col("general"))
    full = claim = 0.0
    for mb in sorted(ar["monthly_breakdown"], key=lambda x: tuple(x["month"])):
        s, e = month_bounds(mb["month"])
        fr = ctx.frac(s, e)
        ok = abs(mb["rate"] * mb["base"] - mb["claim_amount"]) < 1e-6
        rs.add({"month": s, "basis": basis_he.get(mb.get("basis"), ""), "base": mb["base"], "rate": mb["rate"],
                "amount": (lambda r, L: f"={L['rate']}{r}*{L['base']}{r}") if ok else mb["claim_amount"],
                "frac": fr, "claim": claim_formula("amount")}, shade=fr == 0)
        full += mb["claim_amount"]
        claim += mb["claim_amount"] * fr
    rs.totals("month")
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction(rid))
    rs.check = (rid, full, claim)
    rs.finish()
    return rs


def sheet_training_fund(wb, ctx: Ctx) -> RightSheet | None:
    tf = ctx.s["rights_results"].get("training_fund")
    if not tf or not tf.get("eligible") or not tf.get("claim_before_deductions"):
        return None
    rs = RightSheet(wb, "קרן השתלמות", "קרן השתלמות", ctx)
    rs.header(["לכל חודש: בסיס השכר (כולל רכיב הבראה כשחל) × היקף המשרה × שיעור הפרשת המעסיק לפי הוותק.",
               "בחודש שבו השתנה השיעור, כל חלק של החודש מחושב לפי ימיו ולפי השיעור שחל בו."],
              ctx.lim_line("general"))
    rs.table([Col("month", "חודש", 14, FMT_MONTH), Col("base", "בסיס שכר (₪)", 12, FMT_MONEY),
              Col("rec", "רכיב הבראה (₪)", 11, FMT_MONEY), Col("scope", "היקף משרה", 10, FMT_PCT),
              Col("rate", "שיעור", 9, FMT_PCT),
              Col("amount", "סכום (₪)", 14, FMT_MONEY, total=True)] + lim_col("general"))
    full = claim = 0.0
    for md in sorted(tf["monthly_detail"], key=lambda x: tuple(x["month"])):
        s, e = month_bounds(md["month"])
        fr = ctx.frac(s, e)
        rates = {sg["employer_rate"] for sg in md.get("segments", []) if sg.get("eligible")}
        rs.add({"month": s, "base": md["salary_base"], "rec": md["recreation_component"] or None,
                "scope": md["job_scope"], "rate": next(iter(rates)) if len(rates) == 1 else "משתנה",
                "amount": md["month_required"], "frac": fr, "claim": claim_formula("amount")}, shade=fr == 0)
        full += md["month_required"]
        claim += md["month_required"] * fr
    rs.totals("month")
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction("training_fund"))
    rs.check = ("training_fund", full, claim)
    rs.finish(landscape=True)
    return rs


BUILDERS = {
    "overtime": sheet_overtime, "holidays": sheet_holidays, "vacation": sheet_vacation,
    "recreation": sheet_recreation, "severance": sheet_severance, "pension": sheet_pension,
    "travel": sheet_travel, "training_fund": sheet_training_fund,
    "salary_completion": sheet_salary_completion, "meal_allowance": sheet_meal,
    "seniority_bonus": sheet_seniority_bonus,
    "annual_grant": partial(_sheet_allowance, rid="annual_grant"),
    "meal_money": partial(_sheet_allowance, rid="meal_money"),
    "family_allowance": partial(_sheet_allowance, rid="family_allowance"),
    "daily_meals": partial(_sheet_allowance, rid="daily_meals"),
}


