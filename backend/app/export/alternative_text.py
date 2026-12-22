"""Plain words for the options of the alternative calculation (SSOTInput.alternative).

Neutral wording only: the file may be shown to the court or the parties, so nothing says what
it is for (user, 13.12.2026).
"""


def _num(x) -> str:
    v = float(x)
    return f"{v:g}"


def describe_alternative(alt: dict | None) -> list[str]:
    """One line per option that differs from the regular calculation."""
    if not alt:
        return []
    lines = []
    if alt.get("net_as_gross"):
        lines.append("השכר ששולם בנטו נחשב כברוטו, בלי גילום לברוטו.")
    elif alt.get("employee_pension") == "with":
        lines.append("הגילום לברוטו כולל את חלק העובד בהפרשות לפנסיה.")
    elif alt.get("employee_pension") == "without":
        lines.append("הגילום לברוטו אינו כולל את חלק העובד בהפרשות לפנסיה.")
    if alt.get("hourly_basis") == "actual_hours":
        lines.append("שעות נוספות: הערך השעתי לפי כל השעות שעבד העובד בחודש.")
    if alt.get("claim_scope") == "premium_only":
        lines.append("שעות נוספות: נתבעת התוספת בלבד.")
    if alt.get("monthly_ot_cap") not in (None, ""):
        lines.append(f"שעות נוספות: עד {_num(alt['monthly_ot_cap'])} שעות נוספות בחודש.")
    return lines
