"""The case's normative sources, numbered for submission with the affidavits (user, 21.12.2026).

Every group of sources gets its own number, in a fixed substantive order (income tax, national
insurance and health insurance, the civil-service regulations (תקשי"ר) on meals and lodging, ...);
inside a group the documents are numbered 1א, 1ב, ... from the earliest publication to the latest.
Only the documents of the case's claim period are listed (the gross-up rows already start at the
limitation window), so a yearly data update never drags time-barred years into a case.

Documents come from data/official_sources: legislation.json (statutes: verbatim text + page copies)
and index.csv (the yearly Tax Authority booklets and NI circulars: page copies).
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

from .credit_points_text import credit_acts, is_foreign

DATA = Path(__file__).parent.parent.parent / "data" / "official_sources"

# The groups in their substantive order; a group's number = its place among the groups of the case
GROUPS = (
    ("income_tax", "הוראות מס הכנסה"),
    ("social_security", "הוראות הביטוח הלאומי וביטוח הבריאות"),
    ("takshir", "הוראות התקשי\"ר – אש\"ל ולינה"),
    ("construction_order", "צו ההרחבה בענף הבנייה"),
)
GROUP_TITLES = dict(GROUPS)

# The Ordinance sections of every gross-up, in the Ordinance's order (48א for a foreign worker,
# 45א when the employee's pension share is in the gross-up)
ORDINANCE_SECTIONS = ("34", "36", "36א", "45א", "48א", "120ב", "121", "121ב")


@dataclass
class Doc:
    key: str
    group: str
    date: str               # ISO; the order inside the group
    title: str
    source: str = ""
    items: list = field(default_factory=list)   # verbatim provisions: [indent, label, title, text]
    pages: list = field(default_factory=list)   # page copies: {file, caption, url, page}
    years: tuple = ()       # the tax years the document's values serve (yearly documents)
    no: str = ""            # "1א"


def heb_letter(n: int) -> str:
    """1 → א, 10 → י, 15 → טו, 16 → טז, 21 → כא (n < 100)."""
    ones = "אבגדהוזחט"
    tens = "יכלמנסעפצ"
    if n == 15:
        return "טו"
    if n == 16:
        return "טז"
    return (tens[n // 10 - 1] if n >= 10 else "") + (ones[n % 10 - 1] if n % 10 else "")


def number_docs(docs: list[Doc]) -> list[Doc]:
    """Sort by group order then publication date; give each its number ("1א")."""
    order = {g: i for i, (g, _) in enumerate(GROUPS)}
    docs = sorted(docs, key=lambda d: (order.get(d.group, len(order)), d.date, d.title))
    groups = [g for g, _ in GROUPS if any(d.group == g for d in docs)]
    count: dict[str, int] = {}
    for d in docs:
        count[d.group] = count.get(d.group, 0) + 1
        d.no = f"{groups.index(d.group) + 1}{heb_letter(count[d.group])}"
    return docs


def group_title(docs: list[Doc], group: str) -> str:
    """The group's heading; without health insurance in the case (a non-resident) it is left out of
    the title too (user, 21.12.2026)."""
    if group == "social_security" and not any(d.key == "health_law" for d in docs):
        return "הוראות הביטוח הלאומי"
    return GROUP_TITLES.get(group, "")


def group_number(docs: list[Doc], group: str) -> int | None:
    for d in docs:
        if d.group == group:
            return int("".join(ch for ch in d.no if ch.isdigit()))
    return None


def _legislation() -> dict[str, dict]:
    with open(DATA / "legislation.json", encoding="utf-8") as f:
        return {d["key"]: d for d in json.load(f)["docs"]}


def _index() -> list[dict]:
    with open(DATA / "index.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _nearest_year(years: set[int], year: int) -> int | None:
    return min(years, key=lambda y: (abs(y - year), -y)) if years else None


def _statute(law: dict, sections: tuple[str, ...] | None = None) -> Doc:
    items = law.get("items") or []
    if sections is not None:
        items = [it for s in sections for it in law["sections"].get(s, [])]
    return Doc(law["key"], law["group"], law["date"], law["title"], law.get("source", ""), items,
               list(law.get("images") or []))


def gross_up_docs(personal: dict, rows) -> list[Doc]:
    """The numbered sources of the gross-up: the statutes of the case and, for each tax year of the
    claim period, the Tax Authority booklet and the NI circulars."""
    laws = _legislation()
    residency = rows[0].residency if rows else "resident"
    years = claim_years(rows)
    pension = any(r.employee_pension_rate > 0 for r in rows)
    sections = tuple(s for s in ORDINANCE_SECTIONS
                     if (s != "48א" or is_foreign(personal, residency)) and (s != "45א" or pension))
    docs = [_statute(laws["ordinance"], sections)]
    docs += [_statute(laws[k]) for k in credit_acts(personal, residency)]
    if any(y >= 2025 for y in years):
        docs.append(_statute(laws["ordinance_276"]))   # the freeze of 2025-2027
    if any(y >= 2026 for y in years):
        docs.append(_statute(laws["ordinance_288"]))   # the 2026 brackets
    if residency == "resident":
        docs.append(_statute(laws["health_law"]))
    docs.append(_statute(laws["ni_law"]))
    if any(y >= 2025 for y in years):
        docs.append(_statute(laws["ni_amend_252"]))

    # the yearly documents: the year's own (tax), or the nearest year's (NI: unchanged rates)
    rows_idx = _index()
    ni_kind = {"resident": "ni_resident", "area": "ni_area"}.get(residency, "ni_foreign")
    by_url: dict[str, Doc] = {}
    for kind in ("tax_brackets", "tax_credit", "ni_rates", ni_kind):
        have = {int(r["year"]) for r in rows_idx if r["kind"] == kind}
        for y in years:
            doc_year = y if kind.startswith("tax") else _nearest_year(have, y)
            row = next((r for r in rows_idx if r["kind"] == kind and int(r["year"]) == doc_year), None)
            if row is None:
                continue
            group = "income_tax" if kind.startswith("tax") else "social_security"
            doc = by_url.setdefault(row["url"], Doc(row["url"], group, row["date"], _doc_title(row["title"])))
            page = {"file": row["file"], "caption": row["title"], "url": row["url"], "page": int(row["page"])}
            if all(p["file"] != page["file"] for p in doc.pages):
                doc.pages.append(page)
            doc.years = tuple(sorted(set(doc.years) | {y}))
    # the first page of every document, showing what it is and its date (user, 21.12.2026)
    for doc in by_url.values():
        cover = next((r for r in rows_idx if r["kind"] == "cover" and r["url"] == doc.key), None)
        if cover and all(p["page"] != 1 for p in doc.pages):
            doc.pages.append({"file": cover["file"], "caption": cover["title"], "url": cover["url"], "page": 1})
        doc.pages.sort(key=lambda p: p["page"])
    return number_docs(docs + list(by_url.values()))


def claim_years(rows) -> list[int]:
    """Every tax year the gross-up rows cover (a row may run on into the next year when its gross
    did not change, so its own tax_year alone misses years)."""
    years = {r.tax_year for r in rows}
    for r in rows:
        years |= {m[0] for m in getattr(r, "months", None) or []}
    return sorted(years)


def _doc_title(title: str) -> str:
    """A booklet's title without the chapter ("..., פרק ב: שיעורי מס הכנסה" → the booklet)."""
    for cut in (", פרק", ", שיעורי מס הכנסה", ", נקודת זיכוי", ", עמוד השער"):
        if cut in title:
            title = title[: title.index(cut)]
    return title


