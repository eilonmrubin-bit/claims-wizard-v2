"""The paragraphs of the causes of action, each with its affidavit version beside it (claim_voice.py,
affidavit SKILL §0.4). The builder (claim_docx.py) decides which ones the case has; the wording lives
here. The affidavit side: "כאמור לעיל" → "כמפורט לעיל", an entitlement or a legal conclusion opens
"בהתאם לייעוץ משפטי שקיבלתי", and the calculations are the lawyer's (table approved by the user,
22.12.2026).
"""

from __future__ import annotations

import re
from calendar import monthrange

from .claim_voice import ADVICE, fixed, say
from .legal_text import legal_text

ENTITLED = fixed("משכך, זכאי התובע", f"משכך, ו{ADVICE}, אני זכאי")
ENTITLED_ = fixed("משכך זכאי התובע", f"משכך, ו{ADVICE}, אני זכאי")
THEREFORE = fixed("לפיכך, זכאי התובע", f"לפיכך, ו{ADVICE}, אני זכאי")
ALSO_BY_ORDER = fixed("בנוסף, בהתאם לצו ההרחבה זכאי התובע", f"בנוסף, {ADVICE} ולצו ההרחבה, אני זכאי")
ALSO_BY_SECTION_9 = fixed("בנוסף, בהתאם לסעיף 9 לצו ההרחבה זכאי התובע",
                          f"בנוסף, {ADVICE} ולסעיף 9 לצו ההרחבה, אני זכאי")
WAS_ENTITLED = fixed("התובע היה זכאי", f"{ADVICE}, הייתי זכאי")
ONE_MONTH_OF_WORK = fixed("חודש עבודתו", "חודש עבודתי")
REGULAR_WAGE_THEN = fixed("(שכרו הרגיל בתקופה זו)", "(שכרי הרגיל בתקופה זו)")
PAID_BY_DEFENDANT = fixed("ששילמה הנתבעת", "ששילמה לי הנתבעת")
FICTITIOUS_COMPONENT = fixed("(למרות שרשמה רכיב פיקטיבי זה בתלושי השכר)", "(למרות שרשמה רכיב זה בתלושי השכר)")

# ---------------------------------------------------------------- the base of a contributions cause
IN_ALL_EMPLOYMENT = fixed("בכל תקופת עבודתו", "בכל תקופת עבודתי")
DURING_EMPLOYMENT = fixed("במהלך תקופת עבודתו", "במהלך תקופת עבודתי")
ALL_EMPLOYMENT = fixed("במהלך כל תקופת עבודתו", "במהלך כל תקופת עבודתי")
LAST_MONTHS_OF_WORK = fixed("החודשים האחרונים לעבודתו", "החודשים האחרונים לעבודתי")


def monthly_base(hourly: bool) -> str:
    """User's wording, 24.12.2026; claim_xrefs puts the number of the wage paragraph."""
    full = " (שכר יסוד למשרה מלאה)" if hourly else ""
    return say(f"כמפורט בפירוט שכרו לעיל, היה שכרו החודשי של התובע{full} כדלהלן:",
               f"כמפורט בפירוט שכרי לעיל, היה שכרי החודשי{full} כדלהלן:")


AVERAGE_WAGE_CEILING = "השכר הממוצע במשק, תקרת ההפרשה לפי צו ההרחבה"
# metal, more than 20 workers: the industry pension order of 2006
DOUBLE_WAGE_CEILING = "פעמיים השכר הממוצע במשק, תקרת ההפרשה לפי צו ההרחבה הענפי"


def ceiling_parts(capped: list[dict]) -> str:
    """The months employed in part whose ceiling is the same part (user, 24.12.2026: with the
    detail): "חודש 10.2023 – 7 ימים מתוך 31". "" when every capped month is a whole one."""
    out = []
    for it in capped:
        y, m = (int(x) for x in it["month"])
        days, n = it.get("wage_ceiling_days") or 0, monthrange(y, m)[1]
        text = f"חודש {m:02d}.{y} – {'יום אחד' if days == 1 else f'{days} ימים'} מתוך {n}"
        if 0 < days < n and text not in out:
            out.append(text)
    return ", ".join(out)


def ceiling_note(capped: list[dict], double: bool = False) -> str:
    parts = ceiling_parts(capped)
    return f" ({DOUBLE_WAGE_CEILING if double else AVERAGE_WAGE_CEILING}" + (f"; בחודש עבודה חלקי התקרה יחסית: {parts}" if parts else "") + ")"


def total_base(barred: bool, for_cause: bool = False) -> str:
    """for_cause: the severance contributions (user's wording, 24.12.2026)."""
    left = " שטרם התיישנה" if barred else ""
    if for_cause:
        return say(f"משכך, שכר היסוד הכולל של התובע בכל תקופת עבודתו{left}, הרלוונטית לרכיב תביעה זה, היה כדלהלן:",
                   f"משכך, שכר היסוד הכולל שלי בכל תקופת עבודתי{left}, הרלוונטית לרכיב תביעה זה, היה כדלהלן:")
    return say(f"שכר היסוד הכולל של התובע בכל תקופת עבודתו{left} היה כדלהלן:",
               f"שכר היסוד הכולל שלי בכל תקופת עבודתי{left} היה כדלהלן:")


# ---------------------------------------------------------------- wages
UNPAID_WAGES = fixed("כאמור לעיל, הלינה הנתבעת את שכר עבודתו של התובע.",
                     "כמפורט לעיל, הנתבעת לא שילמה לי את שכר עבודתי.")


UNTIL_18 = "עד שמלאו לתובע 18 שנה"


def below_minimum(below: str) -> str:
    mine = below.replace(UNTIL_18, "עד שמלאו לי 18 שנה")
    return say(f"שכרו של התובע נפל {below} בחודשים המפורטים להלן, ולכן זכאי הוא להשלמת שכרו, כדלהלן:",
               f"{ADVICE}, נפל שכרי {mine} בחודשים המפורטים להלן, ולכן אני זכאי להשלמת שכרי, כדלהלן:")


