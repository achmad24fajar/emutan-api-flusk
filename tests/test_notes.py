import pytest

from models import Note, NoteType, ShareLink

URL = "/api/notes"


def test_get(client, seed, me, auth):
    d = seed.directory(me, is_private=True)
    n = seed.note(me, directory_id=d)
    res = client.get(f"{URL}/{n}", headers=auth)
    assert res.status_code == 200
    assert res.json.pop("createdAt") and res.json.pop("updatedAt")
    assert res.json.items() >= {
        "id": n, "title": "Judul", "content": "Isi", "type": "GENERAL",
        "directoryId": d, "directoryPrivate": True,
    }.items()


def test_create_defaults(client, auth):
    res = client.post(URL, json={"title": " Judul ", "content": ""}, headers=auth)
    assert res.status_code == 201
    assert res.json["title"] == "Judul"
    assert res.json["type"] == "GENERAL"
    assert res.json["directoryId"] is None
    assert res.json["directoryPrivate"] is False


def test_create_in_directory_with_type(client, seed, me, auth):
    d = seed.directory(me)
    res = client.post(URL, json={"title": "T", "content": "C", "type": "TODO", "directoryId": d}, headers=auth)
    assert res.status_code == 201
    assert (res.json["type"], res.json["directoryId"]) == ("TODO", d)


@pytest.mark.parametrize("body", [
    {"title": " ", "content": "C"},
    {"title": "T"},
    {"title": "T", "content": "C", "type": "NGAWUR"},
])
def test_create_rejects_invalid_input(client, seed, auth, body):
    assert client.post(URL, json=body, headers=auth).status_code == 400
    assert seed.all(Note) == []


def test_create_in_other_users_directory(client, seed, other, auth):
    d = seed.directory(other)
    assert client.post(URL, json={"title": "T", "content": "C", "directoryId": d}, headers=auth).status_code == 404


def test_update_fields_keeps_directory(client, seed, me, auth):
    d = seed.directory(me)
    n = seed.note(me, directory_id=d)
    res = client.patch(f"{URL}/{n}", json={"title": " Baru ", "content": "", "type": "DIARY"}, headers=auth)
    assert res.status_code == 200
    saved = seed.get(Note, n)
    assert (saved.title, saved.content, saved.type, saved.directory_id) == ("Baru", "", NoteType.DIARY, d)


@pytest.mark.parametrize("body", [{"title": " "}, {"type": "NGAWUR"}])
def test_update_rejects_invalid_input(client, seed, me, auth, body):
    n = seed.note(me)
    assert client.patch(f"{URL}/{n}", json=body, headers=auth).status_code == 400


def test_move_to_directory_then_root(client, seed, me, auth):
    d = seed.directory(me)
    n = seed.note(me)
    assert client.patch(f"{URL}/{n}", json={"directoryId": d}, headers=auth).json["directoryId"] == d
    assert client.patch(f"{URL}/{n}", json={"moveToRoot": True}, headers=auth).json["directoryId"] is None


def test_move_to_other_users_directory(client, seed, me, other, auth):
    n = seed.note(me)
    d = seed.directory(other)
    assert client.patch(f"{URL}/{n}", json={"directoryId": d}, headers=auth).status_code == 404


def test_note_in_private_directory_can_be_edited_but_not_moved(client, seed, me, auth):
    private = seed.directory(me, is_private=True)
    n = seed.note(me, directory_id=private)
    assert client.patch(f"{URL}/{n}", json={"title": "Baru"}, headers=auth).status_code == 200
    assert client.patch(f"{URL}/{n}", json={"moveToRoot": True}, headers=auth).status_code == 403
    assert seed.get(Note, n).directory_id == private


def test_delete(client, seed, me, auth):
    n = seed.note(me)
    assert client.delete(f"{URL}/{n}", headers=auth).status_code == 204
    assert seed.get(Note, n) is None


def test_delete_also_removes_share_links(client, seed, me, auth):
    n = seed.note(me)
    seed.link(n)
    assert client.delete(f"{URL}/{n}", headers=auth).status_code == 204
    assert seed.all(ShareLink) == []


@pytest.mark.parametrize("method", ["get", "patch", "delete"])
def test_other_users_note_is_not_found(client, seed, other, auth, method):
    n = seed.note(other)
    assert getattr(client, method)(f"{URL}/{n}", headers=auth).status_code == 404
    assert seed.get(Note, n) is not None