def ref(docs: list[Doc], key: str) -> str:
    """The number of a statute in this case's list ("" when it is not attached)."""
    return next((d.no for d in docs if d.key == key), "")


def year_refs(docs: list[Doc], year: int, group: str) -> list[str]:
    return [d.no for d in docs if d.group == group and year in d.years]


# The legal notes of the gross-up sheet → the sources in the list that carry them
NOTE_KEYS = {
    "tax": ("ordinance", "ordinance_276", "ordinance_288", "@income_tax"),
    "points": ("ordinance", "fw_regs", "fw_regs_2017", "area_order", "@income_tax"),
    "pension_credit": ("ordinance",),
    "ni": ("ni_law", "ni_amend_252", "@social_security"),
    "health": ("health_law",),
}


def note_refs(docs: list[Doc], note: str, pension: bool = True) -> str:
    """ " (מקורות 1א, 1ג...)" for a legal note of the sheet; "@group" = the group's yearly documents."""
    if note == "pension_credit" and not pension:
        return ""
    nos = []
    for k in NOTE_KEYS.get(note, ()):
        if k.startswith("@"):
            nos += [d.no for d in docs if d.group == k[1:] and d.years]
        else:
            nos += [d.no for d in docs if d.key == k]
    pos = sorted({next(i for i, d in enumerate(docs) if d.no == n) for n in nos})
    if not pos:
        return ""
    # consecutive sources of a group as a range: 1ד–1יב
    runs: list[list[int]] = []
    for i in pos:
        if runs and i == runs[-1][-1] + 1 and docs[i].group == docs[runs[-1][0]].group:
            runs[-1].append(i)
        else:
            runs.append([i])
    parts = []
    for run in runs:  # a range from three sources on
        parts += [f"{docs[run[0]].no}–{docs[run[-1]].no}"] if len(run) > 2 else [docs[i].no for i in run]
    word = "מקור" if len(pos) == 1 else "מקורות"
    return f" ({word} {', '.join(parts)} בגיליון \"מקורות לגילום\")"


