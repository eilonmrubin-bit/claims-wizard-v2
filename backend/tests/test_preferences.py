"""Program preferences: defaults, validation, persistence, reset and launcher flags."""

import pytest
from fastapi.testclient import TestClient

from app import preferences
from app.main import app


@pytest.fixture(autouse=True)
def tmp_prefs(tmp_path, monkeypatch):
    monkeypatch.setattr(preferences, "PREFS_FILE", tmp_path / "preferences.json")


def test_defaults():
    prefs = preferences.load_preferences()
    assert prefs == preferences.DEFAULTS
    assert prefs["window_mode"] == "maximized"
    assert preferences.window_args(prefs) == ["--start-maximized"]


def test_every_default_is_allowed():
    for key, value in preferences.DEFAULTS.items():
        assert preferences._valid(key, value), key
    assert set(preferences.DEFAULTS) == set(preferences.SCHEMA)


def test_save_partial_and_flags():
    preferences.save_preferences({"window_mode": "window", "ui_scale": 125})
    prefs = preferences.load_preferences()
    assert prefs["window_mode"] == "window" and prefs["ui_scale"] == 125
    assert prefs["theme"] == "light"
    assert preferences.window_args({"window_mode": "window"}) == ["--window-size=1400,900"]
    assert preferences.window_args({"window_mode": "fullscreen"}) == ["--start-fullscreen"]


def test_segoe_font_allowed():
    preferences.save_preferences({"ui_font": "segoe"})
    assert preferences.load_preferences()["ui_font"] == "segoe"


def test_invalid_values_rejected():
    with pytest.raises(ValueError):
        preferences.save_preferences({"window_mode": "huge"})
    with pytest.raises(ValueError):
        preferences.save_preferences({"no_such_key": 1})
    with pytest.raises(ValueError):
        preferences.save_preferences({"autosave": 1})  # bool expected, not int


def test_corrupt_or_tampered_file_falls_back():
    preferences.PREFS_FILE.write_text("{not json", encoding="utf-8")
    assert preferences.load_preferences() == preferences.DEFAULTS
    preferences.PREFS_FILE.write_text('{"ui_scale": 999, "theme": "dark"}', encoding="utf-8")
    prefs = preferences.load_preferences()
    assert prefs["ui_scale"] == 100 and prefs["theme"] == "dark"


def test_api_roundtrip_and_reset():
    client = TestClient(app)
    assert client.get("/preferences").json() == preferences.DEFAULTS
    assert client.put("/preferences", json={"window_mode": "fullscreen"}).json()["window_mode"] == "fullscreen"
    assert client.get("/preferences").json()["window_mode"] == "fullscreen"
    assert client.put("/preferences", json={"window_mode": "x"}).status_code == 422
    assert client.post("/preferences/reset").json() == preferences.DEFAULTS
    info = client.get("/preferences/info").json()
    assert info["app_version"] and info["cases_dir"]


def test_parallel_saves_do_not_fail_or_lose_changes():
    """Parallel PUTs used to share one temp file name and fail with FileNotFoundError."""
    from concurrent.futures import ThreadPoolExecutor

    changes = [{"theme": "dark"}, {"ui_scale": 125}, {"motion": "off"}, {"autosave_delay": 10}] * 15
    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(preferences.save_preferences, changes))
    assert len(results) == len(changes)
    final = preferences.load_preferences()
    assert final["theme"] == "dark"
    assert final["ui_scale"] == 125
    assert final["motion"] == "off"
    assert final["autosave_delay"] == 10
    # no temp files left behind
    leftovers = [p.name for p in preferences.PREFS_FILE.parent.iterdir() if p.suffix == ".tmp"]
    assert leftovers == []


def test_ui_scale_slider_range(tmp_path, monkeypatch):
    """Slider / Ctrl+wheel: 80–150 in steps of 5; anything else falls back to 100."""
    monkeypatch.setattr(preferences, "PREFS_FILE", tmp_path / "preferences.json")
    for ok in (80, 95, 135, 150):
        preferences.save_preferences({"ui_scale": ok})
        assert preferences.load_preferences()["ui_scale"] == ok
    for bad in (75, 155, 97):
        preferences.PREFS_FILE.write_text(f'{{"ui_scale": {bad}}}', encoding="utf-8")
        assert preferences.load_preferences()["ui_scale"] == 100


def test_notice_law_default_range(tmp_path, monkeypatch):
    monkeypatch.setattr(preferences, "PREFS_FILE", tmp_path / "preferences.json")
    assert preferences.load_preferences()["notice_law_default"] == 15000
    preferences.save_preferences({"notice_law_default": 7500})
    assert preferences.load_preferences()["notice_law_default"] == 7500
    # above the legal ceiling or off the 500 ₪ steps: refused, the saved value stays
    for bad in (20000, 7400):
        with pytest.raises(ValueError):
            preferences.save_preferences({"notice_law_default": bad})
    assert preferences.load_preferences()["notice_law_default"] == 7500


def test_new_client_is_seeded_from_the_settings(tmp_path, monkeypatch):
    # the settings seed a new client only; a value the client has is kept (user, 21.12.2026)
    monkeypatch.setattr(preferences, "PREFS_FILE", tmp_path / "preferences.json")
    preferences.save_preferences({"notice_law_default": 7500, "net_to_gross_default": "fixed_12"})
    fresh = preferences.seed_new_client({"claim_document": {"manual_items": {"unpaid_wages": "100"}}})
    assert fresh["claim_document"]["manual_items"] == {"unpaid_wages": "100", "notice_law": 7500}
    assert fresh["personal_details"]["net_to_gross_method"] == "fixed_12"
    kept = preferences.seed_new_client({"personal_details": {"net_to_gross_method": "brackets"},
                                        "claim_document": {"manual_items": {"notice_law": 3000}}})
    assert kept["claim_document"]["manual_items"]["notice_law"] == 3000
    assert kept["personal_details"]["net_to_gross_method"] == "brackets"


def test_worked_holidays_default_is_a_list_of_holidays(tmp_path, monkeypatch):
    monkeypatch.setattr(preferences, "PREFS_FILE", tmp_path / "preferences.json")
    assert preferences.load_preferences()["worked_holidays_default"] == []
    preferences.save_preferences({"worked_holidays_default": ["pesach", "shavuot"]})
    for bad in ("pesach", ["purim"], ["pesach", "pesach"], [["pesach"]]):
        with pytest.raises(ValueError):
            preferences.save_preferences({"worked_holidays_default": bad})
    assert preferences.load_preferences()["worked_holidays_default"] == ["pesach", "shavuot"]
