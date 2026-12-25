"""How the exports explain that the regular wage of overtime, severance and pension holds the order's
seniority bonus and family allowance (seniority-bonus/SKILL.md §In the base of other rights). The
values are read from the period-month records; nothing is calculated here."""

from __future__ import annotations

from .layout import Ctx, legal_rule, month_bounds

FIELDS = (("seniority_supplement", "תוספת ותק"), ("family_supplement", "תוספת משפחה"))


def _parts(rec: dict) -> list[tuple[str, float]]:
    return [(label, v) for key, label in FIELDS if (v := float(rec.get(key) or 0)) > 0.005]


def present(records: list[dict]) -> list[str]:
    """The supplements' names, of the records given."""
    return [label for key, label in FIELDS if any(float(r.get(key) or 0) > 0.005 for r in records)]


def wage_parts(last_salary_info: dict) -> str:
    """" (שכר של 7,000.00 ₪, תוספת ותק של 105.00 ₪ ותוספת משפחה של 29.00 ₪)", or ""."""
    used = (last_salary_info.get("pmrs_used") or [None])[0]
    parts = _parts(used) if used else []
    if not parts:
        return ""
    words = [f"שכר של {float(used['salary_alone']):,.2f} ₪", *(f"{label} של {v:,.2f} ₪" for label, v in parts)]
    return f" ({', '.join(words[:-1])} ו{words[-1]}, למשרה מלאה)"


def supplement_lines(ctx: Ctx, topic: str) -> list[str]:
    """The Excel explanation of a sheet: the rule with its source, and the monthly value of the
    supplements by the month it changed (claim period only). Cleaning pension: none, its order's own
    addition is explained there."""
    if topic == "pension" and ctx.inp.get("industry") == "cleaning":
        return []
    recs = sorted((r for r in ctx.s.get("period_month_records") or []
                   if ctx.keep_expired or ctx.frac(*month_bounds(r["month"])) > 0), key=lambda r: tuple(r["month"]))
    runs: list[tuple[str, str]] = []
    for r in recs:
        text = " + ".join(f"{label} {v:,.2f} ₪" for label, v in _parts(r))
        if text != (runs[-1][1] if runs else ""):
            runs.append((f"{int(r['month'][1]):02d}.{int(r['month'][0])}", text))
    if not runs:
        return []
    values = "; ".join(f"מ-{m}: {text or 'ללא תוספת'}" for m, text in runs)
    return [x for x in (legal_rule(topic, "supplements"), f"ערך התוספות לחודש במשרה מלאה: {values}.") if x]
