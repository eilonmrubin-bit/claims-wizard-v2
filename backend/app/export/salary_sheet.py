"""The salary calculation sheet ("תחשיב שכר") of the Excel files.

Right after the summary (user, 12.12.2026), and with a net wage after the gross-up sheet it starts from
(user, 22.12.2026): the salary table (period, wage paid, gross, minimum, effective, hourly / daily / monthly)
and under it the calculation steps of each period in full sentences. The file is served to the court: the
wage is "ששולם", never "שהוזן" (user, 22.12.2026). Display only: every number comes from the SSOT
period×month records. Each right sheet links to the column it uses.
Only months inside the claim period are shown (nothing time-barred in the Excel files).
"""

from __future__ import annotations

from openpyxl.utils import get_column_letter

from .claim_wording_facts import renovation_grade
from .layout import (
    A_CENTER, A_NUM, A_RIGHT, B_CELL, B_HEAD, F_BODY, F_BOLD, F_HEAD, F_NOTE, F_TITLE, FILL_HEAD,
    FILL_TOTAL, FMT_MONEY, Ctx, d, month_bounds, parties_cell, setup_print,
)
from .rule_sources import rule_source
from .youth_sources import SEE, write_youth_sources, youth_rules

SHEET = "תחשיב שכר"
MONTHLY_HOURS = 182


def month_hours(r: dict) -> float:
    """hourly wage × these = the record's monthly wage: 182, fewer for a minor's monthly wage."""
    return float(r.get("salary_month_hours") or MONTHLY_HOURS)


# A minor's monthly wage divided by 173 hours (salary_hours_basis "monthly_youth", ssot SKILL)
YOUTH_DAY = "יום עבודה מלא של עובד שטרם מלאו לו 18 שנה הוא 8 שעות"
YOUTH_MONTH = "משרה מלאה של עובד שטרם מלאו לו 18 שנה היא 40 שעות בשבוע, שהן 173 שעות בחודש"

MONTHS_HE = ["", "ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר",
             "אוקטובר", "נובמבר", "דצמבר"]
UNIT = {"daily": "ליום", "hourly": "לשעה", "monthly": "לחודש", "per_shift": "למשמרת"}

# The salary component each right sheet uses (its link selects that column)
COMPONENT = {
    "שעות נוספות": "hourly",
    "דמי חגים": "daily",
    "חופשה": "daily",
    "פנסיה": "monthly",
    "פיצויי פיטורין": "monthly",
    "קרן השתלמות": "monthly",
    "השלמת שכר": "effective",
    "תוספת ותק": "monthly",
}
COMPONENT_NAME = {
    "hourly": "השכר השעתי",
    "daily": "השכר היומי",
    "monthly": "השכר החודשי למשרה מלאה",
    "effective": "השכר הקובע לחישוב",
}

COLS = [  # key, label, width
    ("period", "תקופה", 32),
    ("input", "השכר ששולם", 22),
    ("gross", "השכר ברוטו (₪)", 14),
    ("minimum", "שכר מינימום (כשהוחל)", 15),
    ("effective", "השכר הקובע לחישוב (₪)", 14),
    ("hourly", "שכר שעתי (₪)", 12),
    ("daily", "שכר יומי (₪)", 12),
    ("monthly", "שכר חודשי למשרה מלאה (₪)", 15),
]


def _money(x: float | None) -> str:
    return f"{(x or 0):,.2f} ₪"


def _hrs(h: float) -> str:
    return f"{h:.2f}".rstrip("0").rstrip(".")


def _days(n: int) -> str:
    return "יום אחד" if n == 1 else f"{n} ימים"


def _month(ym) -> str:
    return f"{MONTHS_HE[int(ym[1])]} {int(ym[0])}"


def _period(first, last, n: int) -> str:
    if tuple(first) == tuple(last):
        return _month(first)
    return f"{_month(first)} – {_month(last)} ({n} חודשים)"


def youth_parts_step(r: dict, unit: str) -> str:
    """The minimum of a month in which a worker under 18 had a birthday: one part for each age."""
    parts = " ו-".join(
        f"{_days(int(p['days']))} לפי "
        + ("שכר המינימום הרגיל" if p.get("factor") is None
           else f"{float(p['factor']):.0%} משכר המינימום")
        + f" ({_money(p['minimum'])})"
        for p in r["minimum_youth_parts"])
    return (f"בחודש זה חל יום ההולדת של התובע, ולכן שכר המינימום חושב לכל חלק של החודש לפי גילו: {parts}. "
            "בכל חלק נלקח הגבוה מבין השכר ששולם לשכר המינימום, והממוצע לפי ימים הוא "
            f"{_money(r.get('minimum_wage_value'))} {unit}.")


