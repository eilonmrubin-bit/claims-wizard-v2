"""Case versions, sharing, importing and duplicate merging (claims-wizard-spec "קובץ תיק")."""

import json

import pytest
from fastapi.testclient import TestClient

from app import __version__, case_transfer, cases
from app.calc_fingerprint import calc_fingerprint
from app.main import app


@pytest.fixture(autouse=True)
def cases_dir(tmp_path, monkeypatch):
    folder = tmp_path / "cases"
    monkeypatch.setattr(cases, "CASES_DIR", folder)
    case_transfer._staged.clear()
    return folder


def _input(name="תיק בדיקה", first="ישראל", defendant="חברה בע\"מ"):
    return {
        "case_metadata": {"case_name": name, "notes": ""},
        "personal_details": {"first_name": first, "last_name": "ישראלי", "birth_year": 1980},
        "defendant_details": {"name": defendant},
        "employment_periods": [{"id": "p1", "start": "2020-01-01", "end": "2022-12-31"}],
    }


def _write_raw(folder, case_id, data):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{case_id}.case").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _shared(case_id, input_data, version=__version__):
    return json.dumps({"version": version, "case_id": case_id, "input": input_data}, ensure_ascii=False)


# --- versions ---------------------------------------------------------------


def test_parse_version():
    assert cases.parse_version("0.9.0") == (0, 9, 0)
    assert cases.parse_version("v0.10.2") == (0, 10, 2)
    assert cases.parse_version("1.0") == (1, 0, 0)
    assert cases.parse_version("0.10.0") > cases.parse_version("0.9.9")


def test_save_stamps_program_version(cases_dir):
    cases.save_case("a1", _input())
    data = json.loads((cases_dir / "a1.case").read_text(encoding="utf-8"))
    assert data["version"] == __version__


def test_legacy_file_opens_and_recalculates(cases_dir):
    """Files saved before versions were unified carry "1.0": they open, results are recomputed."""
    inp = _input()
    _write_raw(cases_dir, "old", {
        "version": "1.0", "input": inp,
        "cache": {"input_hash": cases.compute_input_hash(inp), "ssot": {"x": 1}},
    })
    result = cases.load_case("old")
    assert result.success
    assert result.version_warning is None
    assert result.needs_recalculation and result.cache is None
    assert result.version_changed


def test_same_version_uses_cache(cases_dir):
    inp = _input()
    cases.save_case("a1", inp, cache={"ssot": {"x": 1}})
    result = cases.load_case("a1")
    assert result.success and not result.needs_recalculation and result.cache
    assert not result.version_changed


# --- calculation fingerprint: results survive updates that don't change the calculation ----


def test_save_stamps_calc_fingerprint(cases_dir):
    inp = _input()
    cases.save_case("a1", inp, cache={"ssot": {"x": 1}})
    data = json.loads((cases_dir / "a1.case").read_text(encoding="utf-8"))
    assert data["cache"]["calc_fingerprint"] == calc_fingerprint()
    # Stale results (marker only) carry no fingerprint
    cases.save_case("a2", inp, cache={"input_hash": cases.STALE_HASH})
    data = json.loads((cases_dir / "a2.case").read_text(encoding="utf-8"))
    assert "calc_fingerprint" not in data["cache"]


def test_other_version_same_calculation_uses_cache(cases_dir):
    """Results saved by another program version with the same calculation open as they are."""
    inp = _input()
    _write_raw(cases_dir, "a1", {
        "version": "0.1.0", "input": inp,
        "cache": {"input_hash": cases.compute_input_hash(inp), "calc_fingerprint": calc_fingerprint(), "ssot": {"x": 1}},
    })
    result = cases.load_case("a1")
    assert result.success and not result.needs_recalculation and result.cache
    assert not result.version_changed and not result.results_outdated


def test_changed_calculation_recalculates(cases_dir):
    """Same program version, but the results came from another calculation: recalculated."""
    inp = _input()
    _write_raw(cases_dir, "a1", {
        "version": __version__, "input": inp,
        "cache": {"input_hash": cases.compute_input_hash(inp), "calc_fingerprint": "0" * 64, "ssot": {"x": 1}},
    })
    result = cases.load_case("a1")
    assert result.success and result.needs_recalculation and result.cache is None
    assert result.version_changed


