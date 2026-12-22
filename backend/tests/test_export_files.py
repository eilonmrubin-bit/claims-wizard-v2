"""Exported files in Documents\\אשף התביעות (winpaths.save_export).

User rule 10.12.2026: same data -> the existing file opens as is; changed data -> it is replaced.
User rule 11.12.2026: a client keeps one file of each kind; a new file under another name
(a name was filled or changed) deletes the previous one.
"""

from app import winpaths


def _save(tmp_path, monkeypatch, name, fp, owner=None, content=b"x"):
    monkeypatch.setattr(winpaths, "_exports_index_file", lambda: tmp_path / "exports.json")
    return winpaths.save_export(content, name, fp, tmp_path / "out", owner)


def test_same_data_reopens_changed_data_replaces(tmp_path, monkeypatch):
    path, status = _save(tmp_path, monkeypatch, "נספח חישובים - א.xlsx", "f1", "c1|appendix", b"one")
    assert status == "created"
    assert _save(tmp_path, monkeypatch, "נספח חישובים - א.xlsx", "f1", "c1|appendix", b"two")[1] == "existing"
    assert path.read_bytes() == b"one"
    assert _save(tmp_path, monkeypatch, "נספח חישובים - א.xlsx", "f2", "c1|appendix", b"two")[1] == "replaced"
    assert path.read_bytes() == b"two"


def test_new_name_for_same_client_deletes_previous_file(tmp_path, monkeypatch):
    old, _ = _save(tmp_path, monkeypatch, "כתב תביעה - יאסר.docx", "f1", "c1|claim")
    new, _ = _save(tmp_path, monkeypatch, "כתב תביעה - יאסר נ' חברה.docx", "f2", "c1|claim")
    assert new.exists() and not old.exists()


def test_other_client_and_other_kind_are_kept(tmp_path, monkeypatch):
    a, _ = _save(tmp_path, monkeypatch, "כתב תביעה - א.docx", "f1", "c1|claim")
    b, _ = _save(tmp_path, monkeypatch, "כתב תביעה - ב.docx", "f2", "c2|claim")
    x, _ = _save(tmp_path, monkeypatch, "נספח חישובים - א.xlsx", "f3", "c1|appendix")
    assert a.exists() and b.exists() and x.exists()


def test_two_clients_with_same_names_never_share_a_file(tmp_path, monkeypatch):
    """Safeguard (user, 11.12.2026): another client's file is never opened instead of this one's."""
    a, _ = _save(tmp_path, monkeypatch, "נספח חישובים - יאסר.xlsx", "f1", "aaaaaaaa-1|appendix", b"A")
    b, status = _save(tmp_path, monkeypatch, "נספח חישובים - יאסר.xlsx", "f1", "bbbbbbbb-2|appendix", b"B")
    assert status == "created" and a != b
    assert b.name == "נספח חישובים - יאסר (bbbbbbbb).xlsx"
    assert a.read_bytes() == b"A" and b.read_bytes() == b"B"
    # each client reopens its own file
    assert _save(tmp_path, monkeypatch, "נספח חישובים - יאסר.xlsx", "f1", "aaaaaaaa-1|appendix")[0] == a
    assert _save(tmp_path, monkeypatch, "נספח חישובים - יאסר.xlsx", "f1", "bbbbbbbb-2|appendix")[0] == b


def test_fingerprint_includes_the_client():
    from app.api.exports import _export_fingerprint
    body = {"ssot": {"x": 1}, "open": True, "file_name": "a.xlsx"}
    assert _export_fingerprint({**body, "case_id": "1"}, "a.xlsx") != _export_fingerprint({**body, "case_id": "2"}, "a.xlsx")
