"""Therapist flag review: FR-16..FR-18 (TC-14), privacy and role checks."""
import pytest

from app.ai.service import get_ai_service
from app.main import app
from app.models import RiskFlag
from seed.seed import seed_exercises
from tests.helpers import auth, therapist
from tests.test_chat import FakeAI, new_session, send


@pytest.fixture()
def flagged(client, db_session):
    """A user with one flagged session and one unflagged session."""
    seed_exercises(db_session)
    db_session.commit()
    app.dependency_overrides[get_ai_service] = lambda: FakeAI()
    h = auth(client, email="user@example.com")
    private_sid = new_session(client, h)
    send(client, h, private_sid, "secret normal chat")
    sid = new_session(client, h)
    send(client, h, sid, "قبلها كنت كويس")
    send(client, h, sid, "بفكر في الانتحار")
    return {"user": h, "sid": sid, "private_sid": private_sid}


def test_list_and_detail_only_flagged_session(client, db_session, flagged):
    t = therapist(client, db_session)
    flags = client.get("/api/therapist/flags", headers=t).json()
    assert len(flags) == 1
    f = flags[0]
    assert f["status"] == "open" and f["source"] == "keyword"
    assert f["user_alias"].startswith("Anonymous-") and f["user_language"] == "ar"
    assert "user@example.com" not in str(f)

    detail = client.get(f"/api/therapist/flags/{f['id']}", headers=t).json()
    contents = [m["content"] for m in detail["messages"]]
    assert "بفكر في الانتحار" in contents and "قبلها كنت كويس" in contents
    assert "secret normal chat" not in contents               # other sessions stay private
    assert detail["messages"][0]["emotion"] is not None or detail["messages"][0]["sender"] == "bot"


def test_review_and_close(client, db_session, flagged):  # TC-14
    t = therapist(client, db_session)
    fid = client.get("/api/therapist/flags", headers=t).json()[0]["id"]
    r = client.patch(f"/api/therapist/flags/{fid}", json={"status": "reviewed", "reply": "تواصل معانا"}, headers=t)
    body = r.json()
    assert r.status_code == 200 and body["status"] == "reviewed" and body["reviewed_at"]
    assert body["therapist_id"] is not None and body["therapist_reply"] == "تواصل معانا"
    first_reviewed = body["reviewed_at"]

    r = client.patch(f"/api/therapist/flags/{fid}", json={"status": "closed"}, headers=t).json()
    assert r["status"] == "closed" and r["therapist_reply"] == "تواصل معانا"
    assert r["reviewed_at"] == first_reviewed
    assert client.get("/api/therapist/flags", headers=t).json() == []          # default: open only
    assert len(client.get("/api/therapist/flags?status=closed", headers=t).json()) == 1


def test_cannot_reopen(client, db_session, flagged):
    t = therapist(client, db_session)
    fid = db_session.query(RiskFlag).one().id
    assert client.patch(f"/api/therapist/flags/{fid}", json={"status": "open"}, headers=t).status_code == 422


def test_users_cannot_access_therapist_api(client, flagged):
    h = flagged["user"]
    assert client.get("/api/therapist/flags", headers=h).status_code == 403
    assert client.get("/api/therapist/flags/1", headers=h).status_code == 403


def test_unknown_flag_404(client, db_session):
    t = therapist(client, db_session)
    assert client.get("/api/therapist/flags/999", headers=t).status_code == 404


def test_queue_counts_open_and_overdue(client, db_session, flagged):
    from datetime import datetime, timedelta, timezone
    t = therapist(client, db_session)
    q = client.get("/api/therapist/queue", headers=t).json()
    assert q["open_count"] == 1 and q["overdue_count"] == 0 and q["target_minutes"] == 60
    flag = db_session.query(RiskFlag).one()
    flag.created_at = datetime.now(timezone.utc) - timedelta(hours=2)
    db_session.commit()
    assert client.get("/api/therapist/queue", headers=t).json()["overdue_count"] == 1
    client.patch(f"/api/therapist/flags/{flag.id}", json={"status": "reviewed"}, headers=t)
    assert client.get("/api/therapist/queue", headers=t).json()["open_count"] == 0


def test_queue_is_therapist_only(client, flagged):
    assert client.get("/api/therapist/queue", headers=flagged["user"]).status_code == 403
