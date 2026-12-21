"""Defendant details from earlier cases: name, ח.פ / ע.מ / ת.ז and address (user, 21.12.2026).

When a defendant's name (full or partial, e.g. "ברדריאן") is typed in the form, the wizard looks
for the same defendant in two places, both on this computer only:

- the wizard's saved clients (each holds its defendants in separate fields), and
- earlier statements of claim in the library (the office's folders, e.g. היכל המשפט's Docs).
  היכל המשפט itself does not hold the defendant (user, 21.12.2026: the case is opened with the
  client only), so the details come from the pleadings. Claim files are often named after the
  plaintiff only, so a claim is recognised by its text: "כתב תביעה" and a "נגד" line, after which
  the defendants' lines are read (name + id number, then the address).

The result is only a SUGGESTION: the form shows it in yellow and nothing is saved or used before
the user approves it. Nothing here writes anywhere or sends anything off this computer.
"""

from __future__ import annotations

import re
from collections import Counter
from contextlib import closing
from typing import Any, Iterable

from . import library

MIN_QUERY = 3          # letters typed before searching
MAX_DOCUMENTS = 300    # claim documents read per search (newest first)
HEAD_CHARS = 8000      # a claim's header is at its start
MAX_SOURCES = 8        # sources listed per suggestion
MAX_SUGGESTIONS = 5

# ---- names ---------------------------------------------------------------------------------

_FINALS = str.maketrans("ךםןףץ", "כמנפצ")
_PUNCT = re.compile(r"[\"'׳״`.,:;()\[\]{}\-–—/\\]+")
# Words that say what kind of body it is, not which one ("בע"מ" → "בעמ" once quotes are gone).
_GENERIC = {"בעמ", "בע", "מ", "ltd", "limited", "inc", "חברת", "חברה", "עמותת", "שותפות"}


def name_words(name: Any) -> list[str]:
    """The distinguishing words of a name: no punctuation, final letters as regular ones,
    without "בע"מ" and the like."""
    if not isinstance(name, str):
        return []
    text = _PUNCT.sub(" ", name.replace('"', "").replace("״", "").casefold()).translate(_FINALS)
    return [w for w in text.split() if w and w not in _GENERIC]


def name_matches(query: str, name: str) -> bool:
    """Every word typed appears in the name (inside a word, so "ברדריאן" finds "וברדריאן";
    a 1-2 letter word only at the start of a word)."""
    q = name_words(query)
    words = name_words(name)
    if not q or not words:
        return False
    for w in q:
        if len(w) >= 3:
            if not any(w in x for x in words):
                return False
        elif not any(x.startswith(w) for x in words):
            return False
    return True


def name_key(name: Any) -> str:
    return " ".join(sorted(name_words(name)))


def id_digits(value: Any) -> str | None:
    """An id number as digits only (ח.פ / ע.מ / ת.ז have 8-9 digits; 7-10 accepted)."""
    if not isinstance(value, str):
        return None
    digits = re.sub(r"\D", "", value)
    return digits if 7 <= len(digits) <= 10 else None


# ---- the defendants' lines of a statement of claim ----------------------------------------

_NEGED = re.compile(r"^[\s\-–—_*]*נ\s*ג\s*ד[\s\-–—_*:]*$")
# The id marker: ח.פ, ח"פ, ע.מ, ע"מ, ת.ז, ת"ז, מס' חברה... never inside a word ("בע"מ").
_ID = re.compile(
    r"(?<![א-ת])(?:ח\s?\.?\s?פ|ע\s?\.?\s?מ|ת\s?\.?\s?ז|ח[\"״]פ|ע[\"״]מ|ת[\"״]ז|מס['׳]?\s*(?:חברה|עוסק|זהות))"
    r"\s*\.?\s*[:\-–]?\s*(\d[\d\-\s]{5,14}\d)(?!\d)"
)
_ROLE = re.compile(r"^(?:\d+\s*[.)]\s*)?ה?נתבע(?:ת|ים|ות)?(?:\s*\d+)?\s*[:.]?$")
_STOP = re.compile(r"^(?:סכום התביעה|מהות התביעה|כתב תביעה|תביעה)")
_LAWYER = re.compile(r"^(?:ע[\"״]י|על ידי|באמצעות|ב[\"״]כ)")
_CONTACT = re.compile(r"^(?:טל|טלפון|פקס|נייד|דוא[\"״]ל|מייל|email)\b", re.IGNORECASE)
_NUMBERING = re.compile(r"^\d+\s*[.)]\s*")
_CONTACT_TAIL = re.compile(r"\s+(?:טל|טלפון|פקס|נייד)\s*[:.].*$")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip(" ,.;:-–—\t")


