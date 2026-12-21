"""Hebrew summary of a filled questionnaire, for whoever prepares the claim (user, 21.12.2026).

Every answer is shown in Hebrew under its section, with the question in its Hebrew wording:
choices, yes/no and days by their Hebrew labels, numbers and months as they are. Free text the
client typed in Arabic is shown as typed and marked for translation. Nothing is sent anywhere:
translating free text is the staffer's job (no cloud translation of client data).
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

DAYS = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת"]
LANGS = {"ar": "ערבית", "he": "עברית"}
_ARABIC = re.compile(r"[\u0600-\u06FF]")


def folder() -> Path | None:
    """questionnaire/: next to app/ in the packaged program, at the repo root in dev."""
    here = Path(__file__).resolve().parent
    for base in (here.parent, here.parent.parent):
        if (base / "questionnaire" / "questions.json").is_file():
            return base / "questionnaire"
    return None


@lru_cache(maxsize=1)
def questions() -> dict:
    base = folder()
    if base is None:
        return {"sections": []}
    return json.loads((base / "questions.json").read_text(encoding="utf-8"))


def page(client: bool = False, send: list[dict] | None = None) -> str | None:
    """The questionnaire as one HTML page: for the wizard window (staff, embedded, no list), or
    with client=True the client's copy (Arabic, client questions, WhatsApp buttons to `send`)."""
    base = folder()
    if base is None or not (base / "app.js").is_file():
        return None
    html = (base / "index.html").read_text(encoding="utf-8")
    css = (base / "style.css").read_text(encoding="utf-8")
    js = (base / "app.js").read_text(encoding="utf-8")
    data = json.dumps(questions(), ensure_ascii=False).replace("</", "<\\/")
    html = html.replace('<link rel="stylesheet" href="style.css">', f"<style>\n{css}\n</style>")
    if client:
        rows = json.dumps(send or [], ensure_ascii=False).replace("</", "<\\/")
        mode = f"window.QUESTIONNAIRE_SEND = {rows};\n"
    else:
        html = html.replace('<html lang="ar" dir="rtl">', '<html lang="he" dir="rtl">')
        mode = "window.QUESTIONNAIRE_STAFF = true;\nwindow.QUESTIONNAIRE_EMBED = true;\n"
    inline = (f"<script>{mode}"
              f"window.QUESTIONNAIRE_DATA = {data};</script>\n<script>\n{js}\n</script>")
    return html.replace('<script src="app.js"></script>', inline)


def _month(value: str) -> str:
    m = re.fullmatch(r"(\d{4})-(\d{2})", value)
    return f"{m.group(2)}.{m.group(1)}" if m else value


# an answer that is not one clear value: a range, "sometimes", "about", "or" (user, 21.12.2026:
# open and mixed answers are marked yellow beside the form, for attention)
_MIXED = re.compile(r"\d\s*[-–]\s*\d|לפעמים|בערך|בדרך כלל|לפחות|או |אולי|תלוי|לא זוכר|לא יודע|"
                    r"أحيان|تقريب|يمكن|حوالي|مش متأكد|او |أو ")


def _answer(q: dict, v: Any) -> str:
    t = q.get("type")
    if t == "yesno":
        return "כן" if v is True else "לא" if v is False else str(v)
    if t == "choice":
        opt = next((o for o in q.get("options") or [] if o.get("v") == v), None)
        return opt["he"] if opt else str(v)
    if t == "days" and isinstance(v, list):
        return ", ".join(DAYS[d] for d in v if isinstance(d, int) and 0 <= d <= 6)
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
    labels = {q.get("id"): q.get("he", q.get("id")) for s in questions().get("sections") or []
              for q in s.get("questions") or []}
    missing = [labels.get(i, i) for i in data.get("missing") or [] if isinstance(i, str)]
    if missing:
        sections.insert(0, {"id": "missing", "title": "חסר בשאלון", "rows": [{"q": m, "a": "לא נענתה", "arabic": False}
                                                             for m in missing]})
    name = answers.get("full_name") if isinstance(answers.get("full_name"), str) else ""
    return {"name": name.strip(), "filled_at": data.get("at") if isinstance(data.get("at"), str) else None,
            "lang": LANGS.get(data.get("lang"), ""), "staff": bool(data.get("staff")),
            "sections": sections, "to_translate": to_translate, "missing": len(missing),
            "handover": bool(data.get("handover"))}
