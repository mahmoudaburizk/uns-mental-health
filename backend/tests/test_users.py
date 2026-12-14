"""Account endpoints: FR-03, FR-14, FR-15 (TC-15)."""
from app.ai.service import get_ai_service
from app.main import app
from app.models import ChatSession, Message, MoodEntry, Post, RiskFlag, User
from seed.seed import seed_exercises
from tests.helpers import auth, therapist
from tests.test_chat import FakeAI, new_session, send


def test_update_language_and_name(client):
    h = auth(client)
    r = client.patch("/api/users/me", json={"language": "en", "display_name": " Sara M "}, headers=h)
    assert r.status_code == 200
    assert r.json()["language"] == "en" and r.json()["display_name"] == "Sara M"
    assert client.patch("/api/users/me", json={"language": "fr"}, headers=h).status_code == 422


def test_delete_account_removes_everything(client, db_session):  # TC-15
    seed_exercises(db_session)
    db_session.commit()
    app.dependency_overrides[get_ai_service] = lambda: FakeAI()
    h = auth(client)
    sid = new_session(client, h)
    send(client, h, sid, "بفكر في الانتحار")
    client.put("/api/mood/today", json={"score": 2}, headers=h)
    client.post("/api/posts", json={"content": "hello"}, headers=h)

    assert client.delete("/api/users/me", headers=h).status_code == 204
    for model in (User, ChatSession, Message, RiskFlag, MoodEntry, Post):
        assert db_session.query(model).count() == 0, model.__name__
    assert client.get("/api/auth/me", headers=h).status_code == 401   # token no longer valid


def test_my_flags_shows_therapist_reply(client, db_session):  # TC-14 (user side)
    seed_exercises(db_session)
    db_session.commit()
    app.dependency_overrides[get_ai_service] = lambda: FakeAI()
    h = auth(client)
    sid = new_session(client, h)
    send(client, h, sid, "أنا عايز أموت")
    flags = client.get("/api/users/me/flags", headers=h).json()
    assert len(flags) == 1 and flags[0]["status"] == "open" and flags[0]["therapist_reply"] is None

    t = therapist(client, db_session)
    client.patch(f"/api/therapist/flags/{flags[0]['id']}",
                 json={"status": "closed", "reply": "أنا هنا علشانك"}, headers=t)
    flags = client.get("/api/users/me/flags", headers=h).json()
    assert flags[0]["status"] == "closed" and flags[0]["therapist_reply"] == "أنا هنا علشانك"
    assert flags[0]["session_id"] == sid