def is_full_day(r: dict, hours: float) -> bool:
    """These hours are the legal full day of the record's own week (8 hours are one only in a
    six-day week). A case saved before the field existed: by the number."""
    full = float(r.get("salary_full_day_hours") or 0)
    return abs(hours - full) < 0.005 if full else min(abs(hours - 8), abs(hours - 8.4)) < 0.005


def _youth_day_value(r: dict, day_hours: float) -> str:
    """A day of a minor's hourly / monthly wage: 8 hours (user, 24.12.2026)."""
    if is_full_day(r, day_hours):
        return f"{YOUTH_DAY}, ולכן שכר יום הוא השכר השעתי כפול {_hrs(day_hours)} שעות."
    return (f"{YOUTH_DAY}. בחודש זה מלאו לתובע 18 שנה, ולכן שכר יום הוא השכר השעתי כפול שעות היום "
            f"לפי ימים: {_hrs(day_hours)} שעות.")


def calc_steps(r: dict, net_as_gross: bool = False, renovation: bool = False) -> list[str]:
    """The salary calculation in full sentences (the steps of the app's salaryCalc.ts, worded for the court)."""
    typ = r.get("salary_input_type")
    net = r.get("salary_input_net_or_gross") == "net"
    unit = UNIT.get(typ, "")
    unit_hours = r.get("salary_unit_hours") or 0
    day_hours = r.get("salary_day_hours") or 0
    lengths = [tuple(x) for x in (r.get("pattern_day_lengths") or [])]
    days_total = sum(c for _, c in lengths)
    steps = [f"השכר ששולם: {_money(r.get('salary_input_amount'))} {'נטו ' if net else ''}{unit}."]
    if net and net_as_gross:
        steps.append("שכר הנטו נחשב כברוטו, בלי גילום.")
    elif net and r.get("net_to_gross_method") == "fixed_12":
        steps.append(f"שכר נטו בתוספת 12%: {_money(r.get('salary_input_amount'))} × 1.12 = "
                     f"{_money(r.get('salary_gross_amount'))} {unit}.")
    elif net:
        # each number named (user, 20.12.2026): monthly net, monthly gross, then wage × gross ÷ net
        amt = _money(r.get('salary_input_amount'))
        g = r.get("net_to_gross") or {}
        weekly = float(g.get("weekly_hours") or 0)
        per = float(g.get("avg_day_hours" if typ == "daily" else "avg_shift_hours") or 0)
        units = (f"{_hrs(weekly)} שעות בשבוע" if typ == "hourly" else
                 f"{_hrs(weekly / per) if per > 0 else 0} {'ימי עבודה' if typ == 'daily' else 'משמרות'} בשבוע")
        if typ != "monthly":
            steps.append(f"שכר נטו חודשי: {amt} × {units} × 52 שבועות ÷ 12 חודשים = "
                         f"{_money(r.get('net_monthly_basis'))}.")
        steps.append(f"שכר ברוטו חודשי לאחר גילום (גיליון \"גילום נטו לברוטו\"): {_money(r.get('gross_monthly_basis'))}.")
        if typ != "monthly":
            steps.append(f"שכר ברוטו: {amt} × {_money(r.get('gross_monthly_basis'))} ÷ "
                         f"{_money(r.get('net_monthly_basis'))} = {_money(r.get('salary_gross_amount'))} {unit}.")
    else:
        steps.append("השכר נקוב בערכי ברוטו, ולכן לא נדרש גילום.")

    if typ in ("daily", "per_shift"):
        what = "ביום" if typ == "daily" else "במשמרת"
        basis = r.get("salary_hours_basis")
        if basis == "regular":
            regular = next((x for x in lengths if abs(x[0] - day_hours) < 1e-6), None)
            share = ""
            if regular and days_total:
                share = (f" ({regular[1]} מתוך {_days(days_total)} בדפוס העבודה)" if days_total <= 14
                         else f" ({round(regular[1] / days_total * 100)}% מימי העבודה)")
            steps.append(f"השכר מחולק בשעות יום העבודה הרגיל, כלומר אורך היום שחל ברוב ימי העבודה{share}: "
                         f"{_hrs(unit_hours)} שעות {what}.")
        elif basis == "full_day":
            steps.append("השכר מחולק ביום עבודה מלא (8.4 שעות, ובשבוע של שישה ימים 8 שעות), בלי קשר לאורך "
                         f"הימים בפועל: {_hrs(unit_hours)} שעות ביום." if typ == "daily" else
                         "השכר מחולק ביום עבודה מלא (8.4 שעות, ובשבוע של שישה ימים 8 שעות) חלקי מספר המשמרות "
                         f"ביום: {_hrs(unit_hours)} שעות במשמרת.")
        elif basis == "full_day_youth":
            steps.append(f"{YOUTH_DAY}, ולכן השכר מחולק ב-{_hrs(unit_hours)} שעות {what}." if typ == "daily" else
                         f"{YOUTH_DAY}. השכר מחולק בו חלקי מספר המשמרות ביום: {_hrs(unit_hours)} שעות {what}.")
        elif basis == "full_day_youth_18":
            steps.append(f"{YOUTH_DAY}. בחודש זה מלאו לתובע 18 שנה, ולכן השכר מחולק לפי ימים, "
                         f"ב-{_hrs(unit_hours)} שעות {what}.")
        elif basis == "longest_day":
            steps.append("אף יום בשבוע אינו מגיע ליום עבודה מלא, ולכן השכר מחולק באורך היום הארוך ביותר "
                         f"בשבוע העבודה: {_hrs(unit_hours)} שעות {what}.")
        else:
            why = ("אין יום עבודה רגיל (אף אורך יום לא חל ברוב ימי העבודה), ולכן השכר מחולק בממוצע השעות של דפוס העבודה"
                   if basis == "no_regular_day"
                   else "השכר מחולק בממוצע השעות של דפוס העבודה")
            if basis == "average_paid" and typ == "daily" and (cap := float(r.get("daily_pay_covers_hours") or 0)):
                # a global daily wage pays for a full day at most: the average is of the capped hours
                if any(h > cap for h, _ in lengths):
                    why += f", עד {_hrs(cap)} שעות ביום (יום עבודה מלא)"
                paid: dict[float, int] = {}
                for h, n in lengths:
                    paid[min(h, cap)] = paid.get(min(h, cap), 0) + n
                lengths = sorted(paid.items(), key=lambda x: (-x[1], -x[0]))
            if len(lengths) > 1 and typ == "daily":
                parts = " + ".join(f"{_days(c)} × {_hrs(h)} שעות" for h, c in lengths)
                how = f": ({parts}) ÷ {_days(days_total)} = {_hrs(unit_hours)} שעות ביום"
            else:
                how = f": {_hrs(unit_hours)} שעות {what}"
            steps.append(f"{why}{how}.")
    elif str(r.get("salary_hours_basis")).startswith("hourly_full_day_youth"):
        steps.append(_youth_day_value(r, day_hours))
    elif typ == "hourly" and r.get("salary_hours_basis") in ("hourly_full_day", "hourly_longest_day"):
        steps.append("שכר יום הוא השכר השעתי כפול יום עבודה מלא (8.4 שעות, ובשבוע של שישה ימים 8 שעות), בלי "
                     f"קשר לאורך הימים בפועל: {_hrs(day_hours)} שעות." if r.get("salary_hours_basis") == "hourly_full_day"
                     else "אף יום בשבוע אינו מגיע ליום עבודה מלא, ולכן שכר יום הוא השכר השעתי כפול היום הארוך "
                     f"ביותר: {_hrs(day_hours)} שעות.")
    elif r.get("salary_hours_basis") == "monthly_youth":
        steps.append(f"{YOUTH_MONTH}, ולכן השכר מחולק ב-{_hrs(unit_hours)} שעות.")
    elif r.get("salary_hours_basis") == "monthly_youth_18":
        steps.append(f"{YOUTH_MONTH}, ומגיל 18 היא {MONTHLY_HOURS} שעות. בחודש זה מלאו לתובע 18 שנה, ולכן השכר "
                     f"מחולק לפי ימים, ב-{_hrs(unit_hours)} שעות.")
    elif typ == "monthly":
        scope = unit_hours / MONTHLY_HOURS
        steps.append(
            f"שכר חודשי משלם על {MONTHLY_HOURS} שעות במשרה מלאה. היקף המשרה לפי דפוס העבודה הוא {scope * 100:.1f}%, "
            f"ולכן השכר מחולק ב-{_hrs(unit_hours)} שעות." if scope < 0.9995 else
            f"שכר חודשי משלם על {MONTHLY_HOURS} שעות במשרה מלאה, ולכן השכר מחולק ב-{MONTHLY_HOURS} שעות.")

    basis = str(r.get("salary_hours_basis"))
    full = is_full_day(r, day_hours)
    if basis.startswith("monthly_youth") and (full or day_hours > 8):
        steps.append(_youth_day_value(r, day_hours))
    elif typ == "monthly" and day_hours > 0:  # user, 24.12.2026
        steps.append("שכר יום הוא השכר השעתי כפול יום עבודה מלא (8.4 שעות, ובשבוע של שישה ימים 8 שעות), בלי "
                     f"קשר לאורך הימים בפועל: {_hrs(day_hours)} שעות." if full else
                     "אף יום בשבוע אינו מגיע ליום עבודה מלא, ולכן שכר יום הוא השכר השעתי כפול היום הארוך "
                     f"ביותר: {_hrs(day_hours)} שעות.")

    src = r.get("minimum_source")
    if r.get("minimum_applied") and src == "tariff":
        steps.append(f"השכר נמוך מהשכר התעריפי בצו ההרחבה בענף הבנייה{' לעובד שיפוצים' if renovation else ''} (דרגה {r.get('tariff_grade') or 1}: "
                     f"{_money(r.get('minimum_wage_value'))} {unit}), ולכן החישוב נעשה לפי השכר התעריפי.")
    elif r.get("minimum_applied") and src == "cleaning":
        steps.append(f"השכר נמוך משכר המינימום הענפי בענף הניקיון ({_money(r.get('minimum_wage_value'))} {unit}), "
                     "ולכן החישוב נעשה לפיו.")
    elif r.get("minimum_applied") and src == "youth" and r.get("minimum_youth_parts"):
        steps.append(youth_parts_step(r, unit))
    elif r.get("minimum_applied") and src == "youth":
        pct = round(float(r.get("minimum_youth_factor") or 0) * 100)
        steps.append(f"לתובע טרם מלאו 18 שנה, ולכן חל שכר המינימום לנער עובד ({pct}% משכר המינימום): "
                     f"{_money(r.get('minimum_wage_value'))} {unit}. השכר נמוך משכר המינימום, ולכן החישוב נעשה לפיו.")
    elif r.get("minimum_applied"):
        steps.append(f"השכר נמוך משכר המינימום ({_money(r.get('minimum_wage_value'))} {unit}), "
                     "ולכן החישוב נעשה לפי שכר המינימום.")
    else:
        steps.append("השכר גבוה משכר המינימום, ולכן אין השלמה.")

    hourly = r.get("salary_hourly")
    if typ == "hourly":
        steps.append(f"שכר שעתי: {_money(hourly)}.")
    elif unit_hours > 0:
        steps.append(f"שכר שעתי: {_money(r.get('effective_amount'))} ÷ {_hrs(unit_hours)} שעות = {_money(hourly)}.")
    if day_hours > 0:
        steps.append(f"שכר יומי: {_money(hourly)} × {_hrs(day_hours)} שעות = {_money(r.get('salary_daily'))}.")
    steps.append(f"שכר חודשי למשרה מלאה: {_money(hourly)} × {_hrs(month_hours(r))} שעות = {_money(r.get('salary_monthly'))}.")
    return steps


