"""What a travel day is worth: the plaintiff's cost against the order's daily cap
(travel/SKILL.md §Daily Cost, user decision 22.12.2026).

The orders refund expenses up to a daily cap; the cap is not an amount due by itself, and the
worker proves the route and its cost (בר"ע 65578-06-25; ע"ע 21590-04-20). Pure functions: the
pipeline reads the input and hands the rate to compute_travel.
"""

from datetime import date
from decimal import Decimal
from typing import Callable

from app.ssot import TravelData

# The industry's order refunds the actual public-transport fare, with no daily cap (§Actual Fare)
FARE_INDUSTRIES = ("wood", "agriculture", "gardening")

Rate = Callable[[str, Decimal | None, date], Decimal]


def _positive(x: Decimal | None) -> Decimal | None:
    return x if x is not None and x > 0 else None


def day_costs(daily_fare: Decimal | None, home_cost: Decimal | None,
              on_site: bool) -> tuple[Decimal | None, Decimal | None]:
    """(a day travelled from home and back, a day of leaving the site or returning to it: one way),
    None when the form does not say. Slept on site: both are of the same way home, so either
    field gives the other. In an apartment the trip home is not the daily way to work."""
    daily, home = _positive(daily_fare), _positive(home_cost) if on_site else None
    both_ways = home or daily
    return daily or home, both_ways / 2 if both_ways else None


def capped(cap: Rate, cost: Decimal | None) -> Rate:
    """The rate of a travel day: the lower of its cost and the cap; no cost entered = the cap.
    Wood (up to 20 workers), agriculture and gardening: the higher of the fare and the general
    rate (user, 13.12.2026 and again 22.12.2026)."""
    def rate(industry: str, distance_km: Decimal | None, d: date) -> Decimal:
        top = cap(industry, distance_km, d)
        if cost is None:
            return top
        return max(cost, top) if industry in FARE_INDUSTRIES else min(cost, top)
    return rate


def missing_details(travel: TravelData, daily: Decimal | None, one_way: Decimal | None, route: str,
                    lodging_missing: bool = False) -> list[str]:
    """What the form does not say of what the plaintiff has to prove: "route", "home_cost" (the
    trip home from the site), "daily_cost" (a day travelled from home). "lodging_periods": slept on
    site but no lodging periods, so every work day was counted as a travel day."""
    trips = any(m.travel_days > m.commute_days for m in travel.monthly_breakdown)
    commutes = any(m.commute_days for m in travel.monthly_breakdown)
    out = ["lodging_periods"] if lodging_missing else []
    if not route.strip():
        out.append("route")
    if trips and one_way is None:
        out.append("home_cost")
    elif commutes and daily is None:
        out.append("daily_cost")
    return out


def cost_below_cap(travel: TravelData, cap: Rate) -> bool:
    """The cost entered, lower than the cap, was the rate of at least one travel day."""
    return any(m.claim_amount < m.travel_days * cap(travel.industry, travel.distance_km, date(*m.month, 1))
               for m in travel.monthly_breakdown)