def is_claim(text: str) -> bool:
    head = text[:HEAD_CHARS]
    return "תביעה" in head and any(_NEGED.match(line) for line in head.split("\n")[:120])


def claim_defendants(text: str) -> list[dict[str, str | None]]:
    """The defendants listed after "נגד" in a statement of claim: [{name, id_number, address}].

    Empty when the text has no "נגד" line near its start. Lines are paragraphs; a line break
    inside a paragraph reaches here as a space, so an address may follow the id on the same line.
    """
    lines = [_clean(x) for x in text[:HEAD_CHARS].split("\n")]
    start = next((i for i, x in enumerate(lines[:120]) if _NEGED.match(x)), None)
    if start is None:
        return []
    parties: list[dict[str, str | None]] = []
    current: dict[str, str | None] | None = None
    lawyer = False
    for line in lines[start + 1:start + 40]:
        if not line:
            continue
        if _STOP.match(line):
            break
        if _ROLE.match(line):
            current, lawyer = None, False
            continue
        if _LAWYER.match(line):
            lawyer = True
            continue
        if _CONTACT.match(line):
            continue
        body = _NUMBERING.sub("", line)
        m = _ID.search(body)
        if m:
            name = _clean(body[:m.start()])
            rest = _clean(_CONTACT_TAIL.sub("", body[m.end():]))
            if not name and current and not current.get("id_number"):
                current["id_number"] = id_digits(m.group(1))
                current["address"] = current.get("address") or rest or None
                continue
            current = {"name": name or None, "id_number": id_digits(m.group(1)), "address": rest or None}
            parties.append(current)
            lawyer = False
        elif current is not None and not current.get("address") and not lawyer:
            current["address"] = _clean(_CONTACT_TAIL.sub("", body)) or None
        elif current is None and not lawyer and len(body) <= 120:
            current = {"name": body, "id_number": None, "address": None}
            parties.append(current)
    return [p for p in parties if p.get("name") and len(p["name"] or "") <= 120]


# ---- the search ----------------------------------------------------------------------------


def _saved(query: str, summaries: Iterable[tuple[str, dict]], exclude: str | None) -> list[dict]:
    out = []
    for case_id, summary in summaries:
        if case_id == exclude or not isinstance(summary, dict):
            continue
        for d in summary.get("defendants") or []:
            if isinstance(d, dict) and name_matches(query, d.get("name") or ""):
                out.append({
                    "name": _clean(d.get("name") or ""), "id_number": id_digits(d.get("id_number")),
                    "address": _clean(d.get("address") or "") or None,
                    "source": {"kind": "client", "case_id": case_id,
                               "title": summary.get("worker_name") or summary.get("case_name") or case_id,
                               "date": summary.get("last_modified") or ""},
                })
    return out


