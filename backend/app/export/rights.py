"""One sheet builder per right. Each returns a RightSheet (or None when the right has no amount)."""

import math

from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter

from .claim_periods import REST_NAME as REST_DAY_NAME
from .layout import (
    OT_CLAIM_PARAM, OT_GLOBAL_LINE, OT_YOUTH_LINE, is_youth_shift, ot_column_label, ot_full_hour,
    INDUSTRY,
    A_NUM, A_RIGHT, F_BODY, FMT_DATE, FMT_INT, FMT_MONEY, FMT_MONTH, FMT_NUM2, FMT_FRAC, FMT_PCT, FMT_PCT0,
    WEEKDAY_HE, Col, Ctx, RightSheet, _monthly_grouped_sheet, claim_formula, d, fmt_d, lim_col,
    month_bounds, order_name, shift_month,
)
from .claim_framework import youth_days_words
from ..modules.overtime.day_names import WEEKLY_REST_NAMES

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


# ---------------------------------------------------------------------------
# Entitlement tables by seniority (user, 11.12.2026): only the rows the worker's seniority
# reaches in the claim period, neighbouring rows with the same days merged. Same rule as the
# normative framework in the statement of claim.
# ---------------------------------------------------------------------------

def _years_txt(a: int, b: int) -> str:
    if b >= 999:
        return f"{a} ומעלה"
    return str(a) if a == b else f"{a}–{b}"


def seniority_tiers(table: list[tuple], lo: int, hi: int) -> list[tuple]:
    """table rows (min, max, days...) → the rows for seniority lo..hi, neighbours with the same days merged."""
    rows = [r for r in table if r[1] >= lo and r[0] <= hi]
    merged: list[list] = []
    for a, b, *days in rows:
        if merged and merged[-1][2:] == days and merged[-1][1] + 1 == a:
            merged[-1][1] = b
        else:
            merged.append([a, b, *days])
    return [tuple(m) for m in merged]


def seniority_rows(table: list[tuple], lo: int, hi: int) -> list[tuple]:
    """table rows (min, max, days...) → [(years text, days...)] for seniority lo..hi."""
    return [(_years_txt(a, b), *days) for a, b, *days in seniority_tiers(table, lo, hi)]


class SeniorityTable:
    """The days-by-seniority table left of a sheet's main table; formulas refer to its cells."""

    def __init__(self, rs: RightSheet, title: str, heads: tuple[str, ...], tiers: list[tuple]):
        self.tiers = tiers
        self.refs = rs.left_table(title, heads, [(_years_txt(a, b), *days) for a, b, *days in tiers])

    def ref(self, seniority: int, col: int, value: float) -> str | None:
        """The cell of this seniority in column col, when it holds value (else None)."""
        for (a, b, *days), refs in zip(self.tiers, self.refs):
            if a <= seniority <= b and col < len(days) and abs(float(days[col]) - float(value)) < 1e-9:
                return refs[col]
        return None


def seniority_note(ctx: Ctx, yrs: list[int], basis: str | None, lim_type: str) -> str | None:
    """Why only some seniority years appear (user, 12.12.2026): the seniority counts from the start
    of the work (or in the industry), also before the claim period, which shows only its own years."""
    if not yrs:
        return None
    win = ctx.win_start(lim_type)
    starts = [s for s, _ in ctx.employed if s]
    if not (win and starts and min(starts) < win) and basis != "industry":
        return None
    lo, hi = min(yrs), max(yrs)
    span = f"שנת הוותק ה-{lo}" if lo == hi else f"שנות הוותק {lo}–{hi}"
    who = "הוותק הענפי נספר בכל העבודה בענף" if basis == "industry" else "הוותק נספר מתחילת העבודה אצל המעסיק"
    return (f"{who}, גם לפני תקופת התביעה, ולכן בתקופת התביעה חלות {span} בלבד, והטבלה משמאל מציגה "
            "רק אותן (ראו הסבר בגיליון \"סיכום\").")


def year_share(y: dict) -> float:
    """A work year's part in the claim period, as the limitation phase stored it on the year."""
    f = y.get("claimable_fraction")
    return 1.0 if f is None else float(f)


