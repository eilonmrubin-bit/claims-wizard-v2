"""The Excel's explanation of overtime where the industry's order departs from the law
(overtime SKILL §Industry Overrides): the regular day, the rest-window rate and the order's Friday."""

from .layout import legal_rule

# What the orders say, for the wording only: the hours and the sums come from the SSOT. A test
# (test_order_overtime) ties both sets to the calculation's settings.
EIGHT_HOUR_DAY = {"wood", "wood_large", "metal_large"}
REST_AT_175 = {"agriculture", "gardening"}
REST_AT_200 = {"metal_large"}


def regular_day(industry: str | None, nine: bool = False) -> str:
    """"8.4 שעות בשבוע של חמישה ימים, 8 שעות בשבוע של שישה ימים"; one day length by the order (wood, metal over 20 workers).
    nine: the alternative calculation by a 9-hour day in a 5-day week."""
    if industry in EIGHT_HOUR_DAY:
        return "8 שעות"
    return f"{9 if nine else 8.4} שעות בשבוע של חמישה ימים, 8 שעות בשבוע של שישה ימים"


def regular_day_source(industry: str | None, nine: bool = False) -> list[str]:
    """The source of the general regular day (docs/legal/LEGAL_TEXT.md); an order's own day has its order,
    and the source's 8.4 hours are not the alternative calculation's 9."""
    return [] if nine or industry in EIGHT_HOUR_DAY else [x for x in [legal_rule("overtime", "week")] if x]


def rest_lines(industry: str | None, shifts: list[dict]) -> list[str]:
    """How the hours in the rest window are priced, and the Fridays paid at 150% (agriculture)."""
    if industry in REST_AT_175:
        lines = ["שעות שבתוך חלון המנוחה השבועית מתומחרות בשיעור 175%, לרבות השעתיים הנוספות הראשונות שבתוכו, "
                 "והשעות הנוספות שאחריהן בשיעור 200%."]
    elif industry in REST_AT_200:
        lines = ["כל שעה שבתוך חלון המנוחה השבועית מתומחרת בשיעור 200%, לפי צו ההרחבה."]
    else:
        lines = ["שעות שבתוך חלון המנוחה השבועית מתומחרות בשיעור 150%, והשעות הנוספות שבתוכו בשיעור 175% ו-200%."]
    if any(sh.get("order_friday") for sh in shifts):
        lines.append("ביום שישי, במקום עבודה שעובדים בו חמישה ימים בשבוע, כל שעה שלפני זמן המנוחה מתומחרת בשיעור 150%.")
    return lines
