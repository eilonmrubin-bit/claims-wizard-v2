"""The fact paragraphs of the claim, each with its affidavit version beside it (claim_voice.py,
affidavit SKILL §0.4). The builder (claim_docx.py) decides which ones the case has and where they go;
the wording lives here. The affidavit side: a fact the deponent knows has no opening; a legal
conclusion opens "בהתאם לייעוץ משפטי שקיבלתי" (table approved by the user, 22.12.2026).
"""

from __future__ import annotations

from datetime import date

from .claim_voice import ADVICE, fixed, say

# how the employment ended, after "ועד לחודש X אז"
END_OF_EMPLOYMENT = {
    "fired": fixed("פיטרה הנתבעת את התובע", "פיטרה אותי הנתבעת"),
    "resigned_as_fired": fixed("התפטר התובע בנסיבות המזכות אותו בפיצויי פיטורים",
                               f"התפטרתי, ו{ADVICE}, בנסיבות המזכות אותי בפיצויי פיטורים"),
    "resigned": fixed("התפטר התובע", "התפטרתי"),
    "other_stop": fixed("הופסקה עבודתו של התובע", "הופסקה עבודתי"),
}
RESIGNED_FROM_WORK = fixed("התפטר התובע מעבודתו", "התפטרתי מעבודתי")
RESIGNATION_REASONS = {
    "wage_withholding": fixed("על רקע הלנת שכרו השיטתית ולאחר פניות חוזרות ונשנות אל הנתבעת, ",
                              "על רקע הלנת שכרי השיטתית ולאחר פניות חוזרות ונשנות אל הנתבעת, "),
    "pay_cut": fixed("על רקע הרעה מוחשית בתנאי עבודתו, ובכלל זה הורדה חד-צדדית של שכרו, ",
                     "על רקע הרעה מוחשית בתנאי עבודתי, ובכלל זה הורדה חד-צדדית של שכרי, "),
    "no_payslips": fixed("על רקע סירוב הנתבעת להסדיר את העסקתו ולהנפיק לו תלושי שכר כדין, ",
                         "על רקע סירוב הנתבעת להסדיר את העסקתי ולהנפיק לי תלושי שכר, "),
    "humiliation": "על רקע יחס מבזה ופוגעני מצד הנתבעת ומנהליה, ",
}
WORK_STOPPED_BY_WAR = fixed("עבודת התובע הופסקה בשל מלחמת חרבות ברזל", "עבודתי הופסקה בשל מלחמת חרבות ברזל")
WAR_NOT_MINE = fixed("בנסיבות שאינן תלויות בתובע או בנתבעת", "בנסיבות שאינן תלויות בי או בנתבעת")
NO_HEARING = fixed("מבלי שנערך שימוע כדין", "מבלי שנערך לי שימוע")
fixed("ומבלי שנערך שימוע כדין", "ומבלי שנערך לי שימוע")  # after "ללא הודעה מוקדמת"
PERMIT_CANCELLED = fixed("אישור העבודה של התובע בוטל, והנתבעת פיטרה את התובע",
                         "אישור העבודה שלי בוטל, והנתבעת פיטרה אותי")
PERMIT_STOPPED = fixed("הנתבעת הפסיקה את אישור העבודה של התובע ובכך פיטרה את התובע",
                       "הנתבעת הפסיקה את אישור העבודה שלי ובכך פיטרה אותי")
# without a permit there is none to stop or cancel
FIRED_BY_DEFENDANT = fixed("הנתבעת פיטרה את התובע", "הנתבעת פיטרה אותי")

