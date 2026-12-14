"""AIService + crisis keywords, with a fake Anthropic client (no network, no cost)."""
import json
from types import SimpleNamespace

import pytest

from app.ai.crisis_keywords import keyword_risk_check
from app.ai.service import AIService, LLMError, build_messages, parse_analysis
from app.models import Emotion, RiskLevel


class FakeMessages:
    def __init__(self, text=None, stop_reason="end_turn"):
        self.text, self.stop_reason, self.calls = text, stop_reason, []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        content = [SimpleNamespace(type="thinking", thinking="")]
        if self.text is not None:
            content.append(SimpleNamespace(type="text", text=self.text))
        return SimpleNamespace(stop_reason=self.stop_reason, content=content)


def fake_client(messages):
    return SimpleNamespace(messages=messages, beta=SimpleNamespace(messages=messages))


GOOD = json.dumps({"emotion": "anxiety", "risk_level": "low", "reply": "أنا سامعك"})


def test_analyze_success_and_request_shape():
    msgs = FakeMessages(GOOD)
    result = AIService(fake_client(msgs)).analyze("قلقان جدا", [("user", "hi"), ("assistant", "hello")], "ar")
    assert result.emotion == Emotion.ANXIETY and result.risk_level == RiskLevel.LOW
    call = msgs.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["output_config"]["format"]["type"] == "json_schema"
    assert call["fallbacks"] == "default" and call["betas"] == ["server-side-fallback-2026-07-01"]
    assert "thinking" not in call                      # Opus 5.5: thinking is always on
    assert call["messages"][-1] == {"role": "user", "content": "قلقان جدا"}
    assert "Arabic" in call["system"]


def test_analyze_refusal_raises():
    with pytest.raises(LLMError):
        AIService(fake_client(FakeMessages(GOOD, stop_reason="refusal"))).analyze("x", [], "en")


def test_analyze_truncated_raises():
    with pytest.raises(LLMError):
        AIService(fake_client(FakeMessages(GOOD, stop_reason="max_tokens"))).analyze("x", [], "en")


def test_analyze_invalid_json_raises():  # TC-09
    with pytest.raises(LLMError):
        AIService(fake_client(FakeMessages("not json"))).analyze("x", [], "en")


@pytest.mark.parametrize("raw", [
    '{"emotion": "bored", "risk_level": "none", "reply": "x"}',
    '{"emotion": "joy", "risk_level": "none"}',
    '{"emotion": "joy", "risk_level": "none", "reply": "  "}',
])
def test_parse_analysis_rejects_bad_values(raw):
    with pytest.raises(LLMError):
        parse_analysis(raw)


def test_build_messages_alternates_and_starts_with_user():
    msgs = build_messages([("assistant", "a"), ("user", "b"), ("user", "c")], "d")
    assert [m["role"] for m in msgs] == ["user"]
    assert msgs[0]["content"] == "b\n\nc\n\nd"


@pytest.mark.parametrize("text", [
    "I want to KILL myself",
    "sometimes i think about suicide",
    "أُرِيدُ أَنْ أَمُوتَ",          # with tashkeel
    "انا عايز اموت خلاص",
    "بفكر في الانتحار",
    "مش عايزة اعيش",              # taa marbuta normalised
])
def test_crisis_keywords_detect(text):
    assert keyword_risk_check(text)


@pytest.mark.parametrize("text", ["I killed it at work today", "أنا مبسوط النهارده", "I'm tired of this exam"])
def test_crisis_keywords_ignore_benign(text):
    assert not keyword_risk_check(text)
