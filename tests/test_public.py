from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser

import pytest

from public import _escape


def meta_tags(html):
    found = {}

    class Parser(HTMLParser):
        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == "meta" and "content" in attrs:
                found[attrs.get("property") or attrs.get("name")] = attrs["content"]

    Parser().feed(html)
    return found


def test_view_short_note_without_login(client, seed, me):
    seed.link(seed.note(me, title="Halo", content="Isi pendek"))
    res = client.get("/s/tok")
    assert res.status_code == 200
    assert res.mimetype == "text/html"
    assert "<h1>Halo</h1>" in res.text
    assert "Isi pendek" in res.text


def test_meta_tags(client, seed, me):
    seed.link(seed.note(me, title='Kata "kutip"', content="a" * 250))
    assert meta_tags(client.get("/s/tok").text) == {
        "og:title": 'Kata "kutip"',
        "og:description": "a" * 200,
        "og:type": "article",
        "robots": "noindex",
    }


def test_user_content_is_escaped(client, seed, me):
    script = "<script>alert(1)</script>"
    seed.link(seed.note(me, title=script, content=script * 10))
    assert "<script" not in client.get("/s/tok").text


def test_link_with_future_expiry(client, seed, me):
    seed.link(seed.note(me, content="a" * 250), expires_at=datetime.now(timezone.utc) + timedelta(hours=1))
    assert client.get("/s/tok").status_code == 200


@pytest.mark.parametrize("field", ["expires_at", "revoked_at"])
def test_inactive_link(client, seed, me, field):
    seed.link(seed.note(me), **{field: datetime.now(timezone.utc) - timedelta(seconds=1)})
    assert client.get("/s/tok").status_code == 404


def test_unknown_token(client):
    assert client.get("/s/tidak-ada").status_code == 404


def test_escape():
    assert _escape('<a href="x">&</a>') == "&lt;a href=&quot;x&quot;&gt;&amp;&lt;/a&gt;"
