"""Layer 8 facts of the facts chapter (presentation/SKILL.md §facts, plan step 6).

The periods of the facts chapter (consecutive effective periods with the same salary tier and
work pattern, by content), the wage of each, and the wage as entered over all its months: the
figures the claim states about the wage, worked out once here and not in the export.
"""

from __future__ import annotations

import calendar
from dataclasses import asdict, is_dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from ..ssot import BlockFacts, Facts, SalaryRecordFacts, SSOTInput, WageInputFacts
from ..utils.employment_breaks import reset_dates
from .overtime.day_names import is_holiday_rest
from .salary_conversion import DEFAULT_FULL_TIME_HOURS_BASE

ZERO = Decimal(0)
FULL_TIME_HOURS = DEFAULT_FULL_TIME_HOURS_BASE   # the statutory monthly hours (182)
OT_PREMIUM = Decimal("0.25")     # the premium of the first overtime hours (overtime-calculation/SKILL.md)


def _content(x) -> dict:
    d = asdict(x) if is_dataclass(x) else dict(x or {})
    return {k: v for k, v in d.items() if k not in ("id", "start", "end", "duration")}


def _same(a, b) -> bool:
    if a is None or b is None:
        return a is b
    return getattr(a, "id", None) == getattr(b, "id", None) or _content(a) == _content(b)


def _q(x: Decimal, places: int) -> Decimal:
    return x.quantize(Decimal(1).scaleb(-places))


def _weighted(recs: list, value) -> Decimal:
    w = sum((r.work_days_count or 0) for r in recs) or 1
    return sum((value(r) * (r.work_days_count or 0) for r in recs), ZERO) / w


def _salary_paragraph_facts(f: WageInputFacts, rel: list) -> None:
    ratio = lambda r: r.net_to_gross_ratio or Decimal(1)
    f.by_year = len({_q(ratio(r), 9) for r in rel}) > 1
    base = ratio(min(rel, key=lambda r: tuple(r.month))) if f.by_year else None
    norm = (lambda r, x: x / ratio(r) * base) if f.by_year else (lambda r, x: x)
    f.one_wage = (len({_q(norm(r, r.salary_hourly), 6) for r in rel}) == 1
                  and len({_q(r.salary_daily / r.salary_hourly, 6) for r in rel}) == 1)
    r0 = rel[0]
    f.gross_hourly, f.gross_daily = norm(r0, r0.salary_hourly), norm(r0, r0.salary_daily)
    f.gross_monthly, effective = norm(r0, r0.salary_monthly), norm(r0, r0.effective_amount or ZERO)
    f.month_hours = f.gross_monthly / f.gross_hourly
    f.day_length = f.gross_daily / f.gross_hourly
    per_shift = f.input_type == "per_shift"
    f.unit_hours = effective / f.gross_hourly if per_shift else f.gross_daily / f.gross_hourly
    if f.input_type == "monthly" and f.gross_monthly:
        f.job_scope = effective / f.gross_monthly
    f.net_hourly = f.amount / f.unit_hours if f.unit_hours else ZERO


def wage_inputs(pmrs: list) -> list[WageInputFacts]:
    groups: dict[tuple, list] = {}
    for r in pmrs:
        groups.setdefault((r.salary_input_type, r.salary_input_amount), []).append(r)
    out = []
    for (typ, amt), recs in groups.items():
        f = WageInputFacts(input_type=str(getattr(typ, "value", typ) or ""), amount=amt or ZERO)
        rel = [r for r in recs if r.salary_hourly > 0]
        hours = {_q(r.salary_daily / r.salary_hourly, 4) for r in rel}
        hourly = {_q(r.salary_hourly, 4) for r in rel}
        if len(hours) == 1 and len(hourly) == 1:
            f.day_hours, f.hourly = hours.pop(), hourly.pop()
        if rel:
            _salary_paragraph_facts(f, rel)
        out.append(f)
    return out


