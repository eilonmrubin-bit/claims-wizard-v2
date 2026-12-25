"""Step 0a: the rules by which one answer on the form decides another (PIPELINE.md §שלב ⓪א).

Five rules, each approved by the user; no other rule is added here without the skill. Nothing
after this step checks these conditions again: the calculation, the claim, the Excel and the
screen read the value in SSOT.input.
"""

from dataclasses import replace
from datetime import date

from ..ssot import InputNormalization, SSOTInput


def _until(items: list, cutoff: date) -> list:
    """The periods up to the cutoff: one that starts after it is left out, one that ends after it is cut."""
    return [replace(x, end=min(x.end, cutoff)) if x.end else x
            for x in items if x.start is None or x.start <= cutoff]


def normalize(entered: SSOTInput, today: date | None = None) -> tuple[SSOTInput, list[InputNormalization]]:
    """The input to calculate by, and what was changed in it. The entered input is not modified.
    today: the day of the calculation; None = the work is not cut at it."""
    result = entered
    applied: list[InputNormalization] = []

    # The metal order 2004 covers a plant of up to 20 workers only. With more, the metal order
    # 1979 and the industry pension order 2006 apply (user, 20.12.2026)
    size = ((entered.right_specific_inputs or {}).get("industry") or {}).get("employer_size")
    if entered.industry == "metal" and size == "large":
        result = replace(result, industry="metal_large")
        applied.append(InputNormalization("metal_large", "industry", "metal", "metal_large"))

    # The alternative calculation without the agriculture order: a gardening worker is calculated,
    # and shown, as one of the general law (user, 25.12.2026)
    if entered.industry == "gardening" and entered.alternative and entered.alternative.gardening_general_law:
        result = replace(result, industry="general")
        applied.append(InputNormalization("gardening_general_law", "industry", "gardening", "general"))

    # Without a work permit there are by definition no payslips (user, 12.12.2026)
    claim = entered.claim_document
    if claim.work_permit == "without" and claim.payslips != "none":
        result = replace(result, claim_document=replace(claim, payslips="none"))
        applied.append(InputNormalization("no_permit_no_payslips", "claim_document.payslips", claim.payslips, "none"))

    # Slept at home: the lodging periods, kept on the form, are not part of the calculation, so
    # travel is every work day and no אש"ל (user, 12.12.2026)
    if claim.lodging_place == "home" and entered.lodging_input is not None:
        periods = len(entered.lodging_input.periods)
        result = replace(result, lodging_input=None)
        if periods:
            applied.append(InputNormalization("sleeps_at_home", "lodging_input", periods, None))

    # Work that has not been done yet is not claimed: every right is computed up to today, or up to
    # the filing date when it is later (user, 25.12.2026)
    cutoff = max(today, entered.filing_date or today) if today else None
    last = max((p.end for p in entered.employment_periods if p.end), default=None)
    if cutoff and last and last > cutoff and min(p.start for p in entered.employment_periods) <= cutoff:
        lodging = result.lodging_input
        result = replace(
            result,
            employment_periods=_until(result.employment_periods, cutoff),
            work_patterns=_until(result.work_patterns, cutoff),
            salary_tiers=_until(result.salary_tiers, cutoff),
            lodging_input=replace(lodging, periods=_until(lodging.periods, cutoff)) if lodging else None,
        )
        applied.append(InputNormalization("future_end", "employment_periods", last, cutoff))

    return result, applied
