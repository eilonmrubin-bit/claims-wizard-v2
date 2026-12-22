"""One version number everywhere, and one notes file for the next release.

Rules: docs/skills/releases/SKILL.md, sections 3 and 4.
"""
import json
import re
import tomllib
from pathlib import Path

from app import __version__
from app.cases import parse_version

ROOT = Path(__file__).resolve().parents[2]
NOTES = [p.stem for p in (ROOT / "docs" / "releases").glob("v*.md")]


def test_same_version_in_every_file():
    pyproject = tomllib.loads((ROOT / "backend" / "pyproject.toml").read_text(encoding="utf-8"))
    package = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((ROOT / "frontend" / "package-lock.json").read_text(encoding="utf-8"))
    project = pyproject.get("project") or pyproject["tool"]["poetry"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", __version__)
    assert {project["version"], package["version"], lock["version"], lock["packages"][""]["version"]} == {__version__}


def test_release_notes_names():
    assert [n for n in NOTES if not re.fullmatch(r"v\d+\.\d+\.\d+", n)] == []
    assert f"v{__version__}" in NOTES


def test_at_most_one_notes_file_for_the_next_release():
    upcoming = [n for n in NOTES if parse_version(n) > parse_version(__version__)]
    assert len(upcoming) <= 1, upcoming