def blocks(inp: SSOTInput, effective_periods: list, pmrs: list, month_aggregates: list,
           share=None) -> list[BlockFacts]:
    tiers = {t.id: t for t in inp.salary_tiers or []}
    pats = {p.id: p for p in inp.work_patterns or []}
    out: list[BlockFacts] = []
    last_tier = last_pat = None
    for ep in sorted(effective_periods or [], key=lambda e: str(e.start)):
        tier, pat = tiers.get(ep.salary_tier_id), pats.get(ep.work_pattern_id)
        b = out[-1] if out else None
        if (b is not None and _same(last_tier, tier) and _same(last_pat, pat)
                and ep.start is not None and b.end is not None and ep.start == b.end + timedelta(days=1)):
            b.end = ep.end
            b.effective_period_ids.append(ep.id)
        else:
            out.append(BlockFacts(start=ep.start, end=ep.end, salary_tier_id=ep.salary_tier_id or "",
                                  work_pattern_id=ep.work_pattern_id or "", effective_period_ids=[ep.id]))
            last_tier, last_pat = tier, pat
    ma = {tuple(m.month): m for m in month_aggregates or []}
    for b in out:
        if share is not None and b.start is not None and b.end is not None:
            b.claim_share = share.period(b.start, b.end)
            b.claim_days = Decimal((b.end - b.start).days + 1) * b.claim_share
        ids = set(b.effective_period_ids)
        recs = [r for r in pmrs if r.effective_period_id in ids]
        rel = [r for r in recs if r.salary_hourly > 0]
        if rel:
            hr = {_q(r.salary_hourly, 6) for r in rel}
            b.hourly_uniform = len(hr) == 1
            b.hourly = hr.pop() if b.hourly_uniform else _weighted(rel, lambda r: r.salary_hourly)
            r0 = rel[0]
            per_shift = str(getattr(r0.salary_input_type, "value", r0.salary_input_type)) == "per_shift"
            b.unit_hours = (r0.effective_amount if per_shift else r0.salary_daily) / r0.salary_hourly
            b.day_value = b.hourly * b.unit_hours
            by_day = str(getattr(r0.salary_input_type, "value", r0.salary_input_type)) in ("daily", "per_shift")
            if by_day and len({_q(r.salary_unit_hours, 6) for r in rel}) > 1:
                # a wage divided by 8 h before the 18th birthday and by 8.4 after it: no one divisor
                b.unit_hours = ZERO
                b.day_value = _weighted(rel, lambda r: r.effective_amount if per_shift else r.salary_daily)
            mh = {_q(r.salary_month_hours, 6) for r in rel}
            b.month_hours = mh.pop() if len(mh) == 1 else None
            b.month_value = (b.hourly * b.month_hours if b.month_hours is not None
                             else _weighted(rel, lambda r: r.salary_monthly))
            tier = tiers.get(b.salary_tier_id)
            if tier is not None and str(getattr(tier.net_or_gross, "value", tier.net_or_gross)) == "net" and b.unit_hours:
                b.net_hourly = (tier.amount or ZERO) / b.unit_hours
        if recs:
            dl = {_q(r.salary_daily or ZERO, 2) for r in recs}
            h3 = {_q(r.salary_hourly or ZERO, 3) for r in recs}
            b.daily_uniform = len(dl) == 1
            b.daily = dl.pop() if b.daily_uniform else _weighted(recs, lambda r: r.salary_daily or ZERO)
            b.wage_varies = len(dl) > 1 or len(h3) > 1
            # the overtime sentence's hourly (daily wage ÷ day): 25% of it per overtime hour
            hourly3 = h3.pop() if len(h3) == 1 else _weighted(recs, lambda r: r.salary_hourly or ZERO)
            b.ot_premium = hourly3 * OT_PREMIUM
        rated = [r for r in recs if r.net_to_gross_ratio]
        ratios = {_q(r.net_to_gross_ratio, 9) for r in rated}
        if len(ratios) == 1:
            b.net_to_gross = rated[0].net_to_gross_ratio
        elif rated:
            b.net_to_gross, b.net_to_gross_uniform = _weighted(rated, lambda r: r.net_to_gross_ratio), False
        full = []
        for key, m in ma.items():
            first = date(key[0], key[1], 1)
            last = date(key[0], key[1], calendar.monthrange(key[0], key[1])[1])
            if b.start <= first and last <= b.end and m.employed_days == m.days_in_month:
                full.append(m.job_scope or ZERO)
        if full:
            b.job_scope = max(set(full), key=full.count)
    return out


