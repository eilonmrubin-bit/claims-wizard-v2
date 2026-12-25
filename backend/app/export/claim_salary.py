"""The salary paragraphs of the statement of claim (user wording, 10.12.2026).

One salary tier and one work pattern for the whole claim, above the minimum wage:
the wage as paid, how it converts to an hourly wage (a net wage is grossed up per tax year,
claim_net_gross), and the
gross hourly, daily and monthly values the claim is built on. Every salary type
(daily, per shift, hourly, monthly), net or gross, global or not ("גלובלי" is written only
for a daily / per-shift wage marked global; a monthly wage is always global and says
nothing).

- All days of the pattern alike: the salary paragraph states the day's hours, then a
  paragraph with the gross values; the work-hours paragraph stays as it is.
- Days of different lengths (weekly or cyclic pattern, one shift a day): the salary
  sentence, the pattern by kind of day (א', ב'), then the basis of the claim (the main
  work pattern = the regular day, or the pattern average with how it was reached) and the
  gross values.

Anything else (several tiers or patterns, below the minimum, a global wage capped at a
full day, a statistical pattern) returns None and the general sentences stay.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.export import claim_wording as W
from app.export.claim_periods import (  # noqa: F401  (E, EMPH_* re-exported)
    DAY_WORDS, EMPH_CLOSE, EMPH_OPEN, E, absence_divisor, average_explained, day_lengths, day_type_list, money, num,
    scope_txt,
)


from app.export.claim_net_gross import is_fixed, net_basis, net_with_basis, ref as gross_up_ref  # noqa: E402

from app.export.salary_sheet import is_full_day  # noqa: E402


def money3(x: float) -> str:
    """An hourly wage derived from a daily one: three decimals, as in the office's claims."""
    return f"{x:,.3f}"


def hourly_txt(x: float) -> str:
    """Three decimals when the third one is not zero (a wage derived from a daily one), else two."""
    return money3(x) if abs(round(x, 3) - round(x, 2)) > 1e-9 else f"{x:,.2f}"


def _join(parts: list[str]) -> str:
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " ו" + parts[-1]


def _gross_values(hourly, daily, monthly, base_hours, scope, typ, day_basis) -> list[str]:
    """The gross hourly, daily and monthly values, as in the user's Yasser sentence (12.12.2026)."""
    return [
        f"{W.HOURLY} (ברוטו) על {E(money3(hourly) + ' ₪')}",
        f"{W.DAILY} ({day_basis}) על {E(money(daily) + ' ₪')} (ברוטו)",
        (f"שכר יסוד חודשי למשרה מלאה (לפי {num(base_hours)} שעות) על {E(money(monthly) + ' ₪')} (ברוטו)"
         if typ == "monthly" and scope < 0.9995 else
         f"שכר יסוד חודשי (לפי {num(base_hours)} שעות) על {E(money(monthly) + ' ₪')} (ברוטו)"),
    ]


def _all_values(*parts) -> str:
    """ "a, b, c ו-d": the last value joined by "ו"."""
    flat = [x for p in parts for x in (p if isinstance(p, list) else [p])]
    return _join(flat)


def _monthly_first(tier: dict, pattern: dict, amt: float, n: str, scope: float) -> str:
    """A monthly wage. Cut for every absence (user decision 10.12.2026): "שכרו של התובע נקבע
    על בסיס גלובלי חודשי של 10,000 ₪ לחודש עבודה מלא בשבוע עבודה בן שישה ימים, כאשר בגין
    כל יום היעדרות הפחיתה הנתבעת משכרו 1/24 מהשכר החודשי (קרי, 416.67 ₪ ליום)"."""
    div = absence_divisor(tier)
    if div is None:
        sc = f" בהיקף משרה של {scope_txt(scope)}" if scope < 0.9995 else ""
        return f"בפועל, {W.EARNED} שכר חודשי{n} של {money(amt)} ₪{n}{sc}."
    days = len(pattern.get("work_days") or [])
    week = (f" בשבוע עבודה בן {DAY_WORDS[days]}" if pattern.get("pattern_type") in (None, "", "weekly", "weekly_simple")
            and days in DAY_WORDS else "")
    return (f"{W.WAGE} נקבע על בסיס גלובלי חודשי של {money(amt)} ₪{n} לחודש עבודה מלא{week}, "
            f"כאשר בגין כל יום היעדרות {W.REDUCED} 1/{num(div)} מהשכר החודשי "
            f"(קרי, {money(amt / div)} ₪{n} ליום).")


