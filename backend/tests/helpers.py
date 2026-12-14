"""Shared helpers for API tests."""
from app.models import Role, User
from tests.conftest import register


def auth(client, email="sara@example.com", **kw):
    token = register(client, email=email, **kw).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_role(db_session, email, role):
    user = db_session.query(User).filter_by(email=email).one()
    user.role = role
    db_session.commit()
    return user


def therapist(client, db_session, email="doc@example.com"):
    h = auth(client, email=email)
    make_role(db_session, email, Role.THERAPIST)
    return h
