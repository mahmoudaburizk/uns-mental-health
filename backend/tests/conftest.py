"""Test fixtures: a fresh database for every test.

The tests use a throwaway PostgreSQL database: TEST_DATABASE_URL, or by default the local
database "uns_test". All tables are created before and dropped after each test.
"""
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db, make_engine
from app.main import app
from app.ratelimit import limiter


TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://uns:uns-local-only@localhost:5432/uns_test")


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture()
def db_session():
    engine = make_engine(TEST_DATABASE_URL)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture()
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register(client, email="sara@example.com", password="Passw0rd!x", **extra):
    body = {
        "email": email,
        "password": password,
        "display_name": "Sara",
        "language": "ar",
        "accepted_terms": True,
    }
    body.update(extra)
    return client.post("/api/auth/register", json=body)
