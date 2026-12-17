"""Admin: stats endpoint (FR-22) and the SQLAdmin panel (FR-19..FR-21)."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

import app.admin as admin_module
from app.accounts import create_user
from app.database import Base, make_engine
from tests.conftest import TEST_DATABASE_URL
from app.models import Comment, Post, Report, ReportStatus, Role, User
from app.security import verify_password
from tests.helpers import auth, make_role


def test_stats(client, db_session):
    h = auth(client, email="admin@example.com")
    auth(client, email="u1@example.com")
    make_role(db_session, "admin@example.com", Role.ADMIN)
    r = client.get("/api/admin/stats", headers=h)
    assert r.status_code == 200
    body = r.json()
    assert body["users_by_role"] == {"user": 1, "therapist": 0, "admin": 1}
    assert body["open_flags"] == 0 and body["pending_reports"] == 0


def test_stats_forbidden_for_users(client):
    assert client.get("/api/admin/stats", headers=auth(client)).status_code == 403


# ---------- SQLAdmin panel ----------

ADMIN_PW = "Adm1n-pass-123"


@pytest.fixture()
def panel():
    engine = make_engine(TEST_DATABASE_URL)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session() as db:
        create_user(db, "boss@example.com", ADMIN_PW, "Boss", role=Role.ADMIN)
        create_user(db, "plain@example.com", "Passw0rd!x", "Plain")
        db.commit()
    previous = admin_module._session_factory
    test_app = FastAPI()
    admin_module.mount_admin(test_app, engine=engine, session_maker=Session)
    with TestClient(test_app) as c:
        yield c, Session
    admin_module._session_factory = previous
    Base.metadata.drop_all(engine)
    engine.dispose()


def login(c, email, password):
    return c.post("/admin/login", data={"username": email, "password": password}, follow_redirects=False)


def test_panel_requires_admin(panel):
    c, _ = panel
    assert c.get("/admin/user/list", follow_redirects=False).status_code in (302, 303)
    login(c, "plain@example.com", "Passw0rd!x")
    assert c.get("/admin/user/list", follow_redirects=False).status_code in (302, 303)
    login(c, "boss@example.com", "wrong")
    assert c.get("/admin/user/list", follow_redirects=False).status_code in (302, 303)


def test_admin_can_list_and_create_therapist(panel):
    c, Session = panel
    login(c, "boss@example.com", ADMIN_PW)
    page = c.get("/admin/user/list")
    assert page.status_code == 200 and "plain@example.com" in page.text
    assert "$2b$" not in page.text                            # no password hashes in the list

    r = c.post("/admin/user/create", data={
        "email": "Doc@Example.com", "password_hash": "Therapist-123",
        "display_name": "Dr. Mona", "role": "therapist", "language": "ar", "is_active": "y",
    }, follow_redirects=False)
    assert r.status_code in (302, 303), r.text[:500]
    with Session() as db:
        doc = db.query(User).filter_by(email="doc@example.com").one()
        assert doc.role == Role.THERAPIST
        assert verify_password("Therapist-123", doc.password_hash)
        assert doc.anon_alias.startswith("Anonymous-")


def test_hide_content_action(panel):
    c, Session = panel
    with Session() as db:
        plain = db.query(User).filter_by(email="plain@example.com").one()
        post = Post(user_id=plain.id, content="bad post")
        db.add(post)
        db.flush()
        comment = Comment(post_id=post.id, user_id=plain.id, content="ok comment")
        db.add(comment)
        db.flush()
        r1 = Report(reporter_id=plain.id, post_id=post.id, reason="spam")
        r2 = Report(reporter_id=plain.id, comment_id=comment.id, reason="meh")
        db.add_all([r1, r2])
        db.commit()
        ids = (r1.id, r2.id, post.id, comment.id)
    login(c, "boss@example.com", ADMIN_PW)
    assert c.get(f"/admin/report/action/hide-content?pks={ids[0]}", follow_redirects=False).status_code == 302
    assert c.get(f"/admin/report/action/dismiss?pks={ids[1]}", follow_redirects=False).status_code == 302
    with Session() as db:
        assert db.get(Post, ids[2]).is_hidden is True
        assert db.get(Comment, ids[3]).is_hidden is False
        assert all(r.status == ReportStatus.RESOLVED for r in db.query(Report))
