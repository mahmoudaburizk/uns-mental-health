"""End-to-end journey (report 4.2.4 main scenario) through the public API only.

One user, one therapist and one admin go through the whole MVP in order:
register -> chat (crisis) -> therapist reply -> user sees reply -> exercise ->
mood -> progress -> community + report -> admin stats -> delete account.
The LLM is faked; everything else (DB, routers, recommender, keyword check) is real.
"""
from app.ai.service import get_ai_service
from app.main import app
from app.models import Emotion, Role, RiskLevel
from tests.helpers import auth, make_role
from tests.test_chat import FakeAI
from seed.seed import seed_exercises


def test_full_user_journey(client, db_session):
    seed_exercises(db_session)
    db_session.commit()
    ai = FakeAI(emotion=Emotion.SADNESS, risk=RiskLevel.LOW, reply="I'm here with you.")
    app.dependency_overrides[get_ai_service] = lambda: ai

    # 1. User registers (Arabic UI) and opens a chat.
    user = auth(client, email="journey@example.com", language="ar")
    sid = client.post("/api/sessions", json={}, headers=user).json()["id"]

    # 2. An ordinary sad message: reply + up to 3 exercises, no crisis.
    r = client.post(f"/api/sessions/{sid}/messages", json={"content": "I feel very lonely lately"}, headers=user)
    assert r.status_code == 201
    body = r.json()
    assert body["crisis_notice"] is None
    assert body["user_message"]["emotion"] == "sadness"
    assert 1 <= len(body["exercises"]) <= 3

    # 3. A crisis message in Egyptian Arabic: the keyword check flags it even though the LLM said "low".
    r = client.post(f"/api/sessions/{sid}/messages", json={"content": "تعبت ومش عايز أعيش خلاص"}, headers=user)
    assert r.status_code == 201
    assert r.json()["crisis_notice"] is not None
    assert r.json()["user_message"]["risk_level"] == "high"

    # 4. Therapist sees the open flag, without the user's email or name.
    doc = auth(client, email="doc@example.com")
    make_role(db_session, "doc@example.com", Role.THERAPIST)
    flags = client.get("/api/therapist/flags", headers=doc).json()
    assert len(flags) == 1 and flags[0]["source"] == "keyword"
    detail = client.get(f"/api/therapist/flags/{flags[0]['id']}", headers=doc).json()
    assert "journey@example.com" not in str(detail)
    assert len(detail["messages"]) == 4                      # 2 user + 2 bot messages of this session

    # 5. Therapist replies and closes the case; the user sees the reply.
    r = client.patch(f"/api/therapist/flags/{flags[0]['id']}",
                     json={"status": "closed", "reply": "We are here for you."}, headers=doc)
    assert r.status_code == 200
    mine = client.get("/api/users/me/flags", headers=user).json()
    assert mine[0]["status"] == "closed" and mine[0]["therapist_reply"] == "We are here for you."

    # 6. User completes one recommended exercise and logs today's mood.
    recs = client.get("/api/me/exercises?status=recommended", headers=user).json()
    assert recs
    r = client.post(f"/api/me/exercises/{recs[0]['id']}/complete", headers=user)
    assert r.json()["status"] == "completed"
    assert client.put("/api/mood/today", json={"score": 2}, headers=user).status_code == 200

    # 7. Progress reflects the journey.
    p = client.get("/api/progress?days=7", headers=user).json()
    assert p["mood_entries"] == 1 and p["mood_average"] == 2
    assert p["exercises_completed"] == 1
    assert p["emotion_counts"]["sadness"] == 2

    # 8. Community: post, another user comments and reports it; feed shows aliases only.
    post = client.post("/api/posts", json={"content": "Today was hard but I'm trying."}, headers=user).json()
    other = auth(client, email="other@example.com")
    assert client.post(f"/api/posts/{post['id']}/comments", json={"content": "Proud of you"}, headers=other).status_code == 201
    assert client.post("/api/reports", json={"post_id": post["id"], "reason": "test"}, headers=other).status_code == 201
    feed = client.get("/api/posts", headers=other).json()
    assert feed[0]["author"].startswith("Anonymous-") and "journey@example.com" not in str(feed)

    # 9. Admin dashboard counts everything.
    admin = auth(client, email="admin@example.com")
    make_role(db_session, "admin@example.com", Role.ADMIN)
    stats = client.get("/api/admin/stats", headers=admin).json()
    assert stats["open_flags"] == 0 and stats["pending_reports"] == 1
    assert stats["posts"] == 1 and stats["comments"] == 1 and stats["messages"] == 4

    # 10. User deletes the account; the token stops working.
    assert client.delete("/api/users/me", headers=user).status_code == 204
    assert client.get("/api/auth/me", headers=user).status_code == 401
    assert client.get("/api/admin/stats", headers=admin).json()["messages"] == 0
