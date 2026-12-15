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


# A fact the gross-up rests on (user, 13.12.2026: a fact line of its own); kept in the claim
NO_OTHER_INCOME = ("במהלך תקופת עבודתו בשירות הנתבעת לא היו לתובע הכנסות נוספות מלבד שכרו מהנתבעת, "
                   "ולפיכך חושב המס על שכר זה בלבד")


def net_basis_text(letter: str | None = None) -> str:
    return (f"התובע יבסס תביעתו על ערכי ברוטו וימיר את שכר הנטו שקיבל לשכר ברוטו בדרך של גילום, "
            f"{ref(letter)}. {NO_OTHER_INCOME}")


# A fixed 12% chosen for the case (user, 13.12.2026): the office's former wording, no gross-up sheet
FIXED_NET_BASIS = "התובע יבסס תביעתו על ערכי ברוטו וימיר שכר הנטו שקיבל לשכר ברוטו על דרך הוספת 12% משכר זה"


def is_fixed(records: list[dict] | None) -> bool:
    """True when the case's net wage is grossed up by a fixed 12% (personal_details.net_to_gross_method)."""
    return any(r.get("net_to_gross_method") == "fixed_12" for r in records or [])


def net_basis(records: list[dict] | None, letter: str | None = None) -> str:
    """The sentence the salary paragraphs open a net wage with, per the case's gross-up method."""
    return FIXED_NET_BASIS if is_fixed(records) else net_basis_text(letter)
