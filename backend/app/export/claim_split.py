"""Amounts per group of defendants when different defendants employed in different periods
(user, 15.12.2026; the office's sample claim: "מאת הנתבעים 1 ו-2: ... ; מאת הנתבעים 3-5: ...
סכומים אלה חופפים").

Input: claim_document.defendant_periods = [{"start", "end", "defendants": [pos, ...]}], where a
position is the defendant's place in the form (0 = defendant_details, k = additional_defendants[k-1]).
Dates outside every range belong to all the defendants.

Each right is spread over the dates it was earned in (its monthly / yearly breakdown, only the
part inside the claim period). A defendant's share of a right = the part of the right earned on
dates the defendant employed the plaintiff, times the right's final amount (after deductions,
which are thus shared in the same proportion). Defendants with the same share form one group.
The groups' amounts may overlap; the total of the claim is never doubled.

Rights not tied to dates: notice and unlawful dismissal from the defendants of the last day of
work; §26, the notice law and unpaid wages from all the defendants.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from . import claim_layer8 as L8

ALTERNATIVE = "לחילופין"
LAST_DAY_RIGHTS = ("prior_notice", "unlawful_dismissal")
ALL_RIGHTS = ("section_26", "notice_law", "unpaid_wages")


def _d(x) -> date | None:
    if isinstance(x, date):
        return x
    try:
        return date.fromisoformat(str(x)[:10])
    except (TypeError, ValueError):
        return None


def _month_range(m) -> tuple[date, date]:
    y, mo = int(m[0]), int(m[1])
    start = date(y, mo, 1)
    end = (date(y + (mo == 12), mo % 12 + 1, 1)) - timedelta(days=1)
    return start, end


@dataclass
class Range:
    start: date
    end: date
    positions: frozenset[int]


def ranges(cd: dict) -> list[Range]:
    out = []
    for r in cd.get("defendant_periods") or []:
        if not isinstance(r, dict):
            continue
        a, b = _d(r.get("start")), _d(r.get("end"))
        pos = frozenset(int(x) for x in r.get("defendants") or [] if str(x).lstrip("-").isdigit())
        if a and b and a <= b and pos:
            out.append(Range(a, b, pos))
    return out


def segments(ctx, rid: str) -> list[tuple[date, date, float]]:
    """(start, end, amount) pieces of a right inside the claim period, by its breakdown."""
    rr = (ctx.s.get("rights_results") or {}).get(rid) or {}
    lim = (((ctx.s.get("limitation_results") or {}).get("per_right") or {}).get(rid) or {}).get("limitation_type_id") or "general"
    out: list[tuple[date, date, float]] = []

    def monthly(items, key):
        for m in items or []:
            if m.get("month") is None:
                continue
            a, b = _month_range(m["month"])
            out.append((a, b, float(m.get(key) or 0) * ctx.frac(a, b, lim)))

    if rid in ("overtime", "travel", "training_fund", "salary_completion", "seniority_bonus",
               "annual_grant", "meal_money", "family_allowance", "meal_allowance", "daily_meals",
               "travel_time", "shift_supplement"):
        monthly(rr.get("monthly_breakdown"), "claim_amount")
        if not out:
            monthly(rr.get("monthly_breakdown"), "amount")
    elif rid == "pension":
        for m in rr.get("months") or []:
            a = _d(m.get("month_start"))
            if a:
                a, b = _month_range((a.year, a.month))
                out.append((a, b, float(m.get("month_value") or 0) * ctx.frac(a, b, lim)))
    elif rid in ("vacation", "recreation"):
        for y in rr.get("years") or []:
            a, b = _d(y.get("year_start")), _d(y.get("year_end"))
            if a and b:
                out.append((a, b, float(y.get("claimable_value") or 0)))
    elif rid == "holidays":
        for y in rr.get("per_year") or []:
            yr = int(y.get("year"))
            total = float(y.get("claimable_claim") if y.get("claimable_claim") is not None else y.get("total_claim") or 0)
            # each holiday belongs to whoever employed on its date (layer 8 "dates:YYYY"), a
            # temporary worker's share to its month; the election day is spread over the year
            before = len(out)
            for ln in L8.lines(L8.right(ctx.s, rid), f"dates:{yr}"):
                out.append((_d(ln["start"]), _d(ln["end"]), float(ln["amount"])))
            monthly(y.get("temp_pay_months"), "amount")
            rest = total - sum(v for _, _, v in out[before:])
            if rest > 0.005:
                out.append((date(yr, 1, 1), date(yr, 12, 31), rest))
    elif rid == "severance":
        # statutory severance counts the whole employment; only the order's contributions leave out
        # the waiting period and what is time-barred (severance SKILL, §Waiting Period)
        by_order = rr.get("path") == "contributions"
        part = rr.get("required_contributions" if by_order else "full_severance") or {}
        if rr.get("path") == "section_14_holds":  # what the deposits do not replace, month by month
            monthly(rr.get("monthly_breakdown"), "claim_amount")
        else:
            monthly(part.get("base_monthly_detail"), "amount")
        lim = "general"  # the contributions of an employment short of a year lapse by month
        monthly((rr.get("short_period_contributions") or {}).get("base_monthly_detail"), "amount")
    # clip to the employment
    if ctx.first_day and ctx.last_day:
        out = [(max(a, ctx.first_day), min(b, ctx.last_day), v) for a, b, v in out
               if b >= ctx.first_day and a <= ctx.last_day]
    return [s for s in out if s[2] > 0]


def shares(ctx, rid: str, positions: list[int], rs: list[Range]) -> dict[int, float]:
    """Each defendant (by position) → the share (0..1) of the right earned while employing."""
    if rid in ALL_RIGHTS or not rs:
        return {p: 1.0 for p in positions}
    if rid in LAST_DAY_RIGHTS:
        day = ctx.last_day
        cover = set(positions)
        if day:
            inside = [r for r in rs if r.start <= day <= r.end]
            if inside:
                cover = set().union(*(r.positions for r in inside))
        return {p: 1.0 if p in cover else 0.0 for p in positions}
    segs = segments(ctx, rid)
    total = sum(v for _, _, v in segs)
    if total <= 0:
        return {p: 1.0 for p in positions}
    got = {p: 0.0 for p in positions}
    for a, b, v in segs:
        days = (b - a).days + 1
        covered_by = {p: 0 for p in positions}
        # days inside ranges: their defendants; days outside every range: all defendants
        cur = a
        while cur <= b:
            inside = [r for r in rs if r.start <= cur <= r.end]
            who = set().union(*(r.positions for r in inside)) if inside else set(positions)
            for p in who:
                if p in covered_by:
                    covered_by[p] += 1
            cur += timedelta(days=1)
        for p in positions:
            got[p] += v * covered_by[p] / days
    return {p: got[p] / total for p in positions}


def groups(ctx, rid: str, positions: list[int], rs: list[Range], amount: float) -> list[tuple[list[int], float]] | None:
    """[(positions, amount)] when the defendants differ, else None (one line for all, as now).
    Defendants with no share are left out."""
    sh = shares(ctx, rid, positions, rs)
    by_amount: dict[float, list[int]] = {}
    for p in positions:
        v = round(sh[p] * amount, 2)
        if v > 0:
            by_amount.setdefault(v, []).append(p)
    if len(by_amount) == 1 and len(next(iter(by_amount.values()))) == len(positions):
        return None
    out = [(ps, v) for v, ps in by_amount.items()]
    out.sort(key=lambda g: (-g[1], g[0][0]))
    return out


# =============================================================================
# In the statement of claim
# =============================================================================
def refs_text(parties) -> str:
    """"הנתבעת 1" / "הנתבעים 1 ו-2" / "הנתבעים 3-5" (a run of 3 or more as a range)."""
    if len(parties) == 1:
        return parties[0].ref
    word = "הנתבעות" if all(p.female for p in parties) else "הנתבעים"
    nums = [p.n for p in parties]
    if len(nums) >= 3 and nums == list(range(nums[0], nums[-1] + 1)):
        return f"{word} {nums[0]}-{nums[-1]}"
    return f"{word} {', '.join(map(str, nums[:-1]))} ו-{nums[-1]}"


def insert_lines(b, parties) -> None:
    """After each cause's bottom line: "מאת הנתבעים 1 ו-2: X ₪;" per group of defendants, and
    "סכומים אלה חופפים." when the groups' amounts overlap. Only when the form says that different
    defendants employed in different periods. Runs before the grammar pass (refs are protected)."""
    from .claim_defendants import protect
    from .claim_docx import HEADINGS, is_heading, money, ptext, q

    rs = ranges(b.c.cd)
    if not rs or len(parties) < 2:
        return
    by_pos = {p.pos: p for p in parties}
    rs = [Range(r.start, r.end, frozenset(x for x in r.positions if x in by_pos)) for r in rs]
    rs = [r for r in rs if r.positions]
    if not rs:
        return
    heads = dict(b.RIGHT_HEADS)
    heads.update({"prior_notice": HEADINGS["prior_notice"], "unlawful_dismissal": "פיצויים בגין פיטורים שלא כדין"})
    dd = b.doc
    end = dd.find(lambda s: s.startswith("סך חובותיה של הנתבעת"))
    blocks = dd.blocks
    end_i = blocks.index(end) if end is not None else len(blocks)
    all_heads = list(HEADINGS.values()) + list(heads.values()) + ["פיצויי פיטורים שלא כדין", "הפרשות לפיצויים:",
                                                                  "חלף הפרשות לפנסיה"]
    head_idx = [i for i, x in enumerate(blocks[:end_i]) if x.tag == q("p")
                and any(is_heading(ptext(x), h) for h in all_heads)]
    positions = [p.pos for p in parties]
    for rid in b.c.included():
        head = heads.get(rid)
        if head is None:
            continue
        alts = {"pension": ("חלף הפרשות לפנסיה",), "severance": ("הפרשות לפיצויים:",),
                "unlawful_dismissal": ("פיצויי פיטורים שלא כדין",)}.get(rid, ())
        blocks = dd.blocks
        a = next((i for i in head_idx if any(is_heading(ptext(blocks[i]), h_) for h_ in (head,) + alts)), None)
        if a is None:
            continue
        nxt = next((i for i in head_idx if i > a), end_i)
        # severance: the amounts are of the main claim, so before "לחילופין" (the contributions)
        if rid == "severance":
            nxt = next((i for i in range(a + 1, nxt) if ptext(blocks[i]).lstrip().startswith(ALTERNATIVE)), nxt)
        last = next((x for x in reversed(blocks[a + 1:nxt]) if x.tag == q("p") and "₪" in ptext(x)), None)
        if last is None:
            continue
        gs = groups(b.c, rid, positions, rs, b.c.amount(rid))
        if not gs:
            continue
        new = []
        for k, (ps, v) in enumerate(gs):
            who = refs_text([by_pos[x] for x in ps])
            new.append(b.calc_line(protect(f"מאת {who}: "), f"{money(v)} ₪", ";" if k < len(gs) - 1 else "."))
        if sum(v for _, v in gs) > b.c.amount(rid) + 0.005:
            new.append(b.item("סכומים אלה חופפים."))
        dd.insert_after(last, new)
        # the heading list shifts by the inserted lines
        head_idx = [i if i <= a else i + len(new) for i in head_idx]
        end_i += len(new)
