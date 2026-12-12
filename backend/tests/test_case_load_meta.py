"""Loading a case returns the time it was last saved (shown in the status bar)."""

from app import cases


def test_load_returns_last_saved_time(tmp_path, monkeypatch):
    monkeypatch.setattr(cases, "CASES_DIR", tmp_path)
    saved = cases.save_case("case-a", {"case_metadata": {"case_name": "א"}})
    assert saved.success
    loaded = cases.load_case("case-a")
    assert loaded.success
    assert loaded.last_modified == saved.saved_at


def _write(tmp_path, case_id, version, inp):
    import json
    (tmp_path / f"{case_id}.case").write_text(
        json.dumps({"version": version, "input": inp}), encoding="utf-8")


def test_old_client_keeps_old_holiday_settings(tmp_path, monkeypatch):
    """User decision 12.12.2026: new clients did not work on holidays and work the holiday eve
    as on Friday. A client saved before that keeps the settings it was calculated with."""
    monkeypatch.setattr(cases, "CASES_DIR", tmp_path)
    base = {"case_metadata": {"case_name": "א"}}
    _write(tmp_path, "old", "0.19.5", dict(base))
    _write(tmp_path, "old-set", "0.19.5", dict(base, worked_on_holidays=False, holiday_eve_work="none"))
    old = cases.load_case("old").input
    assert old["worked_on_holidays"] is True and old["holiday_eve_work"] == "regular"
    kept = cases.load_case("old-set").input
    assert kept["worked_on_holidays"] is False and kept["holiday_eve_work"] == "none"
