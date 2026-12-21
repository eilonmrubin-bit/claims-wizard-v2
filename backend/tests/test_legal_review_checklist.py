"""The legal review checklist (docs/legal-review/CHECKLIST.md) must name every legal item.

User rule 21.12.2026: every update session starts with a full Nevo review of all legal points.
The checklist is that review's scope, so a new skill, legal topic, industry, data table or
settings block without a checklist line fails here.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKLIST = (ROOT / "docs" / "legal-review" / "CHECKLIST.md").read_text(encoding="utf-8")
DATA = ROOT / "backend" / "data"


def _named(item: str) -> bool:
    return f"`{item}`" in CHECKLIST


def _missing(items) -> list[str]:
    return sorted(i for i in items if not _named(i))


def test_every_skill_listed():
    skills = [p.name for p in (ROOT / "docs" / "skills").iterdir() if (p / "SKILL.md").exists()]
    assert skills
    assert _missing(skills) == []


def test_every_legal_topic_listed():
    src = (ROOT / "frontend" / "src" / "legal" / "sources.ts").read_text(encoding="utf-8")
    body = src[src.index("const TOPICS = {"):]
    topics = re.findall(r"^  (\w+): \{", body, flags=re.M)
    assert "limitation" in topics and "pension" in topics
    assert _missing(topics) == []


def test_every_industry_and_setting_listed():
    settings = json.loads((ROOT / "backend" / "settings.json").read_text(encoding="utf-8"))
    assert _missing(settings.keys()) == []
    assert _missing(settings["severance_config"]["industries"].keys()) == []


def test_every_data_table_listed():
    tables = []
    for p in DATA.rglob("*.csv"):
        rel = p.relative_to(DATA).as_posix()
        # per-city time tables are listed once, by folder
        tables.append(rel.split("/")[0] + "/" if rel.split("/")[0].endswith("_times") else rel)
    assert tables
    assert _missing(set(tables)) == []
