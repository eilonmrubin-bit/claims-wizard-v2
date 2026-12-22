"""No backend file grows past 600 lines (user, 21.12.2026; claims-wizard-spec/SKILL.md §בקאנד).

LEGACY holds the files that were longer when the rule was made, each with its ceiling. The list
only shrinks: never add a file and never raise a ceiling; split the file instead.
"""

from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
LIMIT = 600
# A shortened file must have its ceiling lowered once it is this far below it
SLACK = 100

# The user decided not to split the pipeline (9.12.2026)
EXEMPT = {"app/pipeline.py"}

LEGACY = {
    "app/export/claim_docx.py": 4500,
    "app/export/claim_docx_periods.py": 1100,
    "app/export/claim_periods.py": 750,
    "app/export/layout.py": 850,
    "app/export/rights.py": 1000,
    "app/hub/library.py": 800,
    "app/main.py": 2300,
    "app/modules/pattern_translator.py": 1000,
    "app/modules/salary_conversion.py": 700,
    "app/modules/severance.py": 750,
    "app/modules/vacation.py": 900,
    "app/ssot.py": 1650,
    "app/utils/snapshots.py": 650,
    "app/utils/static_data.py": 750,
    "launcher.py": 700,
}


def _line_counts() -> dict[str, int]:
    files = [BACKEND / "launcher.py", *(BACKEND / "app").rglob("*.py"), *(BACKEND / "scripts").rglob("*.py")]
    return {
        p.relative_to(BACKEND).as_posix(): len(p.read_text(encoding="utf-8").splitlines())
        for p in files
    }


COUNTS = _line_counts()


def test_no_file_is_too_long():
    too_long = {
        name: f"{n} lines, limit {LEGACY.get(name, LIMIT)}"
        for name, n in COUNTS.items()
        if name not in EXEMPT and n > LEGACY.get(name, LIMIT)
    }
    assert too_long == {}, "split the file instead of raising its limit"


def test_the_legacy_list_only_shrinks():
    stale = {
        name: f"{COUNTS.get(name, 'file is gone')}, listed {ceiling}"
        for name, ceiling in LEGACY.items()
        if COUNTS.get(name, 0) <= LIMIT or COUNTS[name] <= ceiling - SLACK
    }
    assert stale == {}, "lower the ceiling to the new length, or remove a file that is within the limit"