def _consolidate(records: list[dict]) -> list[dict]:
    """Consecutive months with the same salary data form one row (as in the results page)."""
    rows: list[dict] = []
    for rec in sorted(records, key=lambda r: (tuple(r["month"]), r["effective_period_id"])):
        cur = rows[-1] if rows else None
        same = cur is not None and all(rec.get(k) == cur["rec"].get(k) for k in (
            "effective_period_id", "salary_input_amount", "minimum_applied", "effective_amount", "salary_hours_basis"))
        # which minimum was compared matters only when it applied: else two rows looked the same
        if same and rec.get("minimum_applied"):
            same = all(rec.get(k) == cur["rec"].get(k) for k in ("minimum_wage_value", "minimum_source"))
        if same and tuple(rec["month"]) != tuple(cur["last"]):
            cur["last"] = rec["month"]
            cur["n"] += 1
        elif not same:
            rows.append({"rec": rec, "first": rec["month"], "last": rec["month"], "n": 1})
    return rows


def _claim_start(ctx: Ctx):
    starts = [d(w.get("effective_window_start")) for w in ctx.windows.values()]
    starts = [s for s in starts if s]
    return min(starts) if starts else None


def _grossed_up(rec: dict) -> bool:
    return rec.get("salary_input_net_or_gross") == "net" and rec.get("salary_gross_amount") is not None