OT_RATE_FIELDS = ("non_rest_ot_tier1_hours", "non_rest_ot_tier2_hours",
                  "rest_window_ot_tier1_hours", "rest_window_ot_tier2_hours")
REST_OT_FIELDS = OT_RATE_FIELDS[2:]
MANY_OT_WEEKLY = Decimal(5)


def hours_facts(shifts: list, monthly_hours) -> dict[str, Decimal]:
    worked, ot = set(), set()
    total = ZERO
    share = {tuple(r.month): r.claim_share for r in monthly_hours.months} if monthly_hours else {}
    for sh in shifts or []:
        if share and share.get(sh.month, ZERO) <= 0:
            continue  # time-barred: the sentence speaks of the claim period
        worked.add(sh.assigned_week)
        h = (sh.ot_tier1_hours or ZERO) + (sh.ot_tier2_hours or ZERO)
        total += h
        if h > 0:
            ot.add(sh.assigned_week)
    out = {"routine_ot": Decimal(int(bool(worked) and 2 * len(ot) >= len(worked))),
           "many_ot": Decimal(int(bool(worked) and total / len(worked) > MANY_OT_WEEKLY))}
    weight = (monthly_hours.weight_total if monthly_hours and monthly_hours.ot_hours > 0 else None) or ZERO
    if weight > 0:
        tot = {k: ZERO for k in OT_RATE_FIELDS}
        for sh in shifts or []:
            f = share.get(sh.month, ZERO)
            for k in tot:
                hours = (getattr(sh, k, None) or ZERO) * f
                tot[k] += hours
                if hours > 0 and k in REST_OT_FIELDS:  # whose rest: the claim names a holiday
                    out[f"{k}:{'holiday' if is_holiday_rest(sh) else 'weekly'}"] = Decimal(1)
        # stated with 2 digits ("כ-50.67 שעות"): the exact average rounded half up, once, here
        out.update({k: (v / weight).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) for k, v in tot.items()})
    return out


def salary_record_facts(pmrs: list) -> list[SalaryRecordFacts]:
    """The figures of each period × month's "איך חושב השכר" steps on the results screen."""
    out = []
    for r in pmrs:
        lengths = [(Decimal(str(h)), int(c)) for h, c in (r.pattern_day_lengths or [])]
        total = sum(c for _, c in lengths)
        regular = next((c for h, c in lengths if abs(h - (r.salary_day_hours or ZERO)) < Decimal("1e-6")), None)
        g = r.net_to_gross or {}
        typ = str(getattr(r.salary_input_type, "value", r.salary_input_type))
        weekly = Decimal(str(g.get("weekly_hours") or 0))
        per = Decimal(str((g.get("avg_day_hours") if typ == "daily" else g.get("avg_shift_hours")) or 0))
        out.append(SalaryRecordFacts(
            effective_period_id=r.effective_period_id, month=tuple(r.month), pattern_days=total,
            regular_days=regular, regular_share=(Decimal(regular) / total) if regular and total else None,
            weekly_units=weekly / per if per > 0 else ZERO, full_time_hours=FULL_TIME_HOURS,
            monthly_scope=(r.salary_unit_hours or ZERO) / FULL_TIME_HOURS,
            net_as_gross=str(getattr(r.salary_input_net_or_gross, "value", r.salary_input_net_or_gross)) == "net"
            and r.salary_gross_amount == r.salary_input_amount))
    return out


def compute_facts(inp: SSOTInput, effective_periods: list, pmrs: list, month_aggregates: list,
                  shifts: list | None = None, monthly_hours=None, share=None) -> Facts:
    scopes = [m.job_scope or ZERO for m in month_aggregates]
    return Facts(wage_inputs=wage_inputs(pmrs), blocks=blocks(inp, effective_periods, pmrs, month_aggregates, share),
                 hours=hours_facts(shifts or [], monthly_hours),
                 job_scope_average=sum(scopes, ZERO) / len(scopes) if scopes else None,
                 salary_records=salary_record_facts(pmrs), long_break=bool(reset_dates(inp.employment_periods or [])))
