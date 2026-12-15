"""One Google Gemini call per chat message -> emotion, risk level and reply.

AIService wraps the google-genai SDK (key from Google AI Studio, or a Vertex AI express-mode key).

Design (report 4.1.4/4.1.5):
- The local keyword check runs separately (crisis_keywords.py); the chat router combines both.
- Any failure (network, API error, refusal, bad JSON, missing key) raises LLMError so the
  caller can fall back to a safe reply. The chat never breaks because the AI is down.
- Only message text is sent: no name, email or user id.
"""
import json
import logging
import time
from dataclasses import dataclass
from typing import List, Optional, Protocol, Sequence, Tuple

from app.ai.prompts import ANALYSIS_SCHEMA, FALLBACK_REPLIES, system_prompt
from app.config import settings
from app.models import Emotion, RiskLevel

logger = logging.getLogger("uns.ai")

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


def _is_transient(exc: Exception) -> bool:
    """Worth one quick retry: server errors (5xx) and rate limits (429). Not timeouts (already slow)."""
    code = getattr(exc, "code", None)
    return isinstance(code, int) and (code >= 500 or code == 429)


RETRY_DELAY_SECONDS = 0.5
RETRY_ONLY_IF_FASTER_THAN = 6.0   # never retry after a slow failure: the user is already waiting


class AIService:
    """Sends the message to Google Gemini (google-genai SDK) and validates the JSON answer.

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
            from google import genai            # imported lazily: tests use a fake client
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
        start = time.monotonic()
        attempt = 0
        while True:
            try:
                response = self.client.models.generate_content(
                    model=settings.gemini_model, contents=contents, config=config
                )
                break
            except LLMError:
                raise
            except Exception as exc:              # API, network, timeout, auth: all mean "use the fallback"
                elapsed = time.monotonic() - start
                if (_is_transient(exc) and attempt < settings.llm_retries
                        and elapsed < RETRY_ONLY_IF_FASTER_THAN):
                    attempt += 1
                    logger.warning("Gemini %s after %.1fs, retry %d", type(exc).__name__, elapsed, attempt)
                    time.sleep(RETRY_DELAY_SECONDS)
                    continue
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


# The common interface: anything with analyze() works (real Gemini or a fake in tests).
class Analyzer(Protocol):
    def analyze(self, text: str, history: History, language: str) -> AnalysisResult: ...


# The one AI service: Google Gemini.
def make_ai_service() -> Analyzer:
    return AIService()


def provider_ready() -> bool:
    """True if a Gemini API key is configured (used by the evaluation script)."""
    return bool(settings.gemini_api_key)


# Human-readable model name, used in evaluation reports.
def provider_label() -> str:
    return f"{settings.gemini_model} (Gemini)"


# One shared AI service for the whole app, created on first use.
_service: Optional[Analyzer] = None


def get_ai_service() -> Analyzer:
    """FastAPI dependency (overridden with a fake in tests)."""
    global _service
    if _service is None:
        _service = make_ai_service()
    return _service
