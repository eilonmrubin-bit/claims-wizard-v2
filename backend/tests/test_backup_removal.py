"""The weekly code backup was removed (user, 22.12.2026): only its old Windows task is cleaned up."""

from app import backup_removal


def test_old_task_deleted_once():
    calls = []
    run = lambda args, **kw: calls.append(args)
    assert backup_removal.remove_scheduled_task(run=run) is True
    assert calls == [["schtasks", "/Delete", "/TN", backup_removal.TASK_NAME, "/F"]]
    # remembered: the next start does not call schtasks again
    assert backup_removal.remove_scheduled_task(run=run) is True
    assert len(calls) == 1


def test_schtasks_missing_is_not_remembered():
    def run(args, **kw):
        raise OSError("no schtasks")
    assert backup_removal.remove_scheduled_task(run=run) is False
    assert not backup_removal.MARKER.exists()
