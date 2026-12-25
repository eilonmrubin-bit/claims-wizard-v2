"""The legal sources of an Excel sheet, short (user, 25.12.2026; legal-sources/SKILL.md §ההערות באקסל).

The sheet is served to the court, so it carries no load: a rule written in a statute or an order gets its
section only, a ruling that changes the calculation gets its gist in less than a line, and only what the
sheet's own figures used is cited. All the texts are in docs/legal/LEGAL_TEXT.md.
"""

from __future__ import annotations

import re

from .legal_text import legal_text

# "ע"ע (ארצי) 300175/97 ...": a ruling, as opposed to a statute, regulations or an order
_RULING = re.compile(r'^\S*"\S+ (?:\([^)]*\) )?(?:\d|[א-ת]{1,3}/\d)')  # also the old numbers: לט/24-3
_SECTION = re.compile(r"^(?:סעיף|סעיפים) (.+?) ל((?:חוק|צו|תקנות|הסכם).+)$")
_REGULATION = re.compile(r"^(?:תקנה|תקנות) (\d.*?) ל(תקנות.+)$")


def is_ruling(part: str) -> bool:
    return bool(_RULING.match(part))


def short_source(text: str) -> str:
    """A source without its Yalkut HaPirsumim number, amendment and start date, as in the claim."""
    text = re.sub(r",? ?י\"פ \d+(?:, עמ' \d+)?", "", text)
    text = re.sub(r", בתוקף מ-[\d.]+| \(תיקון מס' [^)]*\)| \(\)", "", text)
    return text


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} ו-{items[-1]}"


def _sections(found: list[str]) -> list[str]:
    """Single sections in their order; a sub-section is dropped when its whole section is cited."""
    atoms = list(dict.fromkeys(a for s in found for a in re.split(r", | ו-(?=\d)", s)))
    atoms = [a for a in atoms if not any(a != b and a.startswith(f"{b}(") for b in atoms)]
    return sorted(atoms, key=lambda a: int(m.group()) if (m := re.match(r"\d+", a)) else 0)


def join_sources(sources: list[str]) -> str:
    """The statutes and orders of these sources; sections of one statute are listed together."""
    laws: dict[tuple[str, str], list[str]] = {}
    for source in sources:
        for part in short_source(source).split("; "):
            if is_ruling(part):
                continue
            for word, pattern in (("סעיף", _SECTION), ("תקנה", _REGULATION)):
                if m := pattern.match(part):
                    laws.setdefault((word, m.group(2)), []).append(m.group(1))
                    break
            else:
                laws.setdefault(("", part), [])
    out: dict[str, list[str]] = {}
    for (word, law), found in laws.items():  # by the order in which each law first appears
        cited = out.setdefault(law, [])
        if word:
            secs = _sections(found)
            many = len(secs) > 1 or "–" in secs[0]
            cited.append(f"{ {'סעיף': 'סעיפים', 'תקנה': 'תקנות'}[word] if many else word} {_join(secs)}")
    texts = []
    for law, cited in out.items():
        if ("", law) in laws:  # cited as a whole, and perhaps by a section too
            texts.append(f"{law}, לרבות {_join(cited)}" if cited else law)
        else:
            texts.append(f"{_join(cited)} ל{law}")
    return "; ".join(texts)


def topic_rules(topic: str, industry: str | None) -> list[dict]:
    """The rules of a topic for an industry: an industry rule replaces the general one of the same key."""
    t = legal_text().topics.get(topic)
    if not t:
        return []
    extra = t["byIndustry"].get(industry or "general") or []
    keys = {x["key"] for x in extra}
    return [x for x in t["general"] if x["key"] not in keys] + extra


def source_line(rules: list[dict]) -> str | None:
    text = join_sources([x["source"] for x in rules])
    return f"מקור: {text}." if text else None


def excel_note(topic: str, key: str, **values: str) -> str:
    """'<gist> (ראו <ruling>, <paragraph>).': a one-line note of docs/legal/LEGAL_TEXT.md ("הערות לאקסל").
    values: the case's own figures in it, such as {date}."""
    x = legal_text().excel[f"{topic}.{key}"]
    return f"{x['rule'].rstrip('.').format(**values)} (ראו {short_source(x['source'])})."


def ruling_notes(topic: str, rules: list[dict]) -> list[str]:
    """A note for every rule that rests on a ruling: its gist, else the rule itself."""
    out = []
    for x in rules:
        rulings = [p for p in x["source"].split("; ") if is_ruling(p)]
        if not rulings:
            continue
        out.append(excel_note(topic, x["key"]) if f"{topic}.{x['key']}" in legal_text().excel
                   else f"{x['rule'].rstrip('.')} ({rulings[0]}).")
    return out


def legal_rule(topic: str, key: str) -> str | None:
    """'<rule> (<source>).' of one general rule in docs/legal/LEGAL_TEXT.md."""
    for x in (legal_text().topics.get(topic) or {}).get("general") or []:
        if x["key"] == key:
            return f"{x['rule'].rstrip('.')} ({short_source(x['source'])})."
    return None


def rule_source(topic: str, key: str, industry: str | None) -> str:
    """The short source of one rule, for a note that states it in the case's own words."""
    return join_sources([x["source"] for x in topic_rules(topic, industry) if x["key"] == key])
