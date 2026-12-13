"""Statement of claim: the section "גילום שכר הנטו לשכר ברוטו" (user decisions 13.12.2026).

A net wage is grossed up per month (net-to-gross SKILL), grouped into periods in which the
wage and the tax data did not change. The section states the agreement and the legal basis,
the worker's data and the assumptions, and a short summary table; the full calculation per
period (reg. 3(a) + First Schedule) is in the Excel appendix, cited by its letter (user,
13.12.2026: the chapter was half the claim). Only the claim period.
"""

from __future__ import annotations

from app.export.claim_periods import money, num
from app.export.net_gross import (
    MARITAL, RESIDENCY, UNIT, GrossUpRow, gross_up_rows, span_txt,
)

HEADING = "גילום שכר הנטו לשכר ברוטו:"
# Referred to from the salary paragraphs (claim_salary, claim_docx_periods)
REF = 'כמפורט בפרק "גילום שכר הנטו לשכר ברוטו" להלן'
NET_BASIS = f"התובע יבסס תביעתו על ערכי ברוטו וימיר את שכר הנטו שקיבל לשכר ברוטו בדרך של גילום, {REF}"
# A fixed 12% chosen for the case (user, 13.12.2026): the office's former wording, no chapter
FIXED_NET_BASIS = "התובע יבסס תביעתו על ערכי ברוטו וימיר שכר הנטו שקיבל לשכר ברוטו על דרך הוספת 12% משכר זה"


def is_fixed(records: list[dict] | None) -> bool:
    """True when the case's net wage is grossed up by a fixed 12% (personal_details.net_to_gross_method)."""
    return any(r.get("net_to_gross_method") == "fixed_12" for r in records or [])


def net_basis(records: list[dict] | None) -> str:
    """The sentence the salary paragraphs open a net wage with, per the case's gross-up method."""
    return FIXED_NET_BASIS if is_fixed(records) else NET_BASIS

AGREEMENT = (
    "בין הצדדים הוסכם על שכר נטו, כך שהנתבעת נטלה על עצמה לשאת בכל הניכויים מהשכר, לרבות מס הכנסה, "
    "דמי ביטוח לאומי, דמי ביטוח בריאות וחלק העובד בהפרשות לפנסיה. משכך, חלק העובד בהפרשות לפנסיה "
    "הוא חלק משכרו של התובע, ונכלל בגילום."
)
# Only when the form says there was no notice to the employee (user, 13.12.2026; Toma, Cohen)
NO_NOTICE = (
    "משלא נערך בין הצדדים הסכם בכתב ולא נמסרה לתובע הודעה "
    "על תנאי העבודה, הנטל להוכיח כי ההסכמה על שכר נטו לא כללה את חלק העובד בהפרשות מוטל על הנתבעת, "
    "וככל שרצתה לשנות הסכמה זו, היה עליה לעשות כן במפורש ובכתב (סע\"ש (אזורי חי') 597-03-19 תומא נ' "
    "עבדאללה (16.5.2021); סע\"ש (אזורי נצ') 27940-03-20 כהן נ' חוות עמוד בע\"מ (24.12.2025))."
)
LEGAL = (
    "כאשר הוסכם על שכר נטו, יש לחשב את זכויות העובד על בסיס השכר ברוטו המתאים לשכר הנטו, ולשם כך "
    "יש להמיר את שכר הנטו לשכר ברוטו \"בזמן אמת\", קרי, לפי שיעורי המס והניכויים שחלו בכל תקופה "
    "(ע\"ע (ארצי) 3393-02-17 יונתן גב – ג.מ. מעיין אלפיים (07) בע\"מ (24.6.2018)). הסכמה על שכר נטו "
    "היא הסכמה לגיטימית, ובמסגרתה נושא המעסיק בניכויים מהשכר בהתאם להסכמת הצדדים "
    "(ע\"ע (ארצי) 47662-06-25 חואגרה (31.5.2026)). בשכר נטו סכום הנטו קבוע, והשכר ברוטו משתנה "
    "בהתאם לשיעורי המס ולנתוניו האישיים של העובד (ע\"ע (ארצי) 272/06 משה אוחנון נ' קליניק שיווק מזון "
    "(1986) בע\"מ (23.7.2007)). התחייבות לשכר נטו אינה משנה את חבות העובד במס, אך המעסיק נושא בנטל "
    "הכלכלי של המס ומבטיח לעובד את סכום הנטו המוסכם (בג\"ץ 1631/08 ניצנים ניהול והשמה (2003) בע\"מ "
    "נ' רשות המסים בישראל (23.11.2011))."
)
MECHANISM = (
    "הגילום אינו נעשה במקדם קבוע. השכר ברוטו הוא השכר שממנו, לאחר ניכוי מס הכנסה וניכויי החובה, "
    "נותר בידי העובד בדיוק שכר הנטו. המס ממשכורת חודשית מחושב לפי תקנה 3(א) לתקנות מס הכנסה (ניכוי "
    "ממשכורת ומשכר עבודה), התשנ\"ג-1993, ותוספת א' לתקנות: משכורת החודש מוכפלת ב-12, המס מחושב לפי "
    "סעיפים 121 ו-121ב לפקודת מס הכנסה (מדרגות המס של שנת המס), מובאות בחשבון נקודות הזיכוי, והמס "
    "המתקבל מחולק ב-12. כאשר הגילום מעביר את השכר למדרגת מס נוספת, המס מחושב בנפרד לכל מדרגה (וראו: "
    "נ' רטנר וי' רטנר מיסוי שכר – מס הכנסה וביטוח לאומי (2026), פרק 15: גילום מס)."
)