def _net_gross_note(rows: list[dict]) -> str:
    """Where the gross comes from, and why one net wage has a different gross each year (user, 22.12.2026)."""
    recs = [r["rec"] for r in rows if _grossed_up(r["rec"]) and r["rec"].get("net_to_gross")]
    if not recs:
        return ""
    text = " השכר ברוטו חושב בגיליון \"גילום נטו לברוטו\"."
    by_net: dict = {}
    for rec in recs:
        by_net.setdefault((rec.get("salary_input_type"), rec.get("salary_input_amount"),
                           rec["net_to_gross"].get("weekly_hours")), set()).add(rec.get("salary_gross_amount"))
    if any(len(v) > 1 for v in by_net.values()):
        text += (" גם כשהשכר נטו לא השתנה, השכר ברוטו שונה מעט משנה לשנה, משום שמדרגות המס ושיעורי "
                 "דמי הביטוח הלאומי מתעדכנים.")
    return text


def _month_source(records: list[dict]) -> str:
    """The section behind the 182 monthly hours of a full-time adult (user, 25.12.2026: the section only)."""
    if not any(r.get("salary_input_type") == "monthly" and not str(r.get("salary_hours_basis")).startswith("monthly_youth")
               for r in records):
        return ""
    return f" שעות המשרה המלאה: {rule_source('job_scope', 'full_time', None)}."


