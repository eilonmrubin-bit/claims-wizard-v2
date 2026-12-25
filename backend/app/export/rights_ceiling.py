"""The ceiling of the insured wage in the Excel pension and severance-contribution sheets."""

from . import claim_wording_causes as WC
from .layout import Ctx
from .legal_text import name
from .rule_sources import short_source


def wage_ceiling_line(ctx: Ctx) -> str:
    """The ceiling of the insured wage: the average wage, or twice it by the metal order of 2006."""
    double = ctx.inp.get("industry") == "metal_large"
    order, cap = (short_source(name("order.metal_pension2006")), "פעמיים השכר הממוצע במשק") if double else (short_source(name("order.pension")), "השכר הממוצע במשק")
    return f"בחודשים שבהם השכר עלה על {cap}, ההפרשות חושבו לפי תקרה זו, בהיקף משרה מלא ({order})."


def insured_wage(salary_key: str, it: dict) -> tuple[float, float]:
    """A month's insured wage and job scope: a wage above the ceiling is insured up to it, shown as
    the month's salary at full scope (a month employed in part: that part), so that
    salary × scope × rate stays the month's value."""
    if it.get("wage_ceiling") is not None:
        return it["wage_ceiling"], it.get("wage_ceiling_share", 1)
    return it[salary_key], it["job_scope"]


def ceiling_method(months: list[dict], ctx: Ctx) -> list[str]:
    """The explanation lines on the wage ceiling, when it capped a month."""
    capped = [it for it in months if it.get("wage_ceiling") is not None]
    if not capped:
        return []
    out = [wage_ceiling_line(ctx)]
    parts = WC.ceiling_parts(capped)
    if parts:
        out.append(f"בחודש עבודה חלקי התקרה יחסית לימי ההעסקה בחודש, והחלק היחסי מוצג בעמודת היקף המשרה: {parts}.")
    return out