def holiday_hours_included() -> str:
    """After below_minimum: the hours of a monthly wage include its holidays (user, 25.12.2026)."""
    return say(" במניין השעות נכללות גם שעות החגים, שמשכורתו החודשית של התובע שולמה גם בעדן.",
               " במניין השעות נכללות גם שעות החגים, שמשכורתי החודשית שולמה גם בעדן.")


def early_deposits(age: int, amount: str) -> str:
    """Section 14 holds: what was deposited before the order's age, on account (severance/SKILL.md)."""
    return say(f"בניכוי סכומים שהפקידה הנתבעת לפני שמלאו לתובע {age} שנה, על חשבון הפיצויים: {amount} ₪",
               f"בניכוי סכומים שהפקידה הנתבעת לפני שמלאו לי {age} שנה, על חשבון הפיצויים: {amount} ₪")


def permit_deduction(span: str, amount: str) -> str:
    return say(f"כמפורט לעיל, ניכתה הנתבעת שלא כדין משכר התובע את עלות אישורי העבודה, וזאת {span}, "
               f"ובעלות חודשית נומינלית של {amount} ₪.",
               f"כמפורט לעיל, ניכתה הנתבעת משכרי את עלות אישורי העבודה, וזאת {span}, "
               f"ובעלות חודשית נומינלית של {amount} ₪.")


PERMIT_REFUND = fixed("משכך, זכאי התובע להשלמת שכר ולהחזר הכספים שנוכו משכרו שלא כדין, כדלהלן:",
                      f"משכך, ו{ADVICE}, אני זכאי להשלמת שכר ולהחזר הכספים שנוכו משכרי שלא כדין, כדלהלן:")

# ---------------------------------------------------------------- overtime
WAGE_PAID = fixed("השכר ששילמה הנתבעת לתובע", "השכר ששילמה לי הנתבעת")
GLOBAL_WAGE_PAID = fixed("השכר הגלובלי ששילמה הנתבעת לתובע", "השכר הגלובלי ששילמה לי הנתבעת")
# a global wage without proper payslips, and nothing paid for the overtime hours (user's wording, 24.12.2026); claim_xrefs puts the
# number of the wage paragraph
GLOBAL_NO_OVERTIME = fixed(
    "הנתבעת, אשר שילמה לתובע שכר גלובלי, כמפורט לעיל, לא שילמה לתובע כל תשלום עבור השעות הנוספות "
    "(בסיס + תוספת), וזאת בניגוד להוראות סעיף 5 לחוק הגנת השכר האוסר תשלום שכר כולל.",
    "הנתבעת, אשר שילמה לי שכר גלובלי, כמפורט לעיל, לא שילמה לי כל תשלום עבור השעות הנוספות "
    f"(בסיס + תוספת), וזאת, {ADVICE}, בניגוד להוראות סעיף 5 לחוק הגנת השכר האוסר תשלום שכר כולל.")
GLOBAL_NO_OVERTIME_YOUTH = fixed(
    "הנתבעת, אשר שילמה לתובע שכר גלובלי, כמפורט לעיל, לא שילמה לתובע כל תשלום עבור השעות הנוספות (בסיס + תוספת).",
    "הנתבעת, אשר שילמה לי שכר גלובלי, כמפורט לעיל, לא שילמה לי כל תשלום עבור השעות הנוספות (בסיס + תוספת).")
# whose rest the hours priced as rest fell in (layer 8, basis of the "hours" factor); a holiday is
# named (24.12.2026): its hours are paid as the weekly rest day's
REST_WHEN = {"holiday": "בחג", "weekly_holiday": "ביום המנוחה ובחג"}
REST_WHEN_RIGHT = {"holiday": "בחג", "weekly_holiday": "ביום המנוחה השבועית ובחג"}


def rest_when(basis: str | None) -> str:
    return REST_WHEN.get(basis or "", "ביום המנוחה")


def rest_of_lines(bases: list[str | None]) -> str:
    """The basis of several lines together."""
    days = {x for b in bases for x in (b or "weekly").split("_")}
    return "weekly_holiday" if len(days) > 1 else "".join(days) or "weekly"


NOT_PAID_TO = fixed("לא שולם לתובע", "לא שולם לי")
REGULAR_HOURS_UNPAID = fixed(
    "כמו כן, עבור חלק משעות עבודתו הרגילות לא שולם לתובע כל שכר, ולכן זכאי התובע לשכרו הרגיל עבורן.",
    f"כמו כן, עבור חלק משעות עבודתי הרגילות לא שולם לי כל שכר, ולכן, ו{ADVICE}, אני זכאי לשכרי הרגיל עבורן.")
HOURS_PER_SHIFT = fixed(
    "מספר השעות הנוספות בכל תקופה ובכל שיעור תוספת חושב לכל משמרת בנפרד, על בסיס "
    "שעות עבודתו של התובע כאמור לעיל, ומפורט לפי חודשים בתחשיב המצורף.",
    "עורך הדין שלי ערך תחשיב שבו חושב מספר השעות הנוספות לכל משמרת בנפרד, על בסיס שעות עבודתי כמפורט לעיל, "
    "והוא מפורט לפי חודשים בתחשיב המצורף.")


def overtime_a_month(hours: str, in_facts: bool) -> str:
    """in_facts: the hours paragraph states the same average; claim_xrefs puts its number."""
    if in_facts:
        return say(f"כאמור לעיל, ביצע התובע {hours} שעות נוספות בחודש.", f"כאמור לעיל, ביצעתי {hours} שעות נוספות בחודש.")
    return say(f"ככלל, ביצע התובע {hours} שעות נוספות בחודש.", f"ככלל, ביצעתי {hours} שעות נוספות בחודש.")


# The user's wording (24.12.2026), before the gross values of a net wage, in the facts
GROSS_HOURLY_LEAD = fixed(
    'כמפורט בתחשיב הנ"ל (ובהתחשב במדרגות המס המשתנות) עמד שכרו השעתי ברוטו של התובע, כדלהלן:',
    "בהתאם לתחשיב שערך עורך הדין שלי (ובהתחשב במדרגות המס המשתנות) עמד שכרי השעתי ברוטו, כדלהלן:")