def _claimed_seniority(ctx: Ctx, years: list[dict], lim_type: str) -> list[int]:
    return [int(y["seniority_years"]) for y in years if y.get("seniority_years") and year_share(y) > 0]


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
    rs.header([
        # a detailed explanation that cites the base table (user, 21.12.2026)
        "לכל חודש: מספר השעות בכל קטגוריית שעות נוספות × השכר השעתי × השיעור הנתבע.",
        'בסיס החישוב: השעות שביצע התובע בכל חודש, כמפורט בגיליון "ממוצע שעות חודשי" (עמודת "שעות נוספות"). '
        'הטבלה שלהלן מפרטת את אותן שעות נוספות לפי שיעור התוספת, ולצדן השכר השעתי שחל באותו חודש '
        '(גיליון "תחשיב שכר").',
        "חלוקת השעות: כל משמרת נבדקת בנפרד. השעות שמעבר ליום העבודה הרגיל (8.4 שעות בשבוע של חמישה ימים, "
        f"8 שעות בשבוע של שישה ימים, {6 if ctx.inp.get('industry') == 'halls' else 7} שעות במשמרת לילה ו-7 "
        "שעות בערב מנוחה או ערב חג) הן שעות נוספות: השעתיים "
        "הראשונות בשיעור 125% והשעות שאחריהן בשיעור 150%. שעות רגילות שמעבר ל-42 שעות בשבוע נוספות "
        "לשעות הנוספות לפי סדר ביצוען.",
        "שעות שבתוך חלון המנוחה השבועית מתומחרות בשיעור 150%, והשעות הנוספות שבתוכו בשיעור 175% ו-200%.",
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
        *([OT_YOUTH_LINE] if any(is_youth_shift(sh) and (ctx.keep_expired or ctx.frac(*month_bounds(shift_month(sh))) > 0)
                                 for sh in shifts) else []),
        *([OT_GLOBAL_LINE] if any_full else []),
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
    method = ["לכל חג שבגינו קמה זכאות: שווי יום עבודה (השכר היומי בחודש החג).",
              f"חג שחל ביום המנוחה השבועי ({REST_DAY_NAME.get(ctx.inp.get('rest_day') or 'saturday', 'שבת')})"
              " אינו נכלל."]
    # The qualifying period only when it ends inside the claim period: nothing time-barred is
    # shown (user, 12.12.2026)
    win = ctx.win_start("general")
    if elig and (win is None or elig > win):
        method[1] = method[1].removesuffix(" אינו נכלל.") + \
            f", או לפני השלמת תקופת הזכאות, אינו נכלל. תחילת הזכאות: {fmt_d(elig)}."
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
    rs.header(method, ctx.lim_line("general"))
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


def sheet_vacation(wb, ctx: Ctx) -> RightSheet | None:
    v = ctx.s["rights_results"].get("vacation")
    if not v or not v.get("entitled") or not v.get("grand_total_value"):
        return None
    used = bool(v.get("deduct_used_days"))
    rs = RightSheet(wb, "חופשה", "פדיון חופשה", ctx)

    def cut(y: dict) -> bool:
        """A proportional share of the year's days: a part of a day is dropped (vacation SKILL, step 6)."""
        return bool(y.get("is_partial")) and float(y.get("partial_fraction") or 1) < 1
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
    rs.header(method, ctx.lim_line("vacation"))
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
    from ..modules.vacation import VACATION_DAYS_TABLES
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
                      "דמי הבראה; מהחודש השביעי עובד קבוע, ללא שנת המתנה (שנת העבודה הראשונה בחלק היחסי).")
    if rc.get("near_year_presumption"):
        method.append("התובע פוטר לאחר 11 חודשי עבודה ומעלה: חזקה כי פוטר כדי למנוע ממנו את זכויות השנה, "
                      "ולכן לא הוחלה שנת ההמתנה.")
    rs.header(method + ([rec_note] if rec_note else []), ctx.lim_line("general"))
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
        from ..utils.static_data import get_static_data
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

    def insured(it):
        # general order: a wage above the average wage is insured up to it (shown as the
        # month's salary at full scope, so salary × scope × rate stays the month's value)
        if it.get("wage_ceiling") is not None:
            return it["wage_ceiling"], 1
        return it["salary_monthly"], it["job_scope"]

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

    if any(it.get("wage_ceiling") is not None for it in p["months"]):
        method.append("צו ההרחבה הכללי: ההפרשה היא על השכר עד גובה השכר הממוצע במשק. בחודשים שבהם השכר "
                      "(לפי היקף המשרה) עלה עליו, מוצג בעמודת השכר השכר הממוצע במשק, בהיקף משרה מלא.")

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
                 "הזכות נולדה בסיום העבודה, ולכן אינה מתיישנת.")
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
                  "חודשים רצופים זהים מוצגים בשורה אחת; בחודש חלקי היקף המשרה משקף את ימי ההעסקה."]
        if path == "section_14_falls":
            method.append("סעיף 14 אינו חל (ההפקדות בפועל נמוכות מהנדרש), ולכן הפיצויים נתבעים במלואם.")
        elif path == "section_14_holds":
            method.append("סעיף 14 חל: נתבע ההפרש בין הפיצויים המלאים לבין ההפרשות שהמעסיק היה חייב להפקיד.")
    detail = block["base_monthly_detail"]

    def insured(it):
        # the general order's ceiling, as in the pension sheet: the average wage at full scope
        return (it["wage_ceiling"], 1) if it.get("wage_ceiling") is not None else (it[salary_key], it["job_scope"])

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
    if any(it.get("wage_ceiling") is not None for it in claimed):
        method.append("צו ההרחבה הכללי: ההפרשה היא על השכר עד גובה השכר הממוצע במשק. בחודשים שבהם השכר "
                      "(לפי היקף המשרה) עלה עליו, מוצג בעמודת השכר השכר הממוצע במשק, בהיקף משרה מלא.")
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
    if path == "section_14_holds":
        extra.append(("בניכוי ההפרשות שהמעסיק היה חייב להפקיד (סעיף 14)", -req_b["grand_total"],
                      -req_b["grand_total"]))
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
            for col, v in ((amount_col, val), (claim_col, val_claim)):
                if col is None:
                    continue
                c = rs.ws.cell(r, col, v)
                c.number_format = FMT_MONEY
                c.font = F_BODY
                c.alignment = A_NUM
            full_cells.append(f"{get_column_letter(amount_col or claim_col)}{r}")
            claim_cells.append(f"{get_column_letter(claim_col or amount_col)}{r}")
            full += val
            claim += val_claim
            rs.row += 1
        rs.row += 1
        full_ref = f"({base_full}+{'+'.join(full_cells)})"
        claim_ref = f"({base_claim}+{'+'.join(claim_cells)})"
    rs.result = rs.summary_block(full_ref, claim_ref, ctx.deduction("severance"))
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
    rs.header(["לכל חודש: הפער בין שכר המינימום לשעה לבין השכר ששולם לשעה × כל שעות העבודה (כולל שעות נוספות)."],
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


ALLOWANCE_SHEETS = {"annual_grant": "מענק שנתי", "meal_money": "דמי כלכלה", "family_allowance": "תוספת משפחה"}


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


def sheet_annual_grant(wb, ctx: Ctx) -> RightSheet | None:
    return _sheet_allowance(wb, ctx, "annual_grant")


def sheet_meal_money(wb, ctx: Ctx) -> RightSheet | None:
    return _sheet_allowance(wb, ctx, "meal_money")


def sheet_family_allowance(wb, ctx: Ctx) -> RightSheet | None:
    return _sheet_allowance(wb, ctx, "family_allowance")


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
    dep = tf.get("actual_deposits") or 0
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"),
                                 ctx.deduction("training_fund") + dep)
    rs.check = ("training_fund", full, claim)
    rs.finish(landscape=True)
    return rs


BUILDERS = {
    "overtime": sheet_overtime, "holidays": sheet_holidays, "vacation": sheet_vacation,
    "recreation": sheet_recreation, "severance": sheet_severance, "pension": sheet_pension,
    "travel": sheet_travel, "training_fund": sheet_training_fund,
    "salary_completion": sheet_salary_completion, "meal_allowance": sheet_meal,
    "seniority_bonus": sheet_seniority_bonus,
    "annual_grant": sheet_annual_grant,
    "meal_money": sheet_meal_money,
    "family_allowance": sheet_family_allowance,
}


