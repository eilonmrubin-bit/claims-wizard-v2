"""The calculation and the court documents stand alone (user, 21.12.2026: determinism).

The pipeline, the calculation modules and the export (claim, appendix) must not import the
hub (library, search, office settings, היכל המשפט), the intake questionnaire or the office
file sync: none of those may change a number or a sentence of a calculation.
"""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"

GUARDED = [APP / "pipeline.py", *sorted((APP / "ssot").rglob("*.py")), *sorted((APP / "modules").rglob("*.py")),
           *sorted((APP / "ssot_io").rglob("*.py")),
           *sorted((APP / "export").rglob("*.py"))]

FORBIDDEN = ("hub", "questionnaire_import", "questionnaire_inbox", "questionnaire_format",
             "questionnaire_summary", "questionnaire_sync", "questionnaire_waiting", "questionnaire_status",
             "questionnaire_answer",
             "case_sync", "case_versions", "case_folder", "drive_clients", "case_folder_api", "case_transfer", "case_locks",
             "updates", "update_crypto", "backup_removal", "preferences", "api", "main")


def _imported(path: Path) -> list[str]:
    """Every module path the file imports, relative imports resolved against app/."""
    rel = path.relative_to(APP).with_suffix("")
    package = list(rel.parts[:-1])
    out = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[: len(package) - (node.level - 1)] if node.level > 1 else package
                mod = ".".join(["app", *base, *(node.module.split(".") if node.module else [])])
            else:
                mod = node.module or ""
            out.append(mod)
            out += [f"{mod}.{a.name}" for a in node.names]
    return out


def _forbidden(name: str) -> bool:
    parts = name.split(".")
    return len(parts) >= 2 and parts[0] == "app" and parts[1] in FORBIDDEN


# No exceptions. The notice-law amount used to come from this computer's settings at export;
# since 21.12.2026 it is saved in the client (seeded from the settings when the client is created).
KNOWN: set[tuple[str, str]] = set()


def test_calculation_and_export_do_not_import_office_modules():
    bad = {(p.relative_to(APP).as_posix(), m) for p in GUARDED for m in _imported(p) if _forbidden(m)}
    assert bad - KNOWN == set()


def test_the_guard_sees_relative_imports():
    assert _forbidden("app.hub.library")
    assert not _forbidden("app.modules.limitation")