# ---------------------------------------------------------------- severance, pension, training fund
def determining_wage(amount: str, parts: str = "") -> str:
    """parts: what the wage holds, when the order's supplements are part of it (wage_supplements.py)."""
    return say(f"שכרו הקובע של התובע עמד על {amount} ₪{parts}.", f"שכרי הקובע עמד על {amount} ₪{parts}.")


def worked_uninsured(years: str, months: str, what: str, in_part: bool) -> str:
    """The general order, a worker not insured when he started (user's wording, 24.12.2026): the claim is
    for the months after the first six. what: "פיצויים" / "פנסיה"; months: "8.5806 חודשים".
    in_part: something was paid for it (claim_paid.py), so a completion is claimed."""
    pay = "השלמת הפרשות" if in_part else "הפרשות"
    return say(f"התובע עבד בשירות הנתבעת במשך {years} שנים וקודם לתחילת עבודתו בשירותה לא היה מבוטח בביטוח פנסיוני "
               f"כלשהו. משכך, זכאי התובע לתשלום {pay} ל{what} בגין תקופה של {months} בלבד.",
               f"עבדתי בשירות הנתבעת במשך {years} שנים וקודם לתחילת עבודתי בשירותה לא הייתי מבוטח בביטוח פנסיוני "
               f"כלשהו. משכך, ו{ADVICE}, אני זכאי לתשלום {pay} ל{what} בגין תקופה של {months} בלבד.")


def severance_deposits(rate: str) -> str:
    """As the pension cause's sentence, at the severance rate (user, 24.12.2026); claim_xrefs puts the
    number of the framework item."""
    return say(f"בהתאם לצו ההרחבה וכאמור לעיל, היה על הנתבעת להפקיד לקרן פנסיה מדי חודש כספים בשיעור של {rate} כחלק מעביד.",
               f"{ADVICE}, היה על הנתבעת להפקיד עבורי לקרן פנסיה מדי חודש כספים בשיעור של {rate} כחלק מעביד.")


def full_severance(fired: bool) -> str:
    how, me = ("פוטר התובע", "פוטרתי על ידי הנתבעת") if fired else ("התפטר התובע בדין מפוטר", "התפטרתי מעבודתי")
    return say(f"כמפורט לעיל, {how} בנסיבות המזכות אותו על פי דין בפיצויי פיטורים מלאים.", f"כמפורט לעיל, {me}.")


def severance_by_law(wage: str) -> str:
    """Up to the amount ("X ₪ כדלהלן:")."""
    return say(f"שכרו החודשי האחרון של התובע עמד על {wage} ₪ ברוטו ומשכך, זכאי הוא בהתאם לחוק פיצויי פיטורים "
               "לקבלת פיצויים בשיעור ",
               f"שכרי החודשי האחרון עמד על {wage} ₪ ברוטו. משכך, ו{ADVICE}, אני זכאי בהתאם לחוק פיצויי פיטורים "
               "לקבלת פיצויי פיטורים מלאים בשיעור ")


def wage_cut(cuts: list[tuple[str, str]]) -> str:
    """Severance by the law after a reduction of the wage (severance SKILL §Last Salary, 25.12.2026).
    cuts: (the last day of the wage before the reduction, that wage)."""
    many = len(cuts) > 1
    spans = " ו-".join(f"{wage} ₪ עד יום {day}" for day, wage in cuts)
    regs = legal_text().names["law.severance_regs"]
    what = "ההפחתות" if many else "ההפחתה"
    return say(f"שכרו של התובע הופחת במהלך עבודתו. בהתאם לתקנה 8 ל{regs}, התקופה שלפני {what} מחושבת לפי שכרו "
               f"ערב {'כל הפחתה' if many else 'ההפחתה'}: {spans}.",
               f"שכרי הופחת במהלך עבודתי. {ADVICE}, התקופה שלפני {what} מחושבת לפי שכרי "
               f"ערב {'כל הפחתה' if many else 'ההפחתה'}: {spans}.")


IN_THE_ALTERNATIVE = "לחילופין"
SHORT_PERIOD = fixed("בנוסף, בגין תקופת עבודת התובע", "בנוסף, בגין תקופת עבודתי")


def short_period(spans: str, cut: bool) -> str:
    """After a break of more than six months, an employment short of a year: no statutory severance, the
    order's contributions (severance SKILL §Break, user 24.12.2026). spans: "מיום X ועד יום Y"."""
    left = " ושלא התיישנו" if cut else ""
    return say(f"בנוסף, בגין תקופת עבודת התובע {spans}, שבה לא הושלמה שנת עבודה, זכאי התובע להפרשות לפיצויים "
               f"לפי צו ההרחבה, עבור החודשים שבהם חלה חובת ההפרשה{left}, כדלהלן:",
               f"בנוסף, בגין תקופת עבודתי {spans}, שבה לא הושלמה שנת עבודה, ו{ADVICE}, אני זכאי להפרשות לפיצויים "
               f"לפי צו ההרחבה, עבור החודשים שבהם חלה חובת ההפרשה{left}, כדלהלן:")


def pension_order_alternative(rate: str) -> str:
    return say("לחלופין יתבע התובע את זכויותיו בהתאם לצו הפנסיה הכללי במסגרתו חויבה הנתבעת "
               f"להפריש סך השווה ל-{rate} משכר היסוד של התובע אל קופת פיצויים מתאימה.",
               f"לחלופין, ו{ADVICE}, אתבע את זכויותיי בהתאם לצו הפנסיה הכללי, במסגרתו חויבה הנתבעת "
               f"להפריש עבורי סך השווה ל-{rate} משכר היסוד שלי אל קופת פיצויים מתאימה.")


