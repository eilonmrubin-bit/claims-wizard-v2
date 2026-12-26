"""Order of the rights in the claim, the Excel files and the app's results (user, 10.12 + 12.12.2026).

The statement of claim lists its components in this order; the results screen, the rights table
and the Excel sheets follow it. frontend/src/results/rightsOrder.ts keeps a copy (checked by
rightsOrder.test.ts).
"""

RIGHTS_ORDER = ["unpaid_wages", "overtime", "severance",
                "pension", "training_fund", "recreation", "vacation", "holidays", "travel",
                "salary_completion", "unlawful_deductions", "meal_allowance", "daily_meals",
                "travel_time", "shift_supplement",
                "seniority_bonus", "annual_grant", "meal_money",
                "family_allowance", "section_26", "notice_law",
                "prior_notice", "unlawful_dismissal"]  # last, as in the causes (user, 10.12.2026)


def rights_rank(right_id: str) -> int:
    """Position in the claim order; unknown rights go last."""
    return RIGHTS_ORDER.index(right_id) if right_id in RIGHTS_ORDER else len(RIGHTS_ORDER)
