"""TC-01..TC-04 from report section 4.3.1 (auth part)."""
from fastapi import Depends

from app.main import app
from app.models import Role, User
from app.security import require_role
from tests.conftest import register


def test_register_success_hashes_password(client, db_session):  # TC-01
    r = register(client)
    assert r.status_code == 201
    body = r.json()
    assert body["access_token"]
    assert body["user"]["role"] == "user"
    assert body["user"]["language"] == "ar"
    assert body["user"]["anon_alias"].startswith("Anonymous-")
    user = db_session.query(User).one()
    assert user.password_hash != "Passw0rd!x"
    assert user.password_hash.startswith("$2")


def test_register_duplicate_email_case_insensitive(client):  # TC-02
    assert register(client).status_code == 201
    r = register(client, email="SARA@example.com")
    assert r.status_code == 400


def test_register_requires_terms(client):
    r = register(client, accepted_terms=False)
    assert r.status_code == 400


def test_register_rejects_short_password(client):
    r = register(client, password="short")
    assert r.status_code == 422


def test_register_cannot_choose_role(client):
    r = register(client, role="admin")
    assert r.status_code == 201
    assert r.json()["user"]["role"] == "user"


def test_aliases_are_unique(client):
    a = register(client, email="a@example.com").json()["user"]["anon_alias"]
    b = register(client, email="b@example.com").json()["user"]["anon_alias"]
    assert a != b


def test_login_success_and_me(client):
    register(client)
    r = client.post("/api/auth/login", json={"email": "sara@example.com", "password": "Passw0rd!x"})
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "sara@example.com"


def test_login_wrong_password(client):  # TC-03
    register(client)
    r = client.post("/api/auth/login", json={"email": "sara@example.com", "password": "wrong-pass"})
    assert r.status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401
    bad = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-token"})
    assert bad.status_code == 401


def test_disabled_user_blocked(client, db_session):
    token = register(client).json()["access_token"]
    user = db_session.query(User).one()
    user.is_active = False
    db_session.commit()
    r = client.post("/api/auth/login", json={"email": "sara@example.com", "password": "Passw0rd!x"})
    assert r.status_code == 403
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 403


def test_require_role_blocks_wrong_role(client, db_session):  # TC-04
    @app.get("/api/_test/therapist-only")
    def _therapist_only(user=Depends(require_role(Role.THERAPIST))):
        return {"ok": True}

    # Move it before the frontend catch-all route (present when frontend/dist exists).
    app.router.routes.insert(0, app.router.routes.pop())
    try:
        token = register(client).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        assert client.get("/api/_test/therapist-only", headers=headers).status_code == 403

        user = db_session.query(User).one()
        user.role = Role.THERAPIST
        db_session.commit()
        assert client.get("/api/_test/therapist-only", headers=headers).status_code == 200
    finally:
        app.router.routes = [r for r in app.router.routes if getattr(r, "path", "") != "/api/_test/therapist-only"]


def test_login_accepts_local_domain_accounts(client, db_session):
    """Seeded admin accounts may use a .local domain; login must not reject them with 422."""
    from app.accounts import create_user
    create_user(db_session, email="admin@uns.local", password="Admin-pass-123",
                display_name="Admin", role=Role.ADMIN)
    db_session.commit()
    r = client.post("/api/auth/login", json={"email": "Admin@Uns.local", "password": "Admin-pass-123"})
    assert r.status_code == 200
    assert r.json()["user"]["role"] == "admin"
