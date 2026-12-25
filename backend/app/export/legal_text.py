"""Reader of the single legal-text file, docs/legal/LEGAL_TEXT.md (user, 22.12.2026).

All the legal text the program shows is written there and only there: the results' "?", the
guide's normative source, the claim's normative framework and the Excel notes. The screens read
the same file (frontend/src/legal/legalText.ts). The code decides which paragraph appears and
fills its values; the calculation never reads this file. Format: docs/skills/legal-sources/SKILL.md.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

if getattr(sys, "frozen", False):
    _ROOT = Path(__file__).resolve().parents[2]  # the packaged program keeps docs/ beside app/
else:
    _ROOT = Path(__file__).resolve().parents[3]
LEGAL_TEXT_PATH = _ROOT / "docs" / "legal" / "LEGAL_TEXT.md"

_HEADING = re.compile(r"^(#{1,2}) ([^:]+?)(?:: (.+))?$")
_ITEM = re.compile(r"^- \[([\w.-]+)\] (.+)$")
_NAME = re.compile(r"\{((?:law|order|claim_order|case)\.\w+)\}")  # a name listed in the file
_VALUE = re.compile(r"\{(\w+)\}")  # a value of the case, filled by the code


@dataclass
class LegalText:
    names: dict[str, str] = field(default_factory=dict)
    # topic -> {"title", "general": [rule], "byIndustry": {industry: [rule]}}; rule = key, rule, source
    topics: dict[str, dict] = field(default_factory=dict)
    claim: dict[str, str] = field(default_factory=dict)
    notes: dict[str, str] = field(default_factory=dict)
    # "topic.key" -> {"rule", "source"}: the one-line notes of the Excel sheets (user, 25.12.2026)
    excel: dict[str, dict] = field(default_factory=dict)
    next_review: date | None = None  # the half-yearly full review against Nevo (1.1 / 1.7)


def _put(target: dict, key: str, value, line: int) -> None:
    if key in target:
        raise ValueError(f"LEGAL_TEXT.md:{line}: {key} appears twice")
    target[key] = value


def parse(text: str) -> LegalText:
    out = LegalText()
    names, topic, topic_id, kind, rules = False, None, "", None, None

    def resolve(t: str, line: int) -> str:
        def name(m: re.Match) -> str:
            if m.group(1) not in out.names:
                raise ValueError(f"LEGAL_TEXT.md:{line}: unknown name {m.group(1)}")
            return out.names[m.group(1)]
        return _NAME.sub(name, t)

    for i, raw in enumerate(text.splitlines(), 1):
        ln = raw.rstrip()
        if not ln or ln.startswith(">"):
            continue
        if ln.startswith("#"):
            h = _HEADING.match(ln)
            if not h:
                raise ValueError(f"LEGAL_TEXT.md:{i}: unknown heading")
            level, word, rest = h.groups()
            ident, _, title = (rest or "").partition(" | ")
            if level == "#":
                names, topic, kind = word == "שמות", None, None
                if word == "נושא":
                    topic = {"title": title, "general": [], "byIndustry": {}}
                    _put(out.topics, ident, topic, i)
                    topic_id = ident
                elif word == "הבדיקה המלאה הבאה":
                    out.next_review = datetime.strptime(rest or "", "%d.%m.%Y").date()
                elif not names:
                    raise ValueError(f"LEGAL_TEXT.md:{i}: unknown heading {word}")
                continue
            if topic is None or word not in ("כללים", "פסיקה", "כתב התביעה", "הערות לאקסל", "הערות פנימיות"):
                raise ValueError(f"LEGAL_TEXT.md:{i}: unknown heading {word}")
            kind = word
            if kind == "הערות לאקסל":
                rules = []
            if kind == "כללים":
                rules = topic["general"]
                if ident != "כללי":
                    rules = []
                    _put(topic["byIndustry"], ident, rules, i)
            continue
        if kind == "פסיקה":
            continue  # shown in the guide only (legalText.ts)
        if kind in ("כללים", "הערות לאקסל") and ln.startswith("  מקור: "):
            rules[-1]["source"] = resolve(ln.removeprefix("  מקור: "), i)
            continue
        m = _ITEM.match(ln)
        if not m:
            raise ValueError(f"LEGAL_TEXT.md:{i}: unexpected line")
        key, value = m.groups()
        if names:
            _put(out.names, key, value, i)
        elif kind == "כללים":
            if any(r["key"] == key for r in rules):
                raise ValueError(f"LEGAL_TEXT.md:{i}: {key} appears twice")
            rules.append({"key": key, "rule": value})
        elif kind == "הערות לאקסל":
            rules.append({"key": key, "rule": value})
            _put(out.excel, f"{topic_id}.{key}", rules[-1], i)
        elif kind == "כתב התביעה":
            _put(out.claim, key, resolve(value, i), i)
        elif kind == "הערות פנימיות":
            _put(out.notes, key, resolve(value, i), i)
        else:
            raise ValueError(f"LEGAL_TEXT.md:{i}: unexpected line")
    for key, x in out.excel.items():
        if not x.get("source"):
            raise ValueError(f"LEGAL_TEXT.md: {key} has no source")
    for tid, t in out.topics.items():
        for r in [*t["general"], *(r for rs in t["byIndustry"].values() for r in rs)]:
            if not r.get("source"):
                raise ValueError(f"LEGAL_TEXT.md: {tid}/{r['key']} has no source")
    return out


@lru_cache(maxsize=1)
def legal_text() -> LegalText:
    return parse(LEGAL_TEXT_PATH.read_text(encoding="utf-8"))


def name(key: str) -> str:
    """The full name of a law, order or ruling."""
    return legal_text().names[key]


def claim_text(key: str, **values: str) -> str:
    """A paragraph (or a part of one) of the claim's normative framework, its values filled in.
    A value the paragraph does not have, or a missing one, is an error: never a silent gap."""
    text = legal_text().claim[key]
    if set(_VALUE.findall(text)) != set(values):
        raise ValueError(f"LEGAL_TEXT.md {key}: values {sorted(values)} do not fit the text")
    return _VALUE.sub(lambda m: values[m.group(1)], text)


def has_claim_text(key: str) -> bool:
    return key in legal_text().claim