LODGING_PLACE = {
    "sites": fixed("התובע הולן באתרי הנתבעת", "הולנתי באתרי הנתבעת"),
    "employer_apartment": fixed("התובע לן בדירה שסופקה לו על ידי הנתבעת", "לנתי בדירה שסופקה לי על ידי הנתבעת"),
    "own_apartment": fixed("התובע לן בדירה ששכר על חשבונו", "לנתי בדירה ששכרתי על חשבוני"),
}
LODGING_UNKNOWN = fixed("התובע [הולן באתרי הנתבעת / לן בדירה שסופקה לו על ידי הנתבעת / לן בדירה ששכר על חשבונו]",
                        "[הולנתי באתרי הנתבעת / לנתי בדירה שסופקה לי על ידי הנתבעת / לנתי בדירה ששכרתי על חשבוני]")

WORK_PERMIT = {
    "with": "באישור עבודה מטעם הנתבעת",
    "without": "ללא אישור עבודה",
    # a permit bought from a third party (user, 15.12.2026)
    "bought": fixed("באישור עבודה שרכש בכספו מצד שלישי, ולא באישור עבודה מטעם הנתבעת",
                    "באישור עבודה שרכשתי בכספי מצד שלישי, ולא באישור עבודה מטעם הנתבעת"),
}
EMPLOYED_THROUGHOUT = fixed("במהלך כל תקופת העבודה הועסק התובע", "במהלך כל תקופת העבודה הועסקתי")
NO_PAYSLIPS = fixed("במהלך כל תקופת העבודה העסיקה הנתבעת את התובע מבלי שהונפקו לתובע תלושי שכר",
                    "במהלך כל תקופת העבודה העסיקה אותי הנתבעת מבלי שהונפקו לי תלושי שכר")
PAYSLIPS_UNKNOWN = fixed(
    "במהלך כל תקופת העבודה העסיקה הנתבעת את התובע [מבלי שהונפקו לתובע תלושי שכר / תוך הנפקת תלושי שכר פיקטיביים]",
    "במהלך כל תקופת העבודה העסיקה אותי הנתבעת [מבלי שהונפקו לי תלושי שכר / תוך הנפקת תלושי שכר פיקטיביים]")
PAYSLIPS_ISSUED = fixed("במהלך כל תקופת העבודה הנפיקה הנתבעת לתובע תלושי שכר",
                        "במהלך כל תקופת העבודה הנפיקה לי הנתבעת תלושי שכר")
MY_PAYSLIPS = fixed("תלושי השכר של התובע", "תלושי השכר שלי")
BASE_WAGE_ONLY = fixed(
    "בהיעדר תלושי שכר, יבסס התובע את תביעתו על כך שלא קיבל כל תשלום מעבר לשכר היסוד",
    f"בהיעדר תלושי שכר, ו{ADVICE}, אבסס את תביעתי על כך שלא קיבלתי כל תשלום מעבר לשכר היסוד")
HEBREW_CONTRACT = fixed(
    "התובע הוחתם על הסכם עבודה הכתוב בעברית, שפה אשר אינה שגורה בפיו ואותה אינו קורא, ותוכן "
    "ההסכם לא הוסבר לו מעולם. התובע יטען כי אין לראות בהסכם זה משום הודעה לעובד כנדרש בחוק.",
    "הוחתמתי על הסכם עבודה הכתוב בעברית, שפה אשר אינה שגורה בפיי ואותה אינני קורא, ותוכן ההסכם לא הוסבר לי "
    f"מעולם. {ADVICE}, אטען כי אין לראות בהסכם זה משום הודעה לעובד כנדרש בחוק.")
NO_CONTRACT = fixed(
    "התובע לא הוחתם על כל הסכם עבודה (ומכל מקום לא קיבל לידיו הסכם כזה), ואף לא קיבל הודעה על תנאי "
    "העבודה, כנדרש בחוק הודעה לעובד.",
    "לא הוחתמתי על כל הסכם עבודה (ומכל מקום לא קיבלתי לידיי הסכם כזה), ואף לא קיבלתי הודעה על תנאי העבודה.")