def paid_to_fund(seen: str, fund: str, amount: str, note: str, deducted: bool = True) -> str:
    """What the defendant paid at מדור מת"ש, deducted in the claim (user, 21.12.2026). Not deducted
    (section 14 holds, severance SKILL): the fact alone; the calculation deducts the required sum."""
    if not deducted:
        return say(f"עיון בטבלת ריכוז הנתונים של התובע{seen} מעלה כי במהלך תקופת עבודתו הפרישה הנתבעת עבורו {fund} "
                   f"סך כולל של {amount} ₪{note}.",
                   f"מעיון שערך עורך הדין שלי בטבלת ריכוז הנתונים שלי{seen} עולה כי במהלך תקופת עבודתי הפרישה "
                   f"הנתבעת עבורי {fund} סך כולל של {amount} ₪{note}.")
    return say(f"עיון בטבלת ריכוז הנתונים של התובע{seen} מעלה כי במהלך תקופת עבודתו הפרישה הנתבעת עבורו {fund} "
               f"סך כולל של {amount} ₪{note}. במסגרת תחשיבו ניכה התובע את כל הסכומים שהפרישה הנתבעת עבורו {fund} "
               "אצל מדור מת\"ש שברשות האוכלוסין.",
               f"מעיון שערך עורך הדין שלי בטבלת ריכוז הנתונים שלי{seen} עולה כי במהלך תקופת עבודתי הפרישה הנתבעת עבורי "
               f"{fund} סך כולל של {amount} ₪{note}. במסגרת התחשיב ניכה עורך הדין שלי את כל הסכומים שהפרישה הנתבעת "
               f"עבורי {fund} אצל מדור מת\"ש שברשות האוכלוסין.")


def _fixed_pair(section: str, rate: str, of: str) -> str:
    me = of.replace("משכרו", "משכרי").replace("עבודתו", "עבודתי")
    return fixed(f'על פי {section}, זכאי היה התובע לקרן השתלמות בשיעור {rate} ע"ח המעסיק{of}.',
                 f'{ADVICE}, הייתי זכאי לקרן השתלמות בשיעור {rate} ע"ח המעסיק{me}.')


# the order's section for the training fund, by industry (training-fund SKILL)
TRAINING_FUND_SOURCE = {
    "cleaning": _fixed_pair("סעיף 10 לצו ההרחבה", "7.5%", ", משכרו בתוספת דמי ההבראה"),
    "agriculture": _fixed_pair("סעיף 38 לצו ההרחבה", "1%", " משכרו"),
    "gardening": _fixed_pair("סעיף 38 לצו ההרחבה", "1%", " משכרו"),
    "foreman": _fixed_pair("סעיף 35 לצו ההרחבה", "7.5%", " משכרו, כמנהל עבודה מוסמך, מיום עבודתו הראשון"),
}


def construction_training_fund(six_years: bool) -> str:
    """The workers' tiers of the construction order (the template's sentence), and the second one when reached."""
    more = 'ולאחר צבירת ותק ענפי של 6 שנים להפרשה בשיעור 5% ע"ח המעסיק'
    a = ("בצו ההרחבה לשנת 2010 נקבעה זכותו של עובד בעל ותק של 3 שנים בענף הבנייה הישראלי (וזאת החל מיום תחולת הצו "
         'החדש) יהיה זכאי לקרן השתלמות בשיעור של 2.5% ע"ח המעסיק')
    b = f'{ADVICE}, עובד בעל ותק של 3 שנים בענף הבנייה זכאי לקרן השתלמות בשיעור של 2.5% ע"ח המעסיק'
    return say(f"{a}, {more}.", f"{b}, {more}.") if six_years else say(f"{a}.", f"{b}.")


TRAINING_FUND_AGREEMENT = "[מקור הזכאות לקרן השתלמות]"


def paid_to_fund_no_report(fund: str, amount: str, note: str) -> str:
    """The same with no report of מדור מת"ש to cite: no work permit, or an Israeli resident (user, 24.12.2026)."""
    return say(f"במהלך תקופת עבודתו של התובע הפרישה הנתבעת עבורו {fund} סך כולל של {amount} ₪{note}. "
               f"במסגרת תחשיבו ניכה התובע את כל הסכומים שהפרישה הנתבעת עבורו {fund}.",
               f"במהלך תקופת עבודתי הפרישה הנתבעת עבורי {fund} סך כולל של {amount} ₪{note}. "
               f"במסגרת התחשיב ניכה עורך הדין שלי את כל הסכומים שהפרישה הנתבעת עבורי {fund}.")


def paid_for_vacation(amount: str) -> str:
    return say(f"מסכום זה יש לנכות את הסכומים ששילמה הנתבעת לתובע עבור ימי חופשה, בסך של {amount} ₪.",
               f"מסכום זה יש לנכות את הסכומים ששילמה לי הנתבעת עבור ימי חופשה, בסך של {amount} ₪.")


def except_deducted(sums: bool, days: bool) -> str:
    """After "לא קיבל כל תשלום מעבר לשכר": what the claim itself deducts (user, 24.12.2026)."""
    if not (sums or days):
        return ""
    what = ("הסכומים וימי החופשה שנוכו" if sums and days else "הסכומים שנוכו" if sums else "ימי החופשה שנוכו")
    return f", למעט {what} בתחשיב המצורף"


# "הנתבעת לא שילמה לתובע ...": the right when part of it was paid
WHOLE_RIGHT = {"תוספת משמרות": "את מלוא תוספת המשמרות", "תוספת ותק": "את מלוא תוספת הוותק",
               "מענק שנתי": "את מלוא המענק השנתי",
               "דמי כלכלה": "את מלוא דמי הכלכלה", "תוספת משפחה": "את מלוא תוספת המשפחה",
               'אש"ל ליום עבודה': 'את מלוא האש"ל ליום עבודה',
               "עבור זמן הנסיעה": "את מלוא התשלום עבור זמן הנסיעה"}


def paid_to_training_fund(amount: str) -> str:
    return say(f"הנתבעת הפרישה לתובע לקרן השתלמות סך של {amount} ₪ בלבד.",
               f"הנתבעת הפרישה עבורי לקרן השתלמות סך של {amount} ₪ בלבד.")


