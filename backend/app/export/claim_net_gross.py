"""Statement of claim: how the salary paragraphs speak of a net wage grossed up to gross.

A net wage is grossed up per month (net-to-gross SKILL). The claim states it in the salary
paragraphs and cites the gross-up sheet of the Excel appendix by its letter. The former
chapter "גילום שכר הנטו לשכר ברוטו" before the causes was removed (user, 15.12.2026).
"""

from __future__ import annotations

from .claim_voice import ADVICE, fixed, say
from .claim_wording import CLAIM_BASIS_GROSS, MAIN_PATTERN, TO_GROSS_FIXED, WORK_PATTERN

# The claim chapter "גילום שכר הנטו לשכר ברוטו" was removed (user, 15.12.2026): the salary
# paragraphs cite the gross-up sheet of the Excel appendix, and the case law moved to the
# in-app "רקע נורמטיבי" library (frontend/src/legal/background.tsx).
def ref(letter: str | None = None) -> str:
    """Where the claim sends the reader for the gross-up: the appendix sheet."""
    return f"כמפורט בנספח {letter}" if letter else 'כמפורט בנספח החישובים, בגיליון "גילום נטו לברוטו"'


# The user's wording of the salary paragraph (15.12.2026); the letter is the Excel sheet's,
# from the same numbering (excel_appendix.appendix_letters), never written by hand
AGREED_NET = fixed("בין הצדדים הוסכם על שכר נטו, כך שהנתבעת נטלה על עצמה לשאת בכל הניכויים משכר התובע",
                   "ביני לבין הנתבעת הוסכם על שכר נטו, כך שהנתבעת נטלה על עצמה לשאת בכל הניכויים משכרי")
# net in some of the periods only: the agreement is not said of the others
AGREED_NET_PART = fixed("בין הצדדים הוסכם על שכר נטו בחלק מתקופות העבודה, כך שבתקופות אלה הנתבעת נטלה על עצמה לשאת בכל "
                        "הניכויים משכר התובע",
                        "ביני לבין הנתבעת הוסכם על שכר נטו בחלק מתקופות העבודה, כך שבתקופות אלה הנתבעת נטלה על עצמה לשאת "
                        "בכל הניכויים משכרי")
MISSING_SUMS = fixed("סכומים חסרים עבור התובע", "סכומים חסרים עבורי")
AGREEMENT = (f"{AGREED_NET}, לרבות מס הכנסה, "
             "דמי ביטוח לאומי, דמי ביטוח בריאות וחלק העובד בהפרשות לפנסיה (כדבר שבשגרה הפרישה הנתבעת לקופת "
             f"הפנסיה {MISSING_SUMS}, ובכך גילתה דעתה על הסכמתה לשאת גם בחלק העובד שבהפרשות, ומשכך "
             "מגולם גם רכיב זה)")
# The parenthesis: only with fictitious payslips, the employer's routine (partial) deposits show it agreed
# to bear the employee share too (user, 20.12.2026)
# Without the employee pension share (user, 20.12.2026): the gross-up includes it only when the
# payslips were fictitious (net-to-gross SKILL); otherwise the claim does not say the employer took it on
AGREEMENT_NO_PENSION = (f"{AGREED_NET}, "
                        "לרבות מס הכנסה, דמי ביטוח לאומי ודמי ביטוח בריאות")


def with_pension(records: list[dict] | None) -> bool:
    """True when the case's gross-up included the employee pension share."""
    return any(float((r.get("net_to_gross") or {}).get("employee_pension_rate") or 0) > 0 for r in records or [])


def agreement(records: list[dict] | None) -> str:
    text = AGREEMENT if with_pension(records) else AGREEMENT_NO_PENSION
    kinds = {r.get("salary_input_net_or_gross") for r in records or [] if float(r.get("salary_hourly") or 0) > 0}
    return text.replace(AGREED_NET, AGREED_NET_PART) if {"net", "gross"} <= kinds else text


def calc_ref(letter: str | None = None) -> str:
    """"...והכל כמחויב בדין וכמפורט בתחשיב התובע המצורף". The appendix's letter is never inline:
    the paragraph ends with its own line 'מצ"ב תחשיב רלוונטי מסומן א\'.' (user, 23.12.2026: "למחוק
    את המילים ומסומן א'... ולהוסיף בסוף הפסקה בשורה חדשה כמו בהפניות האחרות", "תמיד"), added by
    PeriodSections.gross_up_ref_lines."""
    # "כמחויב בדין" (user, 21.12.2026)
    return say("והכל כמחויב בדין וכמפורט בתחשיב התובע המצורף" + ("" if letter else " לכתב התביעה"),
               f"והכול כמפורט {_my_calc(letter)}")


