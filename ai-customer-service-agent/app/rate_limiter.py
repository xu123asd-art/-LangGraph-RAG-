"""Rate limiting middleware using token-bucket algorithm.

Provides per-IP rate limiting for chat endpoints.  The health check,
documentation, and static file routes are exempt.
"""

import logging
import threading
import time
from collections import defaultdict

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config import get_settings

logger = logging.getLogger(__name__)

EXEMPT_PATHS = {"/health", "/docs", "/openapi.json", "/redoc"}


class TokenBucket:
    """Thread-safe token bucket for rate limiting."""

    def __init__(self, rate: float, burst: int):
        self._rate = rate  # tokens per second
        self._burst = burst  # max tokens
        self._tokens = float(burst)
        self._last_refill = time.monotonic()
        self._lock = threading.Lock()

    def consume(self, tokens: int = 1) -> bool:
        """Try to consume *tokens*. Returns ``True`` if allowed."""
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_refill
            self._tokens = min(self._burst, self._tokens + elapsed * self._rate)
            self._last_refill = now

            if self._tokens >= tokens:
                self._tokens -= tokens
                return True
            return False

    def is_full(self) -> bool:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_refill
            self._tokens = min(self._burst, self._tokens + elapsed * self._rate)
            self._last_refill = now
            return self._tokens >= self._burst * 0.99


class RateLimitMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware that enforces per-IP rate limits.

    Exempts ``/health``, ``/docs``, ``/openapi.json``, ``/redoc``.
    Returns ``429 Too Many Requests`` with a ``Retry-After`` header when
    a client exceeds the limit.
    """

    def __init__(self, app, *args, **kwargs):
        super().__init__(app, *args, **kwargs)
        settings = get_settings()
        self._rate = settings.rate_limit_requests_per_minute / 60.0
        self._burst = settings.rate_limit_burst_size
        self._trust_proxy_headers = settings.trust_proxy_headers
        self._buckets: dict[str, TokenBucket] = {}
        self._buckets_lock = threading.RLock()
        self._cleanup_counter = 0

    def _get_bucket(self, key: str) -> TokenBucket:
        """Get or create a token bucket for the given key."""
        with self._buckets_lock:
            if key not in self._buckets:
                self._buckets[key] = TokenBucket(self._rate, self._burst)
            return self._buckets[key]

    def _cleanup_if_needed(self) -> None:
        """Periodically purge stale buckets to prevent memory leaks."""
        self._cleanup_counter += 1
        if self._cleanup_counter < 10_000:
            return
        self._cleanup_counter = 0

        # Remove buckets that have refilled to full capacity (idle clients)
        with self._buckets_lock:
            stale_keys = [
                key
                for key, bucket in self._buckets.items()
                if bucket.is_full()
            ]
            for key in stale_keys:
                del self._buckets[key]

        if stale_keys:
            logger.debug("Rate limiter cleaned up %d idle buckets", len(stale_keys))

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path in EXEMPT_PATHS or request.url.path.startswith("/static"):
            return await call_next(request)

        self._cleanup_if_needed()

        ip = _get_client_ip(
            request,
            trust_proxy_headers=self._trust_proxy_headers,
        )
        bucket = self._get_bucket(ip)

        if not bucket.consume():
            logger.info("Rate limit exceeded for IP: %s", ip)
            return JSONResponse(
                status_code=429,
                content={"detail": "请求过于频繁，请稍后重试。", "retry_after_seconds": 1},
                headers={"Retry-After": "1"},
            )

        return await call_next(request)


def _get_client_ip(
    request: Request,
    trust_proxy_headers: bool = False,
) -> str:
    """Extract the client IP from the request."""
    forwarded = request.headers.get("X-Forwarded-For")
    if trust_proxy_headers and forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
