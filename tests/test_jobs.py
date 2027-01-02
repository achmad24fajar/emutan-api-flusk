from datetime import datetime, timedelta, timezone

from extensions import db
from helpers import _descendants
from jobs import run_scheduled_deletions, send_deletion_reminders
from models import DeletionAuditLog, DeletionTrigger, Directory, Note


def after(**kw):
    return datetime.now(timezone.utc) + timedelta(**kw)


def run(app, job):
    # context baru tiap kali, sama seperti cron: yang tidak di-commit akan hilang
    with app.app_context():
        return job()


def test_reminder_sent_once_for_directories_due_within_3_hours(app, seed, me):
    due = seed.directory(me, delete_at=after(hours=2))
    later = seed.directory(me, delete_at=after(hours=4))
    seed.directory(me)
    assert run(app, send_deletion_reminders) == 1
    assert seed.get(Directory, due).reminder_sent_at is not None
    assert seed.get(Directory, later).reminder_sent_at is None
    assert run(app, send_deletion_reminders) == 0


def test_scheduled_deletion_removes_due_subtree_and_writes_audit_log(app, seed, me):
    due = seed.directory(me, delete_at=after(minutes=-1))
    child = seed.directory(me, parent_id=due)
    seed.note(me, directory_id=child)
    later = seed.directory(me, delete_at=after(hours=1))
    unscheduled = seed.directory(me)

    assert run(app, run_scheduled_deletions) == 1
    assert {d.id for d in seed.all(Directory)} == {later, unscheduled}
    assert seed.all(Note) == []
    [log] = seed.all(DeletionAuditLog)
    assert (log.user_id, log.directory_id, log.note_count, log.trigger_type) == (me, due, 1, DeletionTrigger.SCHEDULED)


def test_child_due_together_with_parent_is_counted_once(app, seed, me):
    parent = seed.directory(me, delete_at=after(minutes=-1))
    seed.directory(me, parent_id=parent, delete_at=after(minutes=-1))
    assert run(app, run_scheduled_deletions) == 1
    assert seed.all(Directory) == []
    assert len(seed.all(DeletionAuditLog)) == 1


def test_descendants(app, seed, me):
    root = seed.directory(me)
    a = seed.directory(me, parent_id=root)
    b = seed.directory(me, parent_id=root)
    a1 = seed.directory(me, parent_id=a)
    seed.directory(me)
    with app.app_context():
        assert {d.id for d in _descendants(db.session.get(Directory, root), me)} == {a, b, a1}
        assert _descendants(db.session.get(Directory, a1), me) == []
