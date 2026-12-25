"""Layer 8 lines of the contribution rights: pension, severance, training fund
(docs/skills/presentation/SKILL.md, "שורות ועובדות לכל זכות")."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from ..ssot import PensionResult, SeveranceData, SSOTInput, TrainingFundData
from ..ssot import CalcLine, Factor, RightPresentation
from ..utils.pension_eligibility import LOW_FIRST_MONTHS, WAITING_MONTHS, _add_months, first_months_rate
from .pension import CLEANING_PENSION_ADDITIONS
from .presentation import ZERO, MonthShare, exact_places, shown, group, month_rows, month_start, months_lines

PENSION_ADDITIONS = (  # cleaning order §9(b): (line key, the month's field, rate)
    ("recreation", "recreation_addition", CLEANING_PENSION_ADDITIONS["recreation"]),
    ("ot", "ot_addition", CLEANING_PENSION_ADDITIONS["ot"]),
    ("travel", "travel_addition", CLEANING_PENSION_ADDITIONS["travel"]),
    ("seniority_bonus", "seniority_bonus_addition", CLEANING_PENSION_ADDITIONS["seniority_bonus"]),
)


def rate_line(key: str, base: Decimal, rate: Decimal, start: date | None = None) -> CalcLine:
    """"base × rate = amount"."""
    return CalcLine(key=key, start=start, factors=[Factor("value", base, 2), Factor("rate", rate, 5)],
                    amount=rate * base)


def rate_runs(items: list[tuple[date, Decimal, Decimal]]) -> list[list]:
    """(start, rate, base) items by date → runs of the same rate [start, rate, summed base]."""
    out: list[list] = []
    for start, rate, base in sorted(items, key=lambda x: x[0]):
        if out and abs(out[-1][1] - rate) < Decimal("1e-9"):
            out[-1][2] += base
        else:
            out.append([start, rate, base])
    return out


# ---------------------------------------------------------------------------------------- pension

def pension_lines(pn: PensionResult, share: MonthShare, inp: SSOTInput) -> RightPresentation:
    """Groups: "base" (months × insured wage × job scope, the entitled share of each claimed month),
    "rates" (base × rate per run of the same rate: an uninsured worker's first months before 2017,
    then the table rate) and "additions" (cleaning order §9(b): component × rate)."""
    rp = RightPresentation()
    if not pn.entitled:
        return rp
    months = pn.months
    first_end = pn.first_months_end

    def insured(m) -> tuple[Decimal, Decimal]:
        # the general order caps the insured wage at the average wage (17.12.2026)
        if m.wage_ceiling is not None:
            return m.wage_ceiling, m.wage_ceiling_share
        return m.salary_monthly, m.job_scope

    items: list[tuple[date, Decimal, Decimal]] = []
    entries = []
    for m in months:
        f = share.claimed(m.month)
        if f <= 0:
            continue
        wage, scope = insured(m)
        ef = m.eligible_fraction
        low = m.first_months_share
        y_, mo_ = int(m.month[0]), int(m.month[1])
        if low > 0:
            items.append((date(y_, mo_, 1), first_months_rate((y_, mo_)), wage * scope * low * f))
        if ef - low > Decimal("1e-12"):
            start = first_end if (low > 0 and first_end and first_end.year == y_ and first_end.month == mo_) \
                else date(y_, mo_, 1)
            items.append((start, m.pension_rate, wage * scope * (ef - low) * f))
        if f * ef > 0:
            entries.append((m.month, wage, scope, wage * scope * f * ef))
    runs = rate_runs(items)
    base = months_lines(entries, share, "base")
    rp.groups.append(base)
    rp.facts["months"] = _months_of(base)
    six_months = pn.waiting_end if pn.age_from is None or (pn.waiting_end and pn.age_from <= pn.waiting_end) else None
    rp.facts["waiting"] = _waited(six_months, share)
    # an uninsured worker's first six months, by an industry order that insures from the first day
    # and had a lower rate for them: 1 when some of them are claimed (the framework explains the rate)
    first = min((p.start for p in inp.employment_periods if p.start), default=None)
    if inp.industry in LOW_FIRST_MONTHS and not pn.insured_at_start and first and entries:
        rp.facts["first_months"] = Decimal(date(*entries[0][0], 1) < _add_months(first, WAITING_MONTHS))
    rp.groups.append(group("rates", [rate_line("rate", b, rate, start) for start, rate, b in runs]))
    extra = []
    for key, field_, rate in PENSION_ADDITIONS:
        b = sum((getattr(m, field_) / rate * f for m in months if (f := share.claimed(m.month)) > 0), ZERO)
        if b > Decimal("0.005"):
            extra.append(rate_line(key, b, rate))
    rp.groups.append(group("additions", extra))
    rp.facts["base_total"] = sum((x[2] for x in runs), ZERO)
    return rp


# -------------------------------------------------------------------------------------- severance

def _insured(x) -> tuple[Decimal, Decimal]:
    """(wage, job scope) of a severance month row: capped at the average wage when the general order
    capped it, as in the pension lines, so that the months of a line stay the months worked."""
    if x.wage_ceiling is not None:
        return x.wage_ceiling, x.wage_ceiling_share
    return x.salary_used, x.job_scope


def _waited(waiting_end: date | None, share: MonthShare) -> Decimal:
    """Fact "waiting": 1 when the end of the six months is in the claim period, so the lines start
    there (when the months before it are time-barred, they do not shorten the claim)."""
    if waiting_end is None:
        return ZERO
    last = waiting_end - timedelta(days=1)
    return Decimal(int(share.claimed((last.year, last.month)) > 0))


def _months_of(g) -> Decimal:
    return sum((f.value for ln in g.lines for f in ln.factors if f.kind == "months"), ZERO)


def _month_share(x, rate: Decimal) -> Decimal:
    """A severance month row's share of its month: 1, or less when the month is split into several
    periods (app/utils/pmr_weights.py). The row's amount = salary × rate × job scope × share."""
    wage, scope = _insured(x)
    b = wage * scope * rate
    return x.amount / b if b > 0 else ZERO


