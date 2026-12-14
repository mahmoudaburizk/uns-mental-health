"""GeminiService with a fake google-genai client (no network, no cost)."""
from types import SimpleNamespace

import pytest

from app.ai import service as ai_service
from app.ai.service import GeminiService, LLMError
from app.config import settings
from app.models import Emotion, RiskLevel

GOOD = '{"emotion": "anxiety", "risk_level": "low", "reply": "خد نفس عميق"}'


class FakeModels:
    def __init__(self, text=GOOD, reason="STOP", error=None, fail_times=None):
        self.text, self.reason, self.error, self.calls = text, reason, error, []
        self.fail_times = fail_times   # None = always raise `error`; N = only the first N calls

    def generate_content(self, model, contents, config):
        self.calls.append((model, contents, config))
        if self.error and (self.fail_times is None or len(self.calls) <= self.fail_times):
            raise self.error
        cand = SimpleNamespace(finish_reason=SimpleNamespace(name=self.reason) if self.reason else None)
        return SimpleNamespace(candidates=[cand], text=self.text)


def svc(models):
    return GeminiService(SimpleNamespace(models=models))


def test_gemini_parses_json_and_maps_roles():
    models = FakeModels()
    r = svc(models).analyze("قلقان", [("user", "hi"), ("assistant", "hello")], "ar")
    assert (r.emotion, r.risk_level, r.reply) == (Emotion.ANXIETY, RiskLevel.LOW, "خد نفس عميق")
    _, contents, config = models.calls[0]
    assert [c.role for c in contents] == ["user", "model", "user"]
    assert config.response_mime_type == "application/json"


@pytest.mark.parametrize("models", [
    FakeModels(reason="SAFETY"),                 # blocked crisis content -> fallback (keyword check still runs)
    FakeModels(reason="MAX_TOKENS"),
    FakeModels(text="not json"),
    FakeModels(text=""),
    FakeModels(error=TimeoutError("slow")),
])
def test_gemini_failures_raise_llmerror(models):
    with pytest.raises(LLMError):
        svc(models).analyze("x", [], "en")


def test_missing_key_raises_llmerror(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")
    with pytest.raises(LLMError):
        GeminiService().analyze("x", [], "en")


@pytest.mark.parametrize("key,vertex", [("AQ.fake", False), ("AIzaFake", False), ("AQ.fake", True)])
def test_ai_studio_by_default_vertex_only_when_set(monkeypatch, key, vertex):
    from google import genai
    seen = {}
    monkeypatch.setattr(genai, "Client", lambda **kw: seen.update(kw) or SimpleNamespace())
    monkeypatch.setattr(settings, "gemini_api_key", key)
    monkeypatch.setattr(settings, "gemini_vertex", vertex)
    GeminiService().client
    assert seen["vertexai"] is vertex and seen["api_key"] == key


def test_provider_switch(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "gemini")
    assert isinstance(ai_service.make_ai_service(), GeminiService)
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    assert isinstance(ai_service.make_ai_service(), ai_service.AIService)


class FakeServerError(Exception):
    code = 503


@pytest.fixture()
def no_retry_wait(monkeypatch):
    monkeypatch.setattr(ai_service, "RETRY_DELAY_SECONDS", 0)


def test_gemini_retries_once_after_server_error(no_retry_wait):
    models = FakeModels(error=FakeServerError("overloaded"), fail_times=1)
    r = svc(models).analyze("x", [], "en")
    assert r.emotion == Emotion.ANXIETY and len(models.calls) == 2


def test_gemini_gives_up_after_retries(no_retry_wait):
    models = FakeModels(error=FakeServerError("down"))
    with pytest.raises(LLMError):
        svc(models).analyze("x", [], "en")
    assert len(models.calls) == 1 + settings.llm_retries


def test_gemini_does_not_retry_timeouts(no_retry_wait):
    models = FakeModels(error=TimeoutError("slow"))
    with pytest.raises(LLMError):
        svc(models).analyze("x", [], "en")
    assert len(models.calls) == 1
