import pytest

from models import UserPreference

URL = "/api/me/preferences"
DEFAULTS = {
    "theme": "light", "accentColor": "#0F8378", "font": "plus-jakarta-sans",
    "layout": "list", "coverImageUrl": None,
}


def test_creates_defaults_when_missing(client, seed, me, auth):
    res = client.put(URL, json={}, headers=auth)
    assert res.status_code == 200
    assert res.json == DEFAULTS
    assert seed.get(UserPreference, me) is not None


@pytest.mark.parametrize("change", [
    {"theme": "dark"},
    {"accentColor": "#fff"},
    {"accentColor": "#123456"},
    {"font": "inter"},
    {"layout": "grid"},
    {"coverImageUrl": "https://example.com/a.png"},
])
def test_updates_only_the_given_field(client, auth, change):
    client.put(URL, json=change, headers=auth)
    # request kedua memastikan nilainya benar-benar tersimpan
    assert client.put(URL, json={}, headers=auth).json == {**DEFAULTS, **change}


def test_font_truncated_and_cover_cleared(client, auth):
    client.put(URL, json={"coverImageUrl": "https://example.com/a.png"}, headers=auth)
    res = client.put(URL, json={"font": "x" * 60, "coverImageUrl": ""}, headers=auth)
    assert res.json["font"] == "x" * 50
    assert res.json["coverImageUrl"] is None


@pytest.mark.parametrize("change", [
    {"theme": "blue"},
    {"accentColor": "0F8378"},
    {"accentColor": "#12345"},
    {"accentColor": None},
    {"layout": "table"},
])
def test_rejects_invalid_value(client, auth, change):
    assert client.put(URL, json=change, headers=auth).status_code == 400
    assert client.put(URL, json={}, headers=auth).json == DEFAULTS
