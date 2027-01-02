from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from extensions import db


def test_health(client):
    res = client.get("/actuator/health")
    assert res.status_code == 200
    assert res.json == {"status": "UP"}


def test_sqlite_foreign_keys_enabled(app):
    with app.app_context():
        assert db.session.execute(text("PRAGMA foreign_keys")).scalar() == 1


@pytest.mark.parametrize("command, message", [
    ("send-deletion-reminders", "1 pengingat dikirim"),
    ("run-scheduled-deletions", "1 "),
])
def test_cli_commands(app, seed, me, command, message):
    seed.directory(me, delete_at=datetime.now(timezone.utc) - timedelta(minutes=1))
    result = app.test_cli_runner().invoke(args=[command])
    assert result.exit_code == 0, result.exception
    assert result.output.startswith(message)


@pytest.mark.parametrize("method, url", [
    ("get", "/api/directories"),
    ("post", "/api/directories"),
    ("patch", "/api/directories/1"),
    ("delete", "/api/directories/1"),
    ("put", "/api/directories/1/deletion-schedule"),
    ("delete", "/api/directories/1/deletion-schedule"),
    ("get", "/api/notes/1"),
    ("post", "/api/notes"),
    ("patch", "/api/notes/1"),
    ("delete", "/api/notes/1"),
    ("put", "/api/me/preferences"),
    ("get", "/api/notes/1/share-links"),
    ("post", "/api/notes/1/share-links"),
    ("delete", "/api/share-links/1"),
])
def test_endpoint_requires_login(client, method, url):
    assert getattr(client, method)(url).status_code == 401