# ---------------------------------------------------------------- recreation, vacation, holidays
def seniority_at_end(years: str) -> str:
    # with no work permit the claim leaves the opening words out (claim_docx.fit_facts)
    say(f"במועד סיום עבודתו בשירות הנתבעת היה התובע בעל ותק של {years} שנים בענף הבנייה.",
        f"במועד סיום עבודתי בשירות הנתבעת הייתי בעל ותק של {years} שנים בענף הבנייה.")
    return say(f'עפ"י אישור התמ"ת, במועד סיום עבודתו בשירות הנתבעת היה התובע בעל ותק של {years} שנים בענף הבנייה.',
               f'עפ"י אישור התמ"ת, במועד סיום עבודתי בשירות הנתבעת הייתי בעל ותק של {years} שנים בענף הבנייה.')


EMPLOYMENT_ENDED = fixed("עבודת התובע הסתיימה במהלך", "עבודתי הסתיימה במהלך")


def vacation_months(why: str) -> str:
    """After "במהלך חודש X": why the months before are left out, in the claim only."""
    return say(f"ומשכך, {why}, זכאי הוא לפדיון חופשה עבור" if why else "ומשכך זכאי הוא לפדיון חופשה עבור",
               f"ומשכך, ו{ADVICE}, אני זכאי לפדיון חופשה עבור")


def daily_wage_at_end(amount: str) -> str:
    return say(f"שכרו היומי של התובע במועד סיום עבודתו עמד על {amount} ₪ ברוטו.",
               f"שכרי היומי במועד סיום עבודתי עמד על {amount} ₪ ברוטו.")


def vacation_days(source: str, days: str) -> str:
    return say(f"{source} ובהתאם לתקופת ולהיקף עבודת התובע זכאי הוא ל-{days} ימי חופשה וכדלהלן:",
               f"{ADVICE}, ובהתאם לתקופת ולהיקף עבודתי, אני זכאי ל-{days} ימי חופשה וכדלהלן:")


# nothing in the recreation cause is time-barred (else the template's "ובכפוף להוראות ההתיישנות")
RECREATION_ENTITLED = fixed("אשר על כן, זכאי התובע", f"משכך, ו{ADVICE}, אני זכאי")
IN_UNBARRED_PERIOD = fixed("במהלך התקופה שלא התיישנה זכאי התובע",
                           f"{ADVICE}, במהלך התקופה שלא התיישנה אני זכאי")
# the holidays' basis when the form does not say that there was no agreement
HOLIDAYS_BASIS_ONLY = fixed(
    "לצרכי התביעה יחשב התובע את רכיב תביעה זה על בסיס לוח השנה העברי על פיו פעלה הנתבעת.",
    f"לצרכי התביעה, ו{ADVICE}, חישב עורך הדין שלי את רכיב תביעה זה על בסיס לוח השנה העברי על פיו פעלה הנתבעת.")
HOLIDAYS_BASIS = fixed(
    "לצרכי התביעה ובהיעדר כל הסכם עבודה יחשב התובע את רכיב תביעה זה על בסיס לוח השנה העברי על פיו פעלה הנתבעת.",
    f"לצרכי התביעה, בהיעדר כל הסכם עבודה ו{ADVICE}, חישב עורך הדין שלי את רכיב תביעה זה על בסיס לוח השנה העברי "
    "על פיו פעלה הנתבעת.")
SEVEN_DAYS_A_WEEK = fixed(
    "התובע הועסק על בסיס יומיומי שבעה ימים בשבוע ומשכך היה זכאי לתשלום בגין כל ימי החג שבתקופה הרלוונטית.",
    f"הועסקתי על בסיס יומיומי שבעה ימים בשבוע, ומשכך, ו{ADVICE}, הייתי זכאי לתשלום בגין כל ימי החג שבתקופה הרלוונטית.")


def holidays_cut(always: bool) -> str:
    """A monthly wage cut for every day not worked, the holidays too: the order gives a monthly worker no
    separate holiday pay, and the sums cut are due back (user, 24.12.2026; holidays SKILL §Monthly).
    always: all the wages claimed were so, else some of the periods only."""
    when, me = ("הנתבעת ניכתה",) * 2 if always else ("בתקופות שבהן שולם לתובע שכר חודשי, ניכתה הנתבעת",
                                                     "בתקופות שבהן שולם לי שכר חודשי, ניכתה הנתבעת")
    law = 'סעיף 25 לחוק הגנת השכר, התשי"ח-1958'
    return say(f"{when} משכרו החודשי של התובע את ימי החג בהם לא עבד, אף שעובד במשכורת חודשית זכאי למלוא "
               f"משכורתו גם בחודש שחלו בו חגים. ניכוי זה נעשה בניגוד להוראות {law}, ומשכך תביעתו בגין ימים אלה היא "
               "להשבת הסכומים שנוכו משכרו.",
               f"{me} משכרי החודשי את ימי החג בהם לא עבדתי. {ADVICE}, עובד במשכורת חודשית זכאי למלוא "
               f"משכורתו גם בחודש שחלו בו חגים, ניכוי זה נעשה בניגוד להוראות {law}, ותביעתי בגין ימים אלה היא "
               "להשבת הסכומים שנוכו משכרי.")


DAYS_AROUND_HOLIDAY = fixed(
    "התובע יטען כי נוכח מאפייני עבודתו יש לראות אף חגים בהם לא עבד לפני ו/או אחרי החגים כימים "
    "המזכים לקבלת זכות זו וזאת לאור הפסיקה הרואה בהיעדרות זו כהיעדרות בהסכמת המעסיק.",
    f"{ADVICE}, אטען כי נוכח מאפייני עבודתי יש לראות אף חגים בהם לא עבדתי לפני ו/או אחרי החגים כימים "
    "המזכים אותי לקבלת זכות זו.")
ONLY_ELECTION_DAY = fixed(
    "דמי ימי החג כלולים בשכרו החודשי של התובע, ותביעתו ברכיב זה היא בגין יום הבחירה בלבד.",
    "דמי ימי החג כלולים בשכרי החודשי, ותביעתי ברכיב זה היא בגין יום הבחירה בלבד.")
HOLIDAYS_CHECKED = fixed(
    "מבדיקה שערך התובע בלוח השנה העברי עולה כי במהלך התקופה הרלוונטית זכאי הוא ל-",
    "מבדיקה שערך עורך הדין שלי בלוח השנה העברי עולה כי במהלך התקופה הרלוונטית אני זכאי ל-")


