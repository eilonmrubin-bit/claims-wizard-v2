"""Legal explanations and case-law references for the Excel appendix (user, 17.12.2026).

The claim never cites case law; these notes go under each right's table in collapsed rows that
can be opened and printed (layout.RightSheet.legal_notes). Each note is written only when the
rule it explains was applied in the case. The text is in docs/legal/LEGAL_TEXT.md ("הסבר באקסל").
Sources were checked in Nevo on 17.12.2026.
"""

from __future__ import annotations

from .legal_text import excel_note

# Industry orders that insure from the first day: their own note instead of the general order's
PENSION_FAVOURABLE = ("construction", "cleaning", "agriculture", "gardening", "garages", "metal", "metal_large")


def notes_for(right: str, s: dict) -> list[str]:
    """The notes of one right's sheet, by what the calculation applied (ssot dict)."""
    rr = s.get("rights_results") or {}
    inp = s.get("input") or {}
    industry = inp.get("industry") or "general"
    fired = inp.get("termination_reason") == "fired"
    out: list[str] = []
    contributions = right == "pension" or (
        right == "severance" and inp.get("termination_reason") in ("resigned", "other_stop"))
    if contributions:
        if industry in PENSION_FAVOURABLE:
            out += [excel_note(f"pension_favourable.{industry}"), excel_note("pension_principle")]
        else:
            out.append(excel_note("pension_general"))
            pm = (rr.get("pension") or {}).get("months") or []
            if any(m.get("wage_ceiling") is not None for m in pm):
                out.append(excel_note("pension_ceiling"))
    if industry == "metal_large" and right in ("vacation", "holidays", "recreation"):
        out.insert(0, excel_note("metal_large"))
    if right == "severance":
        sv = rr.get("severance") or {}
        by_law = sv.get("path") != "contributions"  # less than a year: contributions only
        if inp.get("termination_reason") == "resigned_as_fired" and by_law:
            out.append(excel_note("section_11"))
        if inp.get("termination_reason") in ("fired", "resigned_as_fired") and by_law:
            out.append(excel_note("severance_delay"))
        if sv.get("section_3_presumption"):
            out.insert(0, excel_note("section_3"))
        if fired:
            out.append(excel_note("notice"))
    if right == "recreation":
        rc = rr.get("recreation") or {}
        if rc.get("near_year_presumption"):
            out.append(excel_note("recreation_near_year"))
        if rc.get("temp_pay_months") or industry in ("agriculture", "gardening"):
            out.append(excel_note("recreation_agri"))
    if right == "holidays":
        h = rr.get("holidays") or {}
        if any(hd.get("exclude_reason") == "חג שחל ביום שאינו יום עבודה לפי הדפוס"
               for y in h.get("per_year") or [] for hd in y.get("holidays") or []):
            out.append(excel_note("holiday_day_off"))
    if right == "vacation":
        v = rr.get("vacation") or {}
        if any(y.get("partial_fraction") is not None for y in v.get("years") or []):
            out.append(excel_note("vacation_partial"))
            if any(float(y.get("five_day_share") or 0) > 0 for y in v.get("years") or []):
                out.append(excel_note("vacation_five_day"))
        out.append(excel_note("vacation_redemption"))
        if fired:
            out.append(excel_note("notice"))
    if right in ("overtime", "holidays", "salary_completion"):
        out.append(excel_note("wage_delay"))
    if right == "salary_completion" and any(
            r.get("minimum_source") == "youth" and r.get("minimum_applied")
            for r in s.get("period_month_records") or []):
        out.insert(0, excel_note("youth_minimum"))
    if right == "travel" and ((inp.get("personal_details") or {}).get("residency") or "non_resident") != "resident":
        out.append(excel_note("travel_checkpoint"))
    return out
