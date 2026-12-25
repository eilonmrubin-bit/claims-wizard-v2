"""Expressions that repeat through the claim's salary and work-hours paragraphs, each with its
affidavit version beside it (claim_voice.py, affidavit SKILL §0.4). The builders put them into their
sentences by name, so the two documents always say the same thing.
"""

from __future__ import annotations

from .claim_voice import ADVICE, fixed, say

# ---------------------------------------------------------------- the wage
EARNED = fixed("השתכר התובע", "השתכרתי")
WAGE = fixed("שכרו של התובע", "שכרי")
WAGE_GROSS = fixed("שכרו ברוטו", "שכרי ברוטו")
HOURLY_WAGE = fixed("שכרו השעתי של התובע", "שכרי השעתי")
HOURLY_WAGE_GROSS = fixed("שכרו השעתי ברוטו של התובע", "שכרי השעתי ברוטו")
DAILY_WAGE = fixed("שכרו היומי של התובע", "שכרי היומי")
HOURLY = fixed("שכרו השעתי", "שכרי השעתי")
DAILY = fixed("שכרו היומי", "שכרי היומי")
REDUCED = fixed("הפחיתה הנתבעת משכרו", "הפחיתה הנתבעת משכרי")
CLAIM_BASIS = fixed("לצרכי התביעה יבסס התובע את תביעתו", f"לצרכי התביעה, ו{ADVICE}, אבסס את תביעתי")
CLAIM_BASIS_GROSS = fixed("התובע יבסס את תביעתו על ערכי ברוטו", f"{ADVICE}, אבסס את תביעתי על ערכי ברוטו")
TO_GROSS_FIXED = fixed("וימיר את שכר הנטו שקיבל לשכר ברוטו על דרך", "ואמיר את שכר הנטו שקיבלתי לשכר ברוטו על דרך")
GROSS_LEAD = fixed("לפיכך, עמד שכרו של התובע ברוטו, שעליו מבוססת התביעה, כדלהלן:",
                   "לפיכך, ובהתאם לתחשיב שערך עורך הדין שלי, עמד שכרי ברוטו, שעליו מבוססת תביעתי, כדלהלן:")
GROSS_LEAD_BRACKETS = fixed(
    "לפיכך (ובכפוף לשינויי מדרגות המס הרלוונטיים לתקופת עבודת התובע) עמד שכרו של התובע ברוטו, "
    "שעליו מבוססת התביעה, כדלהלן:",
    "לפיכך, ובהתאם לתחשיב שערך עורך הדין שלי (ובכפוף לשינויי מדרגות המס הרלוונטיים לתקופת עבודתי), "
    "עמד שכרי ברוטו, שעליו מבוססת תביעתי, כדלהלן:")
# a net wage grossed up by tax brackets: one sentence that sends to the appendix sheet, in
# place of the gross-up step by step (user, 22.12.2026)
GROSS_BY_TAX_YEAR = fixed(
    "לפיכך (ובכפוף לשינויי מדרגות המס הרלוונטיים לתקופת עבודת התובע) עמד שכרו של התובע ברוטו, "
    "שעליו מבוססת התביעה, בכל שנת מס",
    "לפיכך, ובהתאם לתחשיב שערך עורך הדין שלי (ובכפוף לשינויי מדרגות המס הרלוונטיים לתקופת עבודתי), "
    "עמד שכרי ברוטו, שעליו מבוססת תביעתי, בכל שנת מס")
AS_IN_THAT_CALC = fixed("כמפורט בתחשיב התובע", "כמפורט בתחשיב שערך עורך הדין שלי")
CHANGED = fixed("השתנה במהלך תקופת עבודתו", "השתנה במהלך תקופת עבודתי")
CONDITIONS_CHANGED = fixed("תנאי עבודתו של התובע השתנו במהלך תקופת עבודתו", "תנאי עבודתי השתנו במהלך תקופת עבודתי")
NET_PERIODS_FIXED = fixed("ובתקופות בהן השתכר שכר נטו הוסיף התובע 12% לשכר זה",
                          "ובתקופות בהן השתכרתי שכר נטו הוסיף עורך הדין שלי 12% לשכר זה")
NET_PERIODS = fixed("ובתקופות בהן השתכר שכר נטו גולם", "ובתקופות בהן השתכרתי שכר נטו גולם")