def severance_lines(sv: SeveranceData, share: MonthShare, inp: SSOTInput) -> RightPresentation:
    """Groups: "years" (determining wage × years × job scope per job scope, the claim period's
    part), "years_law" (the same over the whole employment, for the general order's wording, or one
    line "last wage × years" when the rows do not add up to the base), "additions" (cleaning:
    component × rate), "short" (the contributions of an employment short of a year, after a long
    break), "contributions_base" / "contributions" (the order's contributions:
    months × wage × scope, base × rate), "alt_base" / "alt" (in the alternative, the general
    pension order's contributions over the claim period). Facts: "years" (the years the lines
    multiply), "section_14" (what the deposits replace, deducted) and "section_14_rate" (its share), "alt_cut" (1 when part of the
    period is time-barred)."""
    rp = RightPresentation()
    if not sv.eligible:
        return rp
    lim = sv.limitation_type.value if hasattr(sv.limitation_type, "value") else str(sv.limitation_type or "general")
    path = sv.path.value if hasattr(sv.path, "value") else sv.path
    full, req = sv.full_severance, sv.required_contributions
    sr, cr = sv.severance_rate, sv.contribution_rate

    def entries(part, rate: Decimal, type_id: str) -> list[tuple]:
        return [(x.month, *_insured(x), _insured(x)[0] * _insured(x)[1] * _month_share(x, rate)
                 * share.claimed(x.month, type_id)) for x in part.base_monthly_detail]

    def years_group(key: str, ents: list[tuple], rate: Decimal):
        lines = []
        for sal, scope, w, b, ms in month_rows(ents, share):
            amount = b * rate
            yrs = w * rate
            lines.append(CalcLine(key="years", start=month_start(ms[0]), factors=[
                Factor("salary", sal, 2, basis="last_salary"),
                Factor("years", yrs, exact_places(yrs, shown(sal, 2) * scope, amount)),
                Factor("scope", scope, 6)], amount=amount))
        return group(key, lines)

    # the years in the facts sentence = the years the lines multiply (21.12.2026 audit)
    if path not in ("contributions", None) and sr:
        ents = [(x.month, x.salary_used, x.job_scope, x.amount / sr) for x in full.base_monthly_detail]
        rp.facts["years"] = sum((w * sr for _, _, w, _, _ in month_rows(ents, share)), ZERO)

    # cleaning: 6% of the OT / rest-day pay, 8.333% of the recreation pay, the claim period's part
    extra = []
    for key, ad in (("ot", sv.ot_addition), ("recreation", sv.recreation_addition)):
        if ad is None:
            continue
        a_amt = sum((x.amount * share.claimed(x.month, lim) for x in ad.monthly_detail), ZERO)
        if ad.rate > 0 and a_amt > Decimal("0.005"):
            extra.append(rate_line(key, a_amt / ad.rate, ad.rate))
    add_total = sum((ln.amount for ln in extra), ZERO)

    if path == "contributions":
        base = months_lines(entries(req, cr, lim), share, "contributions_base")
        rp.groups.append(base)
        base_sum = sum((ln.amount for ln in base.lines), ZERO)
        rp.groups.append(group("contributions", [rate_line("rate", base_sum, cr)]))
        rp.facts["main"] = cr * base_sum
        rp.facts["months"] = _months_of(base)
        rp.facts["waiting"] = _waited(sv.waiting_end, share)
    elif path is not None:
        g = years_group("years", entries(full, sr, lim), sr)
        rp.groups.append(g)
        rp.facts["main"] = sum((ln.amount for ln in g.lines), ZERO)
        if path == "section_14_holds":
            rp.facts["section_14"] = sv.section_14_covered
            # the part of the severance that the deposits replace (6% = 72%), when it is one rate in
            # all the months deposited for (no waiting period, no wage ceiling)
            whole = sum((x.amount * x.deposited_share for x in full.base_monthly_detail), ZERO)
            covered = sum((x.section_14_covered for x in full.base_monthly_detail), ZERO)
            if whole > 0 and sr > 0 and add_total <= 0 and abs(covered - whole * cr / sr) < Decimal("0.01"):
                rp.facts["section_14_rate"] = cr / sr
        # the general order's wording: over the whole employment, or one line when the rows do
        # not add up to the base
        if sr > 0:
            gl = years_group("years_law", entries(full, sr, "none"), sr)
            if not gl.lines or abs(sum((x.amount for x in full.base_monthly_detail), ZERO) - full.base_total) > Decimal("0.01"):
                last = sv.last_salary_info.last_salary
                if last > 0:
                    yrs = full.base_total / last
                    gl = group("years_law", [CalcLine(key="last_x_years", factors=[
                        Factor("salary", last, 2, basis="last_salary"), Factor("years", yrs, 3)],
                        amount=full.base_total)])
            rp.groups.append(gl)
    rp.groups.append(group("additions", extra))

    # after a break of more than six months: the order's contributions for an employment short of a
    # year, months × wage × scope × rate, the months not time-barred
    short = sv.short_period_contributions
    if short is not None and cr > 0:
        months = months_lines(entries(short, cr, "general"), share, "short")
        rp.groups.append(group("short", [
            CalcLine(key="short", start=ln.start, end=ln.end, factors=[*ln.factors, Factor("rate", cr, 5)],
                     amount=ln.amount * cr) for ln in months.lines]))
        rp.facts["with_short"] = rp.facts["main"] + add_total + sum((ln.amount * cr for ln in months.lines), ZERO)

    # in the alternative: the general pension order's contributions, claim period only
    if cr > 0:
        parts = [req, short] if short is not None else [req]  # the order covers the short employment too
        alt_entries = sorted((e for part in parts for e in entries(part, cr, "general")), key=lambda e: e[0])
        rp.facts["alt_cut"] = Decimal(int(any(share.claimed(m.month, "general") < Decimal("0.9999")
                                              for part in parts for m in part.base_monthly_detail)))
        alt = months_lines(alt_entries, share, "alt_base")
        rp.groups.append(alt)
        total = sum((ln.amount for ln in alt.lines), ZERO)
        # the deposits are on account of the contributions too (PATH C: required − actual deposits)
        paid = sv.section_14_comparison.actual_deposits if sv.section_14_comparison else ZERO
        g = group("alt", [rate_line("rate", total, cr)] if alt.lines else [], paid if paid > 0 else None)
        if g.due is not None:
            g.due = max(ZERO, g.due)
        rp.groups.append(g)
    return rp


