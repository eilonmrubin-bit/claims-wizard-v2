"""Excel sheet "זמן נסיעה": a renovation worker's travel time beyond 50 km each way
(travel/SKILL.md §Travel Time)."""

from . import claim_layer8 as L8
from .layout import (
    FMT_INT, FMT_MONEY, FMT_MONTH, FMT_NUM2, Col, Ctx, RightSheet, claim_formula, fmt_d, lim_col, month_bounds,
)
from .normative_sources import source_note
from ..utils.static_data import get_static_data


def site_name(site: dict, i: int) -> str:
    return site.get("place") or f"אתר {i + 1}"


TRAVELLED_FROM = {"home": "ממקום המגורים", "employer_apartment": "מהדירה שסיפק המעסיק", "own_apartment": "מהדירה ששכר העובד",
                  "pickup": "ממקום האיסוף"}


def shares_days(sites: list[dict], i: int) -> bool:
    """Another row takes a number of days in the same dates, so a row with no number has only the rest."""
    site = sites[i]
    return any(j != i and s.get("days") and (s.get("start") or "") <= (site.get("end") or "9999")
               and (site.get("start") or "") <= (s.get("end") or "9999") for j, s in enumerate(sites))


def _site_line(sites: list[dict], i: int, lines: list[dict]) -> str:
    """"תל אביב: 120 ק"מ ו-80 דקות לכל כיוון ממקום המגורים, 3 ימים בשבוע, מיום ... ועד
    יום ...": the claimed dates, as in the claim (layer 8)."""
    site = sites[i]
    start, end = min(L8.day(ln["start"]) for ln in lines), max(L8.day(ln["end"]) for ln in lines)
    n = site.get("days")
    unit = "בחודש" if site.get("days_unit") == "month" else "בשבוע"
    days = ("יתר ימי העבודה" if shares_days(sites, i) else "כל ימי העבודה") if not n else f"יום אחד {unit}" if n == 1 else f"{n} ימים {unit}"
    check = " (אומדן, לא נבדק)" if site.get("estimated") else ""
    return (f"{site_name(site, i)}: {float(site['distance_km']):g} ק\"מ ו-{float(site['travel_minutes']):g} דקות "
            f"לכל כיוון {TRAVELLED_FROM[site.get('origin') or 'home']}{check}, {days}, מיום {fmt_d(start)} ועד יום {fmt_d(end)}.")


def sheet_travel_time(wb, ctx: Ctx) -> RightSheet | None:
    tt = ctx.s["rights_results"].get("travel_time")
    if not tt or not tt.get("entitled") or not tt.get("grand_total"):
        return None
    sites = ctx.s["input"]["work_sites"]
    free = get_static_data().settings.travel_time_config["construction"]["free_km"]
    by_site: dict[int, list[dict]] = {}
    for ln in L8.lines(L8.right(ctx.s, "travel_time"), "sites"):
        by_site.setdefault(int(ln["key"].split(":")[1]), []).append(ln)
    rs = RightSheet(wb, "זמן נסיעה", f"זמן נסיעה מעבר ל-{free} ק\"מ לכל כיוון", ctx)
    rs.header([f"הזמן שמעבר ל-{free} ק\"מ בכל נסיעה = זמן הנסיעה × (המרחק - {free}) ÷ המרחק.",
               "לכל חודש ואתר: מספר הנסיעות × הזמן שמעבר, בשעות × השכר השעתי הרגיל.",
               f"הזכות לפי סעיף 66 לצו ההרחבה{source_note(ctx, 'construction_order')}.",
               "יום שבו נסע העובד לאתר וחזר הוא 2 נסיעות. יום יציאה ללינה או יום חזרה ממנה הוא נסיעה אחת.",
               *[_site_line(sites, i, lines) for i, lines in by_site.items()]], ctx.lim_line("general"))
    rs.table([Col("month", "חודש", 14, FMT_MONTH), Col("site", "אתר", 18),
              Col("trips", "נסיעות", 9, FMT_INT, total=True), Col("km", "מרחק (ק\"מ)", 10, FMT_NUM2),
              Col("minutes", "דקות לכיוון", 10, FMT_NUM2), Col("hours", "שעות", 10, FMT_NUM2, total=True),
              Col("rate", "שכר לשעה (₪)", 11, FMT_MONEY),
              Col("amount", "סכום (₪)", 14, FMT_MONEY, total=True)] + lim_col("general"))
    full = claim = 0.0
    for mb in sorted(tt["monthly_breakdown"], key=lambda x: (tuple(x["month"]), x["site"])):
        s, e = month_bounds(mb["month"])
        fr = ctx.frac(s, e)
        site = sites[mb["site"]]
        rs.add({"month": s, "site": site_name(site, mb["site"]), "trips": mb["trips"],
                "km": float(site["distance_km"]), "minutes": float(site["travel_minutes"]),
                "hours": lambda r, L: f"={L['trips']}{r}*{L['minutes']}{r}*({L['km']}{r}-{free})/{L['km']}{r}/60",
                "rate": mb["rate"], "amount": lambda r, L: f"={L['hours']}{r}*{L['rate']}{r}",
                "frac": fr, "claim": claim_formula("amount")}, shade=fr == 0)
        full += mb["claim_amount"]
        claim += mb["claim_amount"] * fr
    rs.totals("month")
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction("travel_time"))
    rs.check = ("travel_time", full, claim)
    rs.finish()
    return rs
