"""What the defendant already paid, against the wording (user, 24.12.2026): a cause speaks of a
completion ("להשלמת", "את מלוא") only when something was paid for it, and of the whole right
("להפרשות", "כל תשלום") only when nothing was. The facts and the causes ask here, so the two never
disagree. Wording only: the sums are those of the employer-deductions module (layer 7).
"""

from __future__ import annotations

from . import claim_layer8 as L8
from . import claim_wording_causes as WC

CENT = 0.005


def sum_paid(c, rid: str) -> bool:
    """The form's "deductions": the defendant paid part of this right."""
    return float(c.per_right.get(rid, {}).get("deduction_amount") or 0) > CENT


def days_used(c) -> bool:
    """Vacation days the plaintiff took and the claim deducts: not "לא שילמה כל תשלום" either."""
    return bool((c.rr.get("vacation") or {}).get("deduct_used_days")
                and L8.fact(L8.right(c.s, "vacation"), "used_days") > CENT)


def in_part(c, rid: str) -> bool:
    # deposited: also the severance deposits that section 14 keeps in the fund, not deducted here
    return c.deposited(rid) > CENT or (rid == "vacation" and days_used(c))


def except_deducted(c) -> str:
    """What "לא קיבל כל תשלום מעבר לשכר" leaves out, or nothing."""
    return WC.except_deducted(any(sum_paid(c, rid) for rid in c.per_right), days_used(c))


def unpaid_name(c, rid: str, name: str) -> str:
    """The object of "הנתבעת לא שילמה לתובע ...": the right, or the rest of it."""
    return WC.WHOLE_RIGHT[name] if in_part(c, rid) else name


def component(c, rid: str, label: str) -> str:
    """The component's name in "מהות התביעה"."""
    return label.replace("אי הפרשה", "הפרשה חלקית") if in_part(c, rid) else label


# The overtime cause says that no premium (or no pay at all) was received; when the form deducts
# overtime pay, only that not all of it was. For the claim and for the affidavit's first person.
OVERTIME_PAID_IN_PART: tuple[tuple[str, str], ...] = (
    (r"(לא קיבל(?:תי)?) כל תשלום \(לא את שכר הבסיס ולא את התוספת בגין העבודה בשעות הנוספות\)", r"\1 את מלוא התשלום"),
    (r"(עבורן לא קיבל(?:תי)?) תוספת שכר", r"\1 את מלוא תוספת השכר"),
    (r"אף לא את שכר הבסיס\)", "אף לא את מלוא שכר הבסיס)"),
    (r"(שכר(?: כולל)?) ללא תוספת עבור שעות נוספות", r"\1 ללא מלוא התוספת עבור שעות נוספות"),
    (r"את שכר הבסיס בלבד, ללא כל תוספת", "את שכר הבסיס, ללא מלוא התוספת"),
    (r"לא כלל כל תוספת עבור השעות הנוספות, ועבור חלק מהן לא שולם (לתובע|לי) אף שכר הבסיס",
     r"לא כלל את מלוא התוספת עבור השעות הנוספות, ועבור חלק מהן לא שולם \1 מלוא שכר הבסיס"),
    (r"(עבור חלקן לא קיבל(?:תי)?) כל תשלום \(לא את שכר הבסיס ולא את התוספת\), (ועבור היתר לא קיבל(?:תי)?) תוספת שכר",
     r"\1 את מלוא התשלום, \2 את מלוא תוספת השכר"),
    # the sentences of 24.12.2026
    (r"את שכר הבסיס בלבד, ללא תוספת השכר", "את שכר הבסיס, ללא מלוא תוספת השכר"),
    (r"(לא שיל(?:מה|ם|מו) (?:לתובעת|לתובע|לי)) כל תשלום עבור השעות הנוספות \(", r"\1 את מלוא התשלום עבור השעות הנוספות ("),
    (r"לא כלל כל תשלום עבור השעות הנוספות, אף לא שכר הבסיס", "לא כלל את מלוא התשלום עבור השעות הנוספות"),
)