# ---------------------------------------------------------------- work hours
WORKED = fixed("עבד התובע", "עבדתי")
WORKED_ = fixed("התובע עבד", "עבדתי")  # the other word order
IN_WHICH = fixed("במסגרתו עבד", "במסגרתו עבדתי")
HOURS_CHANGED = fixed("שעות עבודתו של התובע השתנו במהלך תקופת עבודתו", "שעות עבודתי השתנו במהלך תקופת עבודתי")
REGULAR_HOURS = fixed("ושעות העבודה הרגילות של התובע", "ושעות העבודה הרגילות שלי")
MEAL_BREAK_ME = "כשבאמצע קיבלתי הפסקת אוכל"
MEAL_BREAK = fixed("כשבאמצע קיבל הפסקת אוכל", MEAL_BREAK_ME)
NOT_WORKED = fixed("לא עבד", "לא עבדתי")
WORK_PATTERN = fixed("בדפוס עבודתו", "בדפוס עבודתי")
MAIN_PATTERN = fixed("דפוס העבודה העיקרי בו עבד", "דפוס העבודה העיקרי בו עבדתי")
PERFORMED = fixed("כך למעשה ביצע התובע", "כך למעשה ביצעתי")
ROUTINE = fixed("כך למעשה ביצע התובע כעניין שבשגרה", "כך למעשה ביצעתי כעניין שבשגרה")
# what was not paid for the overtime hours, by how the wage was set (user, 21.12.2026): an hourly
# wage paid every hour at the base rate; a global (monthly, or daily / per shift marked global) wage
# paid neither the base nor the premium for the hours beyond it
OT_NOT_PAID = {
    "hourly": ("עבורן לא קיבל תוספת שכר כדין", "עבורן לא קיבלתי תוספת שכר"),
    "global": ("עבורן לא קיבל כל תשלום (לא את שכר הבסיס ולא את התוספת בגין העבודה בשעות הנוספות)",
               "עבורן לא קיבלתי כל תשלום (לא את שכר הבסיס ולא את התוספת בגין העבודה בשעות הנוספות)"),
    # a global daily / shift wage covers a whole work day, so some overtime hours were paid at the base
    # rate and some not at all (user, 24.12.2026)
    "global_part": ("עבור חלקן לא קיבל כל תשלום (לא את שכר הבסיס ולא את התוספת), ועבור היתר לא קיבל תוספת שכר כדין",
                    "עבור חלקן לא קיבלתי כל תשלום (לא את שכר הבסיס ולא את התוספת), ועבור היתר לא קיבלתי תוספת שכר"),
    "mixed": ("עבורן לא קיבל תוספת שכר כדין (ובתקופות שבהן שולם לו שכר גלובלי אף לא את שכר הבסיס)",
              "עבורן לא קיבלתי תוספת שכר (ובתקופות שבהן שולם לי שכר גלובלי אף לא את שכר הבסיס)"),
}


def global_wage(tier: dict) -> bool:
    """A global wage, as the calculation reads the tier (salary-conversion SKILL, "Global pay"): a
    monthly wage unless it was turned off, a daily or per-shift wage only when marked. The mark means
    nothing on an hourly wage (it can stay there from a wage type chosen before)."""
    if tier.get("type") == "monthly":
        return tier.get("is_global") is not False
    return tier.get("type") in ("daily", "per_shift") and bool(tier.get("is_global"))


def routine_overtime(many: bool, average: str, kind: str, by_rate: bool) -> str:
    """The overtime sentence in the user's words (24.12.2026): the hours a month in brackets, always
    "כ-X" and never "בממוצע"; by_rate: the hours at each rate follow as items. "רבות" above 5
    overtime hours a week (user, 12.12.2026). In the affidavit the numbers are the lawyer's."""
    lot = " רבות" if many else ""
    unpaid, unpaid_me = OT_NOT_PAID[kind]
    hours = f" ({average} שעות נוספות)" if average else ""
    what = f"(למעט חריגים) שעות נוספות{lot} מדי חודש{hours}"
    me = f"{unpaid_me}, ו{ADVICE}, כדלהלן:" if by_rate else f"{unpaid_me}."
    return say(f"{ROUTINE} {what} {unpaid}{' וכדלהלן:' if by_rate else '.'}",
               f"כך למעשה ביצעתי כעניין שבשגרה {what} {me}")


def hours_at_rate(when: str, rate: str, hours: str) -> str:
    """when: "ביום המנוחה" / "בחג" for the hours of the rest day, else ""."""
    extra = f" הנוספות {when}" if when else ""
    return say(f"שעות עבודתו{extra} המזכות בשכר בשיעור {rate}: {hours}",
               f"שעות עבודתי{extra} המזכות בשכר בשיעור {rate}: {hours}")
