"""A renovation worker's travel time beyond 50 km each way (construction order 2015 §66).

See docs/skills/travel/SKILL.md §Travel Time. The order counts the time of the trip beyond 50 km each
way as work time; it is priced at the regular hourly wage. The trips of each date come from the
travel module (a worker who slept at the site travels only on the days of leaving home and
returning). Limitation is applied later, month by month.
"""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from app.ssot import Shift, TravelTimeMonthDetail, TravelTimeResult, TravelTimeSite, WorkSite


def minutes_beyond(site: WorkSite, free_km: Decimal) -> Decimal | None:
    """The one-way minutes beyond free_km: the part of the trip's time that its distance beyond
    free_km is of the whole distance. 0 up to free_km; None when the distance or the time is missing."""
    if site.distance_km is None:
        return None
    if site.distance_km <= free_km:
        return Decimal("0")
    if site.travel_minutes is None:
        return None
    return site.travel_minutes * (site.distance_km - free_km) / site.distance_km


def assign_sites(days: list[date], sites: list[WorkSite]) -> dict[date, int]:
    """Which site each day went to: first the sites with a number of days a week (Sunday to
    Saturday) or a month, in their order, on the first days free; then a site of every work day."""
    out: dict[date, int] = {}
    used: dict[tuple[int, date], int] = defaultdict(int)
    order = sorted(range(len(sites)), key=lambda i: sites[i].days is None)  # stable: the form's order
    for i in order:
        s = sites[i]
        for d in days:
            if d in out or (s.start and d < s.start) or (s.end and d > s.end):
                continue
            unit = d.replace(day=1) if s.days_unit == "month" else d - timedelta(days=(d.weekday() + 1) % 7)
            if s.days is None or used[i, unit] < s.days:
                used[i, unit] += 1
                out[d] = i
    return out


def compute_travel_time(
    config: dict | None,
    renovation_worker: bool,
    sites: list[WorkSite],
    trips: dict[date, int],
    shifts: list[Shift],
    hourly: dict[tuple[tuple[int, int], str], Decimal],
    right_enabled: bool = True,
) -> TravelTimeResult:
    """trips: the one-way trips of each work date. hourly: the hourly wage of each (month,
    effective period)."""
    result = TravelTimeResult()
    if not config or not renovation_worker or not right_enabled:
        return result
    result.source = config.get("source", "")
    if not sites:
        result.not_entitled_reason = "no_sites"
        return result
    beyond = [minutes_beyond(s, Decimal(str(config["free_km"]))) for s in sites]
    result.sites = [TravelTimeSite(minutes_beyond=m) for m in beyond]

    record: dict[date, tuple[tuple[int, int], str]] = {}  # the month and the period each date counts in
    for s in sorted(shifts, key=lambda s: (s.assigned_day or s.date, s.shift_index)):
        record.setdefault(s.assigned_day or s.date, (s.month, s.effective_period_id))
    rows: dict[tuple, list[int]] = defaultdict(lambda: [0, 0])
    for d, i in assign_sites(sorted(d for d, n in trips.items() if n > 0 and d in record), sites).items():
        result.sites[i].days += 1
        row = rows[(*record[d], i)]
        row[0] += 1
        row[1] += trips[d]

    for (month, ep_id, i), (days, n) in sorted(rows.items()):
        if not beyond[i]:
            continue
        hours, rate = n * beyond[i] / 60, hourly.get((month, ep_id), Decimal("0"))
        result.monthly_breakdown.append(TravelTimeMonthDetail(
            month=month, effective_period_id=ep_id, site=i, days=days, trips=n, hours=hours, rate=rate,
            claim_amount=hours * rate))
        result.grand_total += hours * rate
    for s in result.sites:
        s.status = ("missing" if s.minutes_beyond is None else "near" if s.minutes_beyond == 0
                    else "counted" if s.days else "no_days")
    result.entitled = result.grand_total > 0
    if not result.entitled:
        found = {s.status for s in result.sites}
        result.not_entitled_reason = next((r for r in ("missing", "no_days", "near") if r in found), None)
    return result