# ---------------------------------------------------------------------------------------------
# The תקשי"ר group: אש"ל in construction (user, 21.12.2026). The nightly rate = the 4 meals of the
# Wage Commissioner's circulars (תקשי"ר 26.231); data/official_sources/meal_takshir.json.
# ---------------------------------------------------------------------------------------------

def _meal_data() -> list[dict]:
    with open(DATA / "meal_takshir.json", encoding="utf-8") as f:
        return json.load(f)["docs"]


def _to_doc(d: dict) -> Doc:
    return Doc(d["key"], d["group"], d["date"], d["title"], d.get("source", ""), list(d.get("items") or []),
               list(d.get("images") or []))


def meal_docs(months) -> list[Doc]:
    """The תקשי"ר chapter and the circulars whose rates the claimed אש"ל months used.

    months: the (year, month) of the claimed months with nights. A month before the first
    circular's own date uses the earlier rate that the first circular lists beside its new one.
    """
    months = sorted({(int(m[0]), int(m[1])) for m in months or []})
    if not months:
        return []
    data = _meal_data()
    circulars = sorted((d for d in data if "from" in d), key=lambda d: d["from"])
    used: dict[str, dict] = {}
    for y, m in months:
        day = f"{y:04d}-{m:02d}-01"
        current = [c for c in circulars if c["from"] <= day]
        c = current[-1] if current else circulars[0]   # before the first: its "previous rate" column
        used[c["key"]] = c
    docs = [_to_doc(d) for d in data if "from" not in d]          # the תקשי"ר provisions
    docs += [_to_doc(c) for c in circulars if c["key"] in used]
    return docs


def case_meal_docs(ssot: dict, frac) -> list[Doc]:
    """meal_docs for the case's claimed (not time-barred) אש"ל months; frac(start, end) → claimed share."""
    from .layout import month_bounds
    ma = (ssot.get("rights_results") or {}).get("meal_allowance") or {}
    months = [mb["month"] for mb in ma.get("monthly_breakdown") or []
              if float(mb.get("nights") or 0) > 0 and frac(*month_bounds(mb["month"])) > 0]
    return meal_docs(months)


# ---------------------------------------------------------------------------------------------
# The construction order: the sections of a renovation worker's rights (user, 25.12.2026);
# data/official_sources/construction_order.json.
# ---------------------------------------------------------------------------------------------

def construction_docs(claimed) -> list[Doc]:
    """The order with the definition of a renovation worker and the sections of the claimed rights."""
    with open(DATA / "construction_order.json", encoding="utf-8") as f:
        data = json.load(f)["docs"]
    out = []
    for d in data:
        if any(x["rights"] in claimed for x in d["sections"]):
            items = [x["item"] for x in d["sections"] if x["rights"] is None or x["rights"] in claimed]
            out.append(_to_doc({**d, "items": items}))
    return out


def source_note(ctx, group: str) -> str:
    """"; ראו מקור 2א בגיליון ..." for a sheet's method line, when the case lists such sources."""
    nos = [d.no for d in ctx.extra_docs if d.group == group and d.no]
    if not nos or not ctx.sources_sheet:
        return ""
    span = f"מקור {nos[0]}" if len(nos) == 1 else f"מקורות {nos[0]}–{nos[-1]}"
    return f"; ראו {span} בגיליון \"{ctx.sources_sheet}\""