def test_no_fingerprint_falls_back_to_version(cases_dir, monkeypatch):
    """A build without a fingerprint (or a file without one) goes by the program version."""
    inp = _input()
    _write_raw(cases_dir, "a1", {
        "version": "0.1.0", "input": inp,
        "cache": {"input_hash": cases.compute_input_hash(inp), "calc_fingerprint": calc_fingerprint(), "ssot": {"x": 1}},
    })
    monkeypatch.setattr(cases, "calc_fingerprint", lambda: None)
    result = cases.load_case("a1")
    assert result.needs_recalculation and result.version_changed


def test_calc_fingerprint_covers_calculation_only():
    """Calculation code, static data and the request builder count; case files and exports don't."""
    from app import calc_fingerprint as cf
    names = {p.relative_to(cf._REPO).as_posix() for p in cf._calc_files()}
    assert "backend/app/pipeline.py" in names
    assert "backend/app/modules/overtime/stage8_pricing.py" in names
    assert "backend/data/minimum_wage.csv" in names
    assert "backend/settings.json" in names
    assert "frontend/src/app/calcRequest.ts" in names
    assert "backend/app/cases.py" not in names
    assert "backend/app/__init__.py" not in names
    assert not any(n.startswith("backend/app/export/") for n in names)
    assert calc_fingerprint() and len(calc_fingerprint()) == 64


def test_results_outdated_after_edit(cases_dir):
    """A case edited after its calculation opens without results, and says so (results_outdated)."""
    inp = _input()
    _write_raw(cases_dir, "a1", {
        "version": __version__, "input": {**inp, "case_metadata": {"case_name": "אחר", "notes": ""}},
        "cache": {"input_hash": cases.compute_input_hash(inp), "ssot": {"x": 1}},
    })
    result = cases.load_case("a1")
    assert result.success and result.cache is None and result.results_outdated
    cases.save_case("a2", inp)
    assert not cases.load_case("a2").results_outdated  # never calculated: nothing to report


def test_newer_version_is_refused(cases_dir):
    _write_raw(cases_dir, "new", {"version": "99.0.0", "input": _input()})
    result = cases.load_case("new")
    assert not result.success
    assert "יש לעדכן את התוכנה" in result.error


def test_list_shows_worker_and_defendant(cases_dir):
    cases.save_case("a1", _input())
    [item] = cases.list_cases()
    assert item.worker_name == "ישראל ישראלי"
    assert item.defendant_name == "חברה בע\"מ"


# --- sharing ----------------------------------------------------------------


def test_share_file_name_is_readable_and_safe():
    assert case_transfer.share_file_stem(_input(name='כהן נ\' "אלפא" / בע"מ')) == "כהן נ' אלפא בעמ"
    assert case_transfer.share_file_stem(_input(name="")) == "ישראל ישראלי נגד חברה בעמ"
    assert case_transfer.share_file_stem({}) == "לקוח"


def test_export_then_import_on_another_computer(cases_dir, tmp_path, monkeypatch):
    cases.save_case("a1", _input())
    exported = case_transfer.export_case("a1", tmp_path / "desktop")
    assert exported.name == "תיק בדיקה.ashaf"
    again = case_transfer.export_case("a1", tmp_path / "desktop")
    assert again.name == "תיק בדיקה (2).ashaf"

    other = tmp_path / "other-computer"
    monkeypatch.setattr(cases, "CASES_DIR", other)
    result = case_transfer.import_case(exported.read_text(encoding="utf-8"))
    assert result.status == "imported" and result.case_id == "a1"
    loaded = cases.load_case("a1")
    assert loaded.success and loaded.input == _input()
    assert "case_id" not in json.loads((other / "a1.case").read_text(encoding="utf-8"))


def test_import_identical_case_opens_existing(cases_dir):
    cases.save_case("mine", _input())
    result = case_transfer.import_case(_shared("someone-else", _input()))
    assert result.status == "exists" and result.case_id == "mine"
    assert sorted(p.stem for p in cases_dir.glob("*.case")) == ["mine"]


def test_import_changed_case_asks_then_replaces_or_copies(cases_dir):
    cases.save_case("a1", _input())
    changed = _shared("a1", _input(first="משה"))

    assert case_transfer.import_case(changed).status == "conflict"
    assert cases.load_case("a1").input["personal_details"]["first_name"] == "ישראל"

    copied = case_transfer.import_case(changed, mode="copy")
    assert copied.status == "copied" and copied.case_id != "a1"
    assert copied.case_name == "תיק בדיקה (עותק)"
    assert cases.load_case("a1").input["personal_details"]["first_name"] == "ישראל"

    replaced = case_transfer.import_case(_shared("a1", _input(first="דוד")), mode="replace")
    assert replaced.status == "replaced"
    assert cases.load_case("a1").input["personal_details"]["first_name"] == "דוד"


