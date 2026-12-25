"""Seniority in the Excel appendix: the side table of days by seniority, its notes, and the share
of a year that is in the claim (shared by the vacation, recreation and other sheets)."""

from .layout import Ctx, RightSheet, d, fmt_d
from .rule_sources import excel_note

# ---------------------------------------------------------------------------
# Entitlement tables by seniority (user, 11.12.2026): only the rows the worker's seniority
# reaches in the claim period, neighbouring rows with the same days merged. Same rule as the
# normative framework in the statement of claim.
# ---------------------------------------------------------------------------

def _years_txt(a: int, b: int) -> str:
    if b >= 999:
        return f"{a} ומעלה"
    return str(a) if a == b else f"{a}–{b}"


def seniority_tiers(table: list[tuple], lo: int, hi: int) -> list[tuple]:
    """table rows (min, max, days...) → the rows for seniority lo..hi, neighbours with the same days merged."""
    rows = [r for r in table if r[1] >= lo and r[0] <= hi]
    merged: list[list] = []
    for a, b, *days in rows:
        if merged and merged[-1][2:] == days and merged[-1][1] + 1 == a:
            merged[-1][1] = b
        else:
            merged.append([a, b, *days])
    return [tuple(m) for m in merged]


def seniority_rows(table: list[tuple], lo: int, hi: int) -> list[tuple]:
    """table rows (min, max, days...) → [(years text, days...)] for seniority lo..hi."""
    return [(_years_txt(a, b), *days) for a, b, *days in seniority_tiers(table, lo, hi)]


class SeniorityTable:
    """The days-by-seniority table left of a sheet's main table; formulas refer to its cells."""

    def __init__(self, rs: RightSheet, title: str, heads: tuple[str, ...], tiers: list[tuple]):
        self.tiers = tiers
        self.refs = rs.left_table(title, heads, [(_years_txt(a, b), *days) for a, b, *days in tiers])

    def ref(self, seniority: int, col: int, value: float) -> str | None:
        """The cell of this seniority in column col, when it holds value (else None)."""
        for (a, b, *days), refs in zip(self.tiers, self.refs):
            if a <= seniority <= b and col < len(days) and abs(float(days[col]) - float(value)) < 1e-9:
                return refs[col]
        return None


def seniority_resets(ctx: Ctx) -> list:
    """The days on which the seniority at this employer started over."""
    return [d(x) for x in (ctx.s.get("seniority_totals") or {}).get("employer_seniority_resets") or []]


def _restart_note(day) -> str:
    return excel_note("recreation", "restart", date=fmt_d(day))


def seniority_note(ctx: Ctx, yrs: list[int], basis: str | None, lim_type: str) -> str | None:
    """Why only some seniority years appear (user, 12.12.2026): the seniority counts from the start
    of the work (or in the industry), also before the claim period, which shows only its own years."""
    if not yrs:
        return None
    win = ctx.win_start(lim_type)
    starts = [s for s, _ in ctx.employed if s]
    who = "הוותק הענפי נספר בכל העבודה בענף"
    if basis != "industry":
        # a break of more than six months restarted the count (seniority SKILL), and the table with it
        resets = [r for r in seniority_resets(ctx) if r <= ctx.filing]
        if resets and (win is None or resets[-1] > win):
            return _restart_note(resets[-1])
        if not (win and starts and min(starts) < win):
            return None
        who = "הוותק נספר מתחילת העבודה אצל המעסיק"
    lo, hi = min(yrs), max(yrs)
    span = f"שנת הוותק ה-{lo}" if lo == hi else f"שנות הוותק {lo}–{hi}"
    if basis != "industry" and resets:
        return (f"{_restart_note(resets[-1])} בתקופת התביעה חלות {span} בלבד, והטבלה משמאל מציגה רק אותן "
                "(ראו הסבר בגיליון \"סיכום\").")
    return (f"{who}, גם לפני תקופת התביעה, ולכן בתקופת התביעה חלות {span} בלבד, והטבלה משמאל מציגה "
            "רק אותן (ראו הסבר בגיליון \"סיכום\").")


def year_share(y: dict) -> float:
    """A work year's part in the claim period, as the limitation phase stored it on the year."""
    f = y.get("claimable_fraction")
    return 1.0 if f is None else float(f)


def _claimed_seniority(ctx: Ctx, years: list[dict], lim_type: str) -> list[int]:
    return [int(y["seniority_years"]) for y in years if y.get("seniority_years") and year_share(y) > 0]
