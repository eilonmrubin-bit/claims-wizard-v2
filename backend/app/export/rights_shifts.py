"""The shift-supplement sheet of the Excel appendix (industry-bonuses/SKILL.md §5; layout rules in rights.py)."""

from .layout import (
    FMT_INT, FMT_MONEY, FMT_MONTH, FMT_NUM2, Col, Ctx, RightSheet, claim_formula, lim_col, month_bounds,
)
from .legal_text import name

KIND = {"second_shift": "שנייה", "night_shift": "לילה"}


def sheet_shift_supplement(wb, ctx: Ctx) -> RightSheet | None:
    ar = ctx.s["rights_results"].get("shift_supplement")
    if not ar or not ar.get("entitled") or not ar.get("grand_total"):
        return None
    rows = sorted(ar["monthly_breakdown"], key=lambda x: (tuple(x["month"]), x["basis"]))
    night = any(m["basis"] == "night_shift" and ctx.frac(*month_bounds(m["month"])) > 0 for m in rows)
    rs = RightSheet(wb, "תוספת משמרות", "תוספת משמרות לפי צו ההרחבה", ctx)
    method = ["לכל חודש: שעות התוספת × השכר לשעה.",
              "שעות התוספת במשמרת של 8 שעות עבודה ומעלה: שעות המשמרת × 22.5% (משמרת שנייה) או 42.5% (משמרת לילה); "
              "שעה נוספת נספרת לפי 125% או 150%. "
              "במשמרת קצרה יותר, מ-7.5 שעות בשנייה ומ-6.5 שעות בלילה: תוספת קבועה של שעה ו-40 דקות או שעתיים ו-45 דקות."]
    if (ctx.s["rights_results"].get("overtime") or {}).get("total_claim"):
        method.append("גמול השעות הנוספות מחושב בגיליון נפרד לפי השכר ללא תוספת המשמרות, ולכן אין כפל. "
                      f"תוספת המשמרות היא חלק מהשכר הרגיל: {name('case.lempel')}, סעיפים 23–24.")
    if night:
        method.append("משמרת לילה: לפחות שעתיים בין 22:00 ל-06:00, והתוספת על כל שעות המשמרת: "
                      f"{name('case.sadaka')}, סעיף 14.")
    rs.header(method, ctx.lim_line("general"))
    rs.table([Col("month", "חודש", 14, FMT_MONTH), Col("kind", "משמרת", 10), Col("shifts", "מספר משמרות", 10, FMT_INT),
              Col("hours", "שעות עבודה", 11, FMT_NUM2), Col("base", "שעות תוספת", 11, FMT_NUM2),
              Col("rate", "שכר לשעה (₪)", 11, FMT_MONEY),
              Col("amount", "סכום (₪)", 14, FMT_MONEY, total=True)] + lim_col("general"))
    full = claim = 0.0
    for mb in rows:
        s, e = month_bounds(mb["month"])
        fr = ctx.frac(s, e)
        rs.add({"month": s, "kind": KIND[mb["basis"]], "shifts": mb["shifts"], "hours": mb["shift_hours"],
                "base": mb["base"], "rate": mb["rate"], "amount": lambda r, L: f"={L['base']}{r}*{L['rate']}{r}",
                "frac": fr, "claim": claim_formula("amount")}, shade=fr == 0)
        full += mb["claim_amount"]
        claim += mb["claim_amount"] * fr
    rs.totals("month")
    rs.result = rs.summary_block(rs.tcell("amount"), rs.tcell("claim"), ctx.deduction("shift_supplement"))
    rs.check = ("shift_supplement", full, claim)
    rs.finish(landscape=True)
    return rs
