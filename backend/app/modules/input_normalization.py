"""Step 0a: the rules by which one answer on the form decides another (PIPELINE.md §שלב ⓪א).

Four rules, each approved by the user; no other rule is added here without the skill. Nothing
after this step checks these conditions again: the calculation, the claim, the Excel and the
screen read the value in SSOT.input.
"""

from dataclasses import replace

from ..ssot import InputNormalization, SSOTInput


def normalize(entered: SSOTInput) -> tuple[SSOTInput, list[InputNormalization]]:
    """The input to calculate by, and what was changed in it. The entered input is not modified."""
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

    return result, applied
