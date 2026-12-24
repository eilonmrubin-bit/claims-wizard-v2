"""Hebrew summary of a filled questionnaire, for whoever prepares the claim (user, 21.12.2026).

Every answer is shown in Hebrew under its section, with the question in its Hebrew wording:
choices, yes/no and days by their Hebrew labels, numbers and months as they are. Free text the
client typed in Arabic is shown as typed and marked for translation. Nothing is sent anywhere:
translating free text is the staffer's job (no cloud translation of client data).
"""

from __future__ import annotations

import re
from typing import Any

from .questionnaire_format import TABLES, by_id, questions

DAYS = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת"]
_PER = {"hourly": "לשעה", "daily": "ליום", "monthly": "לחודש"}
LANGS = {"ar": "ערבית", "he": "עברית"}
_ARABIC = re.compile(r"[\u0600-\u06FF]")


def _month(value: str) -> str:
    m = re.fullmatch(r"(\d{4})-(\d{2})", value)
    return f"{m.group(2)}.{m.group(1)}" if m else value


# an answer that is not one clear value: a range, "sometimes", "about", "or" (user, 21.12.2026:
# open and mixed answers are marked yellow beside the form, for attention)
_MIXED = re.compile(r"\d\s*[-–]\s*\d|לפעמים|בערך|בדרך כלל|לפחות|או |אולי|תלוי|לא זוכר|לא יודע|"
                    r"أحيان|تقريب|يمكن|حوالي|مش متأكد|او |أو ")


def _row(kind: str, r: dict[str, Any]) -> str:
    """One row of a table of periods (questionnaire_format.TABLES)."""
    text = f"{_month(str(r.get('from')))} עד {_month(str(r.get('to')))}"
    if kind == "hours_periods":
        days = ", ".join(DAYS[d] for d in r.get("days") or [] if isinstance(d, int) and 0 <= d <= 6)
        text += f": {days}, {r.get('start')} עד {r.get('end')}"
        if r.get("friday_start"):
            text += f", בשישי {r['friday_start']} עד {r.get('friday_end')}"
        if r.get("break_minutes"):
            text += f", הפסקה {r['break_minutes']} דקות"
    elif kind == "salary_periods":
        text += f": {r.get('amount'):,} ₪ {_PER.get(r.get('type'), '')}"
    return text


def _answer(q: dict, v: Any) -> str:
    t = q.get("type")
    if t == "yesno":
        return "כן" if v is True else "לא" if v is False else str(v)
    if t == "choice":
        opt = next((o for o in q.get("options") or [] if o.get("v") == v), None)
        return opt["he"] if opt else str(v)
    if t == "days" and isinstance(v, list):
        return ", ".join(DAYS[d] for d in v if isinstance(d, int) and 0 <= d <= 6)
    if t in TABLES and isinstance(v, list):
        return "; ".join(_row(t, r) for r in v if isinstance(r, dict))
    if t == "month" and isinstance(v, str):
        return _month(v)
    if t == "number" and isinstance(v, (int, float)):
        if "year" in str(q.get("id")):           # a year is not an amount: 1985, not 1,985
            return str(int(v))
        return f"{v:,.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else f"{v:,}"
    return str(v).strip()


def summary(data: dict[str, Any]) -> dict[str, Any]:
    """{name, filled_at, lang, staff, sections: [{title, rows: [{q, a, arabic}]}], to_translate}."""
    answers = data.get("a") or {}
    sections = []
    to_translate = 0
    for s in questions().get("sections") or []:
        rows = []
        for q in s.get("questions") or []:
            v = answers.get(q.get("id"))
            if v is None or v == "" or v == []:
                continue
            a = _answer(q, v)
            arabic = q.get("type") == "text" and bool(_ARABIC.search(a))
            to_translate += arabic
            rows.append({"q": q.get("he", q.get("id")), "a": a, "arabic": arabic, "open": q.get("type") == "text",
                         "mixed": bool(_MIXED.search(a))})
        if rows:
            sections.append({"id": s.get("id"), "title": s.get("he", s.get("id")), "rows": rows})
    # a partial questionnaire saved by the staffer lists the required questions left empty
    missing = [by_id().get(i, {}).get("he", i) for i in data.get("missing") or [] if isinstance(i, str)]
    if missing:
        sections.insert(0, {"id": "missing", "title": "חסר בשאלון", "rows": [{"q": m, "a": "לא נענתה", "arabic": False}
                                                             for m in missing]})
    name = answers.get("full_name") if isinstance(answers.get("full_name"), str) else ""
    return {"name": name.strip(), "filled_at": data.get("at") if isinstance(data.get("at"), str) else None,
            "lang": LANGS.get(data.get("lang"), ""), "staff": bool(data.get("staff")),
            "sections": sections, "to_translate": to_translate, "missing": len(missing),
            "handover": bool(data.get("handover"))}
