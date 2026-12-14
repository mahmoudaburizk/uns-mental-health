"""Application settings, loaded from environment variables / backend/.env."""
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # Paths are anchored to the backend folder, so the app works from any working directory.
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str = "sqlite:///./uns.db"

    @field_validator("database_url")
    @classmethod
    def anchor_sqlite_path(cls, v: str) -> str:
        prefix = "sqlite:///./"
        if v.startswith(prefix):
            return f"sqlite:///{BACKEND_DIR / v[len(prefix):]}"
        # Hosts such as Render give "postgres://" or "postgresql://"; use the installed psycopg 3 driver.
        for scheme in ("postgres://", "postgresql://"):
            if v.startswith(scheme):
                return "postgresql+psycopg://" + v[len(scheme):]
        return v
    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 24
    # The browser keeps the token in an httpOnly cookie (JavaScript cannot read it).
    auth_cookie_name: str = "uns_token"

    # Rate limits (per client IP, or per user for the chat). RATE_LIMIT_ENABLED=false turns them off.
    rate_limit_enabled: bool = True
    login_attempts_per_15min: int = 10      # per IP + email: slows password guessing
    login_requests_per_15min: int = 50      # per IP, all emails together
    registrations_per_hour: int = 10        # per IP (a class on one Wi-Fi shares an IP)
    chat_messages_per_minute: int = 15      # per user: protects the LLM quota

    # Therapist dashboard: an open risk case older than this is shown as overdue.
    flag_response_target_minutes: int = 60
    frontend_origin: str = "http://localhost:5173"
    # Built React app (npm run build). If it exists, FastAPI serves it at "/" (single-process deploy).
    frontend_dist: str = str(BACKEND_DIR.parent / "frontend" / "dist")
    # "production" refuses to start with the default JWT secret.
    environment: str = "development"
    # Used to decide what "today" means for daily mood check-ins.
    app_timezone: str = "Africa/Cairo"

    # Which LLM answers the chat: "anthropic" (Claude) or "gemini" (Google).
    llm_provider: str = "anthropic"

    # Gemini: key from Google AI Studio (aistudio.google.com). GEMINI_VERTEX=true only for a Vertex AI key.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_thinking_budget: int = 1024   # small reasoning budget: keeps replies around 3-4 s
    gemini_vertex: bool = False

    # Claude (Sprint 2). If ANTHROPIC_API_KEY is empty the SDK falls back to its
    # usual credential lookup (environment variables / `ant auth login` profile).
    anthropic_api_key: str = ""
    llm_model: str = "claude-opus-5-5"
    llm_effort: str = "low"          # low | medium | high - low keeps chat replies fast
    llm_timeout_seconds: float = 20.0
    llm_retries: int = 1             # extra attempts after a temporary error (5xx, timeout, 429)
    llm_fallbacks: bool = True       # server-side refusal fallback

    # Comma-separated crisis lines shown with the crisis notice, e.g. "Hotline name: number".
    # Verify current numbers before launch.
    crisis_hotlines: str = ""

    # First admin account, created by seed/seed.py
    admin_email: str = ""
    admin_password: str = ""


settings = Settings()

if settings.environment == "production" and settings.jwt_secret == "dev-secret-change-me":
    raise RuntimeError("Set JWT_SECRET to a long random value before running in production.")
