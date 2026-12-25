"""The Excel's explanation of overtime where the industry's order departs from the law
(overtime SKILL §Industry Overrides): the regular day, the rest-window rate and the order's Friday."""

# What the orders say, for the wording only: the hours and the sums come from the SSOT. A test
# (test_order_overtime) ties both sets to the calculation's settings.
EIGHT_HOUR_DAY = {"wood", "wood_large"}
REST_AT_175 = {"agriculture", "gardening"}


def regular_day(industry: str | None) -> str:
    """"8.4 שעות בשבוע של חמישה ימים, 8 שעות בשבוע של שישה ימים"; one day length by the order (wood)."""
    if industry in EIGHT_HOUR_DAY:
        return "8 שעות"
    return "8.4 שעות בשבוע של חמישה ימים, 8 שעות בשבוע של שישה ימים"


def rest_lines(industry: str | None, shifts: list[dict]) -> list[str]:
    """How the hours in the rest window are priced, and the Fridays paid at 150% (agriculture)."""
    if industry in REST_AT_175:
        lines = ["שעות שבתוך חלון המנוחה השבועית מתומחרות בשיעור 175%, לרבות השעתיים הנוספות הראשונות שבתוכו, "
                 "והשעות הנוספות שאחריהן בשיעור 200%."]
    else:
        lines = ["שעות שבתוך חלון המנוחה השבועית מתומחרות בשיעור 150%, והשעות הנוספות שבתוכו בשיעור 175% ו-200%."]
    if any(sh.get("order_friday") for sh in shifts):
        lines.append("ביום שישי, במקום עבודה שעובדים בו חמישה ימים בשבוע, כל שעה שלפני זמן המנוחה מתומחרת בשיעור 150%.")
    return lines
