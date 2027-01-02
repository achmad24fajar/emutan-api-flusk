import logging
from datetime import datetime, timezone, timedelta
from extensions import db
from models import Directory, Note, DeletionAuditLog, DeletionTrigger
from helpers import _descendants

logger = logging.getLogger(__name__)

def send_deletion_reminders():
    now = datetime.now(timezone.utc)
    soon = now + timedelta(hours=3)

    due = Directory.query.filter(
        Directory.delete_at.isnot(None),
        Directory.delete_at <= soon,
        Directory.reminder_sent_at.is_(None)
    ).all()

    for d in due:
        logger.info("Pengingat hapus: direktori %s milik user %s akan dihapus pada %s", d.id, d.owner_id, d.delete_at)
        d.reminder_sent_at = now

    db.session.commit()
    return len(due)

def run_scheduled_deletions():
    now = datetime.now(timezone.utc)
    due = Directory.query.filter(
        Directory.delete_at.isnot(None),
        Directory.delete_at <= now
    ).all()

    count = 0
    for d in due:
        if Directory.query.get(d.id) is None:
            continue

        ids = [d.id] + [child.id for child in _descendants(d, d.owner_id)]
        note_count = Note.query.filter(Note.directory_id.in_(ids)).count()

        db.session.delete(d)
        db.session.add(DeletionAuditLog(
            user_id=d.owner_id, directory_id=d.id, note_count=note_count, trigger_type=DeletionTrigger.SCHEDULED
        ))
        db.session.flush()
        count += 1

    db.session.commit()
    return count