# ---------------------------------------------------------------------------------- training fund

def training_fund_lines(tf: TrainingFundData, share: MonthShare, inp: SSOTInput) -> RightPresentation:
    """Groups: "base" (months × salary base × job scope; each month's base = the module's
    segment_required ÷ rate, its claimed part) and "rates" (base × rate per employer rate, in order
    of first appearance). Facts: "months" (the months the base lines count), "first_month"
    (YYYYMM of the first claimed month), "base_total"."""
    rp = RightPresentation()
    if not tf.eligible:
        return rp
    md = [(m, share.claimed(m.month)) for m in tf.monthly_detail if m.month_required > 0]
    md = [(m, f) for m, f in md if f > 0]
    by_rate: dict[Decimal, Decimal] = {}
    entries = []
    for m, f in md:
        b_m = ZERO
        for sg in m.segments:
            if sg.employer_rate > 0:
                by_rate[sg.employer_rate] = by_rate.get(sg.employer_rate, ZERO) + sg.segment_required / sg.employer_rate * f
                b_m += sg.segment_required / sg.employer_rate
        entries.append((m.month, m.salary_base, m.job_scope, b_m * f))
    base = months_lines(entries, share, "base")
    rp.groups.append(base)
    rp.groups.append(group("rates", [rate_line("rate", b, rate) for rate, b in by_rate.items()]))
    rp.facts["months"] = sum((w for _, _, w, _, _ in month_rows(entries, share)), ZERO)
    rp.facts["base_total"] = sum(by_rate.values(), ZERO)
    if md:
        y, mo = min(tuple(m.month) for m, _ in md)
        rp.facts["first_month"] = Decimal(y * 100 + mo)
    return rp
