"""LLM output validation, message building and crisis keywords (no network, no cost)."""
import pytest

from app.ai.crisis_keywords import keyword_risk_check
from app.ai.service import LLMError, build_messages, parse_analysis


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