YOUTH_MINIMUM_SOURCE = "תקנות שכר מינימום (נוער עובד וחניכים), התשמ\"ח-1987"
MIN_WAGE_CHANGED = fixed("שכר המינימום השתנה במהלך תקופת עבודת התובע", f"{ADVICE}, השתנה שכר המינימום במהלך תקופת עבודתי")


def not_barred(months: str, years: str) -> str:
    """How much of the employment is not time-barred (user, 12.12.2026), after the whole of it."""
    part = f"כ-{months} חודשים ({years}) שלא התיישנו."
    return say(f", מתוכם {part}", f", מתוכם, ו{ADVICE}, {part}")


def dismissal_as_resigned(law: str) -> str:
    return say(f"התובע יטען כי בנסיבות התפטרותו לא ניתן לדרוש ממנו כי ימשיך בעבודתו, וכי משכך, ובהתאם להוראות {law}, "
               "יש לראות בהתפטרותו פיטורים.",
               f"{ADVICE}, אטען כי בנסיבות התפטרותי לא ניתן לדרוש ממני כי אמשיך בעבודתי, וכי משכך, ובהתאם להוראות "
               f"{law}, יש לראות בהתפטרותי פיטורים.")


def slept_at_home(to: str, fare: str) -> str:
    return say(f"התובע לן בביתו ונסע מדי יום מביתו {to} וחזרה{fare}, על חשבונו.",
               f"לנתי בביתי ונסעתי מדי יום מביתי {to} וחזרה{fare}, על חשבוני.")


def at_daily_cost(amount: str) -> str:
    return f", בעלות יומית של {amount} ₪"


def travel_route(route: str) -> str:
    """route: the lawyer's words, the same in both documents."""
    return say(f"מסלול הנסיעה: {route}.", f"מסלול הנסיעה: {route}.")


def commuted_from_lodging(cost: str) -> str:
    return say(f"התובע נסע מדי יום ממקום לינתו לעבודה וחזרה{cost}, על חשבונו.",
               f"נסעתי מדי יום ממקום לינתי לעבודה וחזרה{cost}, על חשבוני.")


def slept_away(place: str, freq: str, cost: str) -> str:
    """place: LODGING_PLACE / LODGING_UNKNOWN."""
    say(f"והיה שב לביתו {freq}. עלות נסיעות התובע לביתו עמדה על כ-{cost} ₪ (הלוך ושוב) והוא נדרש לממנן על חשבונו.",
        f"והייתי שב לביתי {freq}. עלות נסיעותיי לביתי עמדה על כ-{cost} ₪ (הלוך ושוב) ונדרשתי לממנן על חשבוני.")
    return (f"{place} והיה שב לביתו {freq}. "
            f"עלות נסיעות התובע לביתו עמדה על כ-{cost} ₪ (הלוך ושוב) והוא נדרש לממנן על חשבונו.")


def permit_deducted(span: str, amount: str) -> str:
    return say(f"{span} ניכתה הנתבעת משכרו של התובע את עלות אישורי העבודה, בסך של {amount} ₪ לחודש.",
               f"{span} ניכתה הנתבעת משכרי את עלות אישורי העבודה, בסך של {amount} ₪ לחודש.")


def managed_by(managers: list[str]) -> str:
    def line(lead: str, by: str) -> str:
        ws = [f"{by} {m}" for m in managers]
        return lead + (", ".join(ws[:-1]) + " ו" + ws[-1] if len(ws) > 1 else ws[0]) + "."
    return say(line("התובע נוהל בשוטף ", "באמצעות"), line("נוהלתי בשוטף ", "על ידי"))


def seniority_at_start(years: str) -> str:
    return say(f"במועד תחילת עבודתו בשירות הנתבעת החזיק התובע בוותק ענפי של {years}.",
               f"במועד תחילת עבודתי בשירות הנתבעת החזקתי בוותק ענפי של {years}.")