@dataclass
class SalarySection:
    before: list[str]                         # replace "בפועל, השתכר התובע ..."
    pattern: tuple[str, list[str], str] | None  # lead-in + items + weekly total, replaces "ככלל, עבד התובע ..."
    after: list[str]                          # after the pattern paragraph(s)


def full_day_clause(day_h: float, minor: bool = False) -> str:
    """The basis of a day's value: a legal full day (user decision 20.12.2026); a minor's is 8 hours."""
    if minor:
        return f"על בסיס יום עבודה מלא בן {num(day_h)} שעות לעובד שטרם מלאו לו 18 שנה"
    week = "6 ימים" if abs(day_h - 8) < 0.005 else "5 ימים"
    return f"על בסיס יום עבודה מלא בן {num(day_h)} שעות (בשבוע עבודה בן {week})"


def salary_section(tier: dict, records: list[dict], pattern: dict, sources: dict,
                   gross_up_letter: str | None = None, facts: dict | None = None) -> SalarySection | None:
    typ = tier.get("type")
    if typ not in ("daily", "per_shift", "hourly", "monthly"):
        return None
    rel = [r for r in records if float(r.get("salary_hourly") or 0) > 0]
    if not rel or any(r.get("minimum_applied") for r in rel):
        return None
    # A net wage is grossed up per tax year: its gross values differ between years even when
    # the wage did not change. Then the gross values are given by year in the gross-up section.
    NET_TO_GROSS = net_basis(rel, gross_up_letter)  # the case's gross-up method (bracket / fixed 12%)
    GROSS_UP_REF = gross_up_ref(gross_up_letter)
    # the net-basis sentence already says "משכך" (user's wording, 15.12.2026)
    THEN = "משכך, " if is_fixed(rel) else "לפיכך, "

    fixed = is_fixed(rel)
    f = facts or {}  # layer 8 WageInputFacts (presentation_facts)
    by_year = bool(f.get("by_year"))
    if not f.get("one_wage"):
        return None
    lengths = day_lengths(pattern, sources)
    if not lengths:
        return None
    r0 = rel[0]
    hourly = float(f["gross_hourly"])
    daily = float(f["gross_daily"])
    monthly = float(f["gross_monthly"])
    base_hours = float(f["month_hours"])
    day_h = float(f["day_length"])
    net_hourly = float(f.get("net_hourly") or 0)
    covers = r0.get("daily_pay_covers_hours")
    if typ in ("daily", "per_shift") and covers is not None and day_h >= float(covers) - 0.005 \
            and max(lengths) > float(covers) + 0.005:
        return None  # a global wage capped at a full day: the day was longer
    basis = r0.get("salary_hours_basis") or ""
    # A day's value from a legal full day (user decision 20.12.2026): daily / per-shift wage
    # ÷ 8 or 8.4, hourly wage × 8 or 8.4, whatever the pattern's day lengths
    # and of a monthly one (user, 24.12.2026)
    by_full_day = typ == "monthly" or basis in ("full_day", "full_day_youth", "hourly_full_day", "longest_day",
                                                 "hourly_full_day_youth", "hourly_longest_day")
    varying = len({round(h, 4) for h in lengths}) > 1
    # one day length that is not the full day the wage was divided by (e.g. 9 h days ÷ 8.4)
    day_differs = by_full_day and not varying and abs(day_h - lengths[0]) > 0.005
    by_average = varying and not by_full_day and (
        typ == "hourly" or tier.get("day_hours_basis") == "average"
        or bool(r0.get("no_regular_day")))
    net = tier.get("net_or_gross") == "net"
    n = " נטו" if net else ""
    glob = " גלובלי" if tier.get("is_global") and typ in ("daily", "per_shift") else ""
    amt = float(tier.get("amount") or 0)
    scope = float(f.get("job_scope") or 1) if typ == "monthly" else 1.0
    shift_h = float(f["unit_hours"]) if typ == "per_shift" else None
    h = f"כ-{num(day_h)}" if by_average else num(day_h)

    # The gross values: hourly, daily, monthly
    if typ == "monthly" and scope < 0.9995:
        v_hourly = f"{W.HOURLY_WAGE_GROSS} (לפי {num(base_hours * scope)} שעות בחודש) על {E(money3(hourly) + ' ₪')}"
        v_monthly = f"שכר יסוד חודשי ברוטו למשרה מלאה (לפי {num(base_hours)} שעות) על {E(money(monthly) + ' ₪ ברוטו')}"
    else:
        youth = f" (לפי {num(base_hours)} שעות בחודש)" if basis == "monthly_youth" else ""
        v_hourly = f"{W.HOURLY_WAGE_GROSS}{youth} על {E(money3(hourly) + ' ₪')}"
        v_monthly = f"שכר יסוד חודשי ברוטו (לפי {num(base_hours)} שעות) על {E(money(monthly) + ' ₪ ברוטו')}"
    day_basis = (f"לפי ממוצע של {h} שעות עבודה" if by_average else
                 f"לפי יום עבודה מלא בן {h} שעות" if day_differs else f"לפי {h} שעות עבודה")
    v_daily = f"{W.DAILY} ({day_basis}) על {E(money(daily) + ' ₪ ברוטו')}"
    values = {"hourly": v_hourly, "daily": v_daily, "monthly": v_monthly}
    # Gross input: its own value and the hourly wage already stated are not repeated
    if net:
        listed = ["hourly", "daily", "monthly"]
    else:
        listed = [k for k in ("hourly", "daily", "monthly") if k != typ and not (
            k == "hourly" and typ in ("daily", "per_shift")) and not (k == "monthly" and typ == "monthly" and scope >= 0.9995)]

    if not varying:
        # User 12.12.2026: every salary value in ONE sentence, for all salary types
        if typ == "daily" and day_differs:
            first = (f"בפועל, {W.EARNED} שכר יומי{glob}{n} של {money(amt)} ₪{n} ליום עבודה בן "
                     f"{num(lengths[0])} שעות עבודה. {W.CLAIM_BASIS} "
                     f"{full_day_clause(day_h, basis == 'full_day_youth')}.")
        elif typ == "daily":
            first = f"בפועל, {W.EARNED} שכר יומי{glob}{n} של {money(amt)} ₪{n} ליום עבודה בן {h} שעות עבודה."
        elif typ == "per_shift":
            first = f"בפועל, {W.EARNED} שכר{glob}{n} של {money(amt)} ₪{n} למשמרת בת {num(shift_h)} שעות עבודה."
        elif typ == "hourly":
            first = f"בפועל, {W.EARNED}, בשירות הנתבעת, שכר שעתי{n} של {money(amt)} ₪{n} לשעה."
        else:
            first = _monthly_first(tier, pattern, amt, n, scope)
        # A reference to an appendix always ends its paragraph; what follows is a new paragraph
        # (user, 16.12.2026)
        before = [first]
        if typ in ("daily", "per_shift"):
            if net and by_year:
                before += [f"{NET_TO_GROSS}.", f"{THEN}עמד {W.HOURLY_WAGE} על {money3(net_hourly)} ₪ נטו "
                              f"לשעה, ו{W.WAGE_GROSS} בכל שנת מס {GROSS_UP_REF}."]
            elif net:
                before += [f"{NET_TO_GROSS}.", THEN + _all_values(
                    f"עמד {W.HOURLY_WAGE} על {money3(net_hourly)} ₪ נטו לשעה",
                    _gross_values(hourly, daily, monthly, base_hours, scope, typ, day_basis)) + "."]
            else:
                before.append("משכך, " + _join(
                    [f"עמד {W.HOURLY_WAGE} על {E(money3(hourly) + ' ₪ לשעה')}"]
                    + [values[k] for k in listed]) + ".")
        elif net and by_year:
            before.append(f"{NET_TO_GROSS}.")
        elif net:
            g = _gross_values(hourly, daily, monthly, base_hours, scope, typ, day_basis)
            before += [f"{NET_TO_GROSS}.", THEN + _all_values(["עמד " + g[0]] + g[1:]) + "."]
        elif listed:
            before.append("משכך, עמד " + _join([values[k] for k in listed]) + ".")
        return SalarySection(before, None, [])

    listing = day_type_list(pattern, sources)
    if listing is None:
        return None
    if typ == "daily":
        first = f"בפועל, {W.EARNED} שכר יומי{glob}{n} של {money(amt)} ₪{n} ליום עבודה."
    elif typ == "per_shift":
        first = f"בפועל, {W.EARNED} שכר{glob}{n} של {money(amt)} ₪{n} למשמרת."
    elif typ == "hourly":
        first = f"בפועל, {W.EARNED}, בשירות הנתבעת, שכר שעתי{n} של {money(amt)} ₪{n} לשעה."
    else:
        first = _monthly_first(tier, pattern, amt, n, scope)
    longest = not is_full_day(r0, day_h) if typ == "monthly" else basis.endswith("longest_day")
    if by_full_day and not longest:
        clause = full_day_clause(day_h, basis in ("full_day_youth", "monthly_youth", "hourly_full_day_youth"))
    elif by_average:
        # a global daily wage pays for a full day at most, so the average is of the capped hours
        cap = float(covers) if basis == "average_paid" and covers is not None else None
        over = cap is not None and max(lengths) > cap + 0.005
        most = f", עד {num(cap)} שעות ביום" if over else ""
        clause = (f"על בסיס ממוצע שעות העבודה {W.WORK_PATTERN}{most} (קרי, עבודה בהיקף ממוצע של {h} שעות ביום: "
                  f"{average_explained([min(x, cap) for x in lengths] if over else lengths)})")
    elif typ == "per_shift":
        clause = f"על בסיס {W.MAIN_PATTERN} (קרי, משמרת בהיקף של {num(shift_h)} שעות)"
    else:
        clause = f"על בסיס {W.MAIN_PATTERN} (קרי, עבודה בהיקף של {h} שעות ביום)"
    if net:
        # User's wording (12.12.2026, Yasser): the basis, then ONE sentence with the net hourly
        # wage and the gross values; only the gross values are emphasised
        basis = (f"{W.CLAIM_BASIS} על ערכי ברוטו {W.TO_GROSS_FIXED} "
                 f"הוספת 12% משכר זה וכן {clause}." if fixed else
                 net_with_basis(clause, records, gross_up_letter))
        lead_net = ([f"עמד {W.HOURLY_WAGE} על {money3(net_hourly)} ₪ נטו לשעה"]
                    if typ in ("daily", "per_shift") else [])
        if by_year:
            if lead_net:
                return SalarySection([first], listing, [basis, THEN + lead_net[0]
                                                        + f", ו{W.WAGE_GROSS} בכל שנת מס {GROSS_UP_REF}."])
            return SalarySection([first], listing, [basis])
        gross = _gross_values(hourly, daily, monthly, base_hours, scope, typ, day_basis)
        if not lead_net:
            gross = ["עמד " + gross[0]] + gross[1:]
        return SalarySection([first], listing, [basis, THEN + _all_values(*lead_net, gross) + "."])
    else:
        basis = f"{W.CLAIM_BASIS} {clause}."
        vals = [values[k] for k in listed]
        if typ in ("daily", "per_shift"):
            vals = [f"עמד {W.HOURLY_WAGE} על {E(money3(hourly) + ' ₪ לשעה')}"] + vals
        elif vals:
            vals[0] = "עמד " + vals[0]
        if vals:  # one sentence with every value (user, 12.12.2026)
            basis += " משכך, " + _join(vals) + "."
    return SalarySection([first], listing, [basis])
