"""How the exports explain severance when section 14 holds (severance/SKILL.md §Section 14 by Deposit
Periods): what the deposits replace, in which periods. The values are read from the SSOT."""

from __future__ import annotations

from datetime import date

from .layout import legal_rule

LAW = "סעיף 14 לחוק פיצויי פיטורים"


def _day(x) -> str:
    return (x if isinstance(x, date) else date.fromisoformat(str(x)[:10])).strftime("%d.%m.%Y")


def _periods(sv: dict) -> str:
    """"01.01.2019–31.12.2020 ו-01.03.2022–31.12.2022", or "" when the whole employment was deposited for."""
    spans = [f"{_day(p['start'])}–{_day(p['end'])}" for p in sv.get("deposit_periods") or []]
    if not spans:
        return ""
    return f"{', '.join(spans[:-1])} ו-{spans[-1]}" if spans[1:] else spans[0]


def _excess(sv: dict) -> bool:
    """More was deposited than the order's rate, and it is credited to the top-up."""
    return float(sv.get("section_14_excess") or 0) > 0.005


def deduction_label(sv: dict, rate: float) -> str:
    """The line that takes off what the deposits replace. rate: its share of the severance, 0 = varies."""
    spans = _periods(sv)
    where = f" בתקופת ההפקדות {spans}" if spans else ""
    of_what = "אותה תקופה" if spans else "כל התקופה"
    share = f" ({rate:.0%} מהפיצויים בגין {of_what})" if rate > 0.005 else ""
    above = " וההפקדות שמעבר לשיעור שבצו" if _excess(sv) else ""
    return f"בניכוי חלק הפיצויים שההפקדות באות במקומו לפי {LAW}{above}{where}{share}"


def summary_label(sv: dict) -> dict:
    """The label of the deduction in the summary, when it is only what was deposited before the order's age."""
    age = sv.get("on_account_age")
    return {"deduction_label": f"בניכוי סכומים שהופקדו לפני גיל {age}, על חשבון הפיצויים"} if age else {}


def method_lines(sv: dict) -> list[str]:
    """The Excel explanation of the calculation."""
    if sv.get("path") == "section_14_falls":
        return ["סעיף 14 אינו חל (ההפקדות בפועל נמוכות מהנדרש), ולכן הפיצויים נתבעים במלואם."]
    if sv.get("path") != "section_14_holds":
        return []
    spans = _periods(sv)
    age = sv.get("on_account_age")
    top_up = ("נתבעת ההשלמה לפי השכר הקובע, בניכוי ההפקדות שמעבר לשיעור שבצו, שהופקדו על חשבונה." if _excess(sv)
              else "נתבעת ההשלמה לפי השכר הקובע. הכספים שבקופה שייכים לעובד ואינם מנוכים"
                   + (", פרט לסכומים שהופקדו לפני גיל {age}." if age else ".").format(age=age))
    if age:
        top_up += f" סכומים שהופקדו לפני גיל {age}, לפני שחלה חובת הפקדה, מנוכים על חשבון הפיצויים."
    where = [f"סעיף 14 חל בתקופה שבה בוצעו ההפקדות ({spans}): {top_up}",
             "בתקופה שבה לא בוצעו הפקדות נתבעים הפיצויים במלואם, לפי השכר הקובע."
             ] if spans else [f"סעיף 14 חל על כל התקופה: {top_up}"]
    return [*where, *(x for x in (legal_rule("severance", "s14"),) if x)]
