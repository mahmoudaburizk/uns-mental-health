"""Exercises, mood and progress: TC-10, TC-11, TC-16 from report 4.3.1."""
from datetime import date

import pytest

from app.models import Exercise, MoodEntry, Role, User
from app.routers import wellness
from seed.seed import seed_exercises
from tests.conftest import register
from tests.test_chat import FakeAI, new_session, send
from app.ai.service import get_ai_service
from app.main import app
from app.models import Emotion


@pytest.fixture()
def seeded(db_session):
    seed_exercises(db_session)
    db_session.commit()


@pytest.fixture()
def day(monkeypatch):
    """Control what 'today' is."""
    current = {"d": date(2026, 12, 4)}
    monkeypatch.setattr(wellness, "today", lambda: current["d"])
    return current


def auth(client, email="sara@example.com", **kw):
    token = register(client, email=email, **kw).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ---------- exercises ----------

def test_list_and_filter_exercises_localized(client, seeded):  # TC-16
    ar = auth(client, language="ar")
    en = auth(client, email="e@example.com", language="en")
    all_ar = client.get("/api/exercises", headers=ar).json()
    assert len(all_ar) == 18
    anx_en = client.get("/api/exercises?emotion=anxiety", headers=en).json()
    assert len(anx_en) == 3 and all(e["target_emotion"] == "anxiety" for e in anx_en)
    first_id = anx_en[0]["id"]
    title_ar = next(e["title"] for e in all_ar if e["id"] == first_id)
    assert title_ar != anx_en[0]["title"]


def test_exercise_detail_steps(client, seeded):
    h = auth(client, language="en")
    ex_id = client.get("/api/exercises", headers=h).json()[0]["id"]
    body = client.get(f"/api/exercises/{ex_id}", headers=h).json()
    assert len(body["steps"]) >= 3
    assert not body["steps"][0][0].isdigit()           # numbering stripped


def test_inactive_exercise_hidden(client, db_session, seeded):
    h = auth(client)
    ex = db_session.query(Exercise).first()
    ex.is_active = False
    db_session.commit()
    assert len(client.get("/api/exercises", headers=h).json()) == 17
    assert client.get(f"/api/exercises/{ex.id}", headers=h).status_code == 404


def test_complete_recommended_exercise(client, seeded):  # TC-10
    ai = FakeAI(emotion=Emotion.STRESS)
    app.dependency_overrides[get_ai_service] = lambda: ai
    h = auth(client)
    sid = new_session(client, h)
    rec = send(client, h, sid, "مضغوط").json()["exercises"]
    ue_id = rec[0]["user_exercise_id"]

    mine = client.get("/api/me/exercises?status=recommended", headers=h).json()
    assert len(mine) == len(rec)

    done = client.post(f"/api/me/exercises/{ue_id}/complete", headers=h).json()
    assert done["status"] == "completed" and done["completed_at"]
    again = client.post(f"/api/me/exercises/{ue_id}/complete", headers=h).json()
    assert again["completed_at"] == done["completed_at"]   # idempotent
    assert len(client.get("/api/me/exercises?status=completed", headers=h).json()) == 1


def test_cannot_complete_someone_elses_exercise(client, seeded):
    app.dependency_overrides[get_ai_service] = lambda: FakeAI()
    a = auth(client, email="a@example.com")
    b = auth(client, email="b@example.com")
    sid = new_session(client, a)
    ue_id = send(client, a, sid, "x").json()["exercises"][0]["user_exercise_id"]
    assert client.post(f"/api/me/exercises/{ue_id}/complete", headers=b).status_code == 404


def test_log_exercise_from_library(client, seeded):
    h = auth(client)
    ex_id = client.get("/api/exercises", headers=h).json()[0]["id"]
    r = client.post("/api/me/exercises", json={"exercise_id": ex_id}, headers=h)
    assert r.status_code == 201 and r.json()["status"] == "completed"
    assert client.post("/api/me/exercises", json={"exercise_id": 9999}, headers=h).status_code == 404


# ---------- mood ----------

def test_mood_upsert_same_day(client, db_session, day):  # TC-11
    h = auth(client)
    assert client.put("/api/mood/today", json={"score": 2, "note": "tired"}, headers=h).status_code == 200
    r = client.put("/api/mood/today", json={"score": 4}, headers=h)
    assert r.json() == {"entry_date": "2026-12-04", "score": 4, "note": None}
    assert db_session.query(MoodEntry).count() == 1


def test_mood_validation(client, day):
    h = auth(client)
    assert client.put("/api/mood/today", json={"score": 0}, headers=h).status_code == 422
    assert client.put("/api/mood/today", json={"score": 6}, headers=h).status_code == 422


def test_mood_history_window(client, day):
    h = auth(client)
    for d, score in [(1, 2), (3, 3), (4, 5)]:
        day["d"] = date(2026, 12, d)
        client.put("/api/mood/today", json={"score": score}, headers=h)
    hist = client.get("/api/mood?days=3", headers=h).json()
    assert [m["entry_date"] for m in hist] == ["2026-12-03", "2026-12-04"]
    assert len(client.get("/api/mood", headers=h).json()) == 3


# ---------- progress ----------

def test_progress_summary(client, day, seeded):
    ai = FakeAI(emotion=Emotion.SADNESS)
    app.dependency_overrides[get_ai_service] = lambda: ai
    h = auth(client)
    for d, score in [(2, 2), (3, 3), (4, 4)]:
        day["d"] = date(2026, 12, d)
        client.put("/api/mood/today", json={"score": score}, headers=h)
    sid = new_session(client, h)
    rec = send(client, h, sid, "حزين").json()["exercises"]
    ai.emotion = Emotion.JOY
    send(client, h, sid, "أحسن شوية")
    client.post(f"/api/me/exercises/{rec[0]['user_exercise_id']}/complete", headers=h)

    p = client.get("/api/progress", headers=h).json()
    assert p["mood_entries"] == 3 and p["mood_average"] == 3.0
    assert p["mood_streak_days"] == 3
    assert p["emotion_counts"]["sadness"] == 1 and p["emotion_counts"]["joy"] == 1
    assert p["emotion_counts"]["anger"] == 0
    assert p["exercises_recommended"] == 6 and p["exercises_completed"] == 1
    assert p["completion_rate"] == round(1 / 6, 2)


def test_progress_empty_user(client, day):
    h = auth(client)
    p = client.get("/api/progress", headers=h).json()
    assert p["mood_average"] is None and p["completion_rate"] is None and p["mood_streak_days"] == 0


def test_streak_continues_from_yesterday(client, day):
    h = auth(client)
    for d in (2, 3):
        day["d"] = date(2026, 12, d)
        client.put("/api/mood/today", json={"score": 3}, headers=h)
    day["d"] = date(2026, 12, 4)                        # nothing logged today yet
    assert client.get("/api/progress", headers=h).json()["mood_streak_days"] == 2
    day["d"] = date(2026, 12, 6)                        # missed a day
    assert client.get("/api/progress", headers=h).json()["mood_streak_days"] == 0


def test_therapist_has_no_mood_endpoints(client, db_session, day):
    h = auth(client)
    db_session.query(User).one().role = Role.THERAPIST
    db_session.commit()
    assert client.put("/api/mood/today", json={"score": 3}, headers=h).status_code == 403
    assert client.get("/api/exercises", headers=h).status_code == 200   # library is readable by any role
