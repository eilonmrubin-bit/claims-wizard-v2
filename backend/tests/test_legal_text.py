"""The single legal-text file, docs/legal/LEGAL_TEXT.md (user, 22.12.2026; legal-sources/SKILL.md)."""

import ast
import json
import re
from pathlib import Path

import pytest

from app.export.legal_text import claim_text, legal_text, parse

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "backend" / "app"
INDUSTRIES = set(json.loads((ROOT / "backend" / "settings.json").read_text(encoding="utf-8"))
                 ["severance_config"]["industries"])


def _keys_in_code(file: str) -> tuple[set[str], list[str]]:
    """The whole keys written in the module, and the patterns of the keys it builds (f"holidays.{ind}")."""
    whole, built = set(), []
    for n in ast.walk(ast.parse((APP / "export" / file).read_text(encoding="utf-8"))):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            whole.add(n.value)
        elif isinstance(n, ast.JoinedStr):
            built.append("".join(re.escape(v.value) if isinstance(v, ast.Constant) else r"\w+" for v in n.values))
        elif isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_by_industry":
            first = n.args[0]
            # a loop variable: the rights of the loop are whole constants of the module
            built.append(re.escape(first.value) + r"\.\w+" if isinstance(first, ast.Constant) else "")
    return whole, [b for b in built if b]


def test_every_claim_text_is_used():
    whole, built = _keys_in_code("claim_framework.py")
    built += [rf"{r}\.\w+" for r in ("annual_grant", "meal_money", "family_allowance")]
    unused = [k for k in legal_text().claim if k not in whole and not any(re.fullmatch(b, k) for b in built)]
    assert unused == []


def test_every_excel_note_is_used_and_exists():
    whole, built = _keys_in_code("legal_notes.py")
    unused = [k for k in legal_text().notes if k not in whole and not any(re.fullmatch(b, k) for b in built)]
    assert unused == []
    called = re.findall(r'excel_note\("(\w+)"\)', (APP / "export" / "legal_notes.py").read_text(encoding="utf-8"))
    assert set(called) <= set(legal_text().notes)


def test_every_claim_key_in_code_exists():
    src = (APP / "export" / "claim_framework.py").read_text(encoding="utf-8")
    called = re.findall(r'claim_text\(\s*"([\w.]+)"', src)
    assert called and set(called) <= set(legal_text().claim)
    names = re.findall(r'name\("([\w.]+)"\)', src)
    assert names and set(names) <= set(legal_text().names)


def test_industries_are_real():
    for topic in legal_text().topics.values():
        assert set(topic["byIndustry"]) <= INDUSTRIES
    orders = {k.split(".")[1] for k in legal_text().names if k.startswith("claim_order.")}
    assert orders - {"construction_2025"} == INDUSTRIES - {"general"}


def test_no_yalkut_numbers_in_the_claim_text():
    texts = [*legal_text().claim.values(), *(v for k, v in legal_text().names.items() if k.startswith("claim_order."))]
    assert not [t for t in texts if 'י"פ' in t or "עמ'" in t]


def test_missing_or_extra_value_is_an_error():
    assert "7.1%" in claim_text("pension.construction", rate="7.1%")
    with pytest.raises(ValueError):
        claim_text("pension.construction")
    with pytest.raises(ValueError):
        claim_text("pension.construction", rate="7.1%", other="x")


@pytest.mark.parametrize("text", [
    "# נושא: x | y\n\n## כללים: כללי\n\n- [a] כלל\n",  # a rule with no source
    "# נושא: x | y\n\n## כללים: כללי\n\n- [a] כלל\n  מקור: {law.nope}\n",  # a name that is not listed
    "# נושא: x | y\n\n## כתב התביעה\n\n- [a] טקסט\n- [a] טקסט\n",  # the same key twice
    "# נושא: x | y\n\n## כותרת אחרת\n",
    "# נושא: x | y\n\n## כתב התביעה\n\nשורה בלי מזהה\n",
])
def test_a_broken_file_is_refused(text):
    with pytest.raises(ValueError):
        parse(text)


def test_the_calculation_never_reads_the_legal_text():
    calc = [APP / "pipeline.py", *(APP / "modules").rglob("*.py"), *(APP / "utils").rglob("*.py")]
    assert not [p.name for p in calc if "legal_text" in p.read_text(encoding="utf-8")]


def test_the_file_is_packaged_in_both_builds():
    for build in ("build_exe.bat", ".github/workflows/release.yml"):
        assert r"docs\legal\LEGAL_TEXT.md;docs\legal" in (ROOT / build).read_text(encoding="utf-8")


def test_next_review_is_a_half_year_date_after_the_last_full_report():
    """User 22.12.2026: a full Nevo review every January and July. A saved full report without
    moving the date (or the opposite: a date in the past of it) fails here."""
    due = legal_text().next_review
    assert due is not None and (due.day, due.month) in {(1, 1), (1, 7)}
    reports = sorted(p.name[:7] for p in (ROOT / "docs" / "legal-review" / "reports").glob("????-??-full.md"))
    if reports:
        assert f"{due:%Y-%m}" > reports[-1]