def work_stopped(long_break: bool) -> str:
    """After the reason. A break of more than half a year, after which the seniority starts again, is not
    a leave of the same work (user, 25.12.2026)."""
    if long_break:
        return say(" חלה הפסקה בעבודתו של התובע.", " חלה הפסקה בעבודתי.")
    return say(' הוצא התובע לחל"ת.', ' הוצאתי לחל"ת.')


def nothing_beyond_wage(items: str, but: str = "") -> str:
    """but: what the claim deducts (claim_paid.except_deducted)."""
    return say(f'מעבר לשכר הנ"ל לא קיבל התובע כל תוספת ו/או זכות סוציאלית כנדרש בצווי ההרחבה ובחוק{but}. '
               f"כך למעשה לא קיבל התובע כל תשלום עבור {items}.",
               f'מעבר לשכר הנ"ל לא קיבלתי כל תוספת ו/או זכות סוציאלית{but}. '
               f"כך למעשה לא קיבלתי כל תשלום עבור {items}.")


def scope_lead(youth: bool, adult: bool) -> str:
    """The law the regular hours were counted by: a worker under 18 is under the youth law (24.12.2026)."""
    if youth and adult:
        return say("על בסיס היקף עבודתו זה, על בסיס חוק עבודת הנוער עד שמלאו לתובע 18 שנה ועל בסיס חוק שעות "
                   "עבודה ומנוחה לאחר מכן, ביצע התובע",
                   f"{ADVICE}, על בסיס חוק עבודת הנוער עד שמלאו לי 18 שנה ועל בסיס חוק שעות עבודה ומנוחה "
                   "לאחר מכן, ביצעתי")
    law = "חוק עבודת הנוער" if youth else "חוק שעות עבודה ומנוחה"
    return say(f"על בסיס היקף עבודתו זה ועל בסיס {law} ביצע התובע", f"{ADVICE}, ועל בסיס {law}, ביצעתי")


SCOPE_IS = fixed("עמד היקף המשרה של התובע", "עמד היקף משרתי")


def hours_full_version(text: str) -> str:
    """The plaintiff's full version of the hours, when the low side was entered (user, 21.12.2026)."""
    return say(f"יצוין, כי לגרסת התובע, {text}. לצרכי התביעה חושבו זכויות התובע על הצד הנמוך, "
               "על בסיס שעות העבודה המפורטות לעיל.",
               f"יצוין, כי {text}. {ADVICE}, לצרכי התביעה חושבו זכויותיי על הצד הנמוך, "
               "על בסיס שעות העבודה המפורטות לעיל.")


# construction order 2015 §6(ו)-(ז), marked on the form (construction-tariff SKILL §עובד שיפוצים)
RENOVATION_WORKER = fixed(
    'התובע ביצע עבודות שיפוצים בשירות הנתבעת, שעיקר עיסוקה בעבודות שיקום, שימור ושדרוג מבנים, ולפיכך הוא '
    '"עובד שיפוצים" כהגדרתו בסעיף 6(ז) לצו ההרחבה בענף הבנייה.',
    f'ביצעתי עבודות שיפוצים בשירות הנתבעת, שעיקר עיסוקה בעבודות שיקום, שימור ושדרוג מבנים. {ADVICE}, אני '
    '"עובד שיפוצים" כהגדרתו בסעיף 6(ז) לצו ההרחבה בענף הבנייה.')


def renovation_grade(inp: dict) -> str:
    """Whose table the tariff grade is of; a certified foreman is on the foremen's table."""
    return " לעובד שיפוצים" if inp.get("is_renovation_worker") and not inp.get("is_construction_foreman") else ""


def construction_orders(start, end) -> str:
    """The construction orders whose wage tables applied in the claim period: 2015, and from 1.4.2025
    the order of 2025 (user, 24.12.2026; construction-tariff SKILL)."""
    new = date(2025, 4, 1)
    if start and start >= new:
        return "צו ההרחבה לשנת 2025"
    return "צווי ההרחבה לשנת 2015 ולשנת 2025" if end and end >= new else "צו ההרחבה לשנת 2015"