def build_salary_sheet(wb, ctx: Ctx, index: int | None = None) -> bool:
    """Add the "תחשיב שכר" sheet (at the tab index given, else last).
    Fills ctx.salary_links {component: range}. False when no salary."""
    start = _claim_start(ctx)
    records = [r for r in ctx.s.get("period_month_records") or []
               if start is None or month_bounds(r["month"])[1] >= start]
    if ctx.keep_expired or not records:
        records = list(ctx.s.get("period_month_records") or [])
    rows = _consolidate(records)
    if not rows:
        return False
    # A column that would stay empty is left out (user, 12.12.2026): minimum wage only when it applied
    minimum = any(r["rec"].get("minimum_applied") for r in rows)
    # A net wage: its gross has a column. Without a minimum wage it is also the wage the rights are
    # calculated by, so the "effective" column would only repeat it.
    as_gross = bool((ctx.inp.get("alternative") or {}).get("net_as_gross"))
    gross = not as_gross and any(_grossed_up(r["rec"]) for r in rows)
    skip = {k for k, shown in (("minimum", minimum), ("gross", gross), ("effective", minimum or not gross)) if not shown}
    cols = [c for c in COLS if c[0] not in skip]
    ws = wb.create_sheet(SHEET, index)
    ws.sheet_view.rightToLeft = True
    ws.sheet_view.showGridLines = False
    n = len(cols)
    last = get_column_letter(n)
    for i, (_, _, w) in enumerate(cols, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.merge_cells(f"A1:{last}1")
    ws["A1"] = f"{ctx.prefix} – תחשיב שכר"
    ws["A1"].font = F_TITLE
    ws["A1"].alignment = A_RIGHT
    ws.row_dimensions[1].height = 27
    ws.merge_cells(f"A2:{last}2")
    parties_cell(ws["A2"], ctx.case_line)
    ws["A2"].alignment = A_RIGHT
    ws.merge_cells(f"A3:{last}3")
    records = [row["rec"] for row in rows]
    youth = youth_rules(records)
    intro = ("השכר שעליו מחושבות הזכויות, לכל תקופה בתקופת התביעה. חודשים רצופים עם אותו שכר מוצגים "
             "בשורה אחת, ואופן החישוב של כל תקופה מפורט מתחת לטבלה."
             + _month_source(records) + (f" {SEE}" if youth else "") + ("" if as_gross else _net_gross_note(rows)))
    ws["A3"] = intro
    ws["A3"].font = F_BODY
    ws["A3"].alignment = A_RIGHT
    ws.row_dimensions[3].height = max(33, 16 * -(-int(len(intro) * 1.15) // sum(w for _, _, w in cols)) + 4)

    r = 5
    for i, (_, label, _) in enumerate(cols, start=1):
        c = ws.cell(r, i, label)
        c.font = F_HEAD
        c.fill = FILL_HEAD
        c.border = B_HEAD
        c.alignment = A_CENTER
    ws.row_dimensions[r].height = 48  # three lines: "שכר חודשי למשרה מלאה (₪)"
    head = r
    r += 1
    for k, row in enumerate(rows, start=1):
        rec = row["rec"]
        net = "נטו" if rec.get("salary_input_net_or_gross") == "net" else "ברוטו"
        vals = {
            "period": f"{k}. {_period(row['first'], row['last'], row['n'])}",
            "input": f"{_money(rec.get('salary_input_amount'))} {UNIT.get(rec.get('salary_input_type'), '')} {net}",
            "gross": rec.get("salary_gross_amount") if _grossed_up(rec) else rec.get("salary_input_amount"),
            "minimum": rec.get("minimum_wage_value") if rec.get("minimum_applied") else None,
            "effective": rec.get("effective_amount"),
            "hourly": rec.get("salary_hourly"),
            "daily": rec.get("salary_daily"),
            "monthly": rec.get("salary_monthly"),
        }
        for i, (key, _, _) in enumerate(cols, start=1):
            c = ws.cell(r, i, vals[key])
            c.font = F_BODY
            c.border = B_CELL
            c.alignment = A_RIGHT if key in ("period", "input") else A_NUM
            if key not in ("period", "input"):
                c.number_format = FMT_MONEY
            if key == "minimum" and vals[key] is not None:
                c.fill = FILL_TOTAL
        r += 1
    last_row = r - 1
    col = {key: get_column_letter(i) for i, (key, _, _) in enumerate(cols, start=1)}
    # Internal link locations: the column (header + values) each right uses, selected on arrival
    col.setdefault("effective", col.get("gross"))
    ctx.salary_links = {key: f"'{SHEET}'!{col[key]}{head}:{col[key]}{last_row}" for key in COMPONENT_NAME}
    ctx.salary_links[""] = f"'{SHEET}'!A{head}:{last}{last_row}"

    r += 1
    ws.merge_cells(f"A{r}:{last}{r}")
    ws.cell(r, 1, "אופן חישוב השכר").font = F_BOLD
    ws.cell(r, 1).alignment = A_RIGHT
    r += 1
    width = sum(w for _, _, w in cols)
    for k, row in enumerate(rows, start=1):
        ws.merge_cells(f"A{r}:{last}{r}")
        h = ws.cell(r, 1, f"{k}. {_period(row['first'], row['last'], row['n'])}")
        h.font = F_BOLD
        h.alignment = A_RIGHT
        r += 1
        for step in calc_steps(row["rec"], as_gross, bool(renovation_grade(ctx.inp))):
            ws.merge_cells(f"A{r}:{last}{r}")
            c = ws.cell(r, 1, step)
            c.font = F_BODY
            c.alignment = A_RIGHT
            lines = max(1, -(-int(len(step) * 1.15) // width))
            ws.row_dimensions[r].height = max(18, 15 * lines + 4)
            r += 1
        r += 1
    ws.merge_cells(f"A{r}:{last}{r}")
    ws.cell(r, 1, "חודש חלקי מופיע לפי השכר שחל בו. החישוב נעשה ללא עיגול ביניים; הסכומים מוצגים בעיגול לאגורה.")
    ws.cell(r, 1).font = F_NOTE
    ws.cell(r, 1).alignment = A_RIGHT
    if youth:
        r = write_youth_sources(ws, r + 2, last, width, records)
    ws.print_title_rows = f"{head}:{head}"
    ws.print_area = f"A1:{last}{r}"
    setup_print(ws, True, ctx, "תחשיב שכר", ctx.prefix)
    return True
