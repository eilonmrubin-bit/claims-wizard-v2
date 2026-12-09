"""Case file size and the case index (claims-wizard-spec "קובץ תיק", ssot "מבנה הקובץ .case").

The cache is an optimisation that may be dropped at any time: results of an earlier input
are not written again, shared files carry no results, and listing cases reads only files
that changed since the last listing.
"""

import json

import pytest

from app import case_transfer, cases


@pytest.fixture(autouse=True)
def cases_dir(tmp_path, monkeypatch):
    folder = tmp_path / "cases"
    monkeypatch.setattr(cases, "CASES_DIR", folder)
    return folder


def _input(name="תיק", first="ישראל"):
    return {
        "case_metadata": {"case_name": name},
        "personal_details": {"first_name": first, "last_name": "ישראלי"},
        "defendant_details": {"name": "חברה"},
    }


def _read(folder, case_id):
    return json.loads((folder / f"{case_id}.case").read_text(encoding="utf-8"))


def test_fresh_results_are_stored_in_full(cases_dir):
    cases.save_case("a", _input(), {"input_hash": "", "computed_at": "t", "ssot": {"x": 1}})
    cache = _read(cases_dir, "a")["cache"]
    assert cache["ssot"] == {"x": 1}
    assert cache["input_hash"] == cases.compute_input_hash(_input())
    loaded = cases.load_case("a")
    assert loaded.cache["ssot"] == {"x": 1} and not loaded.needs_recalculation


@pytest.mark.parametrize("cache", [
    {"input_hash": "stale", "computed_at": "t", "ssot": {"x": 1}},   # older app sending stale results
    {"input_hash": "stale", "computed_at": "t", "ssot": None},       # the app now
])
def test_outdated_results_are_not_written_but_still_reported(cases_dir, cache):
    cases.save_case("a", _input(), cache)
    stored = _read(cases_dir, "a")["cache"]
    assert "ssot" not in stored and stored["input_hash"] == "stale"
    loaded = cases.load_case("a")
    assert loaded.cache is None and loaded.needs_recalculation and loaded.results_outdated
    assert cases.list_cases()[0].has_results is False


def test_file_is_compact(cases_dir):
    cases.save_case("a", _input(), {"input_hash": "", "computed_at": "t", "ssot": {"x": [1, 2]}})
    text = (cases_dir / "a.case").read_text(encoding="utf-8")
    assert "\n" not in text and ": " not in text


def test_listing_reads_only_changed_files(cases_dir, monkeypatch):
    cases.save_case("a", _input("א"))
    cases.save_case("b", _input("ב"))
    reads = []
    real = cases._read_summary
    monkeypatch.setattr(cases, "_read_summary", lambda f: reads.append(f.stem) or real(f))

    assert {c.case_name for c in cases.list_cases()} == {"א", "ב"}
    assert reads == []                              # both known from saving

    (cases_dir / "b.case").write_text(           # changed outside the program
        json.dumps({"version": "0.14.0", "input": _input("ב2")}, ensure_ascii=False), encoding="utf-8")
    assert {c.case_name for c in cases.list_cases()} == {"א", "ב2"}
    assert reads == ["b"]

    (cases_dir / "a.case").unlink()
    assert [c.case_name for c in cases.list_cases()] == ["ב2"]


def test_broken_or_missing_index_is_rebuilt(cases_dir):
    cases.save_case("a", _input("א"))
    (cases_dir / cases.INDEX_FILENAME).write_text("not json", encoding="utf-8")
    assert [c.case_name for c in cases.list_cases()] == ["א"]
    (cases_dir / cases.INDEX_FILENAME).unlink()
    assert [c.case_name for c in cases.list_cases()] == ["א"]
    assert json.loads((cases_dir / cases.INDEX_FILENAME).read_text(encoding="utf-8"))["cases"]["a"]


def test_save_keeps_created_at(cases_dir):
    cases.save_case("a", _input())
    first = _read(cases_dir, "a")["created_at"]
    cases.save_case("a", _input("שונה"))
    assert _read(cases_dir, "a")["created_at"] == first


def test_shared_file_has_no_results(cases_dir, tmp_path):
    cases.save_case("a", _input(), {"input_hash": "", "computed_at": "t", "ssot": {"x": 1}})
    path = case_transfer.export_case("a", tmp_path / "out")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["cache"] == {"input_hash": "stale", "computed_at": "t"}
    assert data["input"] == _input() and data["case_id"] == "a"
    # the receiver's program sees results to recalculate
    path.rename(path.with_suffix(".ashaf"))
    (cases_dir / "a.case").unlink()
    assert case_transfer.import_case(path.with_suffix(".ashaf").read_text(encoding="utf-8")).status == "imported"
    assert cases.load_case("a").results_outdated


def test_shared_file_without_results_has_no_cache(cases_dir, tmp_path):
    cases.save_case("a", _input())
    data = json.loads(case_transfer.export_case("a", tmp_path / "out").read_text(encoding="utf-8"))
    assert "cache" not in data
