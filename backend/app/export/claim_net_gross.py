"""Statement of claim: how the salary paragraphs speak of a net wage grossed up to gross.

A net wage is grossed up per month (net-to-gross SKILL). The claim states it in the salary
paragraphs and cites the gross-up sheet of the Excel appendix by its letter. The former
chapter "גילום שכר הנטו לשכר ברוטו" before the causes was removed (user, 15.12.2026).
"""

from __future__ import annotations


# The claim chapter "גילום שכר הנטו לשכר ברוטו" was removed (user, 15.12.2026): the salary
# paragraphs cite the gross-up sheet of the Excel appendix, and the case law moved to the
# in-app "רקע נורמטיבי" library (frontend/src/legal/background.tsx).
def ref(letter: str | None = None) -> str:
    """Where the claim sends the reader for the gross-up: the appendix sheet."""
    return f"כמפורט בנספח {letter}" if letter else 'כמפורט בנספח החישובים, בגיליון "גילום נטו לברוטו"'


# The user's wording of the salary paragraph (15.12.2026); the letter is the Excel sheet's,
# from the same numbering (excel_appendix.appendix_letters), never written by hand
AGREEMENT = ("בין הצדדים הוסכם על שכר נטו, כך שהנתבעת נטלה על עצמה לשאת בכל הניכויים משכר התובע, לרבות מס הכנסה, "
             "דמי ביטוח לאומי, דמי ביטוח בריאות וחלק העובד בהפרשות לפנסיה (כדבר שבשגרה הפרישה הנתבעת לקופת "
             "הפנסיה סכומים חסרים עבור התובע, ובכך גילתה דעתה על הסכמתה לשאת גם בחלק העובד שבהפרשות, ומשכך "
             "מגולם גם רכיב זה)")
# The parenthesis: only with fictitious payslips, the employer's routine (partial) deposits show it agreed
# to bear the employee share too (user, 20.12.2026)
# Without the employee pension share (user, 20.12.2026): the gross-up includes it only when the
# payslips were fictitious (net-to-gross SKILL); otherwise the claim does not say the employer took it on
AGREEMENT_NO_PENSION = ("בין הצדדים הוסכם על שכר נטו, כך שהנתבעת נטלה על עצמה לשאת בכל הניכויים משכר התובע, "
                        "לרבות מס הכנסה, דמי ביטוח לאומי ודמי ביטוח בריאות")


def with_pension(records: list[dict] | None) -> bool:
    """True when the case's gross-up included the employee pension share."""
    return any(float((r.get("net_to_gross") or {}).get("employee_pension_rate") or 0) > 0 for r in records or [])


def agreement(records: list[dict] | None) -> str:
    return AGREEMENT if with_pension(records) else AGREEMENT_NO_PENSION


def calc_ref(letter: str | None = None) -> str:
    """"...והכל כמפורט בתחשיב התובע המצורף ומסומן א'" (the gross-up sheet's letter)."""
    # "כמחויב בדין" (user, 21.12.2026)
    return f"והכל כמחויב בדין וכמפורט בתחשיב התובע המצורף ומסומן {letter}" if letter else \
        "והכל כמחויב בדין וכמפורט בתחשיב התובע המצורף לכתב התביעה"


def net_basis_text(letter: str | None = None, records: list[dict] | None = None) -> str:
    return (f"{agreement(records) if records is not None else AGREEMENT}, משכך יבסס התובע את תביעתו על ערכי ברוטו וימיר את שכר הנטו שקיבל לשכר ברוטו "
            f"בדרך של גילום, {calc_ref(letter)}")


# A fixed 12% chosen for the case (user, 13.12.2026): the office's former wording, no gross-up sheet
FIXED_NET_BASIS = "התובע יבסס תביעתו על ערכי ברוטו וימיר שכר הנטו שקיבל לשכר ברוטו על דרך הוספת 12% משכר זה"


def is_fixed(records: list[dict] | None) -> bool:
    """True when the case's net wage is grossed up by a fixed 12% (personal_details.net_to_gross_method)."""
    return any(r.get("net_to_gross_method") == "fixed_12" for r in records or [])


def net_basis(records: list[dict] | None, letter: str | None = None) -> str:
    """The sentence the salary paragraphs open a net wage with, per the case's gross-up method."""
    return FIXED_NET_BASIS if is_fixed(records) else net_basis_text(letter, records or [])
