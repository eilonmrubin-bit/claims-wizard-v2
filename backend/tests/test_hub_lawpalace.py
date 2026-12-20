"""היכל המשפט structure check: copies only, schema only, nothing written to the LawPalace folder."""

from pathlib import Path

import pytest

from app.hub import lawpalace


@pytest.fixture
def lp(tmp_path):
    root = tmp_path / "lp"
    (root / "Docs" / "DOC00001").mkdir(parents=True)
    (root / "Docs" / "DOC00042").mkdir()
    (root / "Docs" / "DOCBASIC").mkdir()
    (root / "Docs" / "NETM").mkdir()
    (root / "BakMDB").mkdir()
    (root / "BakMDB" / "OLD.MDB").write_bytes(b"old")
    (root / "OFFICE.MDB").write_bytes(b"office")
    (root / "MDOCS.MDB").write_bytes(b"mdocs")
    (root / "readme.txt").write_text("x")
    return root


def _snapshot(folder: Path):
    return sorted((str(p.relative_to(folder)), p.stat().st_size, p.stat().st_mtime_ns) for p in folder.rglob("*"))


def test_finds_databases_and_doc_numbers(lp):
    assert [p.name for p in lawpalace.find_databases(lp)] == ["MDOCS.MDB", "OFFICE.MDB"]
    assert lawpalace.doc_numbers(lp) == [1, 42]


def test_check_reads_copies_only_and_cleans_up(lp, tmp_path):
    before = _snapshot(lp)
    seen = {}

    def runner(exe, script, job):
        import json
        data = json.loads(job.read_text(encoding="utf-8"))
        seen["docs"] = data["docs"]
        seen["paths"] = [d["copy"] for d in data["databases"]]
        for p in seen["paths"]:
            assert Path(p).exists() and not Path(p).is_relative_to(lp)
        return [{"name": d["name"], "provider": "Microsoft.Jet.OLEDB.4.0", "error": None, "tables": [
            {"name": "CLIENT", "rows": 2, "error": None, "columns": [
                {"name": "NUM", "type": 3, "filled": 2, "doc_matches": 2, "max_length": None},
                {"name": "L_NAME", "type": 130, "filled": 2, "doc_matches": 0, "max_length": 30}]}]}
            for d in data["databases"]]

    data = lawpalace.structure_check(str(lp), runner=runner)
    assert seen["docs"] == [1, 42]
    assert all(not Path(p).exists() for p in seen["paths"])     # copies deleted
    assert _snapshot(lp) == before                              # LawPalace folder untouched
    text = lawpalace.report_text(data)
    assert "CLIENT: 2 שורות" in text and "תואם תיקיות DOC: 2" in text
    report = lawpalace.write_report(data, tmp_path / "desk")
    assert report.read_text(encoding="utf-8-sig").startswith("בדיקת מבנה היכל המשפט")


def test_falls_back_to_32_bit_when_no_driver(lp):
    calls = []

    def runner(exe, script, job):
        calls.append(exe)
        provider = "Microsoft.Jet.OLEDB.4.0" if exe == lawpalace._POWERSHELL_32 else None
        return [{"name": "OFFICE.MDB", "provider": provider, "error": None if provider else "no provider", "tables": []}]

    data = lawpalace.structure_check(str(lp), runner=runner)
    assert calls == [lawpalace._POWERSHELL_64, lawpalace._POWERSHELL_32]
    assert data["databases"][0]["provider"] == "Microsoft.Jet.OLEDB.4.0"


def test_missing_folder_is_a_clear_error(tmp_path):
    with pytest.raises(lawpalace.LawPalaceError):
        lawpalace.structure_check(str(tmp_path / "nothing"), runner=lambda *a: [])


def test_path_setting(tmp_path):
    assert lawpalace.get_path() == r"C:\lp"
    lawpalace.set_path(str(tmp_path))
    assert lawpalace.get_path() == str(tmp_path)


def test_api_wizard_only():
    from fastapi.testclient import TestClient
    from app.main import app
    assert TestClient(app).post("/hub/lawpalace/check").status_code == 401
    assert TestClient(app, headers={"sec-fetch-site": "same-origin"}).get("/hub/lawpalace").json()["path"] == r"C:\lp"


def test_clients_read_names_and_ids_from_a_copy_only(lp):
    before = _snapshot(lp)
    seen = {}

    def runner(exe, script, job):
        import json
        data = json.loads(job.read_text(encoding="utf-8"))
        seen["copy"] = data["copy"]
        assert data["table"] == "CLIENT" and not Path(data["copy"]).is_relative_to(lp)
        return {"provider": "Microsoft.Jet.OLEDB.4.0", "error": None, "rows": [
            {"NUM": "42", "F_NAME": "פלוני", "L_NAME": "אלמוני", "ID": "000000018", "ADDRESS": "רחוב הדוגמה 5"},
            {"L_NAME": "אלמונית", "F_NAME": "פלונית", "ID": "12", "LISHKA_NAME": "לשכה"},
            {"NUM": "7"}]}

    lawpalace._clients_cache.clear()
    keys = lawpalace.clients(str(lp), runner=runner)
    # only ID, F_NAME, L_NAME are used; a short number in ID is not an ID number
    assert keys == [(frozenset({"18"}), frozenset({"פלוני", "אלמוני"})),
                    (frozenset(), frozenset({"אלמונית", "פלונית"}))]
    assert not Path(seen["copy"]).exists()                    # copy deleted
    assert _snapshot(lp) == before                            # LawPalace folder untouched


def test_clients_without_client_database_or_off_windows(tmp_path):
    lawpalace._clients_cache.clear()
    assert lawpalace.clients(str(tmp_path), runner=lambda *a: {"rows": [{"F_NAME": "x", "L_NAME": "y"}]}) == []
    assert lawpalace.clients(str(tmp_path / "missing")) == []