def _basis_sentence(rows: list[GrossUpRow]) -> str:
    """How the monthly net was found: the wage × the units of a month of the pattern."""
    types = {r.input_type for r in rows}
    if types == {"monthly"}:
        return "שכר הנטו החודשי הוא שכרו החודשי של התובע כפי ששולם."
    if len(types) == 1 and len({round(x.units_per_month or 0, 4) for x in rows}) == 1:
        typ = types.pop()
        r = rows[0]
        units = r.units_per_month or 0.0
        if typ == "daily":
            per_week = r.weekly_hours / r.avg_day_hours if r.avg_day_hours else 0
            return (f"שכר הנטו החודשי חושב לפי שכרו היומי נטו של התובע כפול מספר ימי העבודה בחודש לפי "
                    f"דפוס עבודתו: {num(per_week)} ימים בשבוע × 52 שבועות ÷ 12 חודשים = כ-{num(units)} ימים בחודש.")
        if typ == "per_shift":
            per_week = r.weekly_hours / r.avg_shift_hours if r.avg_shift_hours else 0
            return (f"שכר הנטו החודשי חושב לפי שכרו של התובע למשמרת (נטו) כפול מספר המשמרות בחודש לפי "
                    f"דפוס עבודתו: {num(per_week)} משמרות בשבוע × 52 שבועות ÷ 12 חודשים = כ-{num(units)} משמרות בחודש.")
        return (f"שכר הנטו החודשי חושב לפי שכרו השעתי נטו של התובע כפול מספר שעות העבודה בחודש לפי "
                f"דפוס עבודתו: {num(r.weekly_hours)} שעות בשבוע × 52 שבועות ÷ 12 חודשים = כ-{num(units)} שעות בחודש.")
    return ("שכר הנטו החודשי חושב לפי שכרו נטו של התובע כפול היקף עבודתו החודשי לפי דפוס עבודתו "
            "(שעות, ימים או משמרות בשבוע × 52 שבועות ÷ 12 חודשים).")


def data_sentences(rows: list[GrossUpRow], inp: dict) -> list[str]:
    """The worker's data and the assumptions of the calculation."""
    r0 = rows[0]
    personal = inp.get("personal_details") or {}
    marital = MARITAL.get(personal.get("marital_status") or "") or "[מצב משפחתי]"
    points = num(r0.credit_points) if r0.credit_points > 0 else "אין"
    return [
        f"נתוני התובע לצורך התחשיב: מעמד לעניין ביטוח לאומי – {RESIDENCY.get(r0.residency, '')}; "
        f"מצב משפחתי – {marital}; נקודות זיכוי – {points}.",
        # user 13.12.2026: a fact line of its own, not only an assumption
        "במהלך תקופת עבודתו בשירות הנתבעת לא היו לתובע הכנסות נוספות מלבד שכרו מהנתבעת, ולפיכך חושב "
        "המס על שכר זה בלבד.",
        "הנחות התחשיב: השכר ברוטו כולל את חלק העובד בהפרשות לפנסיה "
        "(כחלק משכרו), ואינו כולל הטבות, שווי או רכיבים שאינם שכר; הפרשות המעסיק לפנסיה ולפיצויים אינן "
        "חלק מהשכר ברוטו. מהמס נוכה זיכוי בשיעור 35% מחלק העובד בהפרשות לפנסיה (סעיף 45א לפקודת מס הכנסה).",
        _basis_sentence(rows),
    ]