def _documents(query: str) -> list[dict]:
    words = [w for w in query.replace('"', " ").replace("״", " ").split() if len(w) >= 3]
    if not words:
        return []
    match = " ".join('"' + w + '"' for w in words)
    out = []
    try:
        with closing(library.connect()) as conn:
            rows = conn.execute(
                "SELECT d.path, d.name, d.folder, d.modified, substr(f.body, 1, ?) AS head "
                "FROM documents_fts f JOIN documents d ON d.id = f.rowid "
                "WHERE documents_fts MATCH ? AND d.has_text = 1 ORDER BY d.modified DESC LIMIT ?",
                (HEAD_CHARS, match, MAX_DOCUMENTS)).fetchall()
    except Exception:  # no library yet, or an index from another SQLite: no documents
        return []
    for r in rows:
        head = r["head"] or ""
        if not is_claim(head):
            continue
        for p in claim_defendants(head):
            if name_matches(query, p["name"] or ""):
                out.append({**p, "source": {"kind": "claim", "path": r["path"], "title": r["name"],
                                            "folder": r["folder"], "date": r["modified"] or ""}})
    return out


def _most_common(values: list[tuple[str, str]]) -> tuple[str | None, list[str]]:
    """(the value found most often, newest first on a tie; the other values) from (value, date)."""
    counts: Counter[str] = Counter()
    newest: dict[str, str] = {}
    shown: dict[str, str] = {}
    for value, date in values:
        if not value:
            continue
        key = re.sub(r"[\s\"'׳״.,\-]", "", value.casefold())
        counts[key] += 1
        if date >= newest.get(key, ""):
            newest[key] = date
            shown[key] = value
    if not counts:
        return None, []
    order = sorted(counts, key=lambda k: (counts[k], newest[k]), reverse=True)
    return shown[order[0]], [shown[k] for k in order[1:]]


def suggest(query: str, summaries: Iterable[tuple[str, dict]], exclude: str | None = None) -> list[dict]:
    """Defendants matching the typed name, best first.

    Each: {name, id_number, address, other_names, other_addresses, count, sources[]}. Records
    with the same id number are one defendant; a record without an id joins the defendant whose
    name is the same, when there is exactly one such. More than one suggestion = the details
    differ between the sources, and the user chooses.
    """
    query = (query or "").strip()
    if len(re.sub(r"\W", "", query)) < MIN_QUERY:
        return []
    found = _saved(query, summaries, exclude) + _documents(query)
    groups: dict[str, list[dict]] = {}
    by_name: dict[str, set[str]] = {}
    for rec in found:
        if rec["id_number"]:
            key = "id:" + rec["id_number"].lstrip("0")
            groups.setdefault(key, []).append(rec)
            by_name.setdefault(name_key(rec["name"]), set()).add(key)
    for rec in found:
        if rec["id_number"]:
            continue
        ids = by_name.get(name_key(rec["name"]), set())
        key = next(iter(ids)) if len(ids) == 1 else "name:" + name_key(rec["name"])
        groups.setdefault(key, []).append(rec)

    out = []
    for recs in groups.values():
        recs.sort(key=lambda r: r["source"]["date"], reverse=True)
        name, other_names = _most_common([(r["name"], r["source"]["date"]) for r in recs])
        address, other_addresses = _most_common([(r["address"] or "", r["source"]["date"]) for r in recs])
        id_number = next((r["id_number"] for r in recs if r["id_number"]), None)
        sources, seen = [], set()
        for r in recs:
            s = r["source"]
            key = s.get("case_id") or s.get("path")
            if key in seen:
                continue
            seen.add(key)
            sources.append(s)
        out.append({
            "name": name, "id_number": id_number, "address": address,
            "other_names": other_names[:3], "other_addresses": other_addresses[:3],
            "count": len(sources),
            "clients": sum(1 for s in sources if s["kind"] == "client"),
            "claims": sum(1 for s in sources if s["kind"] == "claim"),
            "last_date": recs[0]["source"]["date"],
            "sources": sources[:MAX_SOURCES],
        })
    # With an id first, then the most sources, then the newest.
    out.sort(key=lambda g: (g["id_number"] is not None, g["count"], g["last_date"]), reverse=True)
    return out[:MAX_SUGGESTIONS]
