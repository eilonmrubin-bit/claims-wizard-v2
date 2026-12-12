"""Loading a case returns the time it was last saved (shown in the status bar)."""

from app import cases


def test_load_returns_last_saved_time(tmp_path, monkeypatch):
    monkeypatch.setattr(cases, "CASES_DIR", tmp_path)
    saved = cases.save_case("case-a", {"case_metadata": {"case_name": "א"}})
    assert saved.success
    loaded = cases.load_case("case-a")
    assert loaded.success
    assert loaded.last_modified == saved.saved_at

