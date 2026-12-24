"""Layer 8: the figures of the gross-up derivation table of one row (net-to-gross/SKILL.md §Display,
plan step 6). The Excel sheet (export/excel_net_gross_table.py) writes them in the user's layout
(20.12.2026); every figure is worked out here, in Decimal, from layer 3's gross-up of the row.

The table: the tax of every full bracket below the top one and the other deductions up to L (where
the stretch the net was solved on starts), the net left there, the net still to reach, the net each
gross shekel adds in the stretch, the gross found in it and its deductions.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal(0)
ONE = Decimal(1)
TWELVE = Decimal(12)
PENSION_CREDIT = Decimal("0.35")   # net-to-gross/SKILL.md: 35% of the employee's pension share
TOLERANCE = Decimal("1e-9")


def _d(x) -> Decimal:
    return Decimal(str(x)) if x is not None else ZERO


def derivation(g: dict, net_month: Decimal, gross_month: Decimal, seg: dict | None) -> dict | None:
    """The table's figures; None without a stretch (a net of 0)."""
    if not seg:
        return None
    L, H = seg["low"], seg["high"]
    th = _d(g.get("ni_threshold"))
    p = _d(g.get("employee_pension_rate"))
    resident = str(g.get("residency")) == "resident" and not g.get("ni_minor")  # health tax is deducted
    brackets = [{k: (None if v is None else _d(v)) for k, v in b.items()} for b in g.get("brackets") or []]
    lower, top = brackets[:-1], brackets[-1]
    top_rate = top["rate"]
    top_lo = top["low"] / TWELVE
    nir, nif = _d(g.get("ni_reduced_rate")), _d(g.get("ni_full_rate"))
    hr, hf = _d(g.get("health_reduced_rate")), _d(g.get("health_full_rate"))
    cp = _d(g.get("credit_points")) * _d(g.get("credit_point_value"))
    out: dict = {"L": L, "H": H, "paid": net_month, "th": th, "p": p, "resident": resident,
                 "top_rate": top_rate, "top_i": len(lower), "top_lo": top_lo, "cp": cp, "lower": [],
                 "top_part": None, "raw": ZERO, "pc": ZERO, "tax_L": ZERO, "ni_L": ZERO, "h_L": ZERO,
                 "pen_L": ZERO, "net_L": ZERO, "at_bracket_end": False, "L_above_th": ZERO}
    tax_parts: list[Decimal] = []
    if L > 0:
        for b in lower:
            lo_m, hi_m = b["low"] / TWELVE, b["high"] / TWELVE
            size = hi_m - lo_m
            out["lower"].append({"lo": lo_m, "hi": hi_m, "size": size, "rate": b["rate"], "tax": size * b["rate"]})
            tax_parts.append(size * b["rate"])
        if L > top_lo + TOLERANCE:
            out["top_part"] = L - top_lo
            tax_parts.append((L - top_lo) * top_rate)
        out["raw"] = sum(tax_parts, ZERO)
        out["pc"] = L * p * PENSION_CREDIT
        out["tax_L"] = max(ZERO, out["raw"] - cp - out["pc"])
        out["ni_L"] = min(L, th) * nir + max(ZERO, L - th) * nif
        out["h_L"] = (min(L, th) * hr + max(ZERO, L - th) * hf) if resident else ZERO
        out["pen_L"] = L * p
        out["L_above_th"] = L - th
        out["net_L"] = L - out["tax_L"] - out["ni_L"] - out["h_L"] - out["pen_L"]
        out["at_bracket_end"] = bool(lower) and abs(L - top_lo) < TOLERANCE
    out["tax_parts"] = tax_parts
    credits = bool(cp or out["pc"])
    out["credits"] = credits
    out["tax_shown"] = out["tax_L"] if credits else out["raw"]
    out["rest"] = net_month - out["net_L"]
    # what is left of one gross shekel in the stretch, from the rates themselves (user, 20.12.2026)
    mid = (L + H) / 2
    taxed = out["raw"] + (mid - L) * top_rate - cp - mid * p * PENSION_CREDIT > 0
    ni_m = nif if L >= th else nir
    h_m = (hf if L >= th else hr) if resident else ZERO
    per = ONE - (top_rate if taxed else ZERO) - ni_m - (h_m if resident else ZERO) - p
    if p and taxed:
        per += PENSION_CREDIT * p
    exact = seg["net_per_gross"]
    out["per_from_rates"] = abs(per - exact) <= TOLERANCE
    if not out["per_from_rates"]:   # never expected; then the stretch's own two points
        per = exact
    add = out["rest"] / per
    out.update(taxed=taxed, ni_m=ni_m, h_m=h_m, per=per, add=add, gross=L + add,
               # the percent as printed, half up from the exact rate (81.555% prints 81.56%)
               per_pct_shown=(per * 100).quantize(Decimal("0.01"), ROUND_HALF_UP))
    out["tax_top"] = (add * top_rate - (add * p * PENSION_CREDIT if p else ZERO)) if taxed else ZERO
    out["ni_top"], out["h_top"], out["pen_top"] = add * ni_m, add * h_m, add * p
    tax_lower = out["tax_L"] if credits else sum(tax_parts, ZERO)
    out["tax_lower"] = tax_lower
    out["tax_rest"] = _d(g.get("income_tax")) - tax_lower
    out["ni_rest"] = _d(g.get("national_insurance")) - out["ni_L"]
    out["h_rest"] = _d(g.get("health")) - out["h_L"]
    out["pen_rest"] = _d(g.get("employee_pension")) - out["pen_L"]
    out["top_ded_total"] = out["tax_top"] + out["ni_top"] + (out["h_top"] if resident else ZERO) + (out["pen_top"] if p else ZERO)
    return out
