from datetime import datetime, timedelta, timezone

import pytest

from models import Directory, Note, ShareLink, User

NOW = datetime(2030, 1, 1, tzinfo=timezone.utc)


@pytest.mark.parametrize("parent_private, requested, expected", [
    (None, False, False),
    (None, True, True),
    (False, False, False),
    (False, True, True),
    (True, False, True),
])
def test_directory_create_privacy(app, parent_private, requested, expected):
    parent = None if parent_private is None else Directory(name="P", is_private=parent_private)
    owner = User(name="U")
    d = Directory.create(owner, parent, "D", requested)
    assert (d.owner, d.parent, d.name, d.is_private) == (owner, parent, "D", expected)


@pytest.mark.parametrize("target_private", [True, False])
def test_directory_move_to(app, target_private):
    target = Directory(name="T", is_private=target_private)
    d = Directory(name="D", is_private=False)
    d.move_to(target)
    assert d.parent is target
    assert d.is_private is target_private


def test_directory_schedule_and_cancel(app):
    d = Directory(name="D", reminder_sent_at=NOW)
    d.schedule_deletion(NOW)
    assert (d.delete_at, d.reminder_sent_at) == (NOW, None)
    d.reminder_sent_at = NOW
    d.cancel_deletion()
    assert (d.delete_at, d.reminder_sent_at) == (None, None)


def test_note_move_to(app):
    public, private = Directory(name="A", is_private=False), Directory(name="B", is_private=True)
    n = Note(title="T", content="C")
    n.move_to(public)
    n.move_to(private)
    assert n.directory is private
    with pytest.raises(PermissionError):
        n.move_to(public)
    assert n.directory is private


@pytest.mark.parametrize("expires_at, active", [
    (None, True),
    (NOW + timedelta(seconds=1), True),
    (NOW, False),
    (NOW - timedelta(seconds=1), False),
])
def test_share_link_is_active(app, expires_at, active):
    link = ShareLink(expires_at=expires_at)
    assert link.is_active(NOW) is active
    link.revoke(NOW)
    assert link.is_active(NOW) is False
