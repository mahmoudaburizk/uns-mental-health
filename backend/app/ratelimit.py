"""Small in-memory rate limiter (sliding window), no extra dependency.

Protects login (password guessing), registration (account spam) and the chat
(LLM cost / abuse). One app process keeps its own counters, which fits the
single-container deploy; several replicas would need a shared store such as Redis.
"""
import threading
import time
from collections import defaultdict, deque
from typing import Callable, Deque, Dict

from fastapi import HTTPException, Request, status

from app.config import settings


class RateLimiter:
    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: int) -> None:
        """Record one attempt for `key`; raise 429 if it is over `limit` per window."""
        if not settings.rate_limit_enabled or limit <= 0:
            return
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= now - window_seconds:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(q[0] + window_seconds - now) + 1)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests, please try again later",
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    # Behind Railway's proxy uvicorn runs with --proxy-headers, so this is the real client address.
    return request.client.host if request.client else "unknown"


def limit_by_ip(name: str, limit: Callable[[], int], window_seconds: int):
    """Dependency factory: at most limit() requests per IP per window for this route."""

    def dependency(request: Request) -> None:
        limiter.hit(f"{name}:{client_ip(request)}", limit(), window_seconds)

    return dependency
