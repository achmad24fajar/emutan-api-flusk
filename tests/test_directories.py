from datetime import datetime, timedelta, timezone

import pytest

from models import DeletionAuditLog, DeletionTrigger, Directory, Note

URL = "/api/directories"


def test_list_only_own_sorted_by_name(client, seed, me, other, auth):
    seed.directory(me, "B")
    seed.directory(me, "A")
    seed.directory(other, "Rahasia")
    res = client.get(URL, headers=auth)
    assert res.status_code == 200
    assert [d["name"] for d in res.json] == ["A", "B"]


def test_create(client, seed, me, auth):
    res = client.post(URL, json={"name": " Kerja "}, headers=auth)
    assert res.status_code == 201
    assert res.json["name"] == "Kerja"
    assert res.json["parentId"] is None
    assert res.json["isPrivate"] is False
    assert res.json["deleteAt"] is None
    assert seed.get(Directory, res.json["id"]).owner_id == me


def test_create_inherits_private_from_parent(client, seed, me, auth):
    parent = seed.directory(me, is_private=True)
    res = client.post(URL, json={"name": "Anak", "parentId": parent, "isPrivate": False}, headers=auth)
    assert res.status_code == 201
    assert res.json["parentId"] == parent
    assert res.json["isPrivate"] is True


def test_create_requires_name(client, auth):
    assert client.post(URL, json={"name": "  "}, headers=auth).status_code == 400


def test_create_under_other_users_directory(client, seed, other, auth):
    parent = seed.directory(other)
    assert client.post(URL, json={"name": "X", "parentId": parent}, headers=auth).status_code == 404


def test_rename(client, seed, me, auth):
    d = seed.directory(me)
    res = client.patch(f"{URL}/{d}", json={"name": " Baru "}, headers=auth)
    assert res.status_code == 200
    assert seed.get(Directory, d).name == "Baru"


def test_rename_to_blank(client, seed, me, auth):
    d = seed.directory(me)
    assert client.patch(f"{URL}/{d}", json={"name": " "}, headers=auth).status_code == 400
    assert seed.get(Directory, d).name == "Dir"


def test_patch_without_body_changes_nothing(client, seed, me, auth):
    d = seed.directory(me)
    assert client.patch(f"{URL}/{d}", headers=auth).status_code == 200


def test_make_private_applies_to_all_descendants(client, seed, me, auth):
    root = seed.directory(me)
    child = seed.directory(me, parent_id=root)
    grandchild = seed.directory(me, parent_id=child)
    sibling = seed.directory(me)
    assert client.patch(f"{URL}/{root}", json={"isPrivate": True}, headers=auth).status_code == 200
    assert [seed.get(Directory, i).is_private for i in (root, child, grandchild, sibling)] == [True, True, True, False]


def test_private_cannot_become_public(client, seed, me, auth):
    d = seed.directory(me, is_private=True)
    assert client.patch(f"{URL}/{d}", json={"isPrivate": False}, headers=auth).status_code == 400
    assert seed.get(Directory, d).is_private is True


def test_move_into_private_parent_makes_subtree_private(client, seed, me, auth):
    private = seed.directory(me, is_private=True)
    d = seed.directory(me)
    child = seed.directory(me, parent_id=d)
    res = client.patch(f"{URL}/{d}", json={"parentId": private}, headers=auth)
    assert res.status_code == 200
    assert res.json["parentId"] == private
    assert seed.get(Directory, d).is_private is True
    assert seed.get(Directory, child).is_private is True


def test_move_to_root(client, seed, me, auth):
    parent = seed.directory(me)
    d = seed.directory(me, parent_id=parent)
    assert client.patch(f"{URL}/{d}", json={"moveToRoot": True}, headers=auth).status_code == 200
    assert seed.get(Directory, d).parent_id is None


def test_cannot_move_into_self_or_descendant(client, seed, me, auth):
    d = seed.directory(me)
    child = seed.directory(me, parent_id=d)
    grandchild = seed.directory(me, parent_id=child)
    for target in (d, child, grandchild):
        assert client.patch(f"{URL}/{d}", json={"parentId": target}, headers=auth).status_code == 400
    assert seed.get(Directory, d).parent_id is None


def test_move_into_other_users_directory(client, seed, me, other, auth):
    d = seed.directory(me)
    target = seed.directory(other)
    assert client.patch(f"{URL}/{d}", json={"parentId": target}, headers=auth).status_code == 404


def test_delete_removes_subtree_and_writes_audit_log(client, seed, me, auth):
    root = seed.directory(me)
    child = seed.directory(me, parent_id=root)
    seed.note(me, directory_id=root)
    seed.note(me, directory_id=child)
    outside = seed.note(me)

    assert client.delete(f"{URL}/{root}", headers=auth).status_code == 204
    assert seed.all(Directory) == []
    assert [n.id for n in seed.all(Note)] == [outside]
    [log] = seed.all(DeletionAuditLog)
    assert (log.user_id, log.directory_id, log.note_count, log.trigger_type) == (me, root, 2, DeletionTrigger.MANUAL)


@pytest.mark.parametrize("method, suffix, body", [
    ("patch", "", {"name": "X"}),
    ("delete", "", None),
    ("put", "/deletion-schedule", {"deleteAt": "2999-01-01T00:00:00+00:00"}),
    ("delete", "/deletion-schedule", None),
])
def test_other_users_directory_is_not_found(client, seed, other, auth, method, suffix, body):
    d = seed.directory(other)
    assert getattr(client, method)(f"{URL}/{d}{suffix}", json=body, headers=auth).status_code == 404
    assert seed.get(Directory, d).name == "Dir"


def test_schedule_deletion_stores_utc_and_resets_reminder(client, seed, me, auth):
    d = seed.directory(me, reminder_sent_at=datetime.now(timezone.utc))
    res = client.put(f"{URL}/{d}/deletion-schedule", json={"deleteAt": "2999-01-15T00:00:00+07:00"}, headers=auth)
    assert res.status_code == 200
    saved = seed.get(Directory, d)
    assert saved.delete_at.replace(tzinfo=None) == datetime(2999, 1, 14, 17)
    assert saved.reminder_sent_at is None


@pytest.mark.parametrize("body", [
    {},
    {"deleteAt": "besok"},
    {"deleteAt": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()},
])
def test_schedule_deletion_rejects_invalid_date(client, seed, me, auth, body):
    d = seed.directory(me)
    assert client.put(f"{URL}/{d}/deletion-schedule", json=body, headers=auth).status_code == 400
    assert seed.get(Directory, d).delete_at is None


def test_schedule_deletion_without_timezone_does_not_crash(client, seed, me, auth):
    d = seed.directory(me)
    res = client.put(f"{URL}/{d}/deletion-schedule", json={"deleteAt": "2999-01-15T00:00:00"}, headers=auth)
    assert res.status_code in (200, 400)


def test_cancel_deletion(client, seed, me, auth):
    now = datetime.now(timezone.utc)
    d = seed.directory(me, delete_at=now, reminder_sent_at=now)
    assert client.delete(f"{URL}/{d}/deletion-schedule", headers=auth).status_code == 204
    saved = seed.get(Directory, d)
    assert saved.delete_at is None
    assert saved.reminder_sent_at is None
