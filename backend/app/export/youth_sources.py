"""The normative sources of a minor's wage, at the end of the salary sheet (user, 24.12.2026).

A monthly wage divided by 173 hours, a daily / per-shift wage by an 8-hour day, or the youth minimum
wage: the rule with its rulings (docs/legal/LEGAL_TEXT.md, topic salary), then the provisions
verbatim and a copy of the regulations (data/official_sources/legislation.json, group "youth").
Only what the sheet's own rows used is shown.
"""

from __future__ import annotations

from openpyxl.worksheet.pagebreak import Break

from .excel_net_gross_sources import _image
from .layout import A_RIGHT, F_BODY, F_BOLD, F_LINK, F_NOTE, legal_rule
from .normative_sources import _legislation

TITLE = "המקורות הנורמטיביים לחישוב שכרו של עובד שטרם מלאו לו 18 שנה"
SEE = 'המקורות הנורמטיביים מובאים בסוף גיליון זה.'
# rule (LEGAL_TEXT.md) -> the provisions quoted for it
PROVISIONS = {
    "youth_month": {"youth_min_regs": ("5א", "6"), "youth_law": ("20",)},
    "youth_day": {"youth_law": ("20",)},
    "youth_min": {"youth_min_regs": ("4", "5א")},
}


def youth_rules(records: list[dict]) -> list[str]:
    """The rules these period×month records used, in the order of the calculation."""
    basis = {str(r.get("salary_hours_basis") or "") for r in records}
    used = {
        "youth_month": any(b.startswith("monthly_youth") for b in basis),
        "youth_day": any("full_day_youth" in b or b.startswith("monthly_youth") for b in basis),
        "youth_min": any(r.get("minimum_applied") and r.get("minimum_source") == "youth" for r in records),
    }
    return [k for k, on in used.items() if on]


def _fix_heights(ws, before: int) -> None:
    """Give every row above the page copy a height: a program that fits row heights only after it
    placed the picture would draw it over the text above it."""
    merged = {(rng.min_row, rng.min_col) for rng in ws.merged_cells.ranges}
    for r in range(1, before):
        if ws.row_dimensions[r].height is None:
            lines = max([1] + [
                -(-int(len(str(c.value)) * 1.15) // (ws.column_dimensions[c.column_letter].width or 10))
                for c in ws[r] if c.value is not None and (r, c.column) not in merged
                and not str(c.value).startswith("=")])
            ws.row_dimensions[r].height = 15 * lines + 2


def write_youth_sources(ws, r: int, last: str, width: float, records: list[dict]) -> int:
    """Write the sources from row r on (columns A..last); returns the next free row."""
    rules = youth_rules(records)
    if not rules:
        return r

    def line(text: str, font=F_BODY) -> None:
        nonlocal r
        ws.merge_cells(f"A{r}:{last}{r}")
        c = ws.cell(r, 1, text)
        c.font, c.alignment = font, A_RIGHT
        ws.row_dimensions[r].height = max(18, 15 * -(-int(len(text) * 1.15) // width) + 4)
        r += 1

    ws.row_breaks.append(Break(id=r - 1))  # the sources start on their own printed page
    line(TITLE, F_BOLD)
    for key in rules:
        line(legal_rule("salary", key) or "")
    laws = _legislation()
    for doc in ("youth_law", "youth_min_regs"):
        wanted = {s for k in rules for s in PROVISIONS[k].get(doc, ())}
        if not wanted:
            continue
        law = laws[doc]
        r += 1
        line(law["title"], F_BOLD)
        for section, items in law["sections"].items():
            if section in wanted:
                for _, label, title, text in items:
                    line(f"{label} {title + ': ' if title else ''}{text}")
        line(f"מקור הנוסח: {law['source']}.", F_NOTE)
        for page in law.get("images") or []:
            line("קישור למסמך המלא", F_LINK)
            ws.cell(r - 1, 1).hyperlink = page["url"]
            _fix_heights(ws, r)
            ws.row_breaks.append(Break(id=r - 1))  # the page copy is never cut between two pages
            r = _image(ws, r, page["file"])
    return r + 1
