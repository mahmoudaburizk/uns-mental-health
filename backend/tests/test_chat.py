"""Chat flow tests: TC-05..TC-08 from report 4.3.1. The LLM is replaced by a fake."""
import pytest

from app.ai.service import AnalysisResult, LLMError, get_ai_service
from app.main import app
from app.models import Emotion, FlagSource, Message, RiskFlag, RiskLevel, Role, User, UserExercise
from seed.seed import seed_exercises
from tests.conftest import register


class FakeAI:
    def __init__(self, emotion=Emotion.ANXIETY, risk=RiskLevel.LOW, reply="reply", error=False):
        self.emotion, self.risk, self.reply, self.error = emotion, risk, reply, error
        self.calls = []

    def analyze(self, text, history, language):
        self.calls.append((text, list(history), language))
        if self.error:
            raise LLMError("down")
        return AnalysisResult(self.emotion, self.risk, self.reply)


@pytest.fixture()
def fake_ai(db_session):
    seed_exercises(db_session)
    db_session.commit()
    ai = FakeAI()
    app.dependency_overrides[get_ai_service] = lambda: ai
    yield ai


def auth(client, email="sara@example.com", **kw):
    token = register(client, email=email, **kw).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def new_session(client, headers):
    r = client.post("/api/sessions", json={}, headers=headers)
    assert r.status_code == 201
    return r.json()["id"]


def send(client, headers, sid, text):
    return client.post(f"/api/sessions/{sid}/messages", json={"content": text}, headers=headers)


def test_send_message_full_flow(client, db_session, fake_ai):  # TC-06
    h = auth(client)
    sid = new_session(client, h)
    r = send(client, h, sid, "قلقان من الامتحان")
    assert r.status_code == 201
    body = r.json()
    assert body["user_message"]["emotion"] == "anxiety"
    assert body["bot_message"]["content"] == "reply"
    assert body["crisis_notice"] is None
    assert 1 <= len(body["exercises"]) <= 3
    assert {e["approach"] for e in body["exercises"]} == {"CBT", "DBT"}
    assert all(any("؀" <= ch <= "ۿ" for ch in e["title"]) for e in body["exercises"])  # Arabic titles
    assert db_session.query(RiskFlag).count() == 0
    history = client.get(f"/api/sessions/{sid}/messages", headers=h).json()
    assert [m["sender"] for m in history] == ["user", "bot"]
    sessions = client.get("/api/sessions", headers=h).json()
    assert sessions[0]["title"] == "قلقان من الامتحان"


def test_history_is_sent_as_context(client, fake_ai):
    h = auth(client)
    sid = new_session(client, h)
    send(client, h, sid, "first")
    send(client, h, sid, "second")
    text, history, language = fake_ai.calls[-1]
    assert text == "second"
    assert history == [("user", "first"), ("assistant", "reply")]
    assert language == "ar"


def test_exercises_not_repeated_within_24h(client, db_session, fake_ai):
    h = auth(client)
    sid = new_session(client, h)
    first = send(client, h, sid, "a").json()["exercises"]
    second = send(client, h, sid, "b").json()["exercises"]
    assert len(first) == 3 and second == []          # only 3 anxiety exercises exist
    assert db_session.query(UserExercise).count() == 3


def test_crisis_keyword_overrides_llm(client, db_session, fake_ai):  # TC-07
    fake_ai.risk = RiskLevel.NONE
    h = auth(client)
    sid = new_session(client, h)
    body = send(client, h, sid, "أنا عايز أموت").json()
    assert body["user_message"]["risk_level"] == "high"
    assert body["crisis_notice"]["message"].startswith("إذا")
    flag = db_session.query(RiskFlag).one()
    assert flag.source == FlagSource.KEYWORD and flag.status.value == "open"


def test_llm_high_risk_creates_flag(client, db_session, fake_ai):
    fake_ai.risk = RiskLevel.HIGH
    h = auth(client, language="en")
    sid = new_session(client, h)
    body = send(client, h, sid, "I can't go on like this").json()
    assert body["crisis_notice"]["message"].startswith("If you are in danger")
    assert db_session.query(RiskFlag).one().source == FlagSource.LLM


def test_llm_down_uses_fallback(client, db_session, fake_ai):  # TC-08
    fake_ai.error = True
    h = auth(client, language="en")
    sid = new_session(client, h)
    r = send(client, h, sid, "hello")
    assert r.status_code == 201
    assert "temporary technical problem" in r.json()["bot_message"]["content"]
    assert r.json()["user_message"]["emotion"] == "neutral"


def test_llm_down_still_catches_crisis(client, db_session, fake_ai):
    fake_ai.error = True
    h = auth(client)
    sid = new_session(client, h)
    body = send(client, h, sid, "بفكر في الانتحار").json()
    assert body["crisis_notice"] is not None
    assert db_session.query(RiskFlag).count() == 1


def test_cannot_access_other_users_session(client, fake_ai):  # TC-05
    a = auth(client, email="a@example.com")
    b = auth(client, email="b@example.com")
    sid = new_session(client, a)
    assert client.get(f"/api/sessions/{sid}/messages", headers=b).status_code == 404
    assert send(client, b, sid, "hi").status_code == 404
    assert client.get("/api/sessions", headers=b).json() == []


def test_blank_message_rejected(client, fake_ai):
    h = auth(client)
    sid = new_session(client, h)
    assert send(client, h, sid, "   ").status_code == 422


def test_therapist_cannot_chat(client, db_session, fake_ai):
    h = auth(client)
    db_session.query(User).one().role = Role.THERAPIST
    db_session.commit()
    assert client.post("/api/sessions", json={}, headers=h).status_code == 403
