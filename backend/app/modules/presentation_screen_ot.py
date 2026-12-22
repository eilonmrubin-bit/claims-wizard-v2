"""Layer 8: the figures of the results screen's overtime breakdown (presentation/SKILL.md "מסך
התוצאות", plan step 7): the hours and amounts of each tier, per effective period and over the whole
employment, before and after limitation, and the hours of every year, month, week and day of the
detailed tab. Everything is summed here, once, in Decimal, from the shifts' pricing.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from ..ssot import LimitationResults, OtHours, OtPeriod, OtTier, OvertimeScreen
from .presentation_screen import _general_start, month_status

ZERO = Decimal(0)
ORDER = [(0, False), (1, False), (2, False), (0, True), (1, True), (2, True)]
RATE = {(0, False): 100, (1, False): 125, (2, False): 150, (0, True): 150, (1, True): 175, (2, True): 200}


def _month(d: date) -> tuple[int, int]:
    return (d.year, d.month)


def tiers_of(shifts: list, share=None, hourly: Decimal = ZERO) -> list[OtTier]:
    """Tier rows in the screen's order (regular first, then rest; in each the premium-only row
    first). `share(shift)` gives each shift's part in the claim period for hours_after."""
    acc: dict[tuple, OtTier] = {}
    for sh in shifts:
        f = share(sh) if share else None
        for b in sh.pricing_breakdown or []:
            key = (b.tier, bool(b.in_rest), bool(b.unpaid_base))
            t = acc.get(key)
            if t is None:
                rate = Decimal(RATE.get((b.tier, bool(b.in_rest)), 100))
                mult = ZERO if (b.tier, bool(b.in_rest)) == (0, False) else (rate if b.unpaid_base else rate - 100) / 100
                t = acc[key] = OtTier(tier=b.tier, in_rest=bool(b.in_rest), full_hour=bool(b.unpaid_base),
                                      rate_pct=rate, hour_claim=mult * hourly)
            t.hours += b.hours
            t.amount += b.claim_amount
            if f is not None:
                t.hours_after += b.hours * f
                t.amount_after += b.claim_amount * f
    return [acc[(t, r, full)] for t, r in ORDER for full in (False, True) if (t, r, full) in acc]


def _add(h: OtHours, sh) -> None:
    h.shifts += 1
    h.regular += sh.regular_hours - (sh.rest_window_regular_hours or ZERO)
    h.rest_regular += sh.rest_window_regular_hours or ZERO
    h.ot1 += sh.ot_tier1_hours - (sh.rest_window_ot_tier1_hours or ZERO)
    h.rest_ot1 += sh.rest_window_ot_tier1_hours or ZERO
    h.ot2 += sh.ot_tier2_hours - (sh.rest_window_ot_tier2_hours or ZERO)
    h.rest_ot2 += sh.rest_window_ot_tier2_hours or ZERO
    h.claim += sh.claim_amount or ZERO


def _summary(p: OtPeriod, shifts: list) -> OtPeriod:
    p.shifts = len(shifts)
    p.total_hours = sum((s.net_hours for s in shifts), ZERO)
    p.regular_hours = sum((s.regular_hours for s in shifts), ZERO)
    p.ot_hours = sum((s.ot_tier1_hours + s.ot_tier2_hours for s in shifts), ZERO)
    p.total_claim = sum((s.claim_amount or ZERO for s in shifts), ZERO)
    p.tier_hours = sum((t.hours for t in p.tiers), ZERO)
    p.tier_hours_after = sum((t.hours_after for t in p.tiers), ZERO)
    return p


def overtime_screen(shifts: list, pmrs: list, effective_periods: list, lim: LimitationResults) -> OvertimeScreen:
    out = OvertimeScreen()
    shifts = [s for s in shifts or [] if s.assigned_day is not None]
    if not shifts:
        return out
    ws = _general_start(lim)
    pr = lim.per_right.get("overtime")
    fractions = {tuple(pm.month): pm.fraction for pm in (pr.partial_months or [])} if pr else {}

    def share(sh) -> Decimal:
        m = _month(sh.assigned_day)
        st = month_status(m, ws)
        return ZERO if st == "excluded" else Decimal(1) if st == "claimable" else fractions.get(m, Decimal(1))

    out.total = _summary(OtPeriod(tiers=tiers_of(shifts, share)), shifts)
    by_period: dict[str, list] = {}
    for sh in shifts:
        by_period.setdefault(sh.effective_period_id, []).append(sh)
    eps = {e.id: e for e in effective_periods or []}
    pm_by: dict[str, list] = {}
    for r in pmrs or []:
        pm_by.setdefault(r.effective_period_id, []).append(r)
    for pid in sorted(by_period, key=lambda k: (min(s.assigned_day for s in by_period[k]), k)):
        ps = by_period[pid]
        recs = pm_by.get(pid, [])
        first = next((s for s in ps if s.pricing_breakdown), None)
        hourly = first.pricing_breakdown[0].hourly_wage if first else ZERO
        ep = eps.get(pid)
        salary_input = getattr(ep, "salary_amount", ZERO) or ZERO
        minimum = any(r.minimum_applied for r in recs)
        months = sorted(tuple(r.month) for r in recs)
        p = _summary(OtPeriod(period_id=pid, hourly_wage=hourly, salary_input=salary_input, minimum_applied=minimum,
                              first_month=months[0] if months else None, last_month=months[-1] if months else None,
                              tiers=tiers_of(ps, hourly=hourly)), ps)
        if minimum and hourly > salary_input:
            p.completion_amount = (hourly - salary_input) * p.regular_hours
        p.last_shift_month = _month(max(s.assigned_day for s in ps))
        p.status = "excluded" if month_status(p.last_shift_month, ws) == "excluded" else "claimable"
        out.periods.append(p)
    out.expired_total = sum((p.total_claim for p in out.periods if p.status == "excluded"), ZERO)
    for sh in shifts:
        d = sh.assigned_day
        ym = f"{d.year:04d}-{d.month:02d}"
        group = "expired" if month_status(_month(d), ws) == "excluded" else "active"
        if group == "expired":
            out.expired_shifts_total += sh.claim_amount or ZERO
        for key in (f"year:{d.year:04d}:{group}", f"month:{ym}", f"week:{ym}:{sh.assigned_week}", f"day:{d.isoformat()}"):
            _add(out.hours.setdefault(key, OtHours()), sh)
    return out