def test_import_rejects_bad_and_newer_files(cases_dir):
    assert case_transfer.import_case("not json").status == "invalid"
    assert case_transfer.import_case(json.dumps({"version": "0.9.0"})).status == "invalid"
    too_new = case_transfer.import_case(_shared("x", _input(), version="99.0.0"))
    assert too_new.status == "too_new" and "יש לעדכן את התוכנה" in too_new.message
    assert not cases_dir.exists() or not list(cases_dir.glob("*.case"))


def test_import_without_valid_id_gets_new_id(cases_dir):
    result = case_transfer.import_case(_shared("../escape", _input()))
    assert result.status == "imported" and result.case_id != "../escape"
    assert (cases_dir / f"{result.case_id}.case").exists()


# --- duplicates -------------------------------------------------------------


def test_merge_duplicates_keeps_newest_and_moves_others(cases_dir):
    inp = _input()
    _write_raw(cases_dir, "old", {"version": "0.9.0", "last_modified_at": "2026-01-01T10:00:00", "input": inp})
    _write_raw(cases_dir, "new", {"version": "0.9.0", "last_modified_at": "2026-02-01T10:00:00", "input": inp})
    _write_raw(cases_dir, "other", {"version": "0.9.0", "last_modified_at": "2026-03-01T10:00:00", "input": _input(first="משה")})

    assert case_transfer.merge_duplicates() == 1
    assert sorted(p.stem for p in cases_dir.glob("*.case")) == ["new", "other"]
    moved = cases_dir / case_transfer.DUPLICATES_DIRNAME / "old.case"
    assert moved.exists()  # moved, never deleted
    assert case_transfer.merge_duplicates() == 0


def test_save_times_do_not_make_cases_different(cases_dir):
    inp = _input()
    _write_raw(cases_dir, "a", {"version": "0.9.0", "last_modified_at": "2026-01-01T10:00:00", "created_at": "x", "input": inp})
    _write_raw(cases_dir, "b", {"version": "1.0", "last_modified_at": "2026-01-02T10:00:00", "created_at": "y", "input": inp})
    assert case_transfer.merge_duplicates() == 1


# --- API ----------------------------------------------------------------------


def test_api_share_and_import(cases_dir, tmp_path, monkeypatch):
    from app import winpaths
    monkeypatch.setattr(winpaths, "desktop_dir", lambda: tmp_path / "desktop")
    client = TestClient(app)
    cases.save_case("a1", _input())

    shared = client.post("/cases/a1/share").json()
    assert shared["success"] and shared["file_name"] == "תיק בדיקה.ashaf"
    assert client.post("/cases/missing/share").status_code == 404

    content = (tmp_path / "desktop" / "תיק בדיקה.ashaf").read_text(encoding="utf-8")
    assert client.post("/cases/import", json={"content": content}).json()["status"] == "exists"

    token = client.post("/cases/stage-import", json={"content": _shared("a1", _input(first="משה"))}).json()["token"]
    first = client.post("/cases/import", json={"token": token}).json()
    assert first["status"] == "conflict"
    second = client.post("/cases/import", json={"token": token, "mode": "copy"}).json()
    assert second["status"] == "copied"
    assert client.post("/cases/import", json={"token": token}).json()["status"] == "invalid"


def test_health_reports_version():
    assert TestClient(app).get("/health").json() == {"status": "ok", "version": __version__}


def test_file_opened_while_window_open_is_handed_to_it_once():
    """Second launch on a case file: the open window gets the token once (single window)."""
    client = TestClient(app)
    case_transfer.take_pending_open()
    plain = client.post("/cases/stage-import", json={"content": "{}"}).json()["token"]
    assert client.get("/cases/pending-open").json() == {"tokens": []}
    token = client.post("/cases/stage-import", json={"content": "{}", "open_in_window": True}).json()["token"]
    assert token != plain
    assert client.get("/cases/pending-open").json() == {"tokens": [token]}
    assert client.get("/cases/pending-open").json() == {"tokens": []}
    assert case_transfer.staged_content(token) == "{}"