def salary_periods(rows: list[GrossUpRow]) -> list[list[GrossUpRow]]:
    """Consecutive rows with the same net wage: one line in the claim (user, 13.12.2026)."""
    out: list[list[GrossUpRow]] = []
    for r in rows:
        if out and (out[-1][-1].input_amount, out[-1][-1].input_type) == (r.input_amount, r.input_type):
            out[-1].append(r)
        else:
            out.append([r])
    return out


def _avg(group: list[GrossUpRow], get) -> float:
    w = [max(1, len(r.months)) for r in group]
    return sum(get(r) * n for r, n in zip(group, w)) / sum(w)


def table_rows(rows: list[GrossUpRow]) -> tuple[list[str], list[int], list[list[str]]]:
    """The summary table: one line per period of the same net wage, the gross and the monthly
    deductions as the month-weighted average of that period (user, 13.12.2026: simple to read;
    period averages as in סע"ש 36367-06-20 בלנגה). Every month is still grossed up by its own
    tax year; the per-year calculation is in the appendix."""
    head = ["תקופה", "השכר נטו", "השכר ברוטו (ממוצע)", "מס הכנסה לחודש", "ב\"ל ובריאות לחודש",
            "פנסיה (עובד) לחודש"]
    widths = [1500, 1300, 1500, 1200, 1200, 0]
    body = []
    for g in salary_periods(rows):
        unit = UNIT.get(g[0].input_type, "")
        first, last = g[0], g[-1]
        span = span_txt(first) if len(g) == 1 and first.first == first.last else \
            f"{span_txt(first).split('–')[0]}–{span_txt(last).split('–')[-1]}"
        avg = "" if len(g) == 1 else "כ-"
        body.append([span, f"{money(first.input_amount)} {unit}".strip(),
                     f"{avg}{money(_avg(g, lambda r: r.gross_amount))} {unit}".strip(),
                     avg + money(_avg(g, lambda r: r.income_tax)),
                     avg + money(_avg(g, lambda r: r.national_insurance + r.health)),
                     avg + money(_avg(g, lambda r: r.employee_pension))])
    return head, widths, body


def net_gross_section(b) -> None:
    """Insert the section right before "העילות:" (after the normative framework)."""
    from app.export.claim_docx import d
    from app.export.claim_docx_periods import TABLE_INDENT, TEXT_WIDTH
    c, dd = b.c, b.doc
    win = next((w for w in (c.s.get("limitation_results") or {}).get("windows", [])
                if w.get("type_id") == "general"), None)
    start = d(win.get("effective_window_start")) if win else None
    rows = gross_up_rows(c.s.get("period_month_records") or [], start)
    causes = dd.starts("העילות:")
    if not rows or causes is None:
        return
    head, widths, body = table_rows(rows)
    widths[-1] = TEXT_WIDTH - TABLE_INDENT - sum(widths)
    agreement = AGREEMENT + (" " + NO_NOTICE if c.cd.get("no_employment_notice") is True else "")
    new = [b.heading(HEADING), b.item(agreement), b.item(LEGAL), b.item(MECHANISM)]
    new += [b.item(x) for x in data_sentences(rows, c.s.get("input") or {})]
    letter = b.c.letters.get("net_gross")
    where = f"בנספח {letter}" if letter else "בנספח החישובים, בגיליון \"גילום נטו לברוטו\""
    new.append(b.item("להלן ריכוז הגילום לכל תקופת שכר (בש\"ח). כל חודש גולם לפי שיעורי המס והניכויים של אותו חודש, ובטבלה מוצג הממוצע לתקופה. "
                      f"התחשיב המלא לכל שנת מס, מהנטו אל הברוטו ובחזרה, מפורט {where}:"))
    new.append(b.build_table(head, widths, body))
    dd.insert_before(causes, new)
