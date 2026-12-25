"""Which rules of a right its Excel sheet used, read from the SSOT (user, 25.12.2026): a source that has
nothing to do with the case (the youth law for an adult, the resignation section for a worker who was
fired) is not cited. No legal rule is decided here: only which of them the calculation already applied."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .layout import Ctx


def _shown(ctx: "Ctx", month) -> bool:
    from .layout import month_bounds
    return ctx.keep_expired or ctx.frac(*month_bounds(month)) > 0


def _overtime(ctx: "Ctx", right: dict) -> set[str]:
    from .layout import is_youth_shift, shift_month
    shifts = [sh for sh in ctx.s.get("shifts") or [] if _shown(ctx, shift_month(sh))]
    used = set()
    for sh in shifts:
        bands = [pb for pb in sh.get("pricing_breakdown") or [] if pb.get("claim_multiplier")]
        rest = [pb for pb in bands if pb["in_rest"]]
        plain = len(rest) < len(bands)
        if rest:
            used |= {"rest", "rest_window"}
        if any(pb.get("tier") for pb in rest):
            used.add("rest_ot")
        if sh.get("order_friday"):
            used.add("friday")
        if plain:
            used.add("rates")
        if bands and is_youth_shift(sh):
            used.add("youth")
        elif plain:
            used.add("week")
            reason = str(sh.get("threshold_reason") or "")
            if "night" in reason or "eve" in reason:
                used.add("short_day")
    return used


def _salary_completion(ctx: "Ctx", right: dict) -> set[str]:
    # A minor's hour (÷173) and day (8 hours) have their sources at the end of the salary sheet
    months = {tuple(mb["month"]) for mb in right.get("monthly_breakdown") or [] if _shown(ctx, mb["month"])}
    used = set()
    for r in ctx.s.get("period_month_records") or []:
        if tuple(r["month"]) not in months or not r.get("minimum_applied"):
            continue
        src = r.get("minimum_source") or "national"
        if src == "tariff" and ctx.inp.get("is_renovation_worker"):
            used.add("renovation")  # the renovation chapter's own table, not §16
        elif src == "tariff":
            used.add("tariff_2025" if tuple(r["month"]) >= (2025, 4) else "tariff")
        else:
            used.add("min_wage")
            used |= {"youth": {"youth_min"}, "cleaning": {"cleaning_min"}}.get(src, set())
    return used or {"min_wage"}


def _holidays(ctx: "Ctx", right: dict) -> set[str]:
    from .layout import d
    win = ctx.win_start("general")
    used = set()
    for y in right.get("per_year") or []:
        if any(_shown(ctx, t["month"]) for t in y.get("temp_pay_months") or []):
            used.add("temp")
        if y.get("election_day_entitled") or any(
                h.get("entitled") and h.get("claim_amount") and (win is None or d(h["gregorian_date"]) >= win)
                for h in y.get("holidays") or []):
            used.add("days")
    start = d(right.get("seniority_eligibility_date"))
    if start and (win is None or start > win):
        used.add("gate")
    return used


def _severance(ctx: "Ctx", right: dict) -> set[str]:
    path = right.get("path")
    if path == "contributions":
        return {"required", "short"} if right.get("contributions_only") else {"required"}
    used = {"law"}
    if (right.get("termination_reason") or ctx.inp.get("termination_reason")) == "resigned_as_fired":
        used.add("as_fired")
    if path == "section_14_holds":
        used.add("required")  # the rule of section 14 itself is stated in the method (section_14.py)
    if right.get("short_period_contributions"):
        used |= {"required", "short"}
    return used


def _recreation(ctx: "Ctx", right: dict) -> set[str]:
    from .layout import d
    new_value = any(d(sg["segment_end"]) >= date(2026, 7, 1)
                    for y in right.get("years") or [] for sg in y.get("segments") or [])
    industry_value = (ctx.inp.get("industry") or "") == "cleaning"
    return {"days"} | ({"value"} if new_value or industry_value else set())


def _pension(ctx: "Ctx", right: dict) -> set[str]:
    adds = ("recreation_addition", "ot_addition", "travel_addition", "seniority_bonus_addition")
    paid = any(float(m.get(k) or 0) > 0 for m in right.get("months") or [] if _shown(ctx, m["month"]) for k in adds)
    return {"rate"} | ({"supplements"} if paid and ctx.inp.get("industry") == "cleaning" else set())


def _travel(ctx: "Ctx", right: dict) -> set[str]:
    return {"rate"} | ({"far"} if right.get("distance_tier") == "far" else set()) \
        | ({"split"} if right.get("split_days") else set())


def _daily_meals(ctx: "Ctx", right: dict) -> set[str]:
    return {"rate"} | ({"higher"} if ctx.s["rights_results"].get("meal_allowance") else set())


def _shift_supplement(ctx: "Ctx", right: dict) -> set[str]:
    night = any(m["basis"] == "night_shift" and _shown(ctx, m["month"]) for m in right.get("monthly_breakdown") or [])
    overtime = (ctx.s["rights_results"].get("overtime") or {}).get("total_claim")
    return {"rate", "short", "ranges"} | ({"whole_shift"} if night else set()) | ({"overtime"} if overtime else set())


def _meal(ctx: "Ctx", right: dict) -> set[str]:
    # who demanded the lodging is argued in the claim, not in the calculation: not cited here
    late = any(tuple(m["month"]) >= (2025, 4) and _shown(ctx, m["month"]) for m in right.get("monthly_breakdown") or [])
    return {"rate", "takshir"} | ({"receipts"} if late else set())


_USED = {
    "overtime": _overtime, "salary_completion": _salary_completion, "holidays": _holidays,
    "severance": _severance, "recreation": _recreation, "pension": _pension, "travel": _travel,
    "meal_allowance": _meal, "daily_meals": _daily_meals,
    "shift_supplement": _shift_supplement,
}


def used_rules(ctx: "Ctx", right_id: str, rules: list[dict]) -> list[dict]:
    """These rules without the ones the sheet did not use; a right that is not listed uses them all."""
    pick = _USED.get(right_id)
    if pick is None:
        return rules
    used = pick(ctx, ctx.s["rights_results"].get(right_id) or {})
    out = [x for x in rules if x["key"] in used]
    if right_id == "overtime" and (ctx.inp.get("alternative") or {}).get("daily_threshold") == "nine":
        # The alternative calculation by a 9-hour day: the ruling on the 8.4-hour day is not its source
        out = [{**x, "source": "; ".join(s for s in x["source"].split("; ") if s.startswith("סעיף"))}
               if x["key"] == "week" else x for x in out]
    return out
