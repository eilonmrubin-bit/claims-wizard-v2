"""The severance sheet's explanation of the determining wage (severance/SKILL.md §Last Salary Determination)."""

from .layout import d, fmt_d, legal_rule


def determining_wage_lines(last_salary_info: dict) -> list[str]:
    """Why a month's determining wage is not the wage it was paid by, with the source (user, 25.12.2026):
    the last wage after a rise, the wage on the eve of a reduction. Empty for a wage that never changed."""
    out = [legal_rule("severance", "last_wage")] if last_salary_info.get("wage_rose") else []
    cuts = [u for u in last_salary_info.get("pmrs_used") or [] if u.get("before_reduction")]
    if cuts:
        out.append(legal_rule("severance", "wage_cut"))
        out.extend(f"השכר ערב ההפחתה, עד {fmt_d(d(u['period_end']))}: {u['salary_monthly']:,.2f} ₪."
                   for u in reversed(cuts))
    return [x for x in out if x]
