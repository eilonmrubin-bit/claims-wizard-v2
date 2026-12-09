"""Launcher: Edge wraps a right-to-left window title in direction marks; the program's window
must still be recognised (otherwise it never gets its sharp icon)."""
from launcher import TITLE, _plain_title


def test_title_wrapped_in_direction_marks_is_recognised():
    wrapped = "‫רשימת תיקים – אשף התביעות‬"
    assert not wrapped.endswith(TITLE)
    assert _plain_title(wrapped).endswith(TITLE)


def test_isolates_and_marks_removed():
    assert _plain_title("⁧‏אשף התביעות‏⁩") == TITLE


def test_edge_browser_window_not_matched():
    assert not _plain_title("‫דף חדש - Microsoft Edge‬").endswith(TITLE)
