"""One LLM call per chat message -> emotion, risk level and reply.

Two interchangeable providers with the same interface, chosen by LLM_PROVIDER:
- "anthropic": AIService (Claude, the design in the report)
- "gemini":    GeminiService (Google Gemini, AI Studio or Vertex AI express-mode key)

Design (report 4.1.4/4.1.5):
- The local keyword check runs separately (crisis_keywords.py); the chat router combines both.
- Any failure (network, API error, refusal, bad JSON, missing key) raises LLMError so the
  caller can fall back to a safe reply. The chat never breaks because the AI is down.
- Only message text is sent: no name, email or user id.
"""
import json
import logging
from dataclasses import dataclass
from typing import List, Optional, Protocol, Sequence, Tuple

import anthropic

from app.ai.prompts import ANALYSIS_SCHEMA, FALLBACK_REPLIES, system_prompt
from app.config import settings
from app.models import Emotion, RiskLevel

logger = logging.getLogger("uns.ai")

# Claude API beta flag that lets the server switch to a backup model if needed.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMError(Exception):
    """The LLM could not produce a usable analysis."""


# What the AI returns for every message: the three things the chat needs.
@dataclass
class AnalysisResult:
    emotion: Emotion
    risk_level: RiskLevel
    reply: str


# (role, text) pairs, role is "user" or "assistant", oldest first.
History = Sequence[Tuple[str, str]]


def build_messages(history: History, text: str) -> List[dict]:
    """Turn stored history + the new message into a valid alternating message list."""
    msgs: List[dict] = []
    for role, content in list(history) + [("user", text)]:
        if not content:
            continue
        if msgs and msgs[-1]["role"] == role:
            msgs[-1]["content"] += "\n\n" + content     # merge same-role neighbours
        else:
            msgs.append({"role": role, "content": content})
    while msgs and msgs[0]["role"] != "user":           # must start with the user
        msgs.pop(0)
    return msgs


def parse_analysis(raw: str) -> AnalysisResult:
    # Check the AI's JSON answer; anything missing or invalid raises LLMError.
    try:
        data = json.loads(raw)
        result = AnalysisResult(
            emotion=Emotion(data["emotion"]),
            risk_level=RiskLevel(data["risk_level"]),
            reply=str(data["reply"]).strip(),
        )
    except (ValueError, KeyError, TypeError) as exc:
        raise LLMError(f"invalid analysis JSON: {exc}") from exc
    if not result.reply:
        raise LLMError("empty reply")
    return result


# Safe fixed reply used when the AI is down (Arabic by default).
def fallback_reply(language: str) -> str:
    return FALLBACK_REPLIES.get(language, FALLBACK_REPLIES["ar"])


# Provider 1: Anthropic Claude.
class AIService:
    def __init__(self, client: Optional[anthropic.Anthropic] = None):
        self._client = client

    # Create the API client only when first needed (tests pass a fake client instead).
    @property
    def client(self) -> anthropic.Anthropic:
        if self._client is None:
            kwargs = {"timeout": settings.llm_timeout_seconds, "max_retries": 1}
            if settings.anthropic_api_key:
                kwargs["api_key"] = settings.anthropic_api_key
            self._client = anthropic.Anthropic(**kwargs)
        return self._client

    def analyze(self, text: str, history: History, language: str) -> AnalysisResult:
        # Request: system prompt + conversation, and force a JSON answer that matches the schema.
        params = dict(
            model=settings.llm_model,
            max_tokens=4000,
            system=system_prompt(language),
            messages=build_messages(history, text),
            output_config={
                "effort": settings.llm_effort,
                "format": {"type": "json_schema", "schema": ANALYSIS_SCHEMA},
            },
        )
        # Every kind of API failure becomes LLMError, so the chat uses the fallback reply.
        try:
            if settings.llm_fallbacks:
                response = self.client.beta.messages.create(
                    betas=[FALLBACK_BETA], fallbacks="default", **params
                )
            else:
                response = self.client.messages.create(**params)
        except anthropic.RateLimitError as exc:
            logger.warning("Claude rate limited: %s", exc)
            raise LLMError("rate limited") from exc
        except anthropic.APIStatusError as exc:
            logger.error("Claude API error %s: %s", exc.status_code, exc.message)
            raise LLMError(f"api error {exc.status_code}") from exc
        except anthropic.APIConnectionError as exc:      # includes timeouts
            logger.error("Claude connection error: %s", exc)
            raise LLMError("connection error") from exc
        except (anthropic.AnthropicError, TypeError) as exc:  # e.g. no credentials configured
            logger.error("Claude client error: %s", exc)
            raise LLMError("client error") from exc

        # Reject refused or cut-off answers, then read the JSON text.
        if response.stop_reason == "refusal":
            raise LLMError("refusal")
        if response.stop_reason == "max_tokens":
            raise LLMError("output truncated")
        text_block = next((b.text for b in response.content if b.type == "text"), None)
        if text_block is None:
            raise LLMError("no text block")
        return parse_analysis(text_block)


