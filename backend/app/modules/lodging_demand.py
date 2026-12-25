"""Whether the lodging nights are claimed at all (meal-allowance/SKILL.md §3.2, user 25.12.2026).

The construction order gives אש"ל to a worker required to sleep away from home by the employer's
demand (2015 §47(א)). The employer's demand is enough by itself. Without one, three circumstances
together stand for it: no transport by the employer, work that ended after 17:00, and a home far away.
When one is missing or not stated the nights are not claimed, unless the lawyer chose to claim them.
"""

from dataclasses import dataclass
from datetime import time
from decimal import Decimal

from app.ssot import ClaimDocumentInput, LodgingInput, Shift

LATE_AFTER = time(17, 0)
FAR_KM = Decimal("40")  # the distance from which the construction orders raise the travel allowance


@dataclass
class LodgingDemand:
    basis: str | None  # "employer" | "circumstances" | "lawyer"; None = not claimed
    reason: str | None  # why not: "own_choice" | "demand_not_shown"
    no_transport: bool | None = None
    late_finish: bool | None = None
    far_from_home: bool | None = None


def finished_late(shifts: list[Shift], lodging: LodgingInput | None) -> bool | None:
    """Most work days of the lodging periods ended after 17:00 (17:00 itself is not after it).
    None: no work day to judge by."""
    spans = [(p.start, p.end) for p in (lodging.periods if lodging else [])
             if p.pattern_type != "none" and p.start and p.end]
    last_end = {}
    for s in shifts:
        if s.end and any(a <= s.date <= b for a, b in spans):
            last_end[s.date] = max(s.end, last_end.get(s.date, s.end))
    if not last_end:
        return None
    late = sum(end.date() > day or end.time() > LATE_AFTER for day, end in last_end.items())
    return late * 2 > len(last_end)


def lodging_demand(claim: ClaimDocumentInput, travel_distance_km: Decimal | None,
                   shifts: list[Shift], lodging: LodgingInput | None) -> LodgingDemand:
    if claim.lodging_demand == "own_choice":
        return LodgingDemand(None, "own_choice")
    facts = {
        "no_transport": None if claim.employer_transport is None else not claim.employer_transport,
        "late_finish": finished_late(shifts, lodging),
        "far_from_home": None if travel_distance_km is None else travel_distance_km >= FAR_KM,
    }
    if claim.lodging_demand == "employer":
        return LodgingDemand("employer", None, **facts)
    if all(facts.values()):
        return LodgingDemand("circumstances", None, **facts)
    if claim.lodging_claim_anyway:
        return LodgingDemand("lawyer", None, **facts)
    return LodgingDemand(None, "demand_not_shown", **facts)