def holiday_years(years: str) -> str:
    """years: "1" / "3.5": "במהלך 3.5 שנות עבודתו בשירות הנתבעת"."""
    span = "שנת" if years == "1" else f"{years} שנות"
    return say(f"במהלך {span} עבודתו בשירות הנתבעת", f"{ADVICE}, במהלך {span} עבודתי בשירות הנתבעת")


# ---------------------------------------------------------------- travel, lodging, seniority, allowances
NO_TRAVEL_PAY = fixed("הנתבעת לא שילמה לתובע דמי נסיעות כדין.", "הנתבעת לא שילמה לי דמי נסיעות כדין.")
TRAVEL_BY_GENERAL_ORDER = fixed(
    "בהתאם לצו ההרחבה הכללי במשק בדבר השתתפות המעביד בהוצאות נסיעה לעבודה זכאי התובע להחזר הוצאות נסיעה בסך",
    f"{ADVICE} ולצו ההרחבה הכללי במשק בדבר השתתפות המעביד בהוצאות נסיעה לעבודה, אני זכאי להחזר הוצאות נסיעה בסך")
TRAVEL_BY_ORDER = fixed("בהתאם לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה בסך",
                        f"{ADVICE} ולצו ההרחבה, אני זכאי להחזר הוצאות נסיעה בסך")


def travel_by_section(section: str, how: str) -> str:
    return say(f"בהתאם ל{section} לצו ההרחבה זכאי התובע להחזר הוצאות נסיעה {how}",
               f"{ADVICE} ול{section} לצו ההרחבה, אני זכאי להחזר הוצאות נסיעה {how}")


def my_daily_fare(amount: str) -> str:
    return say(f"עלות הנסיעה היומית של התובע עמדה על {amount} ₪.", f"עלות הנסיעה היומית שלי עמדה על {amount} ₪.")


WENT_DAILY = fixed("נסע מביתו מדי יום", "נסעתי מביתי מדי יום")
# user, 24.12.2026: an item of the travel cause of a worker who slept at work; every option is yellow,
# and the lawyer leaves the one that fits
LODGED_AT_WORK = fixed(
    "התובע הולן [בחצרי הנתבעת / במדור אשר ניתן לו על ידי הנתבעת] והיה שב לביתו "
    "[מדי שבוע (בימי חמישי) / מדי שבועיים / מדי חודש / מדי חודשיים].",
    "הולנתי [בחצרי הנתבעת / במדור אשר ניתן לי על ידי הנתבעת] והייתי שב לביתי "
    "[מדי שבוע (בימי חמישי) / מדי שבועיים / מדי חודש / מדי חודשיים].")
WENT_HOME = fixed("יצא התובע לביתו", "יצאתי לביתי")
STAYED_ON_SITE = fixed("הולן באתר, יצא לביתו", "הולנתי באתר, יצאתי לביתי")
FROM_HOME = fixed("שנסע מביתו", "שנסעתי מביתי")
AND_BACK_HOME = fixed("ויום החזרה לביתו", "ויום החזרה לביתי")
def two_travel_rates(trip: str, commute: str) -> str:
    return say(f"{trip} ₪ ליום יציאה לביתו או חזרה לאתר, ו-{commute} ₪ ליום שבו נסע מביתו לעבודה וחזר",
               f"{trip} ₪ ליום יציאה לביתי או חזרה לאתר, ו-{commute} ₪ ליום שבו נסעתי מביתי לעבודה וחזרתי")


TRIP_HOME = fixed("יציאה לביתו", "יציאה לביתי")
DAYS_NOT_ON_SITE = fixed("שבהם לא לן התובע באתר ונסע מביתו", "שבהם לא לנתי באתר ונסעתי מביתי")

MEAL_ALLOWANCE = fixed('בהתאם לצו ההרחבה זכאי התובע לתשלום אש"ל', f'{ADVICE} ולצו ההרחבה, אני זכאי לתשלום אש"ל')
EACH_NIGHT = fixed("לכל לילה שבו לן", "לכל לילה שבו לנתי")
IN_EMPLOYER_APARTMENT = fixed("בדירה שסופקה לו על ידי הנתבעת", "בדירה שסופקה לי על ידי הנתבעת")
IN_OWN_APARTMENT = fixed("בדירה ששכר על חשבונו", "בדירה ששכרתי על חשבוני")
# on whose demand he slept there (meal-allowance SKILL §3.2), by the result's demand_basis
LODGING_DEMAND = {
    "employer": "על פי דרישת הנתבעת ו/או מי מטעמה",
    "circumstances": fixed("לאחר שהנתבעת לא העמידה לו כל אפשרות סבירה לשוב לביתו בתום יום העבודה, ובכך נדרש ללון שם",
                           "לאחר שהנתבעת לא העמידה לי כל אפשרות סבירה לשוב לביתי בתום יום העבודה, ובכך נדרשתי ללון שם"),
}
LODGING_DEMAND_UNKNOWN = "[על פי דרישת הנתבעת ו/או מי מטעמה]"
NO_WAY_HOME = fixed(
    "ברוב ימי העבודה הסתיימה עבודתו של התובע לאחר השעה 17:00, מקום מגוריו מרוחק 40 ק\"מ ומעלה מאתר העבודה, והנתבעת "
    "לא סיפקה לו הסעה לביתו. בנסיבות אלה לא יכול היה התובע לשוב לביתו מדי יום ולהתייצב לעבודה למחרת.",
    "ברוב ימי העבודה הסתיימה עבודתי לאחר השעה 17:00, מקום מגוריי מרוחק 40 ק\"מ ומעלה מאתר העבודה, והנתבעת לא "
    "סיפקה לי הסעה לביתי. בנסיבות אלה לא יכולתי לשוב לביתי מדי יום ולהתייצב לעבודה למחרת.")
