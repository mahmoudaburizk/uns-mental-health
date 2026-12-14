"""Hardening added after the project review: rate limits, httpOnly cookie, password rule."""
import pytest

from app.config import settings
from tests.conftest import register
from tests.helpers import auth
from tests.test_chat import FakeAI, new_session, send


def login(client, email="sara@example.com", password="Passw0rd!x"):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_login_is_rate_limited_per_email(client, monkeypatch):
    monkeypatch.setattr(settings, "login_attempts_per_15min", 3)
    register(client)
    for _ in range(3):
        assert login(client, password="wrong-pass1").status_code == 401
    r = login(client)                                   # even the right password waits now
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0
    assert login(client, email="other@example.com").status_code == 401   # other accounts unaffected


def test_registration_is_rate_limited_per_ip(client, monkeypatch):
    monkeypatch.setattr(settings, "registrations_per_hour", 2)
    assert register(client, email="a@example.com").status_code == 201
    assert register(client, email="b@example.com").status_code == 201
    assert register(client, email="c@example.com").status_code == 429


def test_chat_is_rate_limited_per_user(client, db_session, monkeypatch):
    from app.ai.service import get_ai_service
    from app.main import app
    monkeypatch.setattr(settings, "chat_messages_per_minute", 2)
    app.dependency_overrides[get_ai_service] = lambda: FakeAI()
    h = auth(client)
    sid = new_session(client, h)
    send(client, h, sid, "one")
    send(client, h, sid, "two")
    r = client.post(f"/api/sessions/{sid}/messages", json={"content": "three"}, headers=h)
    assert r.status_code == 429


def test_rate_limits_can_be_switched_off(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", False)
    monkeypatch.setattr(settings, "registrations_per_hour", 1)
    for i in range(3):
        assert register(client, email=f"u{i}@example.com").status_code == 201


def test_login_sets_httponly_cookie_that_authenticates(client):
    register(client)
    client.cookies.clear()
    r = login(client)
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/api" in cookie
    assert client.get("/api/auth/me").json()["email"] == "sara@example.com"   # cookie only, no header
    assert client.post("/api/auth/logout").status_code == 204
    client.cookies.clear()       # TestClient keeps cookies; the browser drops the expired one
    assert client.get("/api/auth/me").status_code == 401


def test_logout_expires_cookie(client):
    register(client)
    r = client.post("/api/auth/logout")
    assert 'uns_token=""' in r.headers["set-cookie"] and "max-age=0" in r.headers["set-cookie"].lower()


@pytest.mark.parametrize("password", ["abcdefgh", "12345678", "        "])
def test_register_rejects_weak_passwords(client, password):
    assert register(client, password=password).status_code == 422
