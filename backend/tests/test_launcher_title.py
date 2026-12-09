"""Launcher: Edge wraps a right-to-left window title in direction marks; the program's window
must still be recognised (otherwise it never gets its sharp icon)."""
from launcher import TITLE, _plain_title


def test_title_wrapped_in_direction_marks_is_recognised():
    wrapped = "‫תיקים שמורים – אשף התביעות‬"
    assert not wrapped.endswith(TITLE)
    assert _plain_title(wrapped).endswith(TITLE)


def test_isolates_and_marks_removed():
    assert _plain_title("⁧‏אשף התביעות‏⁩") == TITLE


def test_edge_browser_window_not_matched():
    assert not _plain_title("‫דף חדש - Microsoft Edge‬").endswith(TITLE)


def test_update_restart_does_not_inherit_the_unpacked_folder(monkeypatch):
    """0.12.1 → 0.13.0: the new program reused the old one's unpacked folder (deleted on exit)."""
    import launcher

    monkeypatch.setenv("_PYI_APPLICATION_HOME_DIR", r"C:\Temp\_MEI123")
    monkeypatch.setenv("_PYI_ARCHIVE_FILE", r"C:\x\ClaimsWizard.exe")
    monkeypatch.setenv("_MEIPASS2", r"C:\Temp\_MEI123")
    env = launcher._independent_env()
    assert env["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    assert not any(k.startswith("_PYI_") for k in env) and "_MEIPASS2" not in env
