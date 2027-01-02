from datetime import datetime, timedelta, timezone

import pytest

from models import ShareLink


def test_create(client, seed, me, auth):
    n = seed.note(me)
    res = client.post(f"/api/notes/{n}/share-links", headers=auth)
    assert res.status_code == 201
    assert len(res.json["token"]) == 64
    assert res.json["url"] == f"/s/{res.json['token']}"
    assert res.json["expiresAt"] is None


def test_create_stores_expiry_in_utc(client, seed, me, auth):
    n = seed.note(me)
    res = client.post(f"/api/notes/{n}/share-links", json={"expiresAt": "2999-01-15T00:00:00+07:00"}, headers=auth)
    assert res.status_code == 201
    assert seed.get(ShareLink, res.json["id"]).expires_at.replace(tzinfo=None) == datetime(2999, 1, 14, 17)


def test_create_rejects_invalid_expiry(client, seed, me, auth):
    n = seed.note(me)
    assert client.post(f"/api/notes/{n}/share-links", json={"expiresAt": "besok"}, headers=auth).status_code == 400


def test_cannot_share_note_in_private_directory(client, seed, me, auth):
    n = seed.note(me, directory_id=seed.directory(me, is_private=True))
    assert client.post(f"/api/notes/{n}/share-links", headers=auth).status_code == 403
    assert seed.all(ShareLink) == []


def test_list_only_active_links(client, seed, me, auth):
    n = seed.note(me)
    now = datetime.now(timezone.utc)
    seed.link(n, "selamanya")
    seed.link(n, "masih-aktif", expires_at=now + timedelta(hours=1))
    seed.link(n, "kedaluwarsa", expires_at=now - timedelta(hours=1))
    seed.link(n, "dicabut", revoked_at=now)
    res = client.get(f"/api/notes/{n}/share-links", headers=auth)
    assert res.status_code == 200
    assert {l["token"] for l in res.json} == {"selamanya", "masih-aktif"}


@pytest.mark.parametrize("method", ["get", "post"])
def test_other_users_note_is_not_found(client, seed, other, auth, method):
    n = seed.note(other)
    assert getattr(client, method)(f"/api/notes/{n}/share-links", headers=auth).status_code == 404


def test_revoke(client, seed, me, auth):
    n = seed.note(me)
    keep, revoke = seed.link(n, "a"), seed.link(n, "b")
    assert client.delete(f"/api/share-links/{revoke}", headers=auth).status_code == 204
    assert seed.get(ShareLink, revoke).revoked_at is not None
    assert seed.get(ShareLink, keep).revoked_at is None


def test_cannot_revoke_other_users_link(client, seed, other, auth):
    link = seed.link(seed.note(other))
    assert client.delete(f"/api/share-links/{link}", headers=auth).status_code == 404
    assert seed.get(ShareLink, link).revoked_at is None