def _my_calc(letter: str | None = None) -> str:
    """The affidavit's version of calc_ref: the calculation is the lawyer's."""
    return "בתחשיב שערך עורך הדין שלי, " + ("המצורף" if letter else "המצורף לתצהיר")


# the line that ends a paragraph citing the gross-up sheet (user, 23.12.2026)
def ref_line(letter: str) -> str:
    return f'מצ"ב תחשיב רלוונטי מסומן {letter}.'


def _mine(clause: str) -> str:
    """The day's basis in the first person: its only words about the plaintiff are his work pattern."""
    return clause.replace(WORK_PATTERN, "בדפוס עבודתי").replace(MAIN_PATTERN, "דפוס העבודה העיקרי בו עבדתי")


def net_basis_text(letter: str | None = None, records: list[dict] | None = None) -> str:
    agreed = agreement(records) if records is not None else AGREEMENT
    return agreed + say(
        f", משכך יבסס התובע את תביעתו על ערכי ברוטו וימיר את שכר הנטו שקיבל לשכר ברוטו בדרך של גילום, {calc_ref(letter)}",
        f". משכך, ו{ADVICE}, אבסס את תביעתי על ערכי ברוטו, ושכר הנטו שקיבלתי הומר לשכר ברוטו {_my_calc(letter)}")


def net_with_basis(clause: str, records: list[dict], letter: str | None = None) -> str:
    """The same sentence where the day's basis is stated in it too (a pattern with days of
    different lengths)."""
    return agreement(records) + say(
        f", משכך לצרכי התביעה יבסס התובע את תביעתו על ערכי ברוטו וימיר את שכר הנטו שקיבל לשכר ברוטו בדרך של גילום, "
        f"וכן {clause}, {calc_ref(letter)}.",
        f". משכך, ו{ADVICE}, אבסס את תביעתי על ערכי ברוטו, ושכר הנטו שקיבלתי הומר לשכר ברוטו, "
        f"{_mine(clause)}, {_my_calc(letter)}.")


# A fixed 12% chosen for the case (user, 13.12.2026): the office's former wording, no gross-up sheet
FIXED_NET_BASIS = f"{CLAIM_BASIS_GROSS} {TO_GROSS_FIXED} הוספת 12% משכר זה"


def is_fixed(records: list[dict] | None) -> bool:
    """True when the case's net wage is grossed up by a fixed 12% (personal_details.net_to_gross_method)."""
    return any(r.get("net_to_gross_method") == "fixed_12" for r in records or [])


def net_basis(records: list[dict] | None, letter: str | None = None) -> str:
    """The sentence the salary paragraphs open a net wage with, per the case's gross-up method."""
    return FIXED_NET_BASIS if is_fixed(records) else net_basis_text(letter, records or [])


def wage_input(ssot: dict, tier: dict) -> dict | None:
    """Layer 8 WageInputFacts of a salary tier (by its input type and amount)."""
    amt = round(float(tier.get("amount") or 0), 6)
    for f in ((ssot.get("presentation") or {}).get("facts") or {}).get("wage_inputs") or []:
        if f.get("input_type") == tier.get("type") and round(float(f.get("amount") or 0), 6) == amt:
            return f
    return None


def gross_short(tier: dict, facts: dict | None = None) -> str:
    """The wage as entered, in gross: "448.00 ₪ ליום" (user 12.12.2026). A net wage is grossed
    up per tax year (claim_net_gross): one gross value, or "כ-" and the average by work days
    when the period spans years with different gross-ups."""
    from .claim_periods import money
    unit = {"daily": "ליום", "hourly": "לשעה", "monthly": "לחודש", "per_shift": "למשמרת"}
    amt = float(tier.get("amount") or 0)
    pre = ""
    if tier.get("net_or_gross") == "net" and facts:
        f = facts  # layer 8 BlockFacts: the gross-up ratio over the period's months
        if f.get("net_to_gross") is not None:
            amt *= float(f["net_to_gross"])
            pre = "" if f.get("net_to_gross_uniform", True) else "כ-"
    return f"{pre}{money(amt)} ₪ {unit.get(tier.get('type'), '')}".strip()