# Provider 2: Google Gemini.
class GeminiService:
    """Same contract as AIService, backed by Google Gemini (google-genai SDK).

    The key comes from Google AI Studio (old keys start with "AIza", newer ones with "AQ.").
    Set GEMINI_VERTEX=true only for a Vertex AI express-mode key.
    """

    def __init__(self, client=None):
        self._client = client

    @property
    def client(self):
        if self._client is None:
            if not settings.gemini_api_key:
                raise LLMError("GEMINI_API_KEY is not set")
            from google import genai            # imported lazily: only needed for this provider
            from google.genai import types
            self._client = genai.Client(
                api_key=settings.gemini_api_key,
                vertexai=settings.gemini_vertex,
                http_options=types.HttpOptions(timeout=int(settings.llm_timeout_seconds * 1000)),
            )
        return self._client

    def analyze(self, text: str, history: History, language: str) -> AnalysisResult:
        from google.genai import types

        # Convert the conversation to Gemini's format ("assistant" is called "model").
        contents = [
            types.Content(role="model" if m["role"] == "assistant" else "user", parts=[types.Part(text=m["content"])])
            for m in build_messages(history, text)
        ]
        # System prompt + force JSON output that matches ANALYSIS_SCHEMA.
        config = types.GenerateContentConfig(
            system_instruction=system_prompt(language),
            response_mime_type="application/json",
            response_json_schema=ANALYSIS_SCHEMA,
            max_output_tokens=4000,
            thinking_config=types.ThinkingConfig(thinking_budget=settings.gemini_thinking_budget),
        )
        try:
            response = self.client.models.generate_content(
                model=settings.gemini_model, contents=contents, config=config
            )
        except LLMError:
            raise
        except Exception as exc:                  # API, network, timeout, auth: all mean "use the fallback"
            logger.error("Gemini error: %s: %s", type(exc).__name__, exc)
            raise LLMError(f"gemini error: {type(exc).__name__}") from exc

        # Check why Gemini stopped: only a normal finish (STOP) is accepted.
        candidate = (response.candidates or [None])[0]
        reason = getattr(getattr(candidate, "finish_reason", None), "name", None)
        if reason == "MAX_TOKENS":
            raise LLMError("output truncated")
        if reason not in (None, "STOP"):
            logger.warning("Gemini stopped with %s", reason)   # e.g. SAFETY: blocked crisis content
            raise LLMError(f"blocked: {reason}")
        if not response.text:
            raise LLMError("no text")
        return parse_analysis(response.text)


# The common interface: anything with analyze() works (real AI or a fake in tests).
class Analyzer(Protocol):
    def analyze(self, text: str, history: History, language: str) -> AnalysisResult: ...


# Pick the provider from the LLM_PROVIDER setting.
def make_ai_service() -> Analyzer:
    return GeminiService() if settings.llm_provider == "gemini" else AIService()


def provider_ready() -> bool:
    """True if the configured provider has an API key (used by the evaluation script)."""
    return bool(settings.gemini_api_key if settings.llm_provider == "gemini" else settings.anthropic_api_key)


# Human-readable model name, used in evaluation reports.
def provider_label() -> str:
    if settings.llm_provider == "gemini":
        return f"{settings.gemini_model} (Gemini)"
    return f"{settings.llm_model} (Claude, effort {settings.llm_effort})"


# One shared AI service for the whole app, created on first use.
_service: Optional[Analyzer] = None


def get_ai_service() -> Analyzer:
    """FastAPI dependency (overridden with a fake in tests)."""
    global _service
    if _service is None:
        _service = make_ai_service()
    return _service
