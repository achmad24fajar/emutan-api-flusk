from datetime import datetime, timedelta, timezone

import jwt
import pytest

from models import User, UserPreference

VALID = {"name": "Budi", "email": "budi@example.com", "password": "rahasia123"}


def register(client, **override):
    return client.post("/api/auth/register", json={**VALID, **override})


def test_register_creates_user_and_default_preference(client, seed):
    res = register(client, name=" Budi ", email="  BUDI@Example.com ")
    assert res.status_code == 201
    assert res.json == {"id": 1, "email": "budi@example.com", "name": "Budi"}
    assert seed.get(User, 1).password_hash != VALID["password"]
    assert seed.get(UserPreference, 1).theme == "light"


@pytest.mark.parametrize("override", [
    {"name": "  "},
    {"email": ""},
    {"password": "1234567"},
    {"password": "a" * 73},
    {"password": "é" * 37},  # 37 karakter tapi 74 byte
])
def test_register_rejects_invalid_input(client, seed, override):
    res = register(client, **override)
    assert res.status_code == 400
    assert "error" in res.json
    assert seed.all(User) == []


@pytest.mark.parametrize("password", ["a" * 8, "a" * 72])
def test_register_password_length_boundaries(client, password):
    assert register(client, password=password).status_code == 201


def test_register_without_body(client):
    assert client.post("/api/auth/register").status_code == 400


def test_register_duplicate_email_ignores_case(client):
    register(client)
    assert register(client, email="BUDI@example.com").status_code == 409


def test_login_token_works_on_protected_endpoint(client):
    register(client)
    res = client.post("/api/auth/login", json={"email": "BUDI@example.com", "password": VALID["password"]})
    assert res.status_code == 200
    assert res.json["tokenType"] == "Bearer"
    assert res.json["expiresIn"] == 3600

    headers = {"Authorization": f"Bearer {res.json['accessToken']}"}
    assert client.put("/api/me/preferences", json={}, headers=headers).status_code == 200


@pytest.mark.parametrize("email, password", [
    (VALID["email"], "salah12345"),
    ("tidakada@example.com", VALID["password"]),
    ("tidakada@example.com", "DummyKu123"),  # password dari _DUMMY_HASH
])
def test_login_wrong_credentials(client, email, password):
    register(client)
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 401
    assert "accessToken" not in res.json


@pytest.mark.parametrize("key, expires_in", [
    ("kunci-lain-yang-panjangnya-32-karakter", 60),  # tanda tangan salah
    (None, -60),  # kedaluwarsa
])
def test_invalid_token_rejected(app, client, me, key, expires_in):
    token = jwt.encode(
        {"sub": str(me), "exp": datetime.now(timezone.utc) + timedelta(seconds=expires_in)},
        key or app.config["SECRET_KEY"], algorithm="HS256",
    )
    res = client.get("/api/notes/1", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401
    assert res.json["error"] == "Token tidak valid"


def test_non_bearer_scheme_rejected(client, auth):
    token = auth["Authorization"].split()[1]
    assert client.get("/api/notes/1", headers={"Authorization": f"Basic {token}"}).status_code == 401