DEMAND_DETAILS_MISSING = fixed("[מי דרש מהתובע ללון שם, מתי ובאילו נסיבות]", "[מי דרש ממני ללון שם, מתי ובאילו נסיבות]")
# the meals of a renovation worker's work day (construction order 2015 §65)
NO_MEALS = fixed("הנתבעת לא סיפקה לתובע ארוחות בימי עבודתו.", "הנתבעת לא סיפקה לי ארוחות בימי עבודתי.")
MEALS_NOT_STATED = fixed("[הנתבעת לא סיפקה לתובע ארוחות בימי עבודתו.]", "[הנתבעת לא סיפקה לי ארוחות בימי עבודתי.]")
NIGHTS_NOT_COUNTED = 'ימי העבודה שבגינם נתבע אש"ל עבור לינה אינם נכללים בחישוב זה.'
# a renovation worker's travel time beyond 50 km each way (construction order 2015 §66)
TRAVEL_TIME_BEYOND = 'לתשלום עבור זמן הנסיעה שמעבר ל-50 ק"מ לכל כיוון, לפי ערך שעת עבודה רגילה'
ONLY_TRIPS_HOME = fixed(
    "בתקופות שבהן לן התובע מחוץ לביתו נכללות בחישוב זה רק הנסיעות ביום היציאה מביתו וביום החזרה אליו.",
    "בתקופות שבהן לנתי מחוץ לביתי נכללות בחישוב זה רק הנסיעות ביום היציאה מביתי וביום החזרה אליו.")
STAYED = fixed("לן התובע", "לנתי")
STAYED_ = fixed("התובע לן", "לנתי")
TO_HIS_WORK = fixed("לעבודתו", "לעבודתי")
OF_HIS_WAGE = fixed("משכרו בגין כל שנת ותק", "משכרי בגין כל שנת ותק")
BY_JOB_SCOPE = fixed("בהתאם להיקף משרתו", "בהתאם להיקף משרתי")
HALF_MONTHLY_WAGE = fixed("בגובה מחצית משכרו החודשי בכל שנה", "בגובה מחצית משכרי החודשי בכל שנה")
SPOUSE = {
    "not_working": fixed("התובע נשוי ובת זוגו אינה עובדת.", "אני נשוי ובת זוגי אינה עובדת."),
    "working": fixed("התובע נשוי ובת זוגו עובדת.", "אני נשוי ובת זוגי עובדת."),
}


_SHIFTS = {
    ("second_shift",): "במשמרת שנייה (בתחום השעות 14:00 עד 22:00)",
    ("night_shift",): "במשמרת לילה (שלפחות שעתיים ממנה בין השעות 22:00 ל-06:00)",
    ("night_shift", "second_shift"): "במשמרת שנייה (בתחום השעות 14:00 עד 22:00) ובמשמרת לילה (שלפחות שעתיים ממנה "
                                     "בין השעות 22:00 ל-06:00)",
}


def worked_shifts(kinds: set[str]) -> str:
    where = _SHIFTS[tuple(sorted(kinds))]
    return say(f"במסגרת עבודתו עבד התובע אצל הנתבעת {where}.", f"במסגרת עבודתי עבדתי אצל הנתבעת {where}.")


SHIFTS_APART = ("התוספת מחושבת בנפרד מגמול השעות הנוספות שלעיל, אשר חושב לפי השכר ללא תוספת המשמרות, "
                "ואין ביניהם כפל.")


def some_meals(days: str) -> str:
    """days: "יום עבודה אחד" / "3 ימי עבודה"."""
    days = f"-{days}" if days[0].isdigit() else days
    return say(f"הנתבעת סיפקה לתובע ארוחה ב{days} בשבוע בלבד. ימים אלה אינם נכללים בחישוב.",
               f"הנתבעת סיפקה לי ארוחה ב{days} בשבוע בלבד. ימים אלה אינם נכללים בחישוב.")


# From where the 50 km of the travel time are measured (WorkSite.origin): claim, affidavit
TRAVELLED_FROM = {
    "home": ("ממקום מגוריו", "ממקום מגוריי"),
    "employer_apartment": ("מהדירה שסיפקה הנתבעת לתובע", "מהדירה שסיפקה לי הנתבעת"),
    "own_apartment": ("מהדירה ששכר התובע", "מהדירה ששכרתי"),
    "pickup": ("מהמקום שממנו הסיעה הנתבעת את התובע", "מהמקום שממנו הסיעה אותי הנתבעת"),
}


def worked_at_site(span: str, days: str, shared: bool, place: str, km: str, origin: str, minutes: str, beyond: str) -> str:
    """span: "מיום ... ועד יום ..."; days: "3 ימים בשבוע", "" = every work day, or (shared) every
    day left by the rows that have a number of days."""
    every = "ביתר" if shared else "בכל"
    his, mine = TRAVELLED_FROM[origin]
    trip = (f"הנסיעה לכל כיוון ארכה כ-{minutes} דקות, ומתוכן כ-{beyond} דקות מעבר ל-50 הק\"מ הראשונים.")
    return say(f"{span} עבד התובע {days or f'{every} ימי עבודתו'} באתר העבודה ב{place}, המרוחק {km} ק\"מ "
               f"{his}. {trip}",
               f"{span} עבדתי {days or f'{every} ימי עבודתי'} באתר העבודה ב{place}, המרוחק {km} ק\"מ "
               f"{mine}. {trip}")


def by_order(source: str, right: str, unpaid: str) -> str:
    """A right of the industry's order: the entitlement (right: "לתוספת ותק בסך ..."), then that the
    defendant paid nothing for it. The affidavit gives the fact first."""
    me = right
    for claim, mine in ((TO_HIS_WORK, "לעבודתי"), (OF_HIS_WAGE, "משכרי בגין כל שנת ותק"),
                        (BY_JOB_SCOPE, "בהתאם להיקף משרתי"), (HALF_MONTHLY_WAGE, "בגובה מחצית משכרי החודשי בכל שנה")):
        me = me.replace(claim, mine)
    return say(f"בהתאם ל{source} זכאי התובע {right}. הנתבעת לא שילמה לתובע {unpaid}, וסה\"כ:",
               f"הנתבעת לא שילמה לי {unpaid}. {ADVICE} ול{_no_case_law(source)}, אני זכאי {me}, וסה\"כ:")


def _no_case_law(source: str) -> str:
    """The affidavit names the order's section without the judgment that reads it (affidavit SKILL §4.4)."""
    return re.sub(r",? כפי שפורש ב.*$", "", source).rstrip(",")


# ---------------------------------------------------------------- not paid at all / in part
def nothing_paid(what: str, note: str, known: bool = True) -> str:
    """known: False while the sum the defendant deposited is a placeholder in the same cause (user,
    25.12.2026): the word "כל" is left out, so the two sentences do not contradict."""
    pay = "כל תשלום" if known else "תשלום"
    return say(f"כאמור לעיל, לא שילמה הנתבעת לתובע {pay} עבור {what}{note}.",
               f"כמפורט לעיל, לא שילמה לי הנתבעת {pay} עבור {what}{_mine(note)}.")


def paid_in_part(what: str, note: str) -> str:
    return say(f"הנתבעת לא שילמה לתובע את מלוא התשלום עבור {what}{note}.",
               f"הנתבעת לא שילמה לי את מלוא התשלום עבור {what}{_mine(note)}.")


def _mine(note: str) -> str:
    return note.replace("רכיב פיקטיבי זה", "רכיב זה")


# ---------------------------------------------------------------- notice, dismissal, §26
FIRED_WITHOUT_NOTICE = fixed("כאמור לעיל פוטר התובע ללא הודעה מוקדמת.", "כמפורט לעיל, פוטרתי ללא הודעה מוקדמת.")
NOTICE_BY_LAW = fixed(
    "משכך, ובהתאם לוותקו ולחוק הודעה מוקדמת לפיטורים ולהתפטרות, התשס\"א-2001, זכאי התובע לדמי הודעה מוקדמת",
    f"משכך, {ADVICE}, ובהתאם לוותקי ולחוק הודעה מוקדמת לפיטורים ולהתפטרות, התשס\"א-2001, אני זכאי לדמי הודעה מוקדמת")
MONTHLY_WAGE_AS_NOTICE = fixed("לתשלום בערך שכרו החודשי", "לתשלום בערך שכרי החודשי")


def unlawful_dismissal(no_notice: bool, after: str) -> str:
    how, me = (("ללא הודעה מוקדמת ובהיעדר שימוע", "ללא הודעה מוקדמת וללא שימוע") if no_notice
               else ("בהיעדר שימוע", "ללא שימוע"))
    return say(f"כאמור לעיל פוטר התובע {how} כנדרש בחוק וזאת לאחר {after} עבודה בשירות הנתבעת.",
               f"כמפורט לעיל, פוטרתי {me}, וזאת לאחר {after} עבודה בשירות הנתבעת.")


def dismissal_damages(amount: str) -> str:
    return say(f"משכך, יעתור התובע לקבלת פיצויים עונשיים בשיעור של {amount} ₪.",
               f"משכך, ו{ADVICE}, אעתור לקבלת פיצויים בשיעור של {amount} ₪.")


# user, 24.12.2026: the ground is yellow (in brackets), for the lawyer to check before filing
SECTION_26_NO_PAYSLIPS = fixed(
    "כאמור לעיל, [הנתבעת לא מסרה לתובע תלושי שכר במהלך כל תקופת עבודתו], בניגוד להוראות סעיף 24(א) לחוק.",
    "כמפורט לעיל, [הנתבעת לא מסרה לי תלושי שכר במהלך כל תקופת עבודתי].")
SECTION_26_FICTITIOUS = fixed(
    "כאמור לעיל, [הנתבעת מסרה לתובע תלושי שכר פיקטיביים אשר לא שיקפו את שכרו ו/או את תקופת עבודתו "
    "בשירותה], בניגוד להוראות סעיף 24(א) לחוק.",
    "כמפורט לעיל, [הנתבעת מסרה לי תלושי שכר פיקטיביים אשר לא שיקפו את שכרי ו/או את תקופת עבודתי בשירותה].")
PARTIAL_REPORT = fixed(
    'הנתבעת דיווחה למשרד התמ"ת דיווח חלקי וזאת הן באשר לשכר היסוד האמיתי שקיבל התובע '
    "והן בקשר למספר הימים שביצע בפועל בשירותה.",
    f'{ADVICE}, דיווחה הנתבעת למשרד התמ"ת דיווח חלקי, הן באשר לשכר היסוד האמיתי שקיבלתי והן בקשר למספר '
    "הימים שעבדתי בפועל.")


# The source of the extra pay for overtime. חוק שעות עבודה ומנוחה does not apply under 18 (§44 of the
# youth law); there the rulings give a similar "שכר ראוי" (24.12.2026)
EXTRA_BY_LAW = "המחויבת בחוק שעות עבודה ומנוחה"
EXTRA_BY_ORDER = f"{EXTRA_BY_LAW} ובצו ההרחבה"
EXTRA_UNDER_18 = "שנקבעה בפסיקה כשכר ראוי לעובד שטרם מלאו לו 18 שנה, בשיעור דומה לקבוע בחוק שעות עבודה ומנוחה"


def _extra_both(by: str) -> str:
    return fixed(f"{by}, ועד שמלאו לתובע 18 שנה – בתוספת בשיעור דומה, שנקבעה בפסיקה כשכר ראוי",
                 f"{by}, ועד שמלאו לי 18 שנה – בתוספת בשיעור דומה, שנקבעה בפסיקה כשכר ראוי")


EXTRA_BOTH, EXTRA_BOTH_BY_ORDER = _extra_both(EXTRA_BY_LAW), _extra_both(EXTRA_BY_ORDER)


def extra_source(youth: bool, adult: bool, by_order: bool = False) -> str:
    """`by_order`: the industry's order gives more than the law for hours in the claim."""
    if youth and not adult:
        return EXTRA_UNDER_18
    if by_order:
        return EXTRA_BOTH_BY_ORDER if youth else EXTRA_BY_ORDER
    return EXTRA_BOTH if youth else EXTRA_BY_LAW